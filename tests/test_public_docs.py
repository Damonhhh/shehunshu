from __future__ import annotations

import subprocess
import struct
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
HERO = REPO_ROOT / "docs" / "assets" / "shehunshu-hero-v2.png"


class PublicDocsTests(unittest.TestCase):
    def test_current_public_text_has_no_retired_project_reference(self) -> None:
        retired_terms = ("cang" + "jie", "kangaroo" + "king", "仓" + "颉")
        public_files = subprocess.check_output(
            [
                "git",
                "-C",
                str(REPO_ROOT),
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
            ]
        ).decode("utf-8").split("\0")
        matches: list[str] = []
        for relative in public_files:
            path = REPO_ROOT / relative
            if not relative or not path.is_file():
                continue
            payload = path.read_bytes()
            if b"\0" in payload[:8192]:
                continue
            try:
                text = payload.decode("utf-8").lower()
            except UnicodeDecodeError:
                continue
            for term in retired_terms:
                if term in text:
                    matches.append(f"{relative}: {term}")
        self.assertEqual(matches, [])

    def test_readmes_surface_the_hero_obsidian_status_and_roadmap(self) -> None:
        expectations = {
            "README.md": (
                "docs/assets/shehunshu-hero-v2.png",
                "docs/obsidian.md",
                "ROADMAP.md",
                "尚未内置",
                "本地化意味着什么",
                "Codex 原生调用",
                "Windows-first 本地运行",
                "不会直接写入 vault",
            ),
            "README.en.md": (
                "docs/assets/shehunshu-hero-v2.png",
                "docs/obsidian.en.md",
                "ROADMAP.en.md",
                "not yet ship",
                "What localization means",
                "Codex-native invocation",
                "Windows-first local runtime",
                "does not write to an Obsidian vault",
            ),
        }
        for readme_name, required_fragments in expectations.items():
            with self.subTest(readme=readme_name):
                text = (REPO_ROOT / readme_name).read_text(encoding="utf-8")
                for fragment in required_fragments:
                    self.assertIn(fragment, text)

    def test_architecture_makes_localization_and_obsidian_boundaries_explicit(self) -> None:
        text = (REPO_ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        for fragment in (
            "本地化边界",
            "Windows-first",
            "actual_device",
            "不是 v0.1 的内置运行时能力",
            "v0.2 路线图",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, text)

    def test_generated_hero_is_a_reasonably_sized_png(self) -> None:
        self.assertTrue(HERO.is_file())
        payload = HERO.read_bytes()
        self.assertEqual(payload[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", payload[16:24])
        self.assertGreaterEqual(width / height, 1.9)
        self.assertLessEqual(width / height, 2.1)
        self.assertLess(HERO.stat().st_size, 3 * 1024 * 1024)

    def test_roadmap_makes_obsidian_bridge_the_next_milestone(self) -> None:
        requirements = {
            "ROADMAP.md": (
                "v0.2",
                "Obsidian",
                "writer",
                "schema_version",
                "幂等",
                "不推进",
            ),
            "ROADMAP.en.md": (
                "v0.2",
                "Obsidian",
                "writer",
                "schema_version",
                "idempotent",
                "must not advance",
            ),
            "docs/obsidian.md": ("尚未", "asset_writer", "validator"),
            "docs/obsidian.en.md": ("not yet", "asset_writer", "validator"),
        }
        for relative, fragments in requirements.items():
            with self.subTest(document=relative):
                text = (REPO_ROOT / relative).read_text(encoding="utf-8")
                for fragment in fragments:
                    self.assertIn(fragment, text)


if __name__ == "__main__":
    unittest.main()
