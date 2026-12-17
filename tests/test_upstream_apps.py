"""Verify the expanded catalog and its platform-specific release selectors."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_source as builder  # noqa: E402
import verify_source as verifier  # noqa: E402


class UpstreamAppsTests(unittest.TestCase):
    def test_catalog_covers_configured_upstreams(self):
        source = json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))
        self.assertEqual(verifier.validate(source, min_apps=len(builder.APPS)), [])
        self.assertEqual(len(source["apps"]), len(builder.APPS))
        published = {app["name"]: app for app in source["apps"]}
        self.assertEqual(set(published), {app["name"] if app["name"] in published else app.get("previousName")
                                          for app in builder.APPS})
        for cfg in builder.UPSTREAM_APPS:
            app = published[cfg["name"]]
            with self.subTest(repo=cfg["repo"]):
                self.assertEqual(app["bundleIdentifier"], cfg["bundleIdentifier"])
                repos = [cfg["repo"]]
                if cfg.get("previousRepo"):
                    repos.append(cfg["previousRepo"])
                prefixes = tuple(f'https://github.com/{repo}/releases/' for repo in repos)
                self.assertTrue(all(v["source"].startswith(prefixes) or v["source"] == cfg.get("altSourceURL")
                                    for v in app["versions"]))
                self.assertEqual(app.get("installNotes"), cfg.get("installNotes"))

    def test_apollo_follows_glass_rename_without_switching_variants(self):
        cfg = next(c for c in builder.APPS if c.get("bundleIdentifier") == "com.christianselig.Apollo")
        for version, expected in (("4.2.0", "-GLASS"), ("4.2.1", ""), ("4.10.0", "")):
            with self.subTest(version=version):
                names = [f"Apollo-Reborn-{version}{suffix}.ipa" for suffix in (
                    "-NOEXTENSIONS", "", "-GLASS", "-GLASS-NOEXTENSIONS", "-GLASSICONS",
                )]
                self.assertEqual([name for name in names if cfg["asset"](name)],
                                 [f"Apollo-Reborn-{version}{expected}.ipa"])

    def test_provenance_supports_both_official_filenames(self):
        cfg = next(c for c in builder.APPS if c["name"] == "Provenance")
        self.assertTrue(cfg["asset"]("Provenance.ipa"))
        self.assertTrue(cfg["asset"]("Provenance-3.3.0-iOS.ipa"))
        self.assertFalse(cfg["asset"]("Provenance-tvOS.ipa"))
        self.assertEqual(cfg["bundleIdentifier"], "org.provenance-emu.provenance")

    def test_scenebox_ios_selector_ignores_tvos(self):
        cfg = next(c for c in builder.APPS if c["repo"] == "donbytyqi/scenebox")
        self.assertTrue(cfg["asset"]("SceneBox-1.0.4.ipa"))
        self.assertFalse(cfg["asset"]("SceneBox-1.0.4-tvOS.ipa"))


if __name__ == "__main__":
    unittest.main()
