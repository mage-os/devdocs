#!/usr/bin/env python3
"""Validate the XML samples in the docs against the Mage-OS XSD files.

Usage:
    validate_xml_samples.py --source <mageos-magento2 checkout> [--module <module checkout> ...] FILE.md [FILE.md ...]

Every fenced ```xml block that names its schema with xsi:noNamespaceSchemaLocation
is a complete file, so it is validated with xmllint against that schema. Blocks
without a schema location are fragments and are skipped. To skip a complete file
on purpose, for example a sample that shows a mistake, use ```xml no-validate as
the opening fence.

The urn:magento:* locations, including the ones the XSD files use to include each
other, are resolved through a generated XML catalog, the same way Magento's
UrnResolver maps them to files. Mage-OS modules that live in their own repository,
such as MageOS_AdminActivityLog, are added with --module; their name comes from
their registration.php.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

OPENING_FENCE = re.compile(r"^(?P<indent> {0,3})(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
SCHEMA_LOCATION = re.compile(r"""xsi:noNamespaceSchemaLocation\s*=\s*(?P<quote>["'])(?P<urn>[^"']+)(?P=quote)""")
XMLLINT_ERROR = re.compile(r"^(?P<file>[^:]+):(?P<line>\d+): (?P<message>.+)$")
REGISTRATION = re.compile(r"""ComponentRegistrar::MODULE\s*,\s*(?P<quote>["'])(?P<name>\w+_\w+)(?P=quote)""")

# Library components that have their own URN prefix instead of urn:magento:framework.
FRAMEWORK_LIBRARIES = {
    "framework-amqp": "Amqp",
    "framework-bulk": "Bulk",
    "framework-message-queue": "MessageQueue",
}


def module_name(directory: Path) -> str:
    """Read the module name, such as MageOS_AdminActivityLog, from a module's registration.php."""
    registration = directory / "registration.php"
    match = REGISTRATION.search(registration.read_text(encoding="utf-8"))
    if not match:
        raise ValueError(f"{registration} doesn't register a module")
    return match.group("name")


def urn_prefixes(source: Path, modules=()) -> dict:
    """Map each urn:magento:* prefix to the directory it points to."""
    framework = source / "lib/internal/Magento/Framework"
    prefixes = {"urn:magento:framework:": framework}
    for urn_name, directory in FRAMEWORK_LIBRARIES.items():
        prefixes[f"urn:magento:{urn_name}:"] = framework / directory
    for vendor in sorted((source / "app/code").iterdir()):
        if not vendor.is_dir():
            continue
        for module in sorted(vendor.iterdir()):
            if module.is_dir():
                prefixes[f"urn:magento:module:{vendor.name}_{module.name}:"] = module
    for directory in modules:
        prefixes[f"urn:magento:module:{module_name(directory)}:"] = directory
    return prefixes


def write_catalog(prefixes: dict, path: Path) -> None:
    entries = []
    for prefix, directory in prefixes.items():
        target = directory.resolve().as_uri() + "/"
        entries.append(f'  <rewriteURI uriStartString="{prefix}" rewritePrefix="{target}"/>')
        entries.append(f'  <rewriteSystem systemIdStartString="{prefix}" rewritePrefix="{target}"/>')
    path.write_text(
        '<?xml version="1.0"?>\n'
        '<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">\n'
        + "\n".join(entries)
        + "\n</catalog>\n",
        encoding="utf-8",
    )


def resolve(urn: str, prefixes: dict):
    for prefix, directory in prefixes.items():
        if urn.startswith(prefix):
            return directory / urn[len(prefix):]
    return None


def xml_blocks(path: Path):
    """Yield (first content line number, info string, content) for each fenced xml block."""
    lines = path.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        opening = OPENING_FENCE.match(lines[index])
        if not opening:
            index += 1
            continue
        fence = opening.group("fence")
        info = opening.group("info").strip()
        indent = len(opening.group("indent"))
        closing = re.compile(rf"^ {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}\s*$")
        end = index + 1
        while end < len(lines) and not closing.match(lines[end]):
            end += 1
        words = info.split()
        if words and words[0].lower() == "xml":
            body = [line[indent:] if line[:indent].strip() == "" else line for line in lines[index + 1:end]]
            yield index + 2, words[1:], "\n".join(body) + "\n"
        index = end + 1


def annotate(path: str, line: int, message: str) -> str:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return f"::error file={path},line={line}::{message}"
    return f"{path}:{line}: {message}"


def validate(markdown: Path, prefixes: dict, catalog: Path, workdir: Path):
    """Return (number of samples checked, list of error lines)."""
    checked, errors = 0, []
    for first_line, flags, content in xml_blocks(markdown):
        if "no-validate" in flags:
            continue
        location = SCHEMA_LOCATION.search(content)
        if not location:
            continue
        checked += 1
        urn = location.group("urn")
        schema = resolve(urn, prefixes)
        if schema is None or not schema.is_file():
            errors.append(annotate(str(markdown), first_line, f"Unknown schema location {urn}"))
            continue
        sample = workdir / "sample.xml"
        sample.write_text(content, encoding="utf-8")
        result = subprocess.run(
            ["xmllint", "--noout", "--nonet", "--schema", str(schema), str(sample)],
            capture_output=True,
            text=True,
            env={**os.environ, "XML_CATALOG_FILES": str(catalog)},
        )
        if result.returncode == 0:
            continue
        for raw in result.stderr.splitlines():
            match = XMLLINT_ERROR.match(raw)
            if "No precomputed value available" in raw:
                continue
            if match and match.group("file") == str(sample):
                line = first_line + int(match.group("line")) - 1
                errors.append(annotate(str(markdown), line, match.group("message")))
            elif raw.strip() and not raw.endswith("fails to validate") and "^" not in raw:
                errors.append(annotate(str(markdown), first_line, raw.strip()))
    return checked, errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True, type=Path, help="Checkout of mage-os/mageos-magento2")
    parser.add_argument(
        "--module", action="append", default=[], type=Path,
        help="Checkout of a Mage-OS module that lives in its own repository (repeatable)",
    )
    parser.add_argument("files", nargs="+", type=Path, help="Markdown files to check")
    args = parser.parse_args()

    prefixes = urn_prefixes(args.source, args.module)
    total, failures = 0, []
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        catalog = workdir / "catalog.xml"
        write_catalog(prefixes, catalog)
        for markdown in args.files:
            if markdown.suffix != ".md" or not markdown.is_file():
                continue
            checked, errors = validate(markdown, prefixes, catalog, workdir)
            total += checked
            failures.extend(errors)

    for failure in failures:
        print(failure)
    print(f"Checked {total} XML sample(s): {len(failures)} error(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
