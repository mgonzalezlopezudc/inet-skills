import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class SpecialistBindingsTest(unittest.TestCase):
    def test_documented_defaults_match_registered_roles(self):
        rows = (ROOT / "MODELS.md").read_text().splitlines()
        documented = {}
        for line in rows:
            if line.startswith("| inet-"):
                name, codex, antigravity = map(str.strip, line.strip("|").split("|"))
                self.assertNotIn(name, documented)
                documented[name] = (codex, antigravity)
        self.assertTrue(documented)

        for index, platform in enumerate((".codex", ".antigravity")):
            with self.subTest(platform=platform):
                registered = {}
                for path in (ROOT / platform / "agents").glob("inet-*.toml"):
                    role = tomllib.loads(path.read_text())
                    self.assertEqual(role["name"], path.stem)
                    registered[path.stem] = f"{role['model']} / {role['model_reasoning_effort']}"
                self.assertEqual(registered, {name: pair[index] for name, pair in documented.items()})
