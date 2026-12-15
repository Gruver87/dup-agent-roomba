"""TDQS hygiene for Roomba MCP tools/list (Glama-oriented enrichment)."""

from __future__ import annotations

import unittest

from agent_roomba.mcp_server import TOOLS, _TOOLS_RAW
from agent_roomba.mcp_tdqs import MIN_DESC_LEN, TOOL_SPECS, enrich_tools, hygiene_errors


class TestMcpTdqs(unittest.TestCase):
    def test_enriched_tools_pass_hygiene(self) -> None:
        errs = hygiene_errors(TOOLS)
        self.assertEqual(errs, [], msg="\n".join(errs))

    def test_tool_count_matches_specs(self) -> None:
        names = {t["name"] for t in TOOLS}
        self.assertEqual(names, set(TOOL_SPECS))
        self.assertEqual(len(TOOLS), 3)
        self.assertEqual(
            names, {"roomba_scan", "roomba_purge_dry_run", "roomba_clean"}
        )

    def test_every_tool_has_long_desc_and_annotations(self) -> None:
        for t in TOOLS:
            desc = t["description"]
            self.assertGreaterEqual(len(desc), MIN_DESC_LEN, t["name"])
            ann = t["annotations"]
            for hint in ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"):
                self.assertIsInstance(ann[hint], bool, f"{t['name']}.{hint}")
            self.assertTrue(ann.get("title"))
            if t["name"] == "roomba_clean":
                self.assertFalse(ann["readOnlyHint"], t["name"])
                self.assertTrue(ann["destructiveHint"], t["name"])
            else:
                self.assertTrue(ann["readOnlyHint"], t["name"])
                self.assertFalse(ann["destructiveHint"], t["name"])
            for prop_name, prop in (t["inputSchema"].get("properties") or {}).items():
                self.assertTrue(
                    str(prop.get("description") or "").strip(),
                    f"{t['name']}.{prop_name}",
                )

    def test_enrich_is_idempotent(self) -> None:
        once = enrich_tools(_TOOLS_RAW)
        twice = enrich_tools(once)
        self.assertEqual(
            [t["description"] for t in once],
            [t["description"] for t in twice],
        )

    def test_hygiene_catches_short_desc(self) -> None:
        bad = [
            {
                "name": "roomba_scan",
                "description": "short",
                "annotations": {
                    "title": "Scan",
                    "readOnlyHint": True,
                    "destructiveHint": False,
                    "idempotentHint": True,
                    "openWorldHint": False,
                },
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
            }
        ]
        errs = hygiene_errors(bad)
        self.assertTrue(any("description length" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
