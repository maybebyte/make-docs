#!/usr/bin/env python3
"""Property tests for validate_output.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from hypothesis import given, settings, strategies as st

from validate_output import (
    is_plausible_link_target,
    parse_sections,
    strip_code_regions,
    validate_work_phase_doc,
)


PROPERTY_SETTINGS = settings(max_examples=100, deadline=None)

SECTION_TEXT_ALPHABET = list(
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    " .,;:!?_-/()[]{}"
)
PLAIN_TEXT_ALPHABET = SECTION_TEXT_ALPHABET + ["\n", "\t", "#"]
CODE_SAFE_ALPHABET = list("abcdefghijklmnopqrstuvwxyz0123456789 -_./:;()[]{}")

BODY_LINE = st.text(alphabet=SECTION_TEXT_ALPHABET, max_size=60)
PLAIN_TEXT_WITHOUT_CODE_MARKERS = st.text(alphabet=PLAIN_TEXT_ALPHABET, max_size=300)
CODE_LINE = st.text(alphabet=CODE_SAFE_ALPHABET, min_size=1, max_size=50)
PATH_COMPONENT = st.from_regex(r"[A-Za-z0-9_-]{1,12}", fullmatch=True)
STAGE_TASK_COUNTS = st.lists(st.integers(min_value=1, max_value=5), min_size=1, max_size=4)


def _partition_task_ids(task_ids: list[int], stage_counts: list[int]) -> list[list[int]]:
    stages: list[list[int]] = []
    cursor = 0
    for count in stage_counts:
        stages.append(task_ids[cursor : cursor + count])
        cursor += count
    return stages


def _phase_doc(
    stage_task_ids: list[list[int]],
    acceptance_by_stage: list[list[str]] | None = None,
) -> str:
    lines = [
        "## Purpose",
        "Generated phase fixture.",
        "## Overview",
        "Generated overview.",
        "## Source PRD Docs",
        "- PRD fixture.",
    ]

    for index, task_ids in enumerate(stage_task_ids, start=1):
        lines.extend(
            [
                f"## Stage {index} - Generated",
                "### Tasks",
            ]
        )
        lines.extend(f"- [ ] t{task_id}: Generated task." for task_id in task_ids)
        lines.append("### Acceptance criteria")
        if acceptance_by_stage is None:
            lines.append(f"- Acceptance criterion {index}.")
        else:
            lines.extend(acceptance_by_stage[index - 1])
        lines.extend(
            [
                "### Dependencies",
                "- None.",
            ]
        )

    return "\n".join(lines) + "\n"


def _validate_phase_doc(text: str) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "01-generated.md"
        path.write_text(text, encoding="utf-8")
        errors: list[str] = []
        validate_work_phase_doc(path, text, parse_sections(text), errors)
        return errors


def _relative_path(components: list[str], prefix: str = "") -> str:
    return prefix + "/".join(components)


class ParseSectionsProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(st.lists(st.lists(BODY_LINE, max_size=5), min_size=1, max_size=8))
    def test_unique_double_hash_sections_map_to_stripped_bodies(
        self,
        bodies: list[list[str]],
    ) -> None:
        lines: list[str] = []
        expected: dict[str, str] = {}
        for index, body_lines in enumerate(bodies, start=1):
            title = f"Heading {index}"
            lines.append(f"## {title}")
            lines.extend(body_lines)
            expected[title] = "\n".join(body_lines).strip()

        self.assertEqual(parse_sections("\n".join(lines)), expected)

    @PROPERTY_SETTINGS
    @given(
        st.lists(
            st.tuples(
                st.sampled_from(("# ", "### ", "#### ", "##", " ## ", "\t## ")),
                PATH_COMPONENT,
            ),
            min_size=1,
            max_size=20,
        )
    )
    def test_non_double_hash_space_headings_do_not_create_sections(
        self,
        headings: list[tuple[str, str]],
    ) -> None:
        text = "\n".join(f"{prefix}{title}" for prefix, title in headings)

        self.assertEqual(parse_sections(text), {})

    @PROPERTY_SETTINGS
    @given(st.lists(BODY_LINE, max_size=5), st.lists(BODY_LINE, max_size=5))
    def test_duplicate_section_heading_uses_last_body(
        self,
        first_body: list[str],
        last_body: list[str],
    ) -> None:
        text = "\n".join(["## Repeated", *first_body, "## Repeated", *last_body])

        self.assertEqual(parse_sections(text), {"Repeated": "\n".join(last_body).strip()})


class StripCodeRegionsProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(
        before=st.lists(CODE_LINE, max_size=5),
        code=st.lists(CODE_LINE, min_size=1, max_size=8),
        after=st.lists(CODE_LINE, max_size=5),
        fence_char=st.sampled_from(("`", "~")),
        fence_len=st.integers(min_value=3, max_value=6),
        trailing_newline=st.booleans(),
    )
    def test_fenced_code_stripping_preserves_line_count(
        self,
        before: list[str],
        code: list[str],
        after: list[str],
        fence_char: str,
        fence_len: int,
        trailing_newline: bool,
    ) -> None:
        fence = fence_char * fence_len
        text = "\n".join([*before, fence, *code, fence, *after])
        if trailing_newline:
            text += "\n"

        self.assertEqual(len(strip_code_regions(text).splitlines()), len(text.splitlines()))

    @PROPERTY_SETTINGS
    @given(PLAIN_TEXT_WITHOUT_CODE_MARKERS)
    def test_plain_text_without_code_markers_is_unchanged(self, text: str) -> None:
        self.assertEqual(strip_code_regions(text), text)

    @PROPERTY_SETTINGS
    @given(
        token=st.integers(min_value=0, max_value=1_000_000),
        fence_char=st.sampled_from(("`", "~")),
        fence_len=st.integers(min_value=3, max_value=6),
    )
    def test_fenced_code_contents_removed_and_prose_preserved(
        self,
        token: int,
        fence_char: str,
        fence_len: int,
    ) -> None:
        before = f"before prose {token}"
        after = f"after prose {token}"
        marker = f"CODE_REGION_{token}_REMOVED"
        fence = fence_char * fence_len
        text = f"{before}\n{fence}\n{marker}\n{fence}\n{after}\n"

        stripped = strip_code_regions(text)

        self.assertIn(before, stripped)
        self.assertIn(after, stripped)
        self.assertNotIn(marker, stripped)


class LinkTargetProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(PATH_COMPONENT, PATH_COMPONENT)
    def test_rejects_targets_with_commas(self, left: str, right: str) -> None:
        self.assertFalse(is_plausible_link_target(f"{left},{right}"))

    @PROPERTY_SETTINGS
    @given(PATH_COMPONENT, PATH_COMPONENT)
    def test_rejects_targets_with_ellipses(self, left: str, right: str) -> None:
        self.assertFalse(is_plausible_link_target(f"{left}...{right}"))

    @PROPERTY_SETTINGS
    @given(PATH_COMPONENT, st.sampled_from(("'", '"')))
    def test_rejects_targets_with_leading_quotes(self, target: str, quote: str) -> None:
        self.assertFalse(is_plausible_link_target(f"{quote}{target}"))

    @PROPERTY_SETTINGS
    @given(PATH_COMPONENT, st.sampled_from(("'", '"')))
    def test_rejects_targets_with_trailing_quotes(self, target: str, quote: str) -> None:
        self.assertFalse(is_plausible_link_target(f"{target}{quote}"))

    @PROPERTY_SETTINGS
    @given(PATH_COMPONENT, PATH_COMPONENT)
    def test_rejects_targets_with_unescaped_spaces(self, left: str, right: str) -> None:
        self.assertFalse(is_plausible_link_target(f"{left} {right}"))

    @PROPERTY_SETTINGS
    @given(
        components=st.lists(PATH_COMPONENT, min_size=1, max_size=5),
        prefix=st.sampled_from(("", "./", "../")),
        suffix=st.sampled_from(("", ".md", ".txt", "#anchor")),
    )
    def test_accepts_ordinary_relative_path_components(
        self,
        components: list[str],
        prefix: str,
        suffix: str,
    ) -> None:
        target = _relative_path([*components[:-1], components[-1] + suffix], prefix=prefix)

        self.assertTrue(is_plausible_link_target(target))

    @PROPERTY_SETTINGS
    @given(st.lists(PATH_COMPONENT, min_size=2, max_size=5))
    def test_accepts_escaped_spaces(self, words: list[str]) -> None:
        self.assertTrue(is_plausible_link_target(r"\ ".join(words)))


class WorkPhaseValidationProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(STAGE_TASK_COUNTS)
    def test_sequential_task_ids_across_generated_stages_validate(
        self,
        stage_counts: list[int],
    ) -> None:
        total_tasks = sum(stage_counts)
        task_ids = list(range(1, total_tasks + 1))
        text = _phase_doc(_partition_task_ids(task_ids, stage_counts))

        self.assertEqual(_validate_phase_doc(text), [])

    @PROPERTY_SETTINGS
    @given(STAGE_TASK_COUNTS)
    def test_gap_task_ids_produce_errors(self, stage_counts: list[int]) -> None:
        total_tasks = sum(stage_counts)
        task_ids = list(range(1, total_tasks + 1))
        task_ids[-1] = total_tasks + 1
        text = _phase_doc(_partition_task_ids(task_ids, stage_counts))

        errors = _validate_phase_doc(text)

        self.assertTrue(any("expected" in error and "found" in error for error in errors), errors)

    @PROPERTY_SETTINGS
    @given(STAGE_TASK_COUNTS.filter(lambda counts: sum(counts) >= 2))
    def test_duplicate_task_ids_produce_errors(self, stage_counts: list[int]) -> None:
        total_tasks = sum(stage_counts)
        task_ids = list(range(1, total_tasks + 1))
        task_ids[-1] = task_ids[-2]
        text = _phase_doc(_partition_task_ids(task_ids, stage_counts))

        errors = _validate_phase_doc(text)

        self.assertTrue(any("duplicate task id" in error for error in errors), errors)

    @PROPERTY_SETTINGS
    @given(STAGE_TASK_COUNTS, st.sampled_from(("[ ]", "[x]", "[X]")))
    def test_acceptance_checkbox_bullets_produce_errors(
        self,
        stage_counts: list[int],
        checkbox: str,
    ) -> None:
        total_tasks = sum(stage_counts)
        stage_task_ids = _partition_task_ids(list(range(1, total_tasks + 1)), stage_counts)
        acceptance = [[f"- Acceptance criterion {index}."] for index in range(1, len(stage_counts) + 1)]
        acceptance[0] = [f"- {checkbox} Generated acceptance."]
        text = _phase_doc(stage_task_ids, acceptance_by_stage=acceptance)

        errors = _validate_phase_doc(text)

        self.assertTrue(any("must be plain bullets, not checkboxes" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main()
