import tempfile
import unittest
from pathlib import Path

from check_doc_conventions import check

PAGE = """---
description: A short description.
keywords: Mage-OS, example
---

# Example page

[TOC]

{body}
"""


class CheckDocConventionsTest(unittest.TestCase):
    def messages(self, body, page=PAGE):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example.md"
            path.write_text(page.format(body=body))
            return [message for _, message in check(path)]

    def test_page_that_follows_the_conventions_passes(self):
        body = "Text.\n\n```bash\nbin/magento cache:flush\n```\n\n```php\n<?php\n\ndeclare(strict_types=1);\n```\n"
        self.assertEqual([], self.messages(body))

    def test_code_block_without_language_or_with_shell_fails(self):
        self.assertIn("code block has no language", self.messages("```\nls\n```"))
        self.assertIn("use ```bash for commands, not ```shell", self.messages("```shell\nls\n```"))

    def test_nested_fence_is_not_read_as_a_new_block(self):
        self.assertEqual([], self.messages("````markdown\n```\nls\n```\n````"))

    def test_declare_straight_after_php_tag_fails(self):
        self.assertTrue(self.messages("```php\n<?php\ndeclare(strict_types=1);\n```"))
        self.assertEqual([], self.messages("```php\n<?php\n/** @var $block */\n```"))

    def test_heading_inside_code_block_is_not_an_h1(self):
        self.assertEqual([], self.messages("```bash\n# a comment\nls\n```"))
        self.assertIn("page has 2 H1 headings, expected 1", self.messages("# Second"))

    def test_long_prose_line_fails_but_a_long_link_passes(self):
        self.assertTrue(self.messages("word " * 30))
        self.assertEqual([], self.messages("- [A long link text](/docs/{{version}}/" + "x" * 120 + "):"))
        self.assertEqual([], self.messages("| " + "cell " * 30 + "|"))

    def test_missing_front_matter_fields_and_toc_fail(self):
        page = "---\ndescription: Has: a colon.\n---\n\n# Example\n\n{body}\n"
        messages = self.messages("Text.", page)
        self.assertIn('description contains ": ", which breaks the YAML; rephrase it', messages)
        self.assertIn("front matter has no keywords", messages)
        self.assertIn("page has no [TOC] marker", messages)

    def test_section_links_need_the_prefix_and_an_existing_heading(self):
        body = "## Run a `bin/magento` command\n\nSee [it](#content-run-a-binmagento-command)."
        self.assertEqual([], self.messages(body))
        self.assertIn("section link #run-a-binmagento-command needs the prefix #content-",
                      self.messages("## Run it\n\n[it](#run-a-binmagento-command)"))
        self.assertIn("section link #content-db_schema matches no heading of example.md",
                      self.messages("## db_schema.xml\n\n[it](#content-db_schema)"))
        self.assertEqual([], self.messages("## db_schema.xml\n\n[it](#content-dbschemaxml)"))


if __name__ == "__main__":
    unittest.main()
