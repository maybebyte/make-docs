#!/usr/bin/env python3
"""Property tests for check_markdown_style.py."""

from __future__ import annotations

import unittest
from pathlib import Path

from hypothesis import given, settings, strategies as st

import check_markdown_style as checker


PROPERTY_SETTINGS = settings(max_examples=100, deadline=None)

SAFE_LINE_ALPHABET = list(
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    " \t.,;:!?_-/()[]{}#>*+|`~='\""
)
SAFE_LINE = st.text(alphabet=SAFE_LINE_ALPHABET, max_size=100)
GENERATED_LINES = st.lists(SAFE_LINE, max_size=40)
GENERATED_TEXT = st.builds(
    lambda lines, trailing_newline: "\n".join(lines) + ("\n" if trailing_newline else ""),
    GENERATED_LINES,
    st.booleans(),
)
PROTECTED_BLOCK_TYPES = (
    "frontmatter",
    "code-fence",
    "comment",
    "table",
    "blockquote",
    "list",
    "indented",
)
AUTO_FIXED_RULES = {"block-spacing", "paragraph-wrap"}


def _protected_block_lines(block_type: str) -> list[str]:
    if block_type == "frontmatter":
        return ["---", "title: generated", "---"]
    if block_type == "code-fence":
        return ["```md", "generated code", "```"]
    if block_type == "comment":
        return ["<!-- generated", "comment -->"]
    if block_type == "table":
        return ["| Column | Value |", "| --- | --- |", "| generated | value |"]
    if block_type == "blockquote":
        return ["> generated quote"]
    if block_type == "list":
        return ["- generated list item"]
    if block_type == "indented":
        return ["    generated indented line"]
    raise AssertionError(f"unknown protected block type: {block_type}")


class MarkdownStyleProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(GENERATED_LINES)
    def test_parse_blocks_are_ordered_non_overlapping_and_bounded(
        self,
        lines: list[str],
    ) -> None:
        blocks = checker.parse_blocks(lines)
        previous_end = -1

        for block in blocks:
            self.assertGreaterEqual(block.start, 0)
            self.assertLessEqual(block.start, block.end)
            self.assertLess(block.end, len(lines))
            self.assertGreater(block.start, previous_end)
            previous_end = block.end

    @PROPERTY_SETTINGS
    @given(st.sampled_from(PROTECTED_BLOCK_TYPES))
    def test_protected_block_types_are_marked_protected(self, block_type: str) -> None:
        blocks = checker.parse_blocks(_protected_block_lines(block_type))
        matching = [block for block in blocks if block.block_type == block_type]

        self.assertTrue(matching, f"missing generated {block_type!r} block: {blocks!r}")
        self.assertTrue(all(block.protected for block in matching), matching)

    @PROPERTY_SETTINGS
    @given(GENERATED_TEXT)
    def test_fix_text_is_idempotent(self, text: str) -> None:
        fixed = checker.fix_text(text)

        self.assertEqual(checker.fix_text(fixed), fixed)

    @PROPERTY_SETTINGS
    @given(GENERATED_TEXT)
    def test_fix_text_preserves_trailing_newline_presence(self, text: str) -> None:
        self.assertEqual(checker.fix_text(text).endswith("\n"), text.endswith("\n"))

    @PROPERTY_SETTINGS
    @given(GENERATED_TEXT)
    def test_fix_text_removes_fixable_auto_fixed_findings(self, text: str) -> None:
        fixed = checker.fix_text(text)
        remaining_auto_fixable = [
            finding
            for finding in checker.scan_text(Path("generated.md"), fixed)
            if finding.fixable and finding.rule in AUTO_FIXED_RULES
        ]

        self.assertEqual(remaining_auto_fixable, [])


if __name__ == "__main__":
    unittest.main()
