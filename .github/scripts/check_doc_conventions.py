#!/usr/bin/env python3
"""Check the docs pages against the writing conventions in contributing-to-mage-os.md.

Usage:
    check_doc_conventions.py [FILE.md ...]

Without arguments, every page in the repository root is checked. README.md,
documentation.md (the navigation) and the files in SKIP are not pages and are
skipped.

A page passes when:
- it starts with front matter that has a description of at most 160 characters
  without ": " (which breaks the YAML) and a keywords line,
- it has exactly one "# " heading outside code blocks and a [TOC] marker,
- every code block names its language, and command blocks use bash, not shell,
- no PHP sample has declare(strict_types=1); straight after <?php, without the
  blank line between them,
- no prose line is longer than 120 characters. Tables, headings, HTML, code
  blocks and lines that hold a single word, link or code span are exempt,
- every link to a section (#content-...) on the page itself or on another page
  points to a heading that exists. The site builds the anchors like
  league/commonmark's SlugNormalizer, with the prefix "content-".
"""

import functools
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP = {"README.md", "documentation.md", "AGENTS.md", "CLAUDE.md"}
MAX_LINE = 120
MAX_DESCRIPTION = 160
# A word, keeping a link or a code span together, as a line can't be broken inside them.
WORD = re.compile(r"[^\s`\[]*\[[^\]]*\]\([^)]*\)\S*|[^\s`]*`[^`]+`\S*|\S+")
FENCE = re.compile(r"^(?P<indent>\s*)(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
SECTION_LINK = re.compile(r"\]\((?:/docs/\{\{version\}\}/(?P<page>[^)#\s]+))?#(?P<anchor>[^)\s]+)\)")
ANCHOR_PREFIX = "content-"


def slug(heading):
    """Build the anchor of a heading the way league/commonmark's SlugNormalizer does."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    text = re.sub(r"<[^>]+>", "", text).replace("`", "").replace("*", "")
    text = re.sub(r"\s+", "-", text.strip().lower())
    return "".join(c for c in text if c == "-" or unicodedata.category(c)[0] in "LM" or unicodedata.category(c) in ("Nd", "Nl"))


@functools.lru_cache(maxsize=None)
def anchors(path):
    """Return the anchors of every heading of a page, with -1, -2 ... for repeated headings."""
    found = set()
    fence = None
    for line in path.read_text(encoding="utf-8").split("\n"):
        match = FENCE.match(line)
        if fence is None and match:
            fence = match.group("fence")
        elif fence is not None:
            if match and match.group("fence").startswith(fence) and not match.group("info").strip():
                fence = None
        elif re.match(r"^#{1,6} ", line):
            base = slug(line.lstrip("#").strip())
            name, count = base, 0
            while name in found:
                count += 1
                name = f"{base}-{count}"
            found.add(name)
    return found


def check(path):
    """Return a list of (line number, message) for one page."""
    lines = path.read_text(encoding="utf-8").split("\n")
    errors = []

    body_start = 0
    if lines and lines[0] == "---" and "---" in lines[1:]:
        end = lines.index("---", 1)
        body_start = end + 1
        fields = {}
        for number, line in enumerate(lines[1:end], 2):
            key, _, value = line.partition(":")
            fields[key.strip()] = (number, value.strip())
        number, description = fields.get("description", (1, ""))
        if not description:
            errors.append((number, "front matter has no description"))
        elif len(description) > MAX_DESCRIPTION:
            errors.append((number, f"description is {len(description)} characters, the limit is {MAX_DESCRIPTION}"))
        elif ": " in description and description[0] not in "\"'":
            errors.append((number, 'description contains ": ", which breaks the YAML; rephrase it'))
        if not fields.get("keywords", (0, ""))[1]:
            errors.append((1, "front matter has no keywords"))
    else:
        errors.append((1, "page has no front matter"))

    headings = []
    has_toc = False
    fence = None
    php_open = None
    for number, line in enumerate(lines[body_start:], body_start + 1):
        match = FENCE.match(line)
        if fence is None and match:
            fence = match.group("fence")
            info = match.group("info").strip()
            language = info.split()[0] if info else ""
            if not language:
                errors.append((number, "code block has no language"))
            elif language == "shell":
                errors.append((number, "use ```bash for commands, not ```shell"))
            php_open = number if language == "php" else None
            continue
        if fence is not None:
            if match and match.group("fence").startswith(fence) and not match.group("info").strip():
                fence = None
            elif php_open is not None:
                if number == php_open + 1 and line.strip() != "<?php":
                    php_open = None
                elif number == php_open + 2:
                    if line.startswith("declare("):
                        errors.append((number, "put a blank line between <?php and declare(strict_types=1);"))
                    php_open = None
            continue

        for link in SECTION_LINK.finditer(line):
            target = path.parent / f"{link.group('page')}.md" if link.group("page") else path
            anchor = link.group("anchor")
            if not target.exists():
                continue
            if not anchor.startswith(ANCHOR_PREFIX):
                errors.append((number, f"section link #{anchor} needs the prefix #{ANCHOR_PREFIX}"))
            elif anchor[len(ANCHOR_PREFIX):] not in anchors(target):
                errors.append((number, f"section link #{anchor} matches no heading of {target.name}"))

        stripped = line.strip()
        if line.startswith("# "):
            headings.append(number)
        if stripped == "[TOC]":
            has_toc = True
        if len(line) <= MAX_LINE or stripped.startswith(("|", "#", "<")):
            continue
        words = re.sub(r"^(>\s*)?([-*]\s+|\d+\.\s+)?", "", stripped)
        if len(WORD.findall(words)) > 1:
            errors.append((number, f"line is {len(line)} characters, the limit is {MAX_LINE}"))

    if len(headings) != 1:
        errors.append((headings[1] if len(headings) > 1 else 1, f"page has {len(headings)} H1 headings, expected 1"))
    if not has_toc:
        errors.append((1, "page has no [TOC] marker"))
    return errors


def main(arguments):
    paths = [Path(argument) for argument in arguments] or sorted(ROOT.glob("*.md"))
    failed = 0
    for path in paths:
        if path.name in SKIP or path.suffix != ".md":
            continue
        for number, message in check(path):
            print(f"{path}:{number}: {message}")
            failed += 1
    if failed:
        print(f"{failed} problem(s). See 'Writing conventions' in contributing-to-mage-os.md.")
        return 1
    print("All pages follow the conventions.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
