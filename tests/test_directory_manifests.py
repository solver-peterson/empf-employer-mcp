"""Unit tests validating MCP directory listing manifests (Glama, Smithery, Official Registry)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from empf_employer import __version__

ROOT = Path(__file__).resolve().parents[1]


class TestDirectoryManifests(unittest.TestCase):
    def test_glama_json_manifest(self) -> None:
        path = ROOT / "glama.json"
        self.assertTrue(path.is_file())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data.get("$schema"), "https://glama.ai/mcp/schemas/server.json")
        self.assertIn("solver-peterson", data.get("maintainers", []))

    def test_official_server_json_manifest(self) -> None:
        path = ROOT / "server.json"
        self.assertTrue(path.is_file())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data.get("name"), "io.github.solver-peterson/empf-employer-mcp")
        self.assertEqual(data.get("version"), __version__)
        desc = data.get("description", "")
        self.assertTrue(1 <= len(desc) <= 100, f"description length {len(desc)} exceeds 100 chars")
        self.assertEqual(data.get("websiteUrl"), "https://empf.mywealth.work/")
        self.assertEqual(data.get("repository", {}).get("url"), "https://github.com/solver-peterson/empf-employer-mcp")
        remotes = data.get("remotes", [])
        self.assertGreaterEqual(len(remotes), 1)
        self.assertEqual(remotes[0].get("type"), "streamable-http")
        self.assertEqual(remotes[0].get("url"), "https://empf.mywealth.work/mcp/employer")

    def test_smithery_yaml_manifest(self) -> None:
        path = ROOT / "smithery.yaml"
        self.assertTrue(path.is_file())
        content = path.read_text(encoding="utf-8")
        self.assertIn("startCommand:", content)
        self.assertIn("type: http", content)


if __name__ == "__main__":
    unittest.main()
