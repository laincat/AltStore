"""Offline checks for generated app navigation and update history."""
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import render_docs
from split_sources import GROUPS, source_group


def app(name, bundle, version, min_os='15.0', repo='laincat/Rules'):
    release = {'version': version, 'buildVersion': '1', 'minOSVersion': min_os}
    return {
        'name': name,
        'bundleIdentifier': bundle,
        'localizedDescription': f'项目主页：https://github.com/{repo}',
        'releaseChannels': [{'track': 'stable', 'releases': [release]}],
        'versions': [release],
    }


class CatalogTests(unittest.TestCase):
    def test_app_link_uses_bundle_and_marks_previews_and_compatibility(self):
        item = app('Demo', 'com.demo.A', '2.0', '16.0')
        item['versions'][0]['prerelease'] = True
        item['versions'].append({'version': '1.0', 'buildVersion': '0', 'minOSVersion': '15.0'})
        text = render_docs.render_apps([item], {'com.demo.A': 'nightly'})
        self.assertIn('[Demo](#app-com.demo.a)', text)
        self.assertIn('<a name="app-com.demo.a"></a>', text)
        self.assertIn('默认 `2.0`（构建 `1`） · iOS 16.0+ · 预发布', text)
        self.assertIn('兼容 `1.0`（构建 `0`） · iOS 15.0+', text)
        self.assertIn('预发布资产标签 `nightly`', text)

    def test_upstream_prefers_the_selected_package_origin(self):
        item = app('X', 'x.x', '1.0', repo='old/mirror')
        item['versions'][0]['source'] = 'https://github.com/new/author/releases/tag/v1.0'
        self.assertEqual(render_docs.upstream(item), '[new/author](https://github.com/new/author)')

    def test_replace_block_does_not_interpret_backslashes(self):
        text = 'a\n<!-- apps:begin -->\nold\n<!-- apps:end -->\nb'
        once = render_docs.replace_block(text, render_docs.BEGIN, render_docs.END, r'new \1')
        twice = render_docs.replace_block(once, render_docs.BEGIN, render_docs.END, r'new \1')
        self.assertEqual(once, twice)
        self.assertIn(r'new \1', once)
        with self.assertRaises(SystemExit):
            render_docs.replace_block('no markers', render_docs.BEGIN, render_docs.END, 'x')

    def test_tracked_catalog_links_every_bundle_in_the_correct_category(self):
        apps = render_docs.load(ROOT / 'apps.json')
        pages = {key: (render_docs.CATALOG / f'{key}.md').read_text(encoding='utf-8') for key in GROUPS}
        home = (ROOT / 'README.md').read_text(encoding='utf-8')
        index = (render_docs.CATALOG / 'README.md').read_text(encoding='utf-8')
        self.assertIn(f'全部 {len(apps)} 个应用', home)
        self.assertEqual(sum(len(re.findall(r'<a name="app-', text)) for text in pages.values()), len(apps))
        for item in apps:
            key = source_group(item)
            fragment = render_docs.anchor(item)
            self.assertIn(f']({key}.md#{fragment})', index)
            self.assertEqual(pages[key].count(f'<a name="{fragment}">'), 1)

    def test_preview_ignores_unmatched_assets_even_if_newer(self):
        item = app('App', 'com.test.A', '2.0')
        cfg = {'repo': 'own/app', 'bundleIdentifier': 'com.test.A', 'asset': lambda name: name == 'App.ipa'}
        releases = {'own/app': [
            {'tag': 'new-linux', 'pre': True, 'ipas': [{'name': 'Linux.tar.gz'}]},
            {'tag': 'older', 'pre': True, 'published_at': '2026-01-01',
             'ipas': [{'name': 'App.ipa'}, {'name': 'Linux.tar.gz', 'updated_at': '2026-12-01'}]},
            {'tag': 'newer', 'pre': True, 'published_at': '2026-01-02', 'ipas': [{'name': 'App.ipa'}]},
        ]}
        self.assertEqual(render_docs.preview_tags([item], releases, [cfg]), {'com.test.A': 'newer'})


class ChangelogTests(unittest.TestCase):
    def test_repeat_and_month_rollover(self):
        with tempfile.TemporaryDirectory() as directory:
            history = Path(directory)
            index = history / 'README.md'
            index.write_text(f'{render_docs.HISTORY_BEGIN}\n{render_docs.HISTORY_END}\n', encoding='utf-8')
            with patch.multiple(render_docs, HISTORY=history, CHANGELOG=index):
                self.assertFalse(render_docs.append_changelog([], '2026-11-17 10:00 (UTC+8)', 'same'))
                self.assertTrue(render_docs.append_changelog(['- 第一条'], '2026-11-17 10:00 (UTC+8)', 'first'))
                self.assertFalse(render_docs.append_changelog(['- 第一条'], '2026-12-01 09:00 (UTC+8)', 'first'))
                self.assertTrue(render_docs.append_changelog(['- 第二条'], '2026-12-01 09:00 (UTC+8)', 'second'))
                self.assertTrue(render_docs.append_changelog(['- 第三条'], '2026-12-02 09:00 (UTC+8)', 'third'))
                text = (history / '2026-12.md').read_text(encoding='utf-8')
                self.assertLess(text.index('第三条'), text.index('第二条'))
                self.assertNotIn('第一条', text)
                text = index.read_text(encoding='utf-8')
                self.assertLess(text.index('2026-12.md'), text.index('2026-11.md'))

    def test_detects_update_add_remove_rename_and_compatibility(self):
        prev = [app('A', 'a.a', '1.0'), app('B', 'b.b', '1.0'), app('C', 'c.c', '1.0')]
        cur = [app('A', 'a.a', '1.1'), app('D', 'd.d', '0.1'), app('B2', 'b.b', '1.0')]
        cur[0]['versions'].append({'version': '0.9', 'minOSVersion': '12.0'})
        self.assertEqual(render_docs.diff_lines(prev, prev), [])
        lines = render_docs.diff_lines(prev, cur)
        self.assertIn('- **A** 1.0 → 1.1', lines)
        self.assertIn('- **A** 更新低系统兼容包', lines)
        self.assertIn('- 新增 **D** 0.1', lines)
        self.assertIn('- **B** 更名为 **B2**', lines)
        self.assertIn('- 移除 **C**', lines)


if __name__ == '__main__':
    unittest.main()
