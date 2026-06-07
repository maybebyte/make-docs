#!/usr/bin/env python3
"""Property tests for closeout-phase fast-path helper scripts."""

from __future__ import annotations

import re
import string
import tempfile
import unittest
from pathlib import Path
from typing import Any

from hypothesis import example, given, settings, strategies as st

import closeout_history
import closeout_probe
import closeout_validate
import guide_coverage_probe
import work_phase_state


PROPERTY_SETTINGS = settings(max_examples=100, deadline=None)

PATH_SEGMENT = st.text(
    alphabet=string.ascii_lowercase + string.ascii_uppercase + string.digits + "-_",
    min_size=1,
    max_size=12,
)
PATH = st.lists(PATH_SEGMENT, min_size=1, max_size=4).map("/".join)
NAME_STATUS = st.sampled_from(["M", "A", "D", "T", "U", "R100", "R075", "C100"])
PORCELAIN_STATUS = st.sampled_from(list(" MADRCU!"))
COMMAND_TEXT = st.text(
    alphabet=string.ascii_letters + string.digits + " -_./:=+",
    min_size=0,
    max_size=40,
)
COORDINATE = st.fixed_dictionaries(
    {
        "w": st.integers(min_value=0, max_value=500),
        "r": st.integers(min_value=0, max_value=500),
        "p": st.one_of(st.none(), st.integers(min_value=1, max_value=500)),
    }
)
GUIDE_TOKENS = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel"]
CONSOLIDATED_PYTHON_RUNNER = "python3 -B scripts/run-python-tests.py"
PYTHON_HELPER_PATH = st.one_of(
    st.builds(
        lambda skill, script: f"packages/skills/{skill}/scripts/{script}.py",
        PATH_SEGMENT,
        PATH_SEGMENT,
    ),
    st.builds(lambda name: f"packages/docs/tests/test_{name}.py", PATH_SEGMENT),
    st.just("packages/docs/template/.make-docs/scripts/check_path_hygiene.py"),
    st.just("scripts/run-python-tests.py"),
    st.just("pyproject.toml"),
)
NON_PYTHON_NON_HELPER_PATH = st.one_of(
    st.builds(lambda skill: f"packages/skills/{skill}/SKILL.md", PATH_SEGMENT),
    st.builds(
        lambda skill, script: f"packages/skills/{skill}/scripts/{script}.md",
        PATH_SEGMENT,
        PATH_SEGMENT,
    ),
    st.builds(lambda name: f"packages/docs/tests/helper_{name}.py", PATH_SEGMENT),
    st.builds(lambda name: f"docs/guides/developer/{name}.md", PATH_SEGMENT),
    st.builds(lambda name: f"scripts/{name}.sh", PATH_SEGMENT),
    st.builds(
        lambda name: f"packages/docs/template/.make-docs/scripts/helper_{name}.py",
        PATH_SEGMENT,
    ),
)


def coordinate_path(w: int, r: int, p: int, t: int, source_id: int) -> str:
    return f"docs/work/2026-06-06-w{w}-r{r}-source-{source_id}/{p:02d}-t{t}-phase.md"


def expected_coordinate_label(coordinate: dict[str, int | None]) -> str:
    parts = [f"W{coordinate['w']}", f"R{coordinate['r']}"]
    if coordinate.get("p") is not None:
        parts.append(f"P{coordinate['p']}")
    return " ".join(parts)


def expected_coordinate_slug(coordinate: dict[str, int | None]) -> str:
    parts = [f"w{coordinate['w']}", f"r{coordinate['r']}"]
    if coordinate.get("p") is not None:
        parts.append(f"p{coordinate['p']}")
    return "-".join(parts)


class CloseoutProbeProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(records=st.lists(st.tuples(NAME_STATUS, PATH), max_size=20), staged=st.booleans())
    def test_parse_name_status_records_have_required_fields_and_stage_inverse(
        self, records: list[tuple[str, str]], staged: bool
    ) -> None:
        output = "\n".join(f"{status}\t{path}" for status, path in records)

        parsed = closeout_probe.parse_name_status(output, staged)

        for record in parsed.values():
            self.assertTrue({"path", "gitStatus", "staged", "unstaged"}.issubset(record))
            self.assertEqual(record["path"], next(path for path, value in parsed.items() if value is record))
            self.assertEqual(record["staged"], staged)
            self.assertEqual(record["unstaged"], not staged)

    @PROPERTY_SETTINGS
    @given(staged=st.booleans(), status=st.sampled_from(["R100", "R075", "C100"]), old_path=PATH)
    def test_parse_name_status_rename_rows_use_final_path(
        self, staged: bool, status: str, old_path: str
    ) -> None:
        new_path = f"{old_path}-renamed"
        output = f"{status}\t{old_path}\t{new_path}\n"

        parsed = closeout_probe.parse_name_status(output, staged)

        self.assertEqual(list(parsed), [new_path])
        self.assertEqual(parsed[new_path]["path"], new_path)
        self.assertEqual(parsed[new_path]["gitStatus"], status)

    @PROPERTY_SETTINGS
    @given(paths=st.lists(PATH, max_size=20))
    def test_parse_status_short_untracked_entries(self, paths: list[str]) -> None:
        output = "\n".join(f"?? {path}" for path in paths)

        entries = closeout_probe.parse_status_short(output)

        self.assertEqual(
            entries,
            [{"path": path, "index": "?", "workingTree": "?"} for path in paths],
        )

    @PROPERTY_SETTINGS
    @given(entries=st.lists(st.tuples(PORCELAIN_STATUS, PORCELAIN_STATUS, PATH), max_size=20))
    def test_parse_status_short_two_column_entries_preserve_statuses(
        self, entries: list[tuple[str, str, str]]
    ) -> None:
        output = "\n".join(f"{index}{working_tree} {path}" for index, working_tree, path in entries)

        parsed = closeout_probe.parse_status_short(output)

        self.assertEqual(
            parsed,
            [
                {"path": path, "index": index, "workingTree": working_tree}
                for index, working_tree, path in entries
            ],
        )

    @PROPERTY_SETTINGS
    @given(
        case=st.sampled_from(
            [
                ("packages/cli/src/", "code"),
                ("packages/cli/bin/", "code"),
                ("packages/cli/tests/", "tests"),
                ("packages/skills/example/", "skill"),
                (".agents/skills/example/", "skill"),
                (".claude/skills/example/", "skill"),
                ("docs/", "docs"),
                ("packages/docs/template/docs/", "docs"),
            ]
        ),
        tail=PATH_SEGMENT,
    )
    def test_classify_path_generated_prefixes(self, case: tuple[str, str], tail: str) -> None:
        prefix, expected = case

        self.assertEqual(closeout_probe.classify_path(f"{prefix}{tail}.md"), expected)

    @PROPERTY_SETTINGS
    @given(
        case=st.sampled_from(
            [
                (".test.ts", "tests"),
                (".spec.ts", "tests"),
                ("_test.py", "tests"),
                ("test_validate_output.py", "tests"),
                (".json", "config"),
                (".yaml", "config"),
                (".yml", "config"),
                (".toml", "config"),
                (".ts", "code"),
                (".tsx", "code"),
                (".js", "code"),
                (".py", "code"),
                (".rs", "code"),
                (".sh", "code"),
            ]
        ),
        stem=PATH_SEGMENT,
    )
    def test_classify_path_generated_suffixes(self, case: tuple[str, str], stem: str) -> None:
        suffix, expected = case

        self.assertEqual(closeout_probe.classify_path(f"sandbox/{stem}-generated{suffix}"), expected)

    @PROPERTY_SETTINGS
    @given(
        records=st.lists(
            st.tuples(
                st.integers(min_value=0, max_value=200),
                st.integers(min_value=0, max_value=200),
                st.integers(min_value=1, max_value=99),
                st.integers(min_value=1, max_value=200),
                st.integers(min_value=0, max_value=20),
            ),
            max_size=30,
        )
    )
    def test_extract_coordinates_deduplicates_by_coordinate_and_source(
        self, records: list[tuple[int, int, int, int, int]]
    ) -> None:
        paths = [coordinate_path(w, r, p, t, source_id) for w, r, p, t, source_id in records]
        expected: list[tuple[int, int, int, int, str]] = []
        seen: set[tuple[int, int, int, int, str]] = set()
        for w, r, p, t, source_id in records:
            path = coordinate_path(w, r, p, t, source_id)
            key = (w, r, p, t, path)
            if key not in seen:
                seen.add(key)
                expected.append(key)

        coordinates = closeout_probe.extract_coordinates(paths)

        self.assertEqual(
            [(item["w"], item["r"], item["p"], item["t"], item["source"]) for item in coordinates],
            expected,
        )

    @PROPERTY_SETTINGS
    @given(paths=st.lists(PYTHON_HELPER_PATH, min_size=1, max_size=15))
    def test_python_helper_changes_trigger_consolidated_runner_when_available(
        self, paths: list[str]
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner = root / "scripts" / "run-python-tests.py"
            runner.parent.mkdir(parents=True)
            runner.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            files = [{"path": path, "category": closeout_probe.classify_path(path)} for path in paths]

            commands = closeout_probe.validation_hints(files, root)

        self.assertIn(CONSOLIDATED_PYTHON_RUNNER, commands)
        self.assertIn("git diff --check", commands)
        self.assertEqual(commands, list(dict.fromkeys(commands)))

    @PROPERTY_SETTINGS
    @given(paths=st.lists(NON_PYTHON_NON_HELPER_PATH, min_size=1, max_size=15))
    def test_non_python_non_helper_changes_do_not_trigger_consolidated_runner_by_themselves(
        self, paths: list[str]
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner = root / "scripts" / "run-python-tests.py"
            runner.parent.mkdir(parents=True)
            runner.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            files = [{"path": path, "category": closeout_probe.classify_path(path)} for path in paths]

            commands = closeout_probe.validation_hints(files, root)

        self.assertNotIn(CONSOLIDATED_PYTHON_RUNNER, commands)
        self.assertIn("git diff --check", commands)
        self.assertEqual(commands, list(dict.fromkeys(commands)))

    @PROPERTY_SETTINGS
    @given(
        paths=st.lists(
            st.one_of(
                st.sampled_from(
                    [
                        "packages/skills/decompose-codebase/scripts/validate_output.py",
                        "packages/skills/closeout-commit/scripts/closeout_probe.py",
                        "packages/skills/closeout-phase/scripts/closeout_probe.py",
                        "packages/cli/src/index.ts",
                        "packages/cli/tests/install.test.ts",
                        "docs/guides/developer/example.md",
                        "packages/docs/template/docs/example.md",
                        "crates/demo/src/lib.rs",
                        "package.json",
                    ]
                ),
                PATH.map(lambda value: f"misc/{value}.txt"),
            ),
            max_size=25,
        )
    )
    def test_validation_hints_are_deduplicated_and_include_diff_check(self, paths: list[str]) -> None:
        files = [{"path": path, "category": closeout_probe.classify_path(path)} for path in paths]

        commands = closeout_probe.validation_hints(files, None)

        self.assertIn("git diff --check", commands)
        self.assertEqual(commands, list(dict.fromkeys(commands)))


class CloseoutValidateProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(
        hints=st.lists(
            st.one_of(
                st.sampled_from(["git diff --check", "npm test", "python3 -B script.py", ""]),
                COMMAND_TEXT,
                st.integers(),
                st.none(),
            ),
            max_size=30,
        )
    )
    def test_commands_from_probe_preserves_order_deduplicates_and_appends_diff_check(
        self, hints: list[Any]
    ) -> None:
        expected: list[str] = []
        for command in hints:
            if isinstance(command, str) and command not in expected:
                expected.append(command)
        if "git diff --check" not in expected:
            expected.append("git diff --check")

        self.assertEqual(closeout_validate.commands_from_probe({"validationHints": hints}), expected)


class CloseoutHistoryProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(value=st.text(max_size=120))
    def test_slugify_returns_lowercase_slug_or_closeout(self, value: str) -> None:
        slug = closeout_history.slugify(value)

        self.assertTrue(re.fullmatch(r"[a-z0-9-]+", slug), slug)
        self.assertEqual(slug, slug.lower())
        self.assertEqual(slug.strip("-"), slug)

    @PROPERTY_SETTINGS
    @given(
        use_phase=st.booleans(),
        phase_coordinate=COORDINATE,
        probe_coordinates=st.lists(COORDINATE, max_size=5),
    )
    def test_coordinate_label_and_slug_agree_on_available_coordinates(
        self,
        use_phase: bool,
        phase_coordinate: dict[str, int | None],
        probe_coordinates: list[dict[str, int | None]],
    ) -> None:
        phase = {"coordinate": phase_coordinate} if use_phase else {}
        probe = {"coordinates": probe_coordinates}
        expected = phase_coordinate if use_phase else (probe_coordinates[0] if probe_coordinates else None)

        label = closeout_history.coordinate_label(probe, phase)
        slug = closeout_history.coordinate_slug(probe, phase)

        if expected is None:
            self.assertEqual(label, "Uncoordinated")
            self.assertIsNone(slug)
        else:
            self.assertEqual(label, expected_coordinate_label(expected))
            self.assertEqual(slug, expected_coordinate_slug(expected))
            self.assertEqual(label.lower().replace(" ", "-"), slug)


class WorkPhaseStateProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @example(task_numbers=[1, 2, 3], acceptance_checkboxes=[False])
    @example(task_numbers=[1, 3], acceptance_checkboxes=[])
    @example(task_numbers=[1, 1], acceptance_checkboxes=[])
    @example(task_numbers=[1], acceptance_checkboxes=[True])
    @given(
        task_numbers=st.lists(st.integers(min_value=1, max_value=20), max_size=20),
        acceptance_checkboxes=st.lists(st.booleans(), max_size=10),
    )
    def test_warnings_for_generated_task_and_acceptance_cases(
        self, task_numbers: list[int], acceptance_checkboxes: list[bool]
    ) -> None:
        tasks = [{"id": f"t{number}"} for number in task_numbers]
        acceptance = [{"usesCheckbox": uses_checkbox} for uses_checkbox in acceptance_checkboxes]
        expected: list[str] = []
        seen: set[str] = set()
        for expected_number, task in enumerate(tasks, start=1):
            task_id = task["id"]
            if task_id in seen:
                expected.append(f"duplicate task id {task_id}")
            seen.add(task_id)
            if task_id != f"t{expected_number}":
                expected.append(f"expected task id t{expected_number}, found {task_id}")
        if any(acceptance_checkboxes):
            expected.append("acceptance criteria contains checkbox syntax")

        self.assertEqual(work_phase_state.warnings_for(tasks, acceptance), expected)


class GuideCoverageProbeProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(value=st.text(max_size=120))
    def test_tokenize_emits_lowercase_alphanumeric_tokens_of_minimum_length(self, value: str) -> None:
        tokens = guide_coverage_probe.tokenize(value)

        for token in tokens:
            self.assertTrue(re.fullmatch(r"[a-z0-9]+", token), token)
            self.assertEqual(token, token.lower())
            self.assertGreaterEqual(len(token), 3)

    @PROPERTY_SETTINGS
    @given(
        query_tokens=st.sets(st.sampled_from(GUIDE_TOKENS), max_size=5),
        guide_specs=st.lists(
            st.tuples(
                st.sampled_from(["developer", "user"]),
                st.sets(st.sampled_from(GUIDE_TOKENS), max_size=4),
            ),
            min_size=1,
            max_size=8,
        ),
    )
    def test_collect_guides_sorts_by_descending_score_then_path(
        self, query_tokens: set[str], guide_specs: list[tuple[str, set[str]]]
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected_scores: dict[str, int] = {}
            for index, (audience, tokens) in enumerate(guide_specs):
                rel = Path("docs") / "guides" / audience / f"guide-{index}.md"
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                sorted_tokens = sorted(tokens)
                title = " ".join(sorted_tokens) or f"Guide {index}"
                headings = "\n".join(f"## {token}" for token in sorted_tokens)
                path.write_text(
                    f"---\ntitle: {title}\n---\n\n# {title}\n\n{headings}\n",
                    encoding="utf-8",
                )
                expected_scores[rel.as_posix()] = len(query_tokens.intersection(tokens))

            guides = guide_coverage_probe.collect_guides(root, query_tokens)

        self.assertEqual(len(guides), len(guide_specs))
        sort_keys = [(-guide["score"], guide["path"]) for guide in guides]
        self.assertEqual(sort_keys, sorted(sort_keys))
        for guide in guides:
            self.assertEqual(guide["score"], expected_scores[guide["path"]])


if __name__ == "__main__":
    unittest.main()
