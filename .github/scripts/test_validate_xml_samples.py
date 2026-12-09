import tempfile
import unittest
from pathlib import Path

from validate_xml_samples import validate, write_catalog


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
