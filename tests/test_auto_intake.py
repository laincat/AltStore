# -*- coding: utf-8 -*-
"""收录请求的解析、判定与写盘：用 #7 的真实正文做基准。"""
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import auto_intake as intake  # noqa: E402
import render_docs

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
    def test_new_tool_spills_without_moving_old_apps(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for count, group in [(49, "other"), (50, "tools")]:
                apps = [{"name": f"Existing {i}", "bundleIdentifier": f"com.example.old{i}",
                         "category": "utilities", "sourceGroup": "other"} for i in range(count)]
                (root / "apps.json").write_text(json.dumps({"apps": apps}))
                request = intake.build_request(intake.parse_fields(MINIMAL), MINIMAL)
                intake.route_new_tool(request, root)
                self.assertEqual(request.source_group, group)
                self.assertEqual(intake.requested_source(request), f"apps-{group}.json")
                self.assertEqual(intake.read_apps(root / "apps.json"), apps)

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
        self.assertEqual(request.source_group, "acg")  # 正文提到 apps-acg.json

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
        self.assertIn(("duke486/pixap", "com.duke486.pixez.ipad"), entries)
        app, filename = intake.published_app(ROOT, "Duke486/PixAP", "com.duke486.pixez.ipad")
        self.assertEqual(app["bundleIdentifier"], "com.duke486.pixez.ipad")
        self.assertEqual(filename, "apps-acg.json")
        self.assertEqual(intake.SUBSCRIPTIONS[filename], intake.SUB_ACG)

    def test_intake_routes_by_use(self):
        for category, expected in (
            ("影音", "apps-video.json"), ("影视", "apps-video.json"), ("视频", "apps-video.json"),
            ("音乐", "apps-music.json"), ("社交", "apps-social.json"), ("漫画", "apps-acg.json"),
            ("小说", "apps-acg.json"), ("ACG", "apps-acg.json"),
            ("游戏", "apps-games.json"), ("模拟器", "apps-games.json"),
            ("游戏启动器", "apps-games.json"), ("工具", "apps-other.json"),
        ):
            with self.subTest(category=category):
                fields = dict(intake.parse_fields(MINIMAL), category=category)
                request = intake.build_request(fields, MINIMAL)
                self.assertTrue(request.ok, request)
                self.assertEqual(intake.requested_source(request), expected)
                cfg = intake.eval_entry(intake.render_entry(request))
                self.assertEqual(intake.source_group(cfg), request.source_group)
        for category, group in (("游戏", "games"), ("音乐", "music"), ("entertainment", "acg")):
            fields = dict(intake.parse_fields(MINIMAL), category=category)
            request = intake.build_request(fields, MINIMAL + "\napps-acg.json")
            self.assertEqual(request.source_group, group)
        self.assertEqual(set(intake.SUBSCRIPTIONS), set(intake.SOURCE_FILES))
        simulated = [args[2] for _, args in intake.gates(ROOT) if args[1] == "tools/simulate_client.py"]
        self.assertEqual(tuple(simulated), intake.SOURCE_FILES)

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
        split_path = self.tmp / "tools" / "split_sources.py"
        original_split = split_path.read_bytes()
        _, changes = intake.plan_and_apply(request, self.tmp, issue=7, dry_run=False)
        self.assertEqual(changes, ["tools/apps_upstream.py"])
        compiled = (self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8")
        compile(compiled, "apps_upstream.py", "exec")
        _, repeat = intake.plan_and_apply(request, self.tmp, issue=7, dry_run=False)
        self.assertEqual(repeat, [])
        self.assertEqual(split_path.read_bytes(), original_split)
        self.assertEqual(compiled.count('"repo": %r' % request.repo), 1)

    def test_duplicate_pair_is_detected_before_writing(self):
        preseeded = (self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8")
        self.assertIn(("duke486/pixap", "com.duke486.pixez.ipad"), intake.catalog_entries(self.tmp))
        body = ISSUE7.replace("Duke486/PixAP", "DUKE486/pixap").replace("com.duke486.pixez.ipad", "COM.duke486.Pixez.iPad")
        _exit, output = quiet(intake.run, 7, body, root=self.tmp, dry_run=True)
        self.assertIn("已在目录里", output)
        self.assertEqual((self.tmp / "tools" / "apps_upstream.py").read_text(encoding="utf-8"),
                         preseeded)

    def test_same_repo_accepts_distinct_bundle_and_routes_its_own_publication(self):
        body = (MINIMAL.replace("example-org/example", "duke486/PIXAP")
                .replace("com.example.app", "com.duke486.pixez.music")
                .replace("分类：工具", "分类：音乐"))
        req = intake.build_request(intake.parse_fields(body), body)
        _, output = quiet(intake.run, 8, body, root=self.tmp, dry_run=True)
        self.assertIn("生成的条目", output)
        self.assertIn("apps-music.json", output)
        _, changes = intake.plan_and_apply(req, self.tmp, issue=8, dry_run=False)
        self.assertEqual(changes, ["tools/apps_upstream.py"])
        entries = intake.catalog_entries(self.tmp)
        self.assertIn(("duke486/pixap", "com.duke486.pixez.music"), entries)
        self.assertIn(("duke486/pixap", "com.duke486.pixez.ipad"), entries)

        for bundle, group in (("com.duke486.pixez.ipad", "acg"), (req.bundle, "music")):
            app = {"name": group, "bundleIdentifier": bundle, "sourceGroup": group,
                   "versions": [{"source": "https://github.com/Duke486/PixAP/releases/tag/v1"}]}
            (self.tmp / f"apps-{group}.json").write_text(json.dumps({"apps": [app]}), encoding="utf-8")
        app, filename = intake.published_app(self.tmp, req.repo, req.bundle.upper())
        self.assertEqual((app["bundleIdentifier"], filename), (req.bundle, "apps-music.json"))
        _, output = quiet(intake.run, 8, body, root=self.tmp, dry_run=True)
        self.assertIn("已在目录里", output)
        self.assertIn(intake.SUBSCRIPTIONS["apps-music.json"], output)
        with patch.object(intake, "gates", return_value=[]):
            self.assertTrue(intake.run_gates(self.tmp, req=req)[0])
            req.bundle = req.bundle.upper()
            self.assertFalse(intake.run_gates(self.tmp, req=req)[0])
            (self.tmp / "apps-music.json").unlink()
            self.assertFalse(intake.run_gates(self.tmp, req=req)[0])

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


class GeneratedOutputTests(unittest.TestCase):
    def test_intake_preserves_the_index_and_worktree_when_outputs_conflict(self):
        stamp = "2027-01-01 01:00 (UTC+8)"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            intake.git(root, "init", "-q", check=True)
            intake.git(root, "config", "core.autocrlf", "false", check=True)
            readme = root / "README.md"
            readme.write_bytes(b"baseline\n")
            history = root / "docs/history"
            history.mkdir(parents=True)
            index = history / "README.md"
            index.write_bytes(b"history baseline\n")
            intake.git(root, "add", ".", check=True)
            intake.git(root, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                       "commit", "-qm", "Fixture", check=True)
            unrelated = history / "review-unrelated.txt"
            unrelated.write_bytes(b"unrelated staged draft\n")
            intake.git(root, "add", "--", unrelated.relative_to(root).as_posix(), check=True)
            readme.write_bytes(b"baseline\nstaged edit\n")
            intake.git(root, "add", "--", "README.md", check=True)
            readme.write_bytes(b"baseline\nstaged edit\nunstaged edit\n")
            before = intake.git(root, "status", "--porcelain", check=True).stdout
            month = history / "2027-01.md"
            index_object = intake.git(root, "rev-parse", ":README.md", check=True).stdout.strip()
            with (patch.object(intake, "history_stamp", return_value=stamp),
                  patch.object(intake, "plan_and_apply", return_value=("", [])) as apply,
                  patch.object(intake, "run_gates", return_value=(False, "fixture", "offline failure")) as gate):
                code, output = quiet(intake.run, 0, MINIMAL, root=root)
                self.assertEqual(code, 1)
                self.assertIn("MM README.md", output)
                apply.assert_not_called()
                gate.assert_not_called()
                self.assertEqual(intake.git(root, "status", "--porcelain", check=True).stdout, before)
                self.assertEqual(intake.git(root, "rev-parse", ":README.md", check=True).stdout.strip(), index_object)
                self.assertEqual(intake.git(root, "show", ":README.md", check=True).stdout, "baseline\nstaged edit\n")
                self.assertEqual(readme.read_bytes(), b"baseline\nstaged edit\nunstaged edit\n")

                intake.git(root, "restore", "--staged", "--worktree", "--", "README.md", check=True)
                month.write_bytes(b"existing month draft\n")
                code, output = quiet(intake.run, 0, MINIMAL, root=root)
                self.assertEqual(code, 1)
                self.assertIn("?? docs/history/2027-01.md", output)
                self.assertEqual(month.read_bytes(), b"existing month draft\n")
                apply.assert_not_called()
                gate.assert_not_called()

                month.unlink()

                def partial_gate(*args, **kwargs):
                    self.assertEqual(kwargs["stamp"], stamp)
                    readme.write_bytes(b"generated README\n")
                    index.write_bytes(b"generated history index\n")
                    month.write_bytes(b"generated month before manifest\n")
                    return False, "fixture", "offline failure"

                gate.side_effect = partial_gate
                code, output = quiet(intake.run, 0, MINIMAL, root=root)
                self.assertEqual(code, 1)
                self.assertIn("已回滚本轮产物", output)
                apply.assert_called_once()
                self.assertEqual(readme.read_bytes(), b"baseline\n")
                self.assertEqual(index.read_bytes(), b"history baseline\n")
                self.assertFalse(month.exists())
                self.assertEqual(intake.git(root, "status", "--porcelain", check=True).stdout,
                                 "A  docs/history/review-unrelated.txt\n")

                def passes_gate(*args, **kwargs):
                    partial_gate(*args, **kwargs)
                    return True, "", ""

                gate.side_effect = passes_gate
                code, output = quiet(intake.run, 0, MINIMAL, root=root)
                self.assertEqual(code, 1)
                self.assertIn("git add 失败", output)
                self.assertEqual(readme.read_bytes(), b"baseline\n")
                self.assertFalse(month.exists())
                self.assertEqual(intake.git(root, "diff", "--cached", "--name-only", check=True).stdout,
                                 "docs/history/review-unrelated.txt\n")

                def rejected_push(*args):
                    month.write_bytes(b"new user draft before retry\n")
                    return False, "rejected"

                gate.side_effect = None
                gate.return_value = (True, "", "")
                with (patch.object(intake, "commit", return_value="fixture-head"),
                      patch.object(intake, "push", side_effect=rejected_push)):
                    code, output = quiet(intake.run, 0, MINIMAL, root=root, do_push=True)
                self.assertEqual(code, 1)
                self.assertIn("重试前发现产物路径有现有改动", output)
                self.assertEqual(month.read_bytes(), b"new user draft before retry\n")

    def test_new_month_is_committed_and_unrelated_docs_stay_local(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            intake.git(root, "init", "-q", check=True)
            for name in intake.TRACKED_OUTPUTS:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture\n", encoding="utf-8")
            history = root / "docs/history"
            history.mkdir()
            index = history / "README.md"
            index.write_text(f"{render_docs.HISTORY_BEGIN}\n{render_docs.HISTORY_END}\n", encoding="utf-8")
            intake.git(root, "add", ".", check=True)
            intake.git(root, "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                       "commit", "-qm", "Fixture", check=True)
            staged = "docs/apps/review-unrelated.txt"
            unstaged = "docs/history/review-unrelated.txt"
            for filename in (staged, unstaged, "docs/history/2027-02.md"):
                (root / filename).write_text("unrelated draft\n", encoding="utf-8")
            intake.git(root, "add", "--", staged, check=True)
            outputs = []
            with patch.multiple(render_docs, HISTORY=history, CHANGELOG=index):
                self.assertTrue(render_docs.append_changelog(["- 新增 Example"], "2027-01-01 01:00 (UTC+8)",
                                                            "fixture", outputs))
            paths = [path.relative_to(root).as_posix() for path in outputs]
            self.assertEqual(paths, ["docs/history/README.md", "docs/history/2027-01.md"])
            self.assertNotIn("2027-02.md", index.read_text(encoding="utf-8"))
            req = intake.build_request(intake.parse_fields(MINIMAL), MINIMAL)
            old = intake.git(root, "rev-parse", "HEAD", check=True).stdout.strip()
            with self.assertRaisesRegex(ValueError, "git add 失败"):
                intake.commit(root, req, 8, [*paths, "docs/history/2027-03.md"])
            self.assertEqual(intake.git(root, "rev-parse", "HEAD", check=True).stdout.strip(), old)
            candidate = intake.commit(root, req, 8, paths)
            result = intake.git(root, "diff", "--name-only", old, candidate, check=True).stdout.splitlines()
            self.assertEqual(sorted(result), sorted(paths))
            self.assertEqual(intake.git(root, "diff", "--cached", "--name-only", check=True).stdout.strip(), staged)
            payload = subprocess.check_output(["git", "-C", str(root), "archive", "HEAD", "docs"])
            with tarfile.open(fileobj=io.BytesIO(payload)) as archive:
                self.assertIn(paths[1], archive.getnames())
                self.assertNotIn(staged, archive.getnames())
                self.assertNotIn(unstaged, archive.getnames())
            self.assertEqual((root / unstaged).read_text(encoding="utf-8"), "unrelated draft\n")


if __name__ == "__main__":
    unittest.main()
