#!/usr/bin/env python3
"""Property tests for trace_relationships.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from hypothesis import given, settings, strategies as st

from trace_relationships import (
    ARTIFACT_DIRS,
    _add_rel,
    _inverse,
    _new_artifact,
    classify_artifact,
    extract_history_coordinate,
    extract_links,
    extract_related,
    extract_slug,
    resolve_link,
)


PROPERTY_SETTINGS = settings(max_examples=100, deadline=None)

PATH_COMPONENT = st.from_regex(r"[A-Za-z0-9][A-Za-z0-9_-]{0,15}", fullmatch=True)
SLUG = st.from_regex(r"[a-z0-9][a-z0-9-]{0,30}", fullmatch=True)
RELATIVE_HREF = st.lists(PATH_COMPONENT, min_size=1, max_size=4).map(lambda parts: "/".join(parts) + ".md")
RELATION_DIRECTION = st.sampled_from(("upstream", "downstream", "lateral"))


def _artifact_tail(components: list[str], leaf: str) -> str:
    return "/".join([*components, f"{leaf}.md"])


class SlugAndClassificationProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(
        year=st.integers(min_value=0, max_value=9999),
        month=st.integers(min_value=0, max_value=99),
        day=st.integers(min_value=0, max_value=99),
        wave=st.integers(min_value=0, max_value=999),
        revision=st.integers(min_value=0, max_value=999),
        slug=SLUG,
    )
    def test_extract_slug_strips_generated_prefixes_and_markdown_suffix(
        self,
        year: int,
        month: int,
        day: int,
        wave: int,
        revision: int,
        slug: str,
    ) -> None:
        name = f"{year:04d}-{month:02d}-{day:02d}-w{wave}-r{revision}-{slug}.md"

        self.assertEqual(extract_slug(name), slug)

    @PROPERTY_SETTINGS
    @given(
        prefix_and_kind=st.sampled_from(tuple(ARTIFACT_DIRS.items())),
        components=st.lists(PATH_COMPONENT, max_size=3),
        leaf=PATH_COMPONENT,
    )
    def test_classify_artifact_recognizes_configured_directories(
        self,
        prefix_and_kind: tuple[str, str],
        components: list[str],
        leaf: str,
    ) -> None:
        prefix, kind = prefix_and_kind
        rel_path = f"{prefix}/{_artifact_tail(components, leaf)}"

        self.assertEqual(classify_artifact(rel_path), kind)

    @PROPERTY_SETTINGS
    @given(
        root=st.sampled_from(("notes", "prd", "references", "assets/prompts", "guides", "archive")),
        components=st.lists(PATH_COMPONENT, max_size=3),
        leaf=PATH_COMPONENT,
    )
    def test_classify_artifact_ignores_unconfigured_directories(
        self,
        root: str,
        components: list[str],
        leaf: str,
    ) -> None:
        rel_path = f"{root}/{_artifact_tail(components, leaf)}"

        self.assertIsNone(classify_artifact(rel_path))

    @PROPERTY_SETTINGS
    @given(kind=PATH_COMPONENT)
    def test_new_artifact_has_relationship_shape(self, kind: str) -> None:
        artifact = _new_artifact(kind)

        self.assertEqual(artifact["type"], kind)
        self.assertEqual(set(artifact), {"type", "upstream", "downstream", "lateral"})
        self.assertEqual(artifact["upstream"], [])
        self.assertEqual(artifact["downstream"], [])
        self.assertEqual(artifact["lateral"], [])


class LinkAndFrontmatterProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(
        relative_targets=st.lists(RELATIVE_HREF, min_size=1, max_size=10, unique=True),
        skipped_targets=st.lists(
            st.one_of(
                RELATIVE_HREF.map(lambda target: f"http://example.test/{target}"),
                RELATIVE_HREF.map(lambda target: f"https://example.test/{target}"),
                PATH_COMPONENT.map(lambda anchor: f"#{anchor}"),
                PATH_COMPONENT.map(lambda name: f"mailto:{name}@example.test"),
            ),
            max_size=10,
            unique=True,
        ),
    )
    def test_extract_links_filters_generated_external_links_and_keeps_relative_targets(
        self,
        relative_targets: list[str],
        skipped_targets: list[str],
    ) -> None:
        links = [f"[relative-{index}]({target})" for index, target in enumerate(relative_targets)]
        links.extend(f"[skipped-{index}]({target})" for index, target in enumerate(skipped_targets))
        text = "\n".join(links)

        extracted = extract_links(text)

        self.assertEqual(extracted[: len(relative_targets)], relative_targets)
        self.assertTrue(all(target in extracted for target in relative_targets))
        self.assertTrue(all(target not in extracted for target in skipped_targets))

    @PROPERTY_SETTINGS
    @given(related=st.lists(RELATIVE_HREF, min_size=1, max_size=10))
    def test_extract_related_reads_generated_frontmatter_related_entries(self, related: list[str]) -> None:
        text = "---\nrelated:\n" + "".join(f"  - {target}\n" for target in related) + "---\nBody\n"

        self.assertEqual(extract_related(text), related)

    @PROPERTY_SETTINGS
    @given(
        wave=st.integers(min_value=0, max_value=9999),
        revision=st.integers(min_value=0, max_value=9999),
        leaf=SLUG,
    )
    def test_extract_history_coordinate_prefers_generated_frontmatter(
        self,
        wave: int,
        revision: int,
        leaf: str,
    ) -> None:
        text = f"---\ncoordinate: 'W{wave} R{revision}'\n---\nHistory\n"

        self.assertEqual(extract_history_coordinate(text, f"{leaf}.md"), (str(wave), str(revision)))

    @PROPERTY_SETTINGS
    @given(
        wave=st.integers(min_value=0, max_value=9999),
        revision=st.integers(min_value=0, max_value=9999),
        leaf=SLUG,
    )
    def test_extract_history_coordinate_uses_legacy_filename_when_frontmatter_absent(
        self,
        wave: int,
        revision: int,
        leaf: str,
    ) -> None:
        file_name = f"w{wave}-r{revision}-{leaf}.md"

        self.assertEqual(extract_history_coordinate("History without frontmatter\n", file_name), (str(wave), str(revision)))


class RelationshipHelperProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(escape_depth=st.integers(min_value=2, max_value=8), target=PATH_COMPONENT)
    def test_resolve_link_does_not_return_paths_outside_doc_root(self, escape_depth: int, target: str) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            doc_root = Path(tmp) / "docs"
            source = doc_root / "plans" / "source.md"
            source.parent.mkdir(parents=True)
            source.write_text("source\n", encoding="utf-8")
            href = "../" * escape_depth + f"{target}.md"

            self.assertIsNone(resolve_link("plans/source.md", href, doc_root))

    @PROPERTY_SETTINGS
    @given(direction=RELATION_DIRECTION, target=RELATIVE_HREF, via=PATH_COMPONENT, source_file=RELATIVE_HREF)
    def test_add_rel_deduplicates_by_target(
        self,
        direction: str,
        target: str,
        via: str,
        source_file: str,
    ) -> None:
        artifact = _new_artifact("generated")

        _add_rel(artifact, direction, target, via, source_file)
        _add_rel(artifact, direction, target, f"{via}-again", f"other/{source_file}")

        self.assertEqual(len(artifact[direction]), 1)
        self.assertEqual(artifact[direction][0]["target"], target)

    @PROPERTY_SETTINGS
    @given(direction=RELATION_DIRECTION)
    def test_inverse_is_an_involution_for_known_directions(self, direction: str) -> None:
        self.assertEqual(_inverse(_inverse(direction)), direction)


if __name__ == "__main__":
    unittest.main()
