import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from split_sources import split_sources  # noqa: E402
from verify_source import validate  # noqa: E402


class SplitSourcesTests(unittest.TestCase):
    def test_partition_preserves_apps_and_uses_distinct_source_identifiers(self):
        source = json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))
        acg, other = split_sources(source).values()
        self.assertEqual(len({part["identifier"] for part in (source, acg, other)}), 3)
        merged = acg["apps"] + other["apps"]
        self.assertCountEqual(merged, source["apps"])
        self.assertTrue({"VeneraX", "真果鉴", "Kazumi-Swift"} <= {a["name"] for a in acg["apps"]})
        self.assertTrue({"AltStore", "MiniWatts", "KMusic"} <= {a["name"] for a in other["apps"]})
        for part in (acg, other):
            self.assertEqual(validate(part), [])
            ids = {app["bundleIdentifier"] for app in part["apps"]}
            self.assertTrue(set(part["featuredApps"]) <= ids)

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
        self.assertEqual([n["identifier"] for n in parts["apps-other.json"]["news"]], ["welcome-other", "tool-update"])
