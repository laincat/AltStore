# -*- coding: utf-8 -*-
"""收录请求的解析、判定与写盘：用 #7 的真实正文做基准。"""
import contextlib
import io
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import auto_intake as intake  # noqa: E402

# #7 的真实正文，一字不改。#7 当时没写分类/简介，现在这两项必填，所以需要
# 「补齐后的版本」来跑通生成路径（差异由 test_issue7_needs_category_and_summary 覆盖）。
ISSUE7 = (ROOT / "tests" / "fixtures" / "issue7.md").read_text(encoding="utf-8")
ISSUE7_RICH = ISSUE7 + "\n- 分类：漫画\n- 简介：纯 Swift 编写的原生 Pixiv 客户端。\n"

MINIMAL = "\n".join([
    "- 应用名称：Example",
    "- 上游仓库：https://github.com/example-org/example",
    "- Bundle ID：`com.example.app`",
    "- IPA 匹配规则：`^Example-[0-9.]+.ipa$`",
    "- 最低系统：iOS 17.0",
    "- 图标地址：`https://raw.githubusercontent.com/example-org/example/main/icon.png`",
    "- 分类：工具",
    "- 简介：一个示例应用",
])


def quiet(func, *args, **kwargs):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        result = func(*args, **kwargs)
    return result, buffer.getvalue()


class ParseTests(unittest.TestCase):
    def test_issue7_fields(self):
        fields = intake.parse_fields(ISSUE7)
        self.assertEqual(fields["name"], "PixAP")
        self.assertEqual(fields["repo"], "https://github.com/Duke486/PixAP")
        self.assertEqual(fields["bundle"], "com.duke486.pixez.ipad")
        self.assertEqual(fields["asset"], r"^PixAP-iOS\.ipa$")
        self.assertEqual(fields["icon"],
                         "https://raw.githubusercontent.com/Duke486/PixAP/main/docs/posters/pixap-logo.png")
        # 「官方源参考」不是收录字段，不能被误读成上游仓库
        request = intake.build_request(fields, ISSUE7)
        self.assertEqual(request.repo, "Duke486/PixAP")
        self.assertTrue(request.acg)  # 正文提到 apps-acg.json

    def test_issue7_needs_category_and_summary(self):
        # #7 这类旧正文没写分类/简介：只要求补，不猜默认值
        request = intake.build_request(intake.parse_fields(ISSUE7), ISSUE7)
        self.assertFalse(request.ok)
        self.assertTrue(any(item.startswith("分类") for item in request.missing))
        self.assertTrue(any(item.startswith("简介") for item in request.missing))
        self.assertEqual(request.category, "")
        self.assertEqual(request.summary, "")

    def test_issue7_with_category_and_summary_is_accepted(self):
        request = intake.build_request(intake.parse_fields(ISSUE7_RICH), ISSUE7_RICH)
        self.assertTrue(request.ok)
        self.assertEqual(request.category, "books")
        self.assertEqual(request.summary, "纯 Swift 编写的原生 Pixiv 客户端")

    def test_issue_form_rendering_is_parsed(self):
        # GitHub issue 表单渲染成 `### 字段名` 加值，和手写的 `字段：值` 都要认
        form = "\n".join([
            "### 应用名称", "", "PixAP", "",
            "### 上游仓库", "", "https://github.com/Duke486/PixAP", "",
            "### Bundle ID", "", "`com.duke486.pixez.ipad`", "",
            "### IPA 匹配规则", "", r"^PixAP-iOS\.ipa$", "",
            "### 分类", "", "漫画", "",
            "### 简介", "", "纯 Swift 编写的原生 Pixiv 客户端。",
        ])
        request = intake.build_request(intake.parse_fields(form), form)
        self.assertEqual(request.name, "PixAP")
        self.assertEqual(request.repo, "Duke486/PixAP")
        self.assertEqual(request.bundle, "com.duke486.pixez.ipad")
        self.assertEqual(request.asset_pattern, r"^PixAP-iOS\.ipa$")
        self.assertEqual(request.category, "books")
        self.assertEqual(request.summary, "纯 Swift 编写的原生 Pixiv 客户端")

    def test_missing_fields_are_reported_not_raised(self):
        body = "应用名称：Foo\n需要收录一下。"
        request = intake.build_request(intake.parse_fields(body), body)
        self.assertFalse(request.ok)
        self.assertTrue(any(item.startswith("上游仓库") for item in request.missing))
        self.assertIn("Bundle ID", request.missing)
        self.assertTrue(request.errors == [])

    def test_bad_shapes_are_errors(self):
        body = ("应用名称：Bar\n上游仓库：http://github.com/x/y\n"
                "Bundle ID：not a bundle\n图标地址：http://a.example/c.png\n")
        request = intake.build_request(intake.parse_fields(body), body)
        self.assertFalse(request.ok)
        self.assertTrue(any("上游仓库" in item for item in request.errors))
        self.assertTrue(any("Bundle ID" in item for item in request.errors))
        self.assertTrue(any("图标地址" in item for item in request.errors))

    def test_regex_rule_must_compile_and_target_ipa(self):
        body = MINIMAL.replace(r"^Example-[0-9.]+.ipa$", "(")
        request = intake.build_request(intake.parse_fields(body), body)
        self.assertTrue(any("正则" in item for item in request.errors))
        body = MINIMAL.replace(r"^Example-[0-9.]+.ipa$", "^Example-[0-9.]+$")
        request = intake.build_request(intake.parse_fields(body), body)
        self.assertTrue(any("ipa" in item for item in request.errors))

    def test_unique_repo_url_in_body_is_used_as_fallback(self):
        body = "应用名称：Example\nBundle ID：com.example.app\nhttps://github.com/example-org/example 是上游。"
        request = intake.build_request(intake.parse_fields(body), body)
        self.assertEqual(request.repo, "example-org/example")
        self.assertTrue(any("只有一个 GitHub 仓库地址" in note for note in request.notes))


