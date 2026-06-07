#!/usr/bin/env python3
"""Property tests for work-on-phase helper behavior."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from hypothesis import given, settings, strategies as st

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
sys.modules.pop("work_on_wave_common", None)
sys.modules.pop("scope_guard", None)

import scope_guard  # noqa: E402
import work_on_wave_common as common  # noqa: E402

assert Path(common.__file__).resolve().parent == SCRIPT_DIR
assert Path(scope_guard.__file__).resolve().parent == SCRIPT_DIR

PROPERTY_SETTINGS = settings(max_examples=100, deadline=None)

PATH_COMPONENT = st.from_regex(r"[A-Za-z0-9][A-Za-z0-9_-]{0,10}", fullmatch=True)
PATH_HINT_NAMES = tuple(sorted(common.PATH_HINT_NAMES))
PATH_HINT_SUFFIXES = tuple(sorted(common.PATH_HINT_SUFFIXES))
LOCKFILE_MANIFEST_PAIRS = tuple(
    (lockfile, manifest)
    for lockfile, manifests in sorted(scope_guard.LOCKFILE_MANIFESTS.items())
    for manifest in manifests
)

TARGET_PART = st.text(
    alphabet=list("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 _-.:/"),
    min_size=1,
    max_size=20,
)
TARGET_PARTS = st.lists(st.one_of(st.just(""), TARGET_PART), max_size=12)

PATH_HINT = st.one_of(
    st.sampled_from(PATH_HINT_NAMES),
    st.builds(lambda directory, name: f"{directory}/{name}", PATH_COMPONENT, st.sampled_from(PATH_HINT_NAMES)),
    st.builds(lambda stem, suffix: f"{stem}{suffix}", PATH_COMPONENT, st.sampled_from(PATH_HINT_SUFFIXES)),
    st.builds(
        lambda directory, stem, suffix: f"{directory}/{stem}{suffix}",
        PATH_COMPONENT,
        PATH_COMPONENT,
        st.sampled_from(PATH_HINT_SUFFIXES),
    ),
    st.builds(lambda directory: f"{directory}/", PATH_COMPONENT),
)

URL = st.builds(
    lambda scheme, label, path_parts: (
        f"{scheme}://{label.lower()}.example.com"
        + ("/" + "/".join(part.lower() for part in path_parts) if path_parts else "")
    ),
    st.sampled_from(("http", "https")),
    PATH_COMPONENT,
    st.lists(PATH_COMPONENT, max_size=3),
)

PHASE_NUMBER = st.integers(min_value=1, max_value=99)
WAVE_NUMBER = st.integers(min_value=1, max_value=99)
REVISION_NUMBER = st.integers(min_value=0, max_value=99)
TASK_CHECKS = st.lists(st.booleans(), max_size=12)
SOURCE_LINK = st.builds(lambda name: f"../sources/{name}.md", PATH_COMPONENT)
WAVE_SLUG_TAIL = st.from_regex(r"[a-z0-9][a-z0-9-]{0,20}", fullmatch=True)
PATH_PARENT = st.lists(PATH_COMPONENT, max_size=3).map(lambda parts: "/".join(parts))


def _write_wave(root: Path, wave: int, revision: int, phase_numbers: list[int]) -> Path:
    wave_dir = root / "docs" / "work" / f"2026-01-01-w{wave}-r{revision}-sample"
    wave_dir.mkdir(parents=True)
    (wave_dir / "00-index.md").write_text("# Index\n", encoding="utf-8")
    for phase in phase_numbers:
        (wave_dir / f"{phase:02d}-phase-{phase}.md").write_text(
            f"# Phase {phase}\n\n### Tasks\n\n- [ ] t1: Do it.\n",
            encoding="utf-8",
        )
    return wave_dir


def _task(task_id: int) -> dict[str, object]:
    return {"id": f"t{task_id}"}


def _join_path(parent: str, name: str) -> str:
    return f"{parent}/{name}" if parent else name


def _phase_text(
    checks: list[bool],
    declared_paths: list[str],
    source_links: list[str],
) -> str:
    lines = ["# Generated Phase", "", "### Tasks", ""]
    for index, checked in enumerate(checks, start=1):
        marker = "x" if checked else " "
        lines.append(f"- [{marker}] t{index}: Generated task {index}.")

    lines.extend(["", "### Acceptance criteria", "", "- Generated acceptance."])
    for path in declared_paths:
        lines.append(f"- Scope `{path}`.")
    for index, link in enumerate(source_links, start=1):
        lines.append(f"- Source {index}: [generated source]({link}).")
    return "\n".join(lines) + "\n"


class WorkOnPhaseCommonProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(TARGET_PARTS)
    def test_target_from_parts_joins_non_empty_parts_with_single_spaces(self, parts: list[str]) -> None:
        expected = " ".join(part for part in parts if part).strip()

        self.assertEqual(common.target_from_parts(parts), expected)

    @PROPERTY_SETTINGS
    @given(PATH_HINT)
    def test_is_path_hint_accepts_generated_path_like_hints(self, value: str) -> None:
        self.assertTrue(common.is_path_hint(value), value)

    @PROPERTY_SETTINGS
    @given(URL)
    def test_is_path_hint_rejects_generated_urls(self, value: str) -> None:
        self.assertFalse(common.is_path_hint(value), value)

    @PROPERTY_SETTINGS
    @given(PHASE_NUMBER, PATH_COMPONENT)
    def test_phase_number_extracts_valid_phase_file_prefix(self, number: int, slug: str) -> None:
        self.assertEqual(common.phase_number(Path(f"{number:02d}-{slug}.md")), number)

    @PROPERTY_SETTINGS
    @given(
        WAVE_NUMBER,
        REVISION_NUMBER,
        st.lists(PHASE_NUMBER, min_size=1, max_size=15, unique=True),
    )
    def test_phase_docs_excludes_index_and_sorts_numerically(
        self,
        wave: int,
        revision: int,
        phase_numbers: list[int],
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="work-on-phase-props-") as tmp:
            wave_dir = _write_wave(Path(tmp), wave, revision, phase_numbers)
            (wave_dir / "notes.md").write_text("# Notes\n", encoding="utf-8")

            docs = common.phase_docs(wave_dir)

        self.assertEqual([path.name for path in docs], [f"{n:02d}-phase-{n}.md" for n in sorted(phase_numbers)])
        self.assertNotIn("00-index.md", [path.name for path in docs])

    @PROPERTY_SETTINGS
    @given(WAVE_NUMBER, REVISION_NUMBER, PHASE_NUMBER)
    def test_coordinate_for_path_extracts_wave_revision_and_phase(
        self,
        wave: int,
        revision: int,
        phase: int,
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="work-on-phase-props-") as tmp:
            wave_dir = _write_wave(Path(tmp), wave, revision, [phase])
            phase_path = wave_dir / f"{phase:02d}-phase-{phase}.md"

            coordinate = common.coordinate_for_path(phase_path)

        self.assertEqual(coordinate, {"w": wave, "r": revision, "p": phase})

    @PROPERTY_SETTINGS
    @given(st.integers(min_value=0, max_value=20))
    def test_warnings_for_sequential_task_ids_are_empty(self, count: int) -> None:
        tasks = [_task(index) for index in range(1, count + 1)]

        self.assertEqual(common.warnings_for(tasks, []), [])

    @PROPERTY_SETTINGS
    @given(st.integers(min_value=2, max_value=20))
    def test_warnings_for_duplicate_task_ids_are_emitted(self, count: int) -> None:
        task_ids = list(range(1, count + 1))
        task_ids[-1] = task_ids[-2]
        warnings = common.warnings_for([_task(task_id) for task_id in task_ids], [])

        self.assertTrue(any("duplicate task id" in warning for warning in warnings), warnings)

    @PROPERTY_SETTINGS
    @given(st.integers(min_value=1, max_value=20))
    def test_warnings_for_gap_task_ids_are_emitted(self, count: int) -> None:
        task_ids = list(range(1, count + 1))
        task_ids[-1] = count + 1
        warnings = common.warnings_for([_task(task_id) for task_id in task_ids], [])

        self.assertTrue(any("expected task id" in warning for warning in warnings), warnings)

    @PROPERTY_SETTINGS
    @given(
        WAVE_NUMBER,
        REVISION_NUMBER,
        PHASE_NUMBER,
        TASK_CHECKS,
        st.lists(PATH_HINT, max_size=8),
        st.lists(SOURCE_LINK, max_size=8),
    )
    def test_parse_phase_reports_tasks_paths_links_and_completion(
        self,
        wave: int,
        revision: int,
        phase: int,
        checks: list[bool],
        declared_paths: list[str],
        source_links: list[str],
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="work-on-phase-props-") as tmp:
            wave_dir = Path(tmp) / "docs" / "work" / f"2026-01-01-w{wave}-r{revision}-sample"
            wave_dir.mkdir(parents=True)
            phase_path = wave_dir / f"{phase:02d}-generated.md"
            phase_path.write_text(_phase_text(checks, declared_paths, source_links), encoding="utf-8")

            parsed = common.parse_phase(phase_path)

        unchecked_ids = [f"t{index}" for index, checked in enumerate(checks, start=1) if not checked]
        self.assertEqual(parsed["uncheckedTasks"], [task for task in parsed["tasks"] if not task["checked"]])
        self.assertEqual([task["id"] for task in parsed["uncheckedTasks"]], unchecked_ids)
        self.assertEqual(parsed["declaredPaths"], sorted(set(declared_paths)))
        self.assertEqual(parsed["sourceLinks"], sorted(set(source_links)))
        self.assertEqual(parsed["isComplete"], bool(checks) and not unchecked_ids)

    @PROPERTY_SETTINGS
    @given(st.sampled_from(LOCKFILE_MANIFEST_PAIRS), PATH_PARENT)
    def test_derived_reason_is_stable_for_generated_lockfiles(
        self,
        pair: tuple[str, str],
        parent: str,
    ) -> None:
        lockfile, manifest = pair
        lockfile_path = _join_path(parent, lockfile)
        manifest_path = _join_path(parent, manifest)

        reason = scope_guard.derived_reason(lockfile_path, [manifest_path, lockfile_path])

        self.assertEqual(
            reason,
            f"{lockfile} is derived from changed dependency manifest {manifest_path}",
        )

    @PROPERTY_SETTINGS
    @given(WAVE_NUMBER, REVISION_NUMBER, WAVE_SLUG_TAIL)
    def test_managed_state_reason_is_stable_for_generated_state_paths(
        self,
        wave: int,
        revision: int,
        slug_tail: str,
    ) -> None:
        wave_slug = f"2026-01-01-w{wave}-r{revision}-{slug_tail}"
        state_path = f".make-docs/runs/{wave_slug}/state.json"

        self.assertEqual(
            scope_guard.managed_state_reason(state_path, wave_slug),
            "managed work-on-phase checkpoint state",
        )

    @PROPERTY_SETTINGS
    @given(WAVE_NUMBER, REVISION_NUMBER)
    def test_wave_only_coordinates_require_explicit_phase(self, wave: int, revision: int) -> None:
        with tempfile.TemporaryDirectory(prefix="work-on-phase-props-") as tmp:
            root = Path(tmp)
            _write_wave(root, wave, revision, [1])

            with self.assertRaisesRegex(common.WaveError, "requires an explicit phase target"):
                common.resolve_target(f"W{wave} R{revision}", root)

    @PROPERTY_SETTINGS
    @given(WAVE_NUMBER, REVISION_NUMBER, st.lists(PHASE_NUMBER, min_size=1, max_size=6, unique=True))
    def test_directory_targets_are_ambiguous(
        self,
        wave: int,
        revision: int,
        phase_numbers: list[int],
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="work-on-phase-props-") as tmp:
            root = Path(tmp)
            wave_dir = _write_wave(root, wave, revision, phase_numbers)

            with self.assertRaisesRegex(common.WaveError, "directory targets are ambiguous"):
                common.resolve_target(wave_dir.as_posix(), root)

    @PROPERTY_SETTINGS
    @given(
        WAVE_NUMBER,
        REVISION_NUMBER,
        st.lists(PHASE_NUMBER, min_size=1, max_size=8, unique=True),
    )
    def test_explicit_phase_coordinates_resolve_expected_phase_file(
        self,
        wave: int,
        revision: int,
        phase_numbers: list[int],
    ) -> None:
        selected_phase = sorted(phase_numbers)[len(phase_numbers) // 2]
        with tempfile.TemporaryDirectory(prefix="work-on-phase-props-") as tmp:
            root = Path(tmp)
            wave_dir = _write_wave(root, wave, revision, phase_numbers)
            expected_path = wave_dir / f"{selected_phase:02d}-phase-{selected_phase}.md"

            resolution = common.resolve_target(f"W{wave} R{revision} P{selected_phase}", root)

        self.assertEqual(resolution["mode"], "phase")
        self.assertEqual(Path(str(resolution["phasePath"])).resolve(), expected_path.resolve())
        self.assertEqual(resolution["coordinate"], {"w": wave, "r": revision, "p": selected_phase})


if __name__ == "__main__":
    unittest.main()
