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

    def test_retained_compatibility_tags_are_pinned_explicitly(self):
        tags = {cfg["repo"]: cfg.get("compatTag") for cfg in builder.APPS}
        for repo, tag in {"breeze-project-org/Breeze": "v2.13.2",
                          "Predidit/Kazumi": "1.7.6", "Kyosee/VeneraX": "v2.1.11"}.items():
            self.assertEqual(tags[repo], tag)

    def test_confirmed_beta_tags_are_marked_without_reclassifying_other_releases(self):
        for repo, tag, filename in (("ARMSX2/ARMSX3", "ios-0.0.5", "ARMSX3-0.0.5.ipa"),
                                    ("thebcd69/bcd-games", "v0.1.1014", "BCD.ipa")):
            cfg = next(a for a in builder.APPS if a["repo"] == repo)
            release = {"tag_name": tag, "prerelease": False, "published_at": "2026-12-17T00:00:00Z",
                       "assets": [{"name": filename, "browser_download_url": f"https://example.com/{filename}"}]}
            picks = builder.collect([release, dict(release, tag_name="elsewhere")], cfg)
            self.assertEqual([r["prerelease"] for r, _ in picks], [True, False])
            self.assertFalse(release["prerelease"])

    def test_provenance_supports_both_official_filenames(self):
        cfg = next(c for c in builder.APPS if c["name"] == "Provenance")
        self.assertTrue(cfg["asset"]("Provenance.ipa"))
        self.assertTrue(cfg["asset"]("Provenance-3.3.0-iOS.ipa"))
        self.assertFalse(cfg["asset"]("Provenance-tvOS.ipa"))
        self.assertEqual(cfg["bundleIdentifier"], "org.provenance-emu.provenance")

    def test_erosion_cn_uses_official_bilingual_ipa_and_permissions(self):
        cfg = next(c for c in builder.UPSTREAM_APPS if c["repo"] == "Kianuni/Erosion-CN")
        filenames = (
            "Erosion_v1.2.3_Bilingual.ipa", "Erosion_v1.2.3_zh-Hans.ipa",
            "Erosion_v1.2.3_Bilingual-tvOS.ipa", "Erosion_v1.2.3_Bilingual.zip",
            "Camlo_v1.2.3_Bilingual.ipa", "Erosion.ipa",
        )
        self.assertEqual([name for name in filenames if cfg["asset"](name)], [filenames[0]])
        permissions = {"entitlements": ["com.apple.security.application-groups"], "privacy": {}}
        entries = {}
        for filename in ("apps.json", "apps-other.json", "apps-acg.json", "apps-games.json"):
            source = json.loads((ROOT / filename).read_text(encoding="utf-8"))
            entries[filename] = [a for a in source["apps"] if a["bundleIdentifier"] == cfg["bundleIdentifier"]]
        app, = entries["apps.json"]
        self.assertEqual(entries["apps-other.json"], [app])
        self.assertEqual(entries["apps-acg.json"], [])
        self.assertEqual(entries["apps-games.json"], [])
        self.assertEqual(app["category"], "utilities")
        self.assertEqual(app["appPermissions"], permissions)
        self.assertTrue(app["downloadURL"].startswith("https://github.com/Kianuni/Erosion-CN/releases/download/"))
        self.assertIn(cfg["releaseNotes"], app["versionDescription"])

    def test_local_release_notes_preserve_build_date_evidence(self):
        release = {"body": "Upstream notes\nBuild Date: 2026-12-16", "tag_name": "v1.2.3"}
        asset = {"name": "Example.ipa"}
        cached = builder.cached_release_body(release, {"releaseNotes": "Local notes"})
        self.assertEqual(cached, "Build Date: 2026-12-16")
        self.assertEqual(builder.explicit_build_date(dict(release, body=cached), asset),
                         builder.explicit_build_date(release, asset))

    def test_scenebox_ios_selector_ignores_tvos(self):
        cfg = next(c for c in builder.APPS if c["repo"] == "donbytyqi/scenebox")
        self.assertTrue(cfg["asset"]("SceneBox-1.0.4.ipa"))
        self.assertFalse(cfg["asset"]("SceneBox-1.0.4-tvOS.ipa"))


if __name__ == "__main__":
    unittest.main()
