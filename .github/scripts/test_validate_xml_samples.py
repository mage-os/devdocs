import tempfile
import unittest
from pathlib import Path

from validate_xml_samples import urn_prefixes, validate, write_catalog


class ValidateXmlSamplesTest(unittest.TestCase):
    def test_invalid_sample_fails_with_either_attribute_quote(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            prefixes = {"urn:example:": workdir}
            catalog = workdir / "catalog.xml"
            write_catalog(prefixes, catalog)
            (workdir / "example.xsd").write_text(
                '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
                '<xs:element name="expected" type="xs:string"/></xs:schema>'
            )
            page = workdir / "example.md"
            for quote in ("'", '"'):
                with self.subTest(quote=quote):
                    page.write_text(
                        '```xml\n<unexpected xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
                        f'xsi:noNamespaceSchemaLocation={quote}urn:example:example.xsd{quote}/>\n```\n'
                    )
                    checked, errors = validate(page, prefixes, catalog, workdir)
                    self.assertEqual(1, checked)
                    self.assertTrue(errors)

    def test_module_from_its_own_repository_resolves_by_registered_name(self):
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            source = workdir / "mageos"
            (source / "lib/internal/Magento/Framework").mkdir(parents=True)
            (source / "app/code").mkdir(parents=True)
            module = workdir / "module-example"
            (module / "etc").mkdir(parents=True)
            (module / "registration.php").write_text(
                "<?php\n\\Magento\\Framework\\Component\\ComponentRegistrar::register(\n"
                "    \\Magento\\Framework\\Component\\ComponentRegistrar::MODULE,\n"
                "    'MageOS_Example',\n    __DIR__\n);\n"
            )
            (module / "etc/example.xsd").write_text(
                '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
                '<xs:element name="expected" type="xs:string"/></xs:schema>'
            )
            prefixes = urn_prefixes(source, [module])
            self.assertEqual(module, prefixes["urn:magento:module:MageOS_Example:"])
            catalog = workdir / "catalog.xml"
            write_catalog(prefixes, catalog)
            page = workdir / "example.md"
            page.write_text(
                '```xml\n<expected xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
                'xsi:noNamespaceSchemaLocation="urn:magento:module:MageOS_Example:etc/example.xsd"/>\n```\n'
            )
            self.assertEqual((1, []), validate(page, prefixes, catalog, workdir))
