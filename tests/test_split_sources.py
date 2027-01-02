import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from split_sources import BROWSE_LIMIT, GROUPS, SOURCE_FILES, split_sources  # noqa: E402
from verify_source import validate  # noqa: E402


class SplitSourcesTests(unittest.TestCase):
    def test_partition_preserves_apps_and_uses_distinct_source_identifiers(self):
        source = json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))
        parts = split_sources(source)
        self.assertEqual(tuple(parts), SOURCE_FILES[1:])
        self.assertEqual({part["identifier"] for part in parts.values()},
                         {f"{source['identifier']}.{group}" for group in GROUPS})
        merged = [app for part in parts.values() for app in part["apps"]]
        self.assertCountEqual(merged, source["apps"])
        ids = [app["bundleIdentifier"].casefold() for app in merged]
        self.assertEqual(len(ids), len(set(ids)))
        expected = {
            "acg": {"VeneraX", "Kazumi-Swift", "PixAP"},
            "video": {"小果影视", "YouProEXTRA", "i短剧"},
            "music": {"KMusic", "Kumone", "MeloX", "Musly", "Mornye"},
            "games": {"Provenance", "Fathom"},
            "other": {"AltStore", "UTM", "MiniWatts", "LinuxRunner", "Orchard", "Husk", "OpenParsec",
                      "Recon Bolt Revived", "Silverphase", "微信实验室"},
            "social": {"Apollo Reborn", "TiebaPure", "ZhihuMinusMinus"},
        }
        for group, names in expected.items():
            self.assertTrue(names <= {app["name"] for app in parts[f"apps-{group}.json"]["apps"]})
        for filename, part in parts.items():
            with self.subTest(filename=filename):
                self.assertLessEqual(len(part["apps"]), BROWSE_LIMIT)
                self.assertEqual(validate(part), [])
                self.assertEqual(json.loads((ROOT / filename).read_text(encoding="utf-8")), part)
                ids = {app["bundleIdentifier"] for app in part["apps"]}
                self.assertEqual(part["featuredApps"], [app_id for app_id in source["featuredApps"] if app_id in ids])

    def test_browse_limit_allows_49_and_50_but_requires_splitting_51(self):
        self.assertEqual(BROWSE_LIMIT, 50)
        for group in GROUPS:
            with self.subTest(group=group):
                apps = [{"name": f"App {i}", "sourceGroup": group, "category": "utilities",
                         "bundleIdentifier": f"com.example.app{i}"} for i in range(BROWSE_LIMIT + 1)]
                source = {"name": "Test", "identifier": "com.example.source"}
                for count in (BROWSE_LIMIT - 1, BROWSE_LIMIT):
                    self.assertEqual(split_sources(dict(source, apps=apps[:count]))[f"apps-{group}.json"]["apps"],
                                     apps[:count])
                with self.assertRaisesRegex(ValueError, "51.*50"):
                    split_sources(dict(source, apps=apps))

    def test_tool_extension_keeps_legacy_source_and_all_memberships(self):
        legacy = [{"name": f"Old {i}", "category": "utilities",
                   "bundleIdentifier": f"com.example.old{i}"} for i in range(50)]
        extra = [{"name": "New", "category": "utilities", "sourceGroup": "tools",
                  "bundleIdentifier": "com.example.new"}]
        source = {"name": "Test", "identifier": "com.example.source", "apps": legacy + extra}
        parts = split_sources(source)
        self.assertEqual(parts["apps-other.json"]["identifier"], "com.example.source.other")
        self.assertEqual(parts["apps-other.json"]["apps"], legacy)
        self.assertEqual(parts["apps-tools.json"]["identifier"], "com.example.source.tools")
        self.assertEqual(parts["apps-tools.json"]["apps"], extra)
        self.assertCountEqual([app for part in parts.values() for app in part["apps"]], source["apps"])

    def test_total_larger_than_a_browse_source_is_kept_exactly(self):
        app_list = [{"name": f"{group} {i}", "sourceGroup": group, "category": "utilities",
                     "bundleIdentifier": f"com.example.{group}{i}"}
                    for group in GROUPS for i in range(BROWSE_LIMIT)]
        source = {"name": "Test", "identifier": "com.example.source", "apps": app_list}
        parts = split_sources(source)
        self.assertCountEqual([app for part in parts.values() for app in part["apps"]], app_list)
        self.assertIs(source["apps"], app_list)

    def test_app_news_stays_with_its_app(self):
        source = {
            "identifier": "com.example.source", "name": "Test",
            "apps": [{"name": "VeneraX", "category": "books", "bundleIdentifier": "com.example.venera"},
                     {"name": "Tool", "category": "utilities", "bundleIdentifier": "com.example.tool"}],
            "news": [{"identifier": "welcome", "caption": "All apps"},
                     {"identifier": "tool-update", "appID": "com.example.tool"}],
        }
        parts = split_sources(source)
        self.assertEqual([n["identifier"] for n in parts["apps-acg.json"]["news"]], ["welcome-acg"])
        self.assertEqual([n["identifier"] for n in parts["apps-games.json"]["news"]], ["welcome-games"])
        self.assertEqual([n["identifier"] for n in parts["apps-other.json"]["news"]], ["welcome-other", "tool-update"])
