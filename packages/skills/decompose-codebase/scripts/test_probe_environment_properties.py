#!/usr/bin/env python3
"""Property tests for probe_environment.py."""

from __future__ import annotations

import unittest
from pathlib import Path
from typing import Any

from hypothesis import given, settings, strategies as st

from probe_environment import (
    detect_harness,
    extract_servers,
    find_mcp_maps,
    infer_transport,
    score_harness,
)


PROPERTY_SETTINGS = settings(max_examples=100, deadline=None)

HARNESS_NAMES = ("codex", "claude-code", "opencode")
PATH_COMPONENT = st.from_regex(r"[A-Za-z0-9][A-Za-z0-9_-]{0,15}", fullmatch=True)
TRUTHY_VALUE = st.one_of(
    st.just(True),
    st.integers(min_value=1, max_value=1000),
    st.text(min_size=1, max_size=20),
    st.lists(st.integers(), min_size=1, max_size=3),
)
FALSY_VALUE = st.sampled_from((None, False, 0, "", (), frozenset()))
SERVER_CONFIG = st.fixed_dictionaries(
    {},
    optional={
        "url": st.one_of(TRUTHY_VALUE, FALSY_VALUE),
        "command": st.one_of(TRUTHY_VALUE, FALSY_VALUE),
        "args": st.one_of(TRUTHY_VALUE, FALSY_VALUE),
    },
)


def _empty_markers() -> dict[str, list[str]]:
    return {"codex": [], "claude-code": [], "opencode": []}


class TransportProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(url=TRUTHY_VALUE, command=st.one_of(TRUTHY_VALUE, FALSY_VALUE), args=st.one_of(TRUTHY_VALUE, FALSY_VALUE))
    def test_infer_transport_prefers_truthy_url(
        self,
        url: Any,
        command: Any,
        args: Any,
    ) -> None:
        self.assertEqual(infer_transport({"url": url, "command": command, "args": args}), "http")

    @PROPERTY_SETTINGS
    @given(
        url=FALSY_VALUE,
        command=st.one_of(TRUTHY_VALUE, FALSY_VALUE),
        args=TRUTHY_VALUE,
    )
    def test_infer_transport_uses_stdio_for_truthy_command_or_args(
        self,
        url: Any,
        command: Any,
        args: Any,
    ) -> None:
        self.assertEqual(infer_transport({"url": url, "command": command, "args": args}), "stdio")

    @PROPERTY_SETTINGS
    @given(url=FALSY_VALUE, command=FALSY_VALUE, args=FALSY_VALUE)
    def test_infer_transport_unknown_without_truthy_transport_keys(
        self,
        url: Any,
        command: Any,
        args: Any,
    ) -> None:
        self.assertEqual(infer_transport({"url": url, "command": command, "args": args}), "unknown")


class McpMapProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(
        entries=st.lists(
            st.tuples(st.sampled_from(("mcpServers", "mcp_servers")), PATH_COMPONENT),
            min_size=1,
            max_size=8,
            unique_by=lambda item: item[1],
        )
    )
    def test_find_mcp_maps_discovers_generated_nested_maps(self, entries: list[tuple[str, str]]) -> None:
        expected_maps = [{name: {"url": f"https://{name}.example.test"}} for _key, name in entries]
        payload = {
            "outer": [
                {"ignored": index, "nested": {key: expected_map}}
                for index, ((key, _name), expected_map) in enumerate(zip(entries, expected_maps))
            ]
        }

        found = find_mcp_maps(payload)

        for expected_map in expected_maps:
            self.assertIn(expected_map, found)

    @PROPERTY_SETTINGS
    @given(
        names=st.lists(PATH_COMPONENT, min_size=1, max_size=12),
        path_leaf=PATH_COMPONENT,
        harness=st.sampled_from((*HARNESS_NAMES, "repo-local")),
    )
    def test_extract_servers_deduplicates_by_name_and_source(
        self,
        names: list[str],
        path_leaf: str,
        harness: str,
    ) -> None:
        payload = {
            "primary": {"mcpServers": {name: {"url": f"https://{name}.example.test"} for name in names}},
            "secondary": {"mcp_servers": {name: {"command": name} for name in reversed(names)}},
        }
        path = Path("/generated") / f"{path_leaf}.json"

        servers = extract_servers(payload, path, harness)
        pairs = {(server["name"], server["source"]) for server in servers}

        self.assertEqual(len(servers), len(set(names)))
        self.assertEqual(pairs, {(name, str(path)) for name in set(names)})
        self.assertTrue(all(server["configured"] for server in servers))
        self.assertTrue(all(server["harness"] == harness for server in servers))


class HarnessScoringProperties(unittest.TestCase):
    @PROPERTY_SETTINGS
    @given(
        codex_markers=st.lists(PATH_COMPONENT, max_size=4),
        claude_markers=st.lists(PATH_COMPONENT, max_size=4),
        opencode_markers=st.lists(PATH_COMPONENT, max_size=4),
        sources=st.lists(
            st.fixed_dictionaries(
                {
                    "exists": st.booleans(),
                    "harness": st.sampled_from((*HARNESS_NAMES, "repo-local", "unknown")),
                    "path": PATH_COMPONENT,
                }
            ),
            max_size=10,
        ),
    )
    def test_score_harness_always_contains_known_harnesses(
        self,
        codex_markers: list[str],
        claude_markers: list[str],
        opencode_markers: list[str],
        sources: list[dict[str, Any]],
    ) -> None:
        env_markers = {
            "codex": codex_markers,
            "claude-code": claude_markers,
            "opencode": opencode_markers,
        }

        scores = score_harness(env_markers, sources)

        self.assertEqual(set(scores), set(HARNESS_NAMES))
        for data in scores.values():
            self.assertIsInstance(data["score"], int)
            self.assertIsInstance(data["evidence"], list)

    def test_detect_harness_without_evidence_is_unknown_low_confidence(self) -> None:
        self.assertEqual(
            detect_harness(_empty_markers(), []),
            {"name": "unknown", "confidence": "low", "evidence": []},
        )

    @PROPERTY_SETTINGS
    @given(
        harness_pair=st.sampled_from(
            (
                ("codex", "claude-code"),
                ("codex", "opencode"),
                ("claude-code", "opencode"),
            )
        ),
        count=st.integers(min_value=1, max_value=8),
    )
    def test_equal_generated_top_scores_have_low_confidence(
        self,
        harness_pair: tuple[str, str],
        count: int,
    ) -> None:
        sources = [
            {"exists": True, "harness": harness, "path": f"/{harness}/{index}.json"}
            for harness in harness_pair
            for index in range(count)
        ]

        detected = detect_harness(_empty_markers(), sources)

        self.assertIn(detected["name"], harness_pair)
        self.assertEqual(detected["confidence"], "low")


if __name__ == "__main__":
    unittest.main()
