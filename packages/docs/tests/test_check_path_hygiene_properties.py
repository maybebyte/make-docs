#!/usr/bin/env python3
"""Repo-owned property tests for the template path hygiene checker."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from hypothesis import given, settings, strategies as st


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "template"
    / ".make-docs"
    / "scripts"
    / "check_path_hygiene.py"
)
SPEC = importlib.util.spec_from_file_location("check_path_hygiene_template", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)


PROPERTY_SETTINGS = settings(max_examples=100, deadline=None)

DEFAULT_EXTENSIONS = (".md", ".rst", ".txt")
SKILL_EXTENSIONS = (".json", ".py", ".toml", ".yaml", ".yml")
NON_TEXT_EXTENSIONS = (".bin", ".jpg", ".lock", ".png")
PATH_COMPONENT = st.from_regex(r"[A-Za-z0-9][A-Za-z0-9_-]{0,15}", fullmatch=True)
REL_PATH = st.builds(
    lambda parts, ext: "/".join(parts) + ext,
    st.lists(PATH_COMPONENT, min_size=1, max_size=4),
    st.sampled_from(DEFAULT_EXTENSIONS + SKILL_EXTENSIONS),
)
TEXT_REL_PATH = st.builds(
    lambda parts, ext: "/".join(parts) + ext,
    st.lists(PATH_COMPONENT, min_size=1, max_size=4),
    st.sampled_from(DEFAULT_EXTENSIONS),
)


def _manifest_files(paths: list[str], shape: str) -> Any:
    if shape == "dict":
        return {path: {"hash": "generated"} for path in paths}
    if shape == "list-dicts":
        return [{"path": path, "hash": "generated"} for path in paths]
    if shape == "mixed-list":
        return [path if index % 2 == 0 else {"path": path} for index, path in enumerate(paths)]
    return list(paths)


def _path_suffix(components: list[str], ext: str = ".md") -> str:
    return "/".join(components) + ext


class ManifestPathProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(
        file_paths=st.lists(REL_PATH, min_size=1, max_size=8, unique=True),
        skill_paths=st.lists(REL_PATH, max_size=8, unique=True),
        files_shape=st.sampled_from(("dict", "list-strings", "list-dicts", "mixed-list")),
        skills_shape=st.sampled_from(("list-strings", "list-dicts", "mixed-list")),
    )
    def test_iter_manifest_paths_handles_generated_manifest_entry_shapes(
        self,
        file_paths: list[str],
        skill_paths: list[str],
        files_shape: str,
        skills_shape: str,
    ) -> None:
        manifest = {
            "files": _manifest_files(file_paths, files_shape),
            "skillFiles": _manifest_files(skill_paths, skills_shape),
        }

        without_skills = list(checker.iter_manifest_paths(manifest, False))
        with_skills = list(checker.iter_manifest_paths(manifest, True))

        self.assertEqual(without_skills, file_paths)
        self.assertEqual(with_skills, file_paths + skill_paths)

    @PROPERTY_SETTINGS
    @given(stem=PATH_COMPONENT, ext=st.sampled_from(DEFAULT_EXTENSIONS + SKILL_EXTENSIONS + NON_TEXT_EXTENSIONS), uppercase=st.booleans())
    def test_is_text_path_respects_default_and_skill_extensions(
        self,
        stem: str,
        ext: str,
        uppercase: bool,
    ) -> None:
        generated_ext = ext.upper() if uppercase else ext
        path = f"docs/{stem}{generated_ext}"

        self.assertEqual(checker.is_text_path(path, False), ext in DEFAULT_EXTENSIONS)
        self.assertEqual(checker.is_text_path(path, True), ext in DEFAULT_EXTENSIONS + SKILL_EXTENSIONS)


class SuggestionProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(root=PATH_COMPONENT, components=st.lists(PATH_COMPONENT, min_size=1, max_size=4))
    def test_repo_relative_suggestion_uses_link_safe_and_prose_prefixes(
        self,
        root: str,
        components: list[str],
    ) -> None:
        repo_root = f"/tmp/{root}"
        suffix = _path_suffix(components)
        matched = f"{repo_root}/{suffix}"

        self.assertEqual(checker.repo_relative_suggestion(repo_root, matched, True), suffix)
        self.assertFalse(checker.repo_relative_suggestion(repo_root, matched, True).startswith("./"))
        self.assertEqual(checker.repo_relative_suggestion(repo_root, matched, False), f"./{suffix}")

    @PROPERTY_SETTINGS
    @given(
        home_kind=st.sampled_from(("posix-users", "posix-home", "wsl", "windows")),
        user=PATH_COMPONENT,
        components=st.lists(PATH_COMPONENT, min_size=0, max_size=4),
    )
    def test_home_placeholder_suggestion_sanitizes_generated_home_paths(
        self,
        home_kind: str,
        user: str,
        components: list[str],
    ) -> None:
        if home_kind == "posix-users":
            matched = f"/Users/{user}" + ("/" + "/".join(components) if components else "")
            expected_suffix = "/".join(components)
        elif home_kind == "posix-home":
            matched = f"/home/{user}" + ("/" + "/".join(components) if components else "")
            expected_suffix = "/".join(components)
        elif home_kind == "wsl":
            matched = f"/mnt/c/Users/{user}" + ("/" + "/".join(components) if components else "")
            expected_suffix = "/".join(components)
        else:
            matched = f"C:\\Users\\{user}" + ("\\" + "\\".join(components) if components else "")
            expected_suffix = "\\".join(components)

        suggestion = checker.home_placeholder_suggestion(matched)

        self.assertIsNotNone(suggestion)
        assert suggestion is not None
        self.assertTrue(suggestion.startswith("<user-home>"))
        self.assertNotIn("/Users/", suggestion)
        self.assertNotIn("/home/", suggestion)
        if expected_suffix:
            separator = "\\" if home_kind == "windows" else "/"
            self.assertEqual(suggestion, f"<user-home>{separator}{expected_suffix}")
        else:
            self.assertEqual(suggestion, "<user-home>")


class MarkdownLinkProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(components=st.lists(PATH_COMPONENT, min_size=1, max_size=4))
    def test_absolute_markdown_link_findings_reports_generated_local_destinations(
        self,
        components: list[str],
    ) -> None:
        destination = "/" + _path_suffix(components)
        line = f"See [generated]({destination})."

        findings = checker.absolute_markdown_link_findings(line)

        self.assertEqual(len(findings), 1)
        start, end, matched = findings[0]
        self.assertEqual(matched, destination)
        self.assertEqual(line[start:end], destination)

    @PROPERTY_SETTINGS
    @given(
        destination=st.one_of(
            TEXT_REL_PATH.map(lambda path: f"https://example.test/{path}"),
            TEXT_REL_PATH.map(lambda path: f"http://example.test/{path}"),
            PATH_COMPONENT.map(lambda name: f"mailto:{name}@example.test"),
            PATH_COMPONENT.map(lambda scheme: f"{scheme}:generated"),
            TEXT_REL_PATH.map(lambda path: f"//example.test/{path}"),
        )
    )
    def test_absolute_markdown_link_findings_skips_schemes_and_protocol_relative_urls(
        self,
        destination: str,
    ) -> None:
        self.assertEqual(checker.absolute_markdown_link_findings(f"See [generated]({destination})."), [])


class FixAndCollectProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(root=PATH_COMPONENT, components=st.lists(PATH_COMPONENT, min_size=1, max_size=4))
    def test_fix_repo_root_paths_is_idempotent_and_removes_absolute_prefixes(
        self,
        root: str,
        components: list[str],
    ) -> None:
        repo_root = f"/tmp/{root}"
        suffix = _path_suffix(components)
        text = f"See [generated]({repo_root}/{suffix})\nPath `{repo_root}/{suffix}`\n"

        fixed = checker.fix_repo_root_paths(text, repo_root)

        self.assertEqual(checker.fix_repo_root_paths(fixed, repo_root), fixed)
        self.assertNotIn(repo_root, fixed)
        self.assertIn(f"[generated]({suffix})", fixed)
        self.assertIn(f"`./{suffix}`", fixed)

    @PROPERTY_SETTINGS
    @given(root=PATH_COMPONENT, components=st.lists(PATH_COMPONENT, min_size=1, max_size=4))
    def test_collect_line_findings_marks_repo_root_paths_auto_fixable(
        self,
        root: str,
        components: list[str],
    ) -> None:
        repo_root = f"/tmp/{root}"
        suffix = _path_suffix(components)
        line = f"See {repo_root}/{suffix}"

        findings = checker.collect_line_findings(
            "docs/generated.md",
            line,
            1,
            0,
            [line],
            repo_root,
            checker.DEFAULT_ALLOW_TOKEN,
        )

        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual(finding.kind, "repo_root_absolute_path")
        self.assertTrue(finding.auto_fixable)
        self.assertFalse(finding.allowed)
        self.assertEqual(finding.suggestion, f"./{suffix}")

    @PROPERTY_SETTINGS
    @given(
        root=PATH_COMPONENT,
        components=st.lists(PATH_COMPONENT, min_size=1, max_size=4),
        placement=st.sampled_from(("same-line", "previous-line")),
    )
    def test_collect_line_findings_respects_same_and_previous_line_allow_comments(
        self,
        root: str,
        components: list[str],
        placement: str,
    ) -> None:
        repo_root = f"/tmp/{root}"
        line = f"See {repo_root}/{_path_suffix(components)}"
        token = checker.DEFAULT_ALLOW_TOKEN
        if placement == "same-line":
            lines = [f"{line} <!-- {token}: generated -->"]
            line_index = 0
        else:
            lines = [f"<!-- {token}: generated -->", line]
            line_index = 1

        findings = checker.collect_line_findings(
            "docs/generated.md",
            lines[line_index],
            line_index + 1,
            line_index,
            lines,
            repo_root,
            token,
        )

        self.assertTrue(findings)
        self.assertTrue(all(finding.allowed for finding in findings))
        self.assertTrue(all(finding.reason == "generated" for finding in findings))

    @PROPERTY_SETTINGS
    @given(missing_path=TEXT_REL_PATH)
    def test_scan_manifest_reports_generated_missing_files_as_io_errors(self, missing_path: str) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            manifest_path = root / ".make-docs" / "manifest.json"
            manifest_path.parent.mkdir()
            manifest_path.write_text(json.dumps({"files": {missing_path: {}}}), encoding="utf-8")

            result = checker.scan_manifest(
                manifest_path,
                root,
                False,
                checker.DEFAULT_ALLOW_TOKEN,
                False,
            )

        self.assertEqual(result.checked_files, 0)
        self.assertEqual(result.findings, [])
        self.assertEqual(result.changed_files, [])
        self.assertEqual(result.io_errors, [f"missing managed file: {missing_path}"])


if __name__ == "__main__":
    unittest.main()