class AssetTests(unittest.TestCase):
    def test_declared_rule_must_match_a_real_asset(self):
        request = intake.build_request(intake.parse_fields(ISSUE7_RICH), ISSUE7_RICH)
        self.assertEqual(intake.resolve_asset(request, ["PixAP-iOS.ipa"]), r"^PixAP-iOS\.ipa$")
        with self.assertRaises(ValueError):
            intake.resolve_asset(request, ["Other-1.0.ipa"])

    def test_no_assets_is_a_blocking_problem(self):
        request = intake.build_request(intake.parse_fields(MINIMAL), MINIMAL)
        with self.assertRaises(ValueError):
            intake.resolve_asset(request, [])

    def test_rule_is_derived_only_for_a_single_stable_name(self):
        body = MINIMAL.replace(r"- IPA 匹配规则：`^Example-[0-9.]+.ipa$`" + "\n", "")
        request = intake.build_request(intake.parse_fields(body), body)
        self.assertEqual(intake.resolve_asset(request, ["Example-1.0.ipa"]), r"^Example\-1\.0\.ipa$")
        with self.assertRaises(ValueError):
            intake.resolve_asset(request, ["Example-1.0.ipa", "Example-1.0-arm64.ipa"])


class CatalogTests(unittest.TestCase):
    def test_pixap_is_already_catalogued(self):
        entries = intake.catalog_entries(ROOT)
        self.assertIn("duke486/pixap", entries)
        app, filename = intake.published_app(ROOT, "Duke486/PixAP")
        self.assertEqual(app["bundleIdentifier"], "com.duke486.pixez.ipad")
        self.assertEqual(filename, "apps-acg.json")
        self.assertEqual(intake.SUBSCRIPTIONS[filename], intake.SUB_ACG)

    def test_intake_routes_by_use(self):
        for category, expected in (
            ("影音", "apps-acg.json"), ("音乐", "apps-acg.json"), ("漫画", "apps-acg.json"),
            ("游戏", "apps-games.json"), ("模拟器", "apps-games.json"),
            ("游戏启动器", "apps-games.json"), ("工具", "apps-other.json"),
        ):
            with self.subTest(category=category):
                fields = dict(intake.parse_fields(MINIMAL), category=category)
                request = intake.build_request(fields, MINIMAL)
                self.assertTrue(request.ok, request)
                self.assertEqual(intake.requested_source(request), expected)
        fields = dict(intake.parse_fields(MINIMAL), category="游戏")
        request = intake.build_request(fields, MINIMAL + "\napps-acg.json")
        self.assertEqual(intake.requested_source(request), "apps-games.json")

    def test_generated_entry_is_equivalent_to_the_hand_made_one(self):
        request = intake.build_request(intake.parse_fields(ISSUE7_RICH), ISSUE7_RICH)
        block = intake.render_entry(request, issue=7)
        hard, soft = intake.compare_with_catalog(ROOT, block, request.repo)
        self.assertEqual(hard, [], "关键字段必须与手工收录的 PixAP 条目一致")
        # category / subtitle / tintColor / description 是脚本给的默认值，允许人工微调
        self.assertTrue(all("↔" in line for line in soft))

    def test_generated_entry_tracks_the_ipa_asset(self):
        request = intake.build_request(intake.parse_fields(ISSUE7_RICH), ISSUE7_RICH)
        entry = intake.eval_entry(intake.render_entry(request, issue=7))
        self.assertTrue(entry["asset"]("PixAP-iOS.ipa"))
        for other in ("PixAP-iOS.ipa.sig", "PixAP-iOS.dmg", "PixAP-iOS", ""):
            self.assertFalse(entry["asset"](other))
        self.assertEqual(entry["iconURL"],
                         "https://raw.githubusercontent.com/Duke486/PixAP/main/docs/posters/pixap-logo.png")

    def test_entry_without_icon_falls_back_to_owner_avatar(self):
        body = MINIMAL.replace("- 图标地址：`https://raw.githubusercontent.com/example-org/example/main/icon.png`", "")
        request = intake.build_request(intake.parse_fields(body), body)
        self.assertNotIn("iconURL", intake.eval_entry(intake.render_entry(request)))


class WriteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="intake-"))
        (self.tmp / "tools").mkdir()
        for name in ("apps_upstream.py", "split_sources.py"):
            shutil.copy(ROOT / "tools" / name, self.tmp / "tools" / name)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_insert_is_valid_python_and_idempotent(self):
        request = intake.build_request(intake.parse_fields(MINIMAL), MINIMAL)
        block = intake.render_entry(request, issue=7)
        intake.insert_entry(self.tmp, block)
        intake.insert_acg(self.tmp, request.name)
        compiled = (self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8")
        compile(compiled, "apps_upstream.py", "exec")
        split = (self.tmp / "tools" / "split_sources.py").read_text(encoding="utf-8")
        compile(split, "split_sources.py", "exec")
        self.assertIn("    'Example',", split)
        # 第二次写入必须是空操作，不能把条目重复塞进去
        self.assertFalse(intake.insert_acg(self.tmp, request.name))
        self.assertEqual(compiled.count('"repo": %r' % request.repo), 1)

    def test_duplicate_repo_is_detected_before_writing(self):
        preseeded = (self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8")
        request = intake.build_request(intake.parse_fields(ISSUE7_RICH), ISSUE7_RICH)
        self.assertIn("duke486/pixap", intake.catalog_entries(self.tmp))
        _exit, output = quiet(intake.run, 7, ISSUE7, root=self.tmp, dry_run=True)
        self.assertIn("已在目录里", output)
        self.assertEqual((self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8"),
                         preseeded)

    def test_dry_run_for_new_app_does_not_touch_the_tree(self):
        before = (self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8")
        _exit, output = quiet(intake.run, 8, MINIMAL, root=self.tmp, dry_run=True,
                              check_assets=False)
        self.assertIn("生成的条目", output)
        self.assertIn("example-org/example", output)
        self.assertEqual((self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8"),
                         before)

    def test_bundle_id_clash_is_reported_and_not_written(self):
        body = MINIMAL.replace("com.example.app", "com.duke486.pixez.ipad")
        before = (self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8")
        _exit, output = quiet(intake.run, 10, body, root=self.tmp, dry_run=True)
        self.assertIn("Bundle ID 冲突", output)
        self.assertIn("com.duke486.pixez.ipad", output)
        self.assertNotIn("已收录，谢谢", output)
        self.assertEqual((self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8"),
                         before)

    def assert_needs_info_only(self, body):
        before = (self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8")
        _exit, output = quiet(intake.run, 11, body, root=self.tmp, dry_run=True)
        self.assertIn(intake.LABEL_NEEDS, output)
        self.assertNotIn("生成的条目", output)
        self.assertEqual((self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8"),
                         before)

    def test_missing_category_is_blocking(self):
        body = MINIMAL.replace("\n- 分类：工具", "")
        self.assert_needs_info_only(body)

    def test_unrecognised_category_is_blocking(self):
        body = MINIMAL.replace("- 分类：工具", "- 分类：汽车")
        self.assert_needs_info_only(body)

    def test_missing_summary_is_blocking(self):
        body = MINIMAL.replace("\n- 简介：一个示例应用", "")
        self.assert_needs_info_only(body)

    def test_missing_info_plan_keeps_issue_open(self):
        _exit, output = quiet(intake.run, 9, "应用名称：Foo", root=self.tmp, dry_run=True)
        self.assertIn(intake.LABEL_NEEDS, output)
        self.assertNotIn("已收录", output)
        self.assertEqual((self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8"),
                         (ROOT / "tools" / "apps_upstream.py").read_text(encoding="utf-8"))


class SafetyTests(unittest.TestCase):
    def test_redact_hides_tokens(self):
        text = "token ghp_abcdefghijkl and secret-value-123456"
        cleaned = intake.redact(text, ("secret-value-123456",))
        self.assertNotIn("ghp_abcdefghijkl", cleaned)
        self.assertNotIn("secret-value-123456", cleaned)

    def test_url_and_repo_rules(self):
        self.assertTrue(intake.valid_https("https://raw.githubusercontent.com/a/b/main/x.png"))
        for bad in ("http://a.example/x.png", "https://", "https://a.example/x y.png",
                    "https://user:" + "u:pw" + "@a.example/x.png", "https://a.example:8443/x.png"):
            self.assertFalse(intake.valid_https(bad), bad)
        self.assertEqual(intake.parse_repo("https://github.com/Duke486/PixAP.git"), "Duke486/PixAP")
        for bad in ("../etc", "a/b/c", "https://gitlab.com/a/b", "-bad/repo"):
            self.assertIsNone(intake.parse_repo(bad), bad)


if __name__ == "__main__":
    unittest.main()
