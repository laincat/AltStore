"""Verify the expanded catalog and its platform-specific release selectors."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_source as builder  # noqa: E402
import render_docs  # noqa: E402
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
                self.assertTrue(all(v["source"].startswith(prefixes) or v["source"] in (cfg.get("altSourceURL"), cfg.get("authorFeed"))
                                    for v in app["versions"]))
                self.assertEqual(app.get("installNotes"), cfg.get("installNotes"))

    def test_radar_multivariants_select_only_one_install_package(self):
        cases = [
            ("全局高刷", "GlobalRefresh_1.1.3_2026123106_standard.ipa",
             ["GlobalRefresh_1.1.3_2026123106_widgets.ipa", "GlobalRefresh_1.1.3fix_2027010109_widgets.ipa"]),
            ("BBPlayer", "BBPlayer_v1.4.0_iOS15_unsigned.ipa",
             ["BBPlayer_v1.4.0_iOS26_unsigned.ipa"]),
            ("Yorin", "Yorin.ipa", ["Yorin-Friends.ipa", "app.yorin.ios.ipa", "app.yorin.ios.friends.ipa"]),
            ("Cartouche", "Cartouche-0.26.0-SideStore.ipa",
             ["Cartouche-0.26.0.ipa", "Cartouche-0.26.0-Own-Certificate.ipa"]),
            ("WrapPin", "WrapPin-Standard-1.0.30-build123-unsigned.ipa",
             ["WrapPin-Tunnel-1.0.30-build123-unsigned.ipa"]),
            ("Dylix", "Dylix-1.1.4-build284-opensource-unsigned.ipa",
             ["Dylix-1.1.4-build284-unsigned.ipa"]),
        ]
        for name, valid, invalid in cases:
            with self.subTest(name=name):
                app = next(c for c in builder.APPS if c["name"] == name)
                self.assertTrue(app["strictAssetSelection"])
                self.assertTrue(app["asset"](valid))
                self.assertTrue(all(not app["asset"](asset) for asset in invalid))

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

    def test_armsx1_selects_only_official_iphone_ipad_asset_and_apple_tags(self):
        cfg = next(c for c in builder.UPSTREAM_APPS if c["repo"] == "ARMSX2/ARMSX1")
        phone = {"name": "ArmSX1-unsigned.ipa", "browser_download_url": "https://example.com/phone.ipa"}
        tv = {"name": "ArmSX1-tvOS-unsigned.ipa", "browser_download_url": "https://example.com/tv.ipa"}
        release = {"tag_name": "ios-0.4.0", "prerelease": False, "draft": False,
                   "published_at": "2026-12-29T14:59:53Z", "assets": [phone, tv]}
        future = dict(release, tag_name="ios-0.5.0-beta.1", prerelease=True)
        other = dict(release, tag_name="0.7.2")
        picks = builder.collect([release, future, other], cfg)
        self.assertEqual(picks, [(release, phone), (future, phone)])
        self.assertTrue(cfg["strictAssetSelection"])
        self.assertEqual(cfg["bundleIdentifier"], "com.armsx.armsx1")
        all_apps = json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))["apps"]
        app, = [a for a in all_apps if a["bundleIdentifier"] == cfg["bundleIdentifier"]]
        self.assertEqual(app["sourceGroup"], "games")
        for version in app["versions"]:
            self.assertTrue(builder.release_tag_matches(cfg, version["releaseTag"]))
            self.assertTrue(cfg["asset"](version["downloadURL"].rsplit("/", 1)[-1]))
        for group in ("acg", "games", "music", "social", "video", "other"):
            rows = json.loads((ROOT / f"apps-{group}.json").read_text(encoding="utf-8"))["apps"]
            self.assertEqual([a for a in rows if a["bundleIdentifier"] == cfg["bundleIdentifier"]],
                             [app] if group == "games" else [])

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

    def test_shared_repo_fetches_and_caches_all_configured_rolling_tags(self):
        stable = {'repo': 'Owner/Repo', 'name': 'Stable', 'bundleIdentifier': 'test.stable',
                  'asset': lambda _: True, 'developerName': 'Test', 'subtitle': 'Test',
                  'description': 'Test', 'tintColor': '#123456', 'category': 'utilities'}
        alpha = dict(stable, repo='owner/repo', name='Alpha', bundleIdentifier='test.alpha', rollingTag='alpha')
        preview = dict(stable, name='Preview', bundleIdentifier='test.preview', rollingTag='preview/ios')
        missing = dict(alpha, rollingTag='missing')
        configs = [stable, alpha, preview, missing]
        release = {'published_at': '2026-12-16T00:00:00Z', 'prerelease': False, 'draft': False}
        def record(tag, bundle):
            return dict(release, tag_name=tag, assets=[{'name': bundle + '.ipa', 'size': 100,
                        'browser_download_url': f'https://example.com/{bundle}.ipa'}])

        def github(url):
            if '?' in url:
                return [record('stable', 'test.stable')]
            tag = url.rsplit('/', 1)[-1]
            if tag == 'missing':
                raise urllib.error.HTTPError(url, 404, 'not found', {}, None)
            return {'alpha': record('alpha', 'test.alpha'), 'preview%2Fios': record('preview/ios', 'test.preview')}[tag]

        def probe(url, *_args, **_kwargs):
            return {'bundleIdentifier': url.rsplit('/', 1)[-1].removesuffix('.ipa'), 'version': '1.0',
                    'buildVersion': '1', 'minOSVersion': '15.0', 'size': 100}

        with (tempfile.TemporaryDirectory() as cache_dir, patch.object(builder, 'CACHE_DIR', cache_dir),
              patch.object(builder, 'APPS', configs), patch.object(builder, 'UPSTREAM_APPS', configs),
              patch.object(builder, 'gh_json', side_effect=github) as fetch,
              patch.object(builder, 'probe_cached', side_effect=probe)):
            source, _ = builder.build(refresh=True)
            self.assertEqual([call.args[0].rsplit('/', 1)[-1] for call in fetch.call_args_list],
                             ['releases?per_page=100', 'alpha', 'missing', 'preview%2Fios'])
            cache = builder._load('releases.json', {})
            self.assertEqual(list(cache), ['Owner/Repo'])
            self.assertEqual([r['tag'] for r in cache['Owner/Repo']], ['stable', 'alpha', 'preview/ios'])
            cache['Owner/Repo'].pop()
            builder._save('releases.json', cache)
            fetch.reset_mock()
            warm, _ = builder.build()
            self.assertEqual([call.args[0].rsplit('/', 1)[-1] for call in fetch.call_args_list],
                             ['missing', 'preview%2Fios'])
        expected = {'test.stable': 'stable', 'test.alpha': 'alpha', 'test.preview': 'preview/ios'}
        self.assertEqual({a['bundleIdentifier']: a['versions'][0]['releaseTag'] for a in source['apps']}, expected)
        self.assertEqual(warm, source)

    def test_tag_pattern_separates_same_filename_in_builder_and_nightly_table(self):
        stable = {'repo': 'Owner/Repo', 'name': 'Unbound', 'bundleIdentifier': 'test.stable',
                  'releaseTagPattern': r'v\d+(?:\.\d+)+', 'asset': lambda name: name == 'Unbound.ipa'}
        preview = dict(stable, name='Unbound TestFlight', bundleIdentifier='test.preview',
                       releaseTagPattern='loader-latest')
        asset = {'name': 'Unbound.ipa', 'browser_download_url': 'https://example.com/Unbound.ipa'}
        tags = ['v1.2.3', 'v1.2.3-test', 'loader-latest']
        records = [{'tag_name': tag, 'published_at': '2026-12-17T00:00:00Z', 'assets': [asset]}
                   for tag in tags]
        self.assertEqual([r['tag_name'] for r, _ in builder.collect(records, stable)], tags[:1])
        self.assertEqual([r['tag_name'] for r, _ in builder.collect(records, preview)], tags[2:])
        cached = [{'tag': tag, 'pre': tag != 'v1.2.3', 'ipas': [asset]} for tag in tags]
        previews = render_docs.preview_tags([stable, preview], {'owner/repo': cached}, [stable, preview])
        self.assertEqual(previews, {'test.preview': 'loader-latest'})

    def test_ipadn_follows_the_lite_package_when_both_have_the_same_bundle(self):
        cfg = next(c for c in builder.APPS if c['name'] == 'iPadn')
        self.assertTrue(cfg['asset']('iPadn-2.3.5-lite-unsigned.ipa'))
        self.assertFalse(cfg['asset']('iPadn-2.3.5-unsigned.ipa'))

    def test_scenebox_ios_selector_ignores_tvos(self):
        cfg = next(c for c in builder.APPS if c["repo"] == "donbytyqi/scenebox")
        self.assertTrue(cfg["asset"]("SceneBox-1.0.4.ipa"))
        self.assertFalse(cfg["asset"]("SceneBox-1.0.4-tvOS.ipa"))


if __name__ == "__main__":
    unittest.main()
