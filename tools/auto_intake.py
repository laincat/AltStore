#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自动收录：把打了 `收录请求` label 的 issue 变成 apps_upstream.py 里的一条条目。

设计要点（安全优先）
--------------------
* **label 就是门禁**：没有 `收录请求` label 的 issue 一律不读、不改、不评论。
  workflow 只在 `opened` / `labeled` 上触发，别的 label 的增删不会重跑，
  自己写的评论也不会触发自己 —— 不存在自我循环。
* **先校验、再写盘**：owner/repo 走严正则，仓库/图标地址必须是 https，
  Bundle ID 必须像 Bundle ID；仓库地址或可用 IPA 资产缺失时只评论 + 打
  `待补充信息`，issue 保持 open，工作树一个字节都不动。
* **门禁不看结果、只看退出码**：build_source --refresh → verify_source →
  split_sources → render_docs → 总源和各分类源分别跑 simulate_client → 单测 →
  compileall → git diff --check。任何一步非 0 就回滚生成的文件，
  评论失败摘要（凭据已抹掉），打 `自动收录失败`，issue 保持 open。
* **不重复收录**：仓库和 Bundle ID 均相同时回复订阅链接；跨仓库的 Bundle ID 冲突交由人工处理。
* 只用标准库；`--dry-run` 可以完全离线地看它会生成什么。

用法：
  python tools/auto_intake.py --body-file /tmp/issue7.md --dry-run
  python tools/auto_intake.py --issue-number 7 --dry-run
  python tools/auto_intake.py --issue-number 7 --push      # 在 Actions 里跑
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from build_source import repo_of
from render_docs import history_stamp
from split_sources import BROWSE_LIMIT, GROUPS, SOURCE_FILES, source_group

ROOT = Path(__file__).resolve().parents[1]

LABEL_REQUEST = "收录请求"
LABEL_NEEDS = "待补充信息"
LABEL_DONE = "已收录"
LABEL_FAILED = "自动收录失败"

LABELS = {
    LABEL_REQUEST: ("0E8A16", "自动收录的触发门禁，维护者手动加上"),
    LABEL_NEEDS: ("FBCA04", "自动收录缺少必要信息，补齐后重新加 收录请求"),
    LABEL_DONE: ("1D76DB", "自动收录已合并进目录"),
    LABEL_FAILED: ("B60205", "自动收录未完成，可重试"),
}

SUBSCRIPTIONS = {name: f"https://github.com/laincat/AltStore/releases/download/latest/{name}"
                 for name in SOURCE_FILES}
SUB_ACG = SUBSCRIPTIONS["apps-acg.json"]
SUB_GAMES = SUBSCRIPTIONS["apps-games.json"]
SUB_OTHER = SUBSCRIPTIONS["apps-other.json"]
SUB_ALL = SUBSCRIPTIONS["apps.json"]

OWNER_REPO_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?/[A-Za-z0-9_.-]{1,100}$")
BUNDLE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*(?:\.[A-Za-z0-9-]+)+$")
GITHUB_URL_RE = re.compile(r"https://github\.com/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9_.-]+)/?")
ASSET_MAX = 200

CATEGORY_ALIASES = {
    "books": "books", "acg": "books", "漫画": "books", "阅读": "books", "阅读器": "books", "小说": "books",
    "插画": "books", "绘图": "books", "图片": "books", "图源": "books",
    "entertainment": "entertainment", "影音": "entertainment", "影视": "entertainment",
    "视频": "entertainment", "音乐": "entertainment", "娱乐": "entertainment", "社交": "entertainment",
    "games": "games", "游戏": "games", "模拟器": "games", "游戏启动器": "games",
    "utilities": "utilities", "工具": "utilities", "实用工具": "utilities", "系统": "utilities",
}
CATEGORY_GROUPS = {
    "漫画": "acg", "小说": "acg", "acg": "acg",
    "视频": "video", "影视": "video", "影音": "video", "音乐": "music", "社交": "social",
}
CATEGORY_SUBTITLE = {
    "books": "阅读",
    "entertainment": "影音娱乐",
    "games": "游戏",
    "utilities": "实用工具",
}
TINTS = ("#4E8DF5", "#F26D9C", "#36D9AD", "#B655CE", "#CFA94A", "#42D142", "#32D2CD", "#D043B2")

FIELD_ALIASES = {
    "name": ("应用名称", "应用名", "名称", "应用", "appname", "app", "name", "application"),
    "repo": ("上游仓库", "仓库地址", "仓库", "开源仓库", "上游项目", "上游", "repo", "repository",
             "upstream", "upstreamrepo", "github"),
    "bundle": ("bundleid", "bundle", "包名", "bundle标识", "bundleidentifier"),
    "asset": ("ipa匹配规则", "ipa规则", "匹配规则", "资产规则", "ipa", "asset", "assetpattern"),
    "minos": ("最低系统", "最低系统版本", "系统要求", "系统版本", "minos", "minimumos",
              "minimumosversion"),
    "icon": ("图标地址", "图标", "icon", "iconurl"),
    "category": ("分类", "类别", "类型", "category"),
    "subtitle": ("副标题", "subtitle"),
    "summary": ("简介", "描述", "description", "summary"),
}
# 归一化后的别名 → 槽位（避免手写重复）
ALIAS_MAP = {}
for _slot, _names in FIELD_ALIASES.items():
    for _name in _names:
        ALIAS_MAP[re.sub(r"[\s*_`.\-]", "", _name).casefold()] = _slot

FENCE = "```"


# ---------------------------------------------------------------- 解析与校验
def clean_value(value: str) -> str:
    text = value.strip()
    # 去掉 markdown 强调与行内代码
    text = text.strip("*_` ")
    if text.startswith("[") and "](" in text:
        text = text.split("](", 1)[1].rstrip(")")
    text = text.strip("`'\"")
    text = text.rstrip("。，、；;,")
    return text.strip()


def norm_key(key: str) -> str:
    return re.sub(r"[\s*_`.\-]", "", key).casefold()


HEADING_RE = re.compile(r"^#{1,6}\s*(?P<key>.+?)\s*#*$")
BOLD_LABEL_RE = re.compile(r"^\*\*(?P<key>[^*]{1,28})\*\*:?$")


def parse_fields(body: str) -> dict:
    """从 issue 正文里抽出字段值。

    支持两种写法，`收录请求` 的 markdown 模板与 issue 表单各用其一：
      · 行内：`- 应用名称：PixAP`（容忍列表符号、加粗、行内代码）
      · 表单：`### 应用名称` 换行后紧跟值（GitHub issue 表单渲染出来就是这样）
    """
    fields = {}
    pending = None
    for raw in (body or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        heading = HEADING_RE.match(line) or BOLD_LABEL_RE.match(line)
        if heading:
            pending = norm_key(heading.group("key"))
            continue
        stripped = re.sub(r"^(?:[-*+>]\s*)+", "", line).strip()
        slot = ALIAS_MAP.get(pending) if pending else None
        if slot and not stripped.startswith(("|", "```")):
            # 表单里的值可能跨多行，取第一段非空内容即可
            value = clean_value(stripped)
            if value and slot not in fields:
                fields[slot] = value
                pending = None
                continue
        pending = None
        match = re.match(r"^(?P<key>[^:：]{1,28})[:：]\s*(?P<val>.+)$", stripped)
        if not match:
            continue
        slot = ALIAS_MAP.get(norm_key(match.group("key")))
        value = clean_value(match.group("val"))
        if slot and value and slot not in fields:
            fields[slot] = value
    return fields


def valid_https(url: str) -> bool:
    if not url or len(url) > 2048:
        return False
    if any(c.isspace() or ord(c) < 33 for c in url):
        return False
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    if parts.scheme != "https" or not parts.hostname:
        return False
    if parts.username or parts.password or parts.port not in (None, 443):
        return False
    host = parts.hostname
    if not re.fullmatch(r"[A-Za-z0-9.-]+", host) or host.startswith(".") or ".." in host:
        return False
    return True


def parse_repo(value: str):
    """接受 `owner/repo`、仓库主页 URL、以及带 .git 的克隆地址。"""
    text = (value or "").strip()
    match = GITHUB_URL_RE.search(text)
    if match:
        text = "%s/%s" % (match.group(1), match.group(2))
    text = re.sub(r"\.git$", "", text.strip("/"))
    if OWNER_REPO_RE.fullmatch(text):
        return text
    return None


@dataclass
class Request:
    name: str = ""
    repo: str = ""
    bundle: str = ""
    asset_pattern: str = ""
    minos: str = ""
    icon: str = ""
    category: str = ""
    subtitle: str = ""
    summary: str = ""
    source_group: str = "other"
    missing: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    @property
    def owner(self) -> str:
        return self.repo.split("/", 1)[0]

    @property
    def ok(self) -> bool:
        return not self.missing and not self.errors


def build_request(fields: dict, body: str) -> Request:
    req = Request()

    name = (fields.get("name") or "").strip()
    if not name:
        req.missing.append("应用名称")
    elif len(name) > 64 or any(ord(c) < 32 for c in name) or any(c in name for c in '<>"\\|'):
        req.errors.append("应用名称包含不可用字符或过长（上限 64 字符）")
    else:
        req.name = name

    repo = parse_repo(fields.get("repo", ""))
    if not repo:
        candidates = {parsed for parsed in
                      (parse_repo(m.group(0)) for m in GITHUB_URL_RE.finditer(body or ""))
                      if parsed}
        if len(candidates) == 1:
            repo = candidates.pop()
            req.notes.append("正文里只有一个 GitHub 仓库地址，按它作为上游仓库：%s" % repo)
        elif not fields.get("repo"):
            req.missing.append("上游仓库（https://github.com/owner/repo）")
        else:
            req.errors.append("上游仓库必须是 https://github.com/owner/repo，且 owner/repo 合法")
    if repo:
        req.repo = repo

    bundle = (fields.get("bundle") or "").strip()
    if not bundle:
        req.missing.append("Bundle ID")
    elif not BUNDLE_RE.fullmatch(bundle):
        req.errors.append("Bundle ID 格式不合法：%s" % bundle)
    else:
        req.bundle = bundle

    pattern = (fields.get("asset") or "").strip()
    if pattern:
        compiled = None
        if len(pattern) > ASSET_MAX:
            req.errors.append("IPA 匹配规则过长（上限 %d 字符）" % ASSET_MAX)
        else:
            try:
                compiled = re.compile(pattern)
            except re.error as exc:
                req.errors.append("IPA 匹配规则不是合法正则：%s" % exc)
        if compiled is not None and "ipa" not in pattern.casefold():
            req.errors.append("IPA 匹配规则必须只匹配 .ipa 资产（规则里要出现 ipa）")
        elif compiled is not None:
            req.asset_pattern = pattern
    else:
        req.notes.append("未给 IPA 匹配规则，联网时按仓库现有资产推断（只接受唯一且稳定的 .ipa 名）")

    minos = (fields.get("minos") or "").strip()
    if minos:
        match = re.search(r"\d+(?:\.\d+){0,2}", minos)
        if not match:
            req.notes.append("最低系统无法解析，已忽略：%s" % minos[:40])
        else:
            req.minos = minos[:60]

    icon = (fields.get("icon") or "").strip()
    if icon:
        if valid_https(icon):
            req.icon = icon
        else:
            req.errors.append("图标地址必须是 https 直链")
    else:
        req.notes.append("未给图标地址，按 build_source 默认回退到 owner 头像")

    raw_category = (fields.get("category") or "").strip()
    category_key = norm_key(raw_category)
    req.category = CATEGORY_ALIASES.get(category_key, "")
    if not req.category:
        choices = "漫画 / 小说 / ACG / 影音 / 音乐 / 社交 / 游戏 / 模拟器 / 工具"
        detail = "%r 无法识别，请写 " % raw_category if raw_category else ""
        req.missing.append("分类（%s%s）" % (detail, choices))
    if req.category == "games":
        req.source_group = "games"
    else:
        legacy_group = "acg" if "apps-acg" in (body or "").casefold() else "other"
        req.source_group = CATEGORY_GROUPS.get(category_key, legacy_group)

    if fields.get("subtitle"):
        req.subtitle = clean_value(fields["subtitle"])[:40]
    if fields.get("summary"):
        req.summary = clean_value(fields["summary"])[:280]
    else:
        req.missing.append("简介（会写进源里的应用描述）")

    return req


def tint_for(name: str) -> str:
    digest = hashlib.sha256(name.encode("utf-8")).digest()
    return TINTS[digest[0] % len(TINTS)]


# ---------------------------------------------------------------- 目录状态
def catalog_entries(root: Path = ROOT) -> dict:
    """Index configured apps by casefolded repo and bundle, including previous repo aliases."""
    published_bundles = {}
    for app in read_apps(root / "apps.json"):
        if repo := repo_of(app):
            published_bundles.setdefault((repo.casefold(), app["name"]), set()).add(app["bundleIdentifier"].casefold())
    configs = []
    for path in (root / "tools" / "apps_upstream.py", root / "tools" / "build_source.py"):
        if not path.exists():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            data = {}
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    data[key.value] = value
            repo = data.get("repo")
            if not (isinstance(repo, ast.Constant) and isinstance(repo.value, str)):
                continue
            name = data.get("name")
            label = name.value if isinstance(name, ast.Constant) and isinstance(name.value, str) else repo.value
            bundle = data.get("bundleIdentifier")
            bundle_key = bundle.value.casefold() if isinstance(bundle, ast.Constant) and isinstance(bundle.value, str) else None
            previous = data.get("previousRepo")
            repos = [repo.value]
            if isinstance(previous, ast.Constant) and isinstance(previous.value, str):
                repos.append(previous.value)
            previous_name = data.get("previousName")
            names = [label]
            if isinstance(previous_name, ast.Constant) and isinstance(previous_name.value, str):
                names.append(previous_name.value)
            configs.append((bundle_key, names, (label, str(path.relative_to(root)), tuple(repos))))
    found = {}
    for bundle, _, entry in configs:
        if bundle:
            for repo in entry[2]:
                found.setdefault((repo.casefold(), bundle), entry)
    for bundle, names, entry in configs:
        if bundle:
            continue
        repos = [repo.casefold() for repo in entry[2]]
        candidates = {candidate for repo in repos for name in names
                      for candidate in published_bundles.get((repo, name), ()) if (repo, candidate) not in found}
        resolved = next(iter(candidates)) if len(candidates) == 1 else None
        for repo in repos:
            found.setdefault((repo, resolved), entry)
    return found


def catalog_bundles(entries: dict) -> dict:
    """Index configured bundles for collision checks across repositories."""
    found = {}
    for (_, bundle), entry in entries.items():
        if bundle:
            found.setdefault(bundle, entry)
    return found


def read_apps(path: Path) -> list:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("apps", [])
    except (FileNotFoundError, ValueError):
        return []


def published_app(root: Path, repo: str, bundle: str, *aliases: str):
    """Find the published app by repo and bundle, preferring its split subscription."""
    repos = {upstream.casefold() for upstream in (repo, *aliases)}
    prefixes = tuple(f"https://github.com/{upstream}/" for upstream in repos)
    legacy_match = (None, None)
    filenames = [name for name in SOURCE_FILES if name != "apps.json"] + ["apps.json"]
    for filename in filenames:
        for app in read_apps(root / filename):
            if app.get("bundleIdentifier", "").casefold() != bundle.casefold():
                continue
            versions = [*app.get("versions", []),
                        *(v for channel in app.get("releaseChannels", []) for v in channel.get("releases", []))]
            if (repo_of(app) or "").casefold() not in repos and not any(
                    str(v.get("source", "")).casefold().startswith(prefixes) for v in versions):
                continue
            if filename == f"apps-{source_group(app)}.json":
                return app, filename
            if legacy_match[0] is None:
                legacy_match = (app, filename)
    return legacy_match


def route_new_tool(req: Request, root: Path = ROOT) -> None:
    # Preserve the configured source of all existing apps. Only new other
    # requests spill to the additive tools feed when the original is full.
    if req.source_group == "other":
        count = sum(source_group(app) == "other" for app in read_apps(root / "apps.json"))
        if count >= BROWSE_LIMIT:
            req.source_group = "tools"


def requested_source(req: Request) -> str:
    return f"apps-{req.source_group}.json"


# ---------------------------------------------------------------- 生成条目
def render_entry(req: Request, issue: int = 0, root: Path = ROOT) -> str:
    subtitle = req.subtitle or "%s · 上游 %s" % (CATEGORY_SUBTITLE.get(req.category, "应用"),
                                                 req.owner)
    notes = ("由收录请求 #%d 自动添加。" % issue) if issue else "由自动收录添加。"
    notes += "Bundle ID %s 与上游一致，设备上已装同 ID 应用会互相覆盖。" % req.bundle
    if req.minos:
        notes += "上游标注最低系统 %s，源里的真实值以 IPA 内 Info.plist 为准。" % req.minos
    summary = req.summary or "%s 的 iOS 构建。" % req.name

    lines = [
        "    {",
        '        "bundleIdentifier": %r,' % req.bundle,
        '        "repo": %r,' % req.repo,
        '        "asset": lambda n: re.match(%r, n) is not None,' % req.asset_pattern,
        '        "name": %r,' % req.name,
        '        "developerName": %r,' % req.owner,
        '        "subtitle": %r,' % subtitle,
        '        "category": %r,' % req.category,
        '        "sourceGroup": %r,' % req.source_group,
        '        "tintColor": %r,' % tint_for(req.name),
    ]
    if req.icon:
        lines.append('        "iconURL": %r,' % req.icon)
    lines += [
        '        "installNotes": %r,' % notes,
        '        "installNotesSource": %r,' % ("https://github.com/%s" % req.repo),
        '        "description": (',
        "            %r" % summary,
        '            "\\n\\n上游项目：https://github.com/%s"' % req.repo,
        '            "\\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"',
        "        ),",
        "    },",
    ]
    return "\n".join(lines)


def eval_entry(block: str) -> dict:
    """把生成的条目文本当表达式求值（单元测试与 dry-run 对照都用它）。"""
    namespace = {"re": re}
    text = block.strip()
    if text.endswith(","):
        text = text[:-1].rstrip()
    return eval(text, namespace)  # noqa: S307 - 只求值本函数自己生成的字面量


def insert_entry(root: Path, block: str) -> bool:
    path = root / "tools" / "apps_upstream.py"
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.startswith("UPSTREAM_APPS = ["))
    except StopIteration:
        raise SystemExit("apps_upstream.py 里找不到 UPSTREAM_APPS")
    close = None
    for i in range(len(lines) - 1, start, -1):
        if lines[i].rstrip() == "]":
            close = i
            break
    if close is None:
        raise SystemExit("apps_upstream.py 里找不到 UPSTREAM_APPS 的结尾")
    lines[close:close] = block.splitlines()
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return True


# ---------------------------------------------------------------- 门禁
def gates(root: Path, manifest: Path | None = None, stamp: str | None = None) -> list:
    py = sys.executable
    stamp = stamp or history_stamp()
    render = [py, "tools/render_docs.py", "--date", stamp]
    if manifest is not None:
        render.extend(["--manifest", str(manifest)])
    steps = [
        ("build_source --refresh", [py, "tools/build_source.py", "--refresh"]),
        ("verify_source --min-apps auto", [py, "tools/verify_source.py", "--min-apps", "auto"]),
        ("split_sources", [py, "tools/split_sources.py"]),
        ("render_docs", render),
    ]
    for source in SUBSCRIPTIONS:
        steps.append(("simulate_client %s" % source,
                      [py, "tools/simulate_client.py", source, "--client", "all"]))
    steps += [
        ("unittest tests", [py, "-m", "unittest", "discover", "-s", "tests"]),
        ("unittest .github/scripts", [py, "-m", "unittest", "discover", "-s", ".github/scripts"]),
        ("compileall", [py, "-m", "compileall", "-q", "tools", "tests", ".github/scripts"]),
        ("git diff --check", ["git", "diff", "--check", "--", *attempt_paths(stamp)]),
    ]
    return steps


def run_gates(root: Path, *, req: Request | None = None, doc_outputs: list | None = None,
              stamp: str | None = None) -> tuple:
    """跑完整门禁；返回 (是否全绿, 失败步骤名, 输出)。"""
    with tempfile.TemporaryDirectory() as directory:
        manifest = Path(directory) / "generated-docs.txt"
        result = run_steps(root, gates(root, manifest, stamp), req)
        if doc_outputs is not None and manifest.exists():
            doc_outputs.extend(manifest.read_text(encoding="utf-8").splitlines())
        return result


def run_steps(root, steps, req):
    chunks = []
    for label, argv in steps:
        print("  → %s" % label)
        started = time.time()
        try:
            done = subprocess.run(argv, cwd=str(root), capture_output=True, text=True,
                                  timeout=900)
        except (OSError, subprocess.TimeoutExpired) as exc:
            output = "无法执行：%r" % (exc,)
            chunks.append("### %s\n%s" % (label, output))
            return False, label, "\n\n".join(chunks)
        output = (done.stdout or "") + (done.stderr or "")
        chunks.append("### %s（%.1fs，退出码 %d）\n%s" % (label, time.time() - started,
                                                       done.returncode, output.strip()[-4000:]))
        if done.returncode != 0:
            return False, label, "\n\n".join(chunks)
        print("  ✓ %s" % label)
    if req:
        app, _ = published_app(root, req.repo, req.bundle)
        if app is None or app["bundleIdentifier"] != req.bundle:
            return False, "verify_source", "未找到同仓库及精确 Bundle ID 的已生成应用。"
    return True, "", "\n\n".join(chunks)


def git(root: Path, *args: str, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          check=check)


# 回滚和提交都使用具体产物路径，目录里可以有用户自己的文件。
TRACKED_OUTPUTS = (
    *SUBSCRIPTIONS, "README.md", "docs/apps/README.md", *(f"docs/apps/{key}.md" for key in GROUPS),
    "tools/apps_upstream.py", "cache/releases.json", "cache/probes.json", "cache/icons.json",
)


def output_paths(doc_outputs):
    return tuple(dict.fromkeys((*TRACKED_OUTPUTS, *doc_outputs)))


def attempt_paths(stamp: str) -> tuple[str, ...]:
    return (*TRACKED_OUTPUTS, "docs/history/README.md", f"docs/history/{stamp[:7]}.md",
            *(f"{name}.tmp" for name in SUBSCRIPTIONS))


def conflicting_outputs(root: Path, paths: tuple[str, ...]) -> str:
    return git(root, "status", "--porcelain=v1", "--no-renames", "--untracked-files=all",
               "--ignored=matching", "--", *paths, check=True).stdout.rstrip()


def rollback(root: Path, outputs: tuple[str, ...]) -> None:
    """恢复本轮开始前已确认干净的路径，也清理未完成的生成物。"""
    tracked = git(root, "ls-tree", "-r", "--name-only", "HEAD", "--", *outputs, check=True).stdout.splitlines()
    if tracked:
        git(root, "restore", "--source=HEAD", "--staged", "--worktree", "--", *tracked, check=True)
    for name in sorted(set(outputs) - set(tracked)):
        target = root / name
        if target.is_file():
            git(root, "rm", "--cached", "--ignore-unmatch", "--", name, check=True)
            target.unlink()


def commit(root: Path, req: Request, issue: int, doc_outputs=()) -> str:
    outputs = output_paths(doc_outputs)
    staged = git(root, "add", "--", *outputs)
    if staged.returncode:
        raise ValueError("git add 失败：%s" % staged.stderr.strip())
    message = [
        "Add %s to the catalog" % req.name,
        "",
        "%s (%s) from %s, tracked from its GitHub Release asset." % (req.name, req.bundle, req.repo),
        "",
        "Refs #%d" % issue if issue else "",
    ]
    text = "\n".join(line for line in message if line is not None).rstrip() + "\n"
    if git(root, "diff", "--cached", "--quiet", "--", *outputs).returncode == 0:
        print("工作树没有可提交的改动（条目已存在），沿用当前提交")
        return git(root, "rev-parse", "HEAD").stdout.strip()
    done = git(root, "-c", "user.name=github-actions[bot]",
               "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
               "commit", "--only", "-m", text, "--", *outputs)
    if done.returncode != 0:
        raise ValueError("git commit 失败：%s" % done.stderr.strip())
    return git(root, "rev-parse", "HEAD").stdout.strip()


def push(root: Path) -> tuple:
    env = dict(os.environ)
    done = subprocess.run(
        ["git", "-C", str(root), "-c", "credential.helper=",
         "-c", "credential.helper=!gh auth git-credential", "push", "origin", "HEAD:main"],
        capture_output=True, text=True, env=env)
    return done.returncode == 0, (done.stdout + done.stderr).strip()


# ---------------------------------------------------------------- GitHub API
API_ROOT = "https://api.github.com"


class Api:
    def __init__(self, repo: str, token: str):
        self.repo = repo
        self.token = token or ""

    def call(self, method: str, path: str, payload=None, attempts: int = 3):
        url = path if path.startswith("https://") else API_ROOT + path
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {
            "User-Agent": "laincat-altstore-auto-intake",
            "Accept": "application/vnd.github+json",
        }
        if self.token:
            headers["Authorization"] = "Bearer %s" % self.token
        if data is not None:
            headers["Content-Type"] = "application/json"
        last = None
        for attempt in range(attempts):
            try:
                request = urllib.request.Request(url, data=data, headers=headers, method=method)
                with urllib.request.urlopen(request, timeout=45) as response:
                    raw = response.read(4 * 1024 * 1024)
                    return response.status, (json.loads(raw) if raw.strip() else None)
            except urllib.error.HTTPError as exc:
                body = exc.read(64 * 1024).decode("utf-8", "replace")
                if exc.code in (403, 429) and attempt + 1 < attempts:
                    last = exc
                    time.sleep(2 + attempt * 3)
                    continue
                return exc.code, body
            except (urllib.error.URLError, TimeoutError) as exc:
                last = exc
                if attempt + 1 < attempts:
                    time.sleep(2 + attempt * 3)
                    continue
                raise
        raise RuntimeError("GitHub API 连续失败：%r" % (last,))

    # 具体操作
    def issue(self, number: int):
        status, data = self.call("GET", "/repos/%s/issues/%d" % (self.repo, number))
        if status != 200 or not isinstance(data, dict):
            raise RuntimeError("读取 issue #%d 失败（HTTP %s）" % (number, status))
        return data

    def comment(self, number: int, body: str) -> None:
        status, data = self.call("POST", "/repos/%s/issues/%d/comments" % (self.repo, number),
                                 {"body": body})
        if status not in (200, 201):
            raise RuntimeError("评论 issue #%d 失败（HTTP %s）：%s" % (number, status, data))

    def add_labels(self, number: int, labels) -> None:
        status, data = self.call("POST", "/repos/%s/issues/%d/labels" % (self.repo, number),
                                 {"labels": list(labels)})
        if status not in (200, 201):
            raise RuntimeError("加 label 失败（HTTP %s）：%s" % (status, data))

    def remove_label(self, number: int, label: str) -> None:
        quoted = urllib.parse.quote(label, safe="")
        self.call("DELETE", "/repos/%s/issues/%d/labels/%s" % (self.repo, number, quoted))

    def close_completed(self, number: int) -> None:
        status, data = self.call("PATCH", "/repos/%s/issues/%d" % (self.repo, number),
                                 {"state": "closed", "state_reason": "completed"})
        if status not in (200, 201):
            raise RuntimeError("关闭 issue #%d 失败（HTTP %s）：%s" % (number, status, data))

    def ensure_labels(self) -> list:
        made = []
        for name, (color, description) in LABELS.items():
            status, _ = self.call("POST", "/repos/%s/labels" % self.repo,
                                  {"name": name, "color": color, "description": description})
            if status in (200, 201):
                made.append(name)
        return made

    def releases(self, repo: str) -> list:
        status, data = self.call("GET", "/repos/%s/releases?per_page=100" % repo)
        if status == 404:
            raise RuntimeError("仓库不存在或无权访问：%s" % repo)
        if status != 200 or not isinstance(data, list):
            raise RuntimeError("读取 %s 的 Release 失败（HTTP %s）" % (repo, status))
        return data


# ---------------------------------------------------------------- 资产核对
def ipa_assets(releases) -> list:
    names = []
    for release in releases:
        if release.get("draft"):
            continue
        for asset in release.get("assets") or []:
            name = asset.get("name") or ""
            if name.lower().endswith(".ipa") and (asset.get("size") or 0) > 0:
                names.append(name)
    return names


def resolve_asset(req: Request, names: list) -> str:
    """确定/校验 IPA 匹配规则。返回最终规则，失败抛 ValueError。"""
    unique = sorted(set(names))
    if not unique:
        raise ValueError("仓库里没有找到任何 `.ipa` Release 资产")
    if req.asset_pattern:
        pattern = re.compile(req.asset_pattern)
        matched = [n for n in unique if pattern.match(n)]
        if not matched:
            raise ValueError("IPA 匹配规则没有匹配到任何资产（现有：%s）"
                             % "、".join("`%s`" % n for n in unique[:6]))
        return req.asset_pattern
    if len(unique) == 1:
        return "^%s$" % re.escape(unique[0])
    raise ValueError("仓库里有多个 IPA 资产（%s），请在 issue 里写清 IPA 匹配规则"
                     % "、".join("`%s`" % n for n in unique[:6]))


# ---------------------------------------------------------------- 评论
def redact(text: str, secrets=()) -> str:
    out = text or ""
    for secret in secrets:
        if secret and len(secret) >= 8:
            out = out.replace(secret, "***")
    out = re.sub(r"gh[pousr]_[A-Za-z0-9]{8,}", "***", out)
    out = re.sub(r"github_pat_[A-Za-z0-9_]{8,}", "***", out)
    return out


def tail(text: str, limit: int = 1600) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return "…\n" + text[-limit:]


def missing_comment(req: Request) -> str:
    parts = ["### 还差一点信息，暂时无法自动收录", ""]
    if req.missing:
        parts += ["缺少这些字段：", ""]
        parts += ["- %s" % item for item in req.missing]
        parts.append("")
    if req.errors:
        parts += ["这些字段不合法：", ""]
        parts += ["- %s" % item for item in req.errors]
        parts.append("")
    parts += [
        "必填：应用名称、上游仓库、Bundle ID、分类、简介；其余字段留空会走默认值。",
        "",
        "请把 issue 正文补成下面这个格式（字段名照抄即可；用 issue 表单重填也行）：",
        "",
        FENCE,
        "应用名称：示例应用",
        "上游仓库：https://github.com/owner/repo",
        "Bundle ID：com.example.app",
        "IPA 匹配规则：^Example-[0-9.]+.ipa$",
        "最低系统：iOS 17.0",
        "图标地址：https://raw.githubusercontent.com/owner/repo/main/icon.png",
        "分类：漫画",
        "简介：一句话说明",
        FENCE,
        "",
        "补好后请维护者重新加一次 `%s` label（本 issue 保持 open）。" % LABEL_REQUEST,
    ]
    return "\n".join(parts)


def failure_comment(step: str, output: str, secrets=()) -> str:
    return "\n".join([
        "### 自动收录未完成",
        "",
        "门禁步骤 `%s` 没有通过，本次没有写入任何内容，`main` 也没被改动。" % step,
        "",
        FENCE + "text",
        redact(tail(output), secrets),
        FENCE,
        "",
        "常见原因：新条目与上游 Release 资产对不上（Bundle ID 或 IPA 匹配规则写错）、"
        "上游暂时没有可用的 `.ipa`、或图标地址打不开。",
        "",
        "修好 issue 正文后，维护者重新加一次 `%s` label 就会再跑一遍。" % LABEL_REQUEST,
    ])


def success_comment(req: Request, app: dict, source_file: str, sub: str, sha: str,
                    repo_full: str, issue: int) -> str:
    version = (app.get("versions") or [{}])[0]
    rows = [
        ("应用", "`%s`" % app.get("name")),
        ("Bundle ID", "`%s`" % app.get("bundleIdentifier")),
        ("版本", str(version.get("version") or "—")),
        ("最低系统", ("iOS %s+" % version["minOSVersion"]) if version.get("minOSVersion") else "—"),
        ("归类", source_file),
        ("订阅", "<%s>" % sub),
        ("提交", "[`%s`](https://github.com/%s/commit/%s)" % (sha[:7], repo_full, sha)),
    ]
    parts = [
        "### 已收录，谢谢 🎉",
        "",
        "| 项 | 值 |",
        "|---|---|",
    ]
    parts += ["| %s | %s |" % (left, right) for left, right in rows]
    parts += [
        "",
        "目录已提交到 GitHub，版本来自上游 GitHub Release 的 `.ipa`。GitHub Release 附件与 CNB 镜像由随后运行的发布流程更新；"
        "发布完成后，在 SideStore / AltStore / LiveContainer 中刷新订阅即可查看。",
        "",
        "总源：<%s>" % SUB_ALL,
        "",
        "关闭本 issue。" if issue else "",
    ]
    return "\n".join(line for line in parts if line is not None).rstrip()


def bundle_conflict_comment(app: dict, source_file: str, req: Request) -> str:
    version = (app.get("versions") or [{}])[0]
    return "\n".join([
        "### Bundle ID 已经被另一个应用占用",
        "",
        "`%s` 这个 Bundle ID 已经属于目录里的 `%s`（%s，当前版本 %s）。"
        % (app.get("bundleIdentifier"), app.get("name"), source_file, version.get("version") or "—"),
        "",
        "同一个源里两个条目用同一个 Bundle ID 会让客户端把其中之一当成同一个应用，"
        "所以这次没有写入。",
        "",
        "如果其实是同一个应用（换了仓库或改了签名方式），请直接在这个已有条目上提修改，"
        "或者说明要替换上游仓库：维护者确认后重新加一次 `%s`。" % LABEL_REQUEST,
        "",
        "如果是 fork 但必须沿用同一个 Bundle ID，需要维护者手工决定收录哪一个。",
    ])


def duplicate_comment(app: dict, source_file: str, sub: str) -> str:
    version = (app.get("versions") or [{}])[0]
    return "\n".join([
        "### 已经在目录里了",
        "",
        "| 项 | 值 |",
        "|---|---|",
        "| 应用 | `%s` |" % app.get("name"),
        "| Bundle ID | `%s` |" % app.get("bundleIdentifier"),
        "| 版本 | %s |" % (version.get("version") or "—"),
        "| 归类 | %s |" % source_file,
        "| 订阅 | <%s> |" % sub,
        "",
        "重复收录会让同一个应用在客户端里出现两次，所以这次不重复写入。"
        "如果这个仓库其实是另一个独立应用（不同 Bundle ID），请把它的 Bundle ID 单独开一个 issue。",
    ])


# ---------------------------------------------------------------- 对照
# 关键字段：写错就说明收录的内容不对，应当视为不一致。
COMPARE_KEYS = ("bundleIdentifier", "repo", "name", "developerName", "iconURL",
                "installNotesSource")
# 展示用字段：由脚本按默认值生成，维护者可以按喜好微调，不算不一致。
COMPARE_SOFT_KEYS = ("category", "subtitle", "tintColor", "description")


def compare_with_catalog(root: Path, block: str, repo: str) -> tuple:
    """把生成的条目与目录里同仓库和 Bundle ID 的条目逐字段对照。

    返回 (关键差异, 展示差异)：前者为空才算「等价」。
    """
    sys.path.insert(0, str(root / "tools"))
    import apps_upstream  # noqa: E402 - 只读配置，无网络副作用

    generated = eval_entry(block)
    bundle = generated["bundleIdentifier"]
    reference = next((cfg for cfg in apps_upstream.UPSTREAM_APPS
                      if cfg["repo"].casefold() == repo.casefold()
                      and cfg["bundleIdentifier"].casefold() == bundle.casefold()), None)
    if reference is None:
        return ["目录里没有 %s / %s 的现有条目，跳过对照" % (repo, bundle)], []
    hard, soft = [], []
    for key in COMPARE_KEYS:
        left, right = reference.get(key), generated.get(key)
        if left != right:
            hard.append("%s：现有 %r ↔ 生成 %r" % (key, left, right))
    for key in COMPARE_SOFT_KEYS:
        left, right = reference.get(key), generated.get(key)
        if left != right:
            soft.append("%s：现有 %r ↔ 生成 %r" % (key, left, right))
    app, _ = published_app(root, repo, bundle)
    samples = []
    if app:
        samples = [str(v.get("downloadURL", "")).rsplit("/", 1)[-1] for v in app.get("versions", [])]
    if samples and callable(reference.get("asset")):
        asset = generated["asset"]
        for name in samples + ["Example-1.0.ipa.sig", "Example-1.0.dmg"]:
            if bool(reference["asset"](name)) != bool(asset(name)):
                hard.append("asset(%s)：现有 %r ↔ 生成 %r"
                            % (name, bool(reference["asset"](name)), bool(asset(name))))
    return hard, soft


# ---------------------------------------------------------------- 主流程
def plan_and_apply(req: Request, root: Path, issue: int, dry_run: bool) -> tuple:
    block = render_entry(req, issue=issue, root=root)
    if dry_run:
        return block, []
    changes = []
    # 重试路径上远端可能已经把条目带上来了，先确认再写，避免重复条目
    known = catalog_entries(root)
    if (req.repo.casefold(), None) not in known and req.bundle.casefold() not in catalog_bundles(known):
        if insert_entry(root, block):
            changes.append("tools/apps_upstream.py")
    return block, changes


def run(issue_number, body, *, root=ROOT, dry_run=False, do_push=False, api=None,
        repo_full="laincat/AltStore", secrets=(), force_new=False,
        check_assets=False) -> int:
    # 只有真的对应一个 issue 时才往 GitHub 写评论/标签，本地 --apply 绝不动远端
    notify = api if (api and issue_number) else None
    fields = parse_fields(body)
    req = build_request(fields, body)

    print("解析结果：name=%r repo=%r bundle=%r asset=%r category=%s sourceGroup=%s"
          % (req.name, req.repo, req.bundle, req.asset_pattern, req.category, req.source_group))
    for note in req.notes:
        print("  注：%s" % note)

    known = catalog_entries(root)
    force_new = force_new and dry_run
    repo_key = req.repo.casefold()
    existing = known.get((repo_key, req.bundle.casefold()))
    if existing and not force_new:
        name, path, repos = existing
        app, source_file = published_app(root, repos[0], req.bundle, *repos[1:])
        name = app.get("name") if app else name
        sub_file = source_file or requested_source(req)
        sub_url = SUBSCRIPTIONS[sub_file]
        print("已在目录里：%s（%s，%s）" % (name, path, sub_url))
        if dry_run:
            print("\n--- 计划：只评论「已收录」+ 关闭，不写任何文件 ---")
            if app:
                print(duplicate_comment(app, sub_file, sub_url))
            return 0
        if notify:
            notify.comment(issue_number, duplicate_comment(
                app or {"name": name, "bundleIdentifier": req.bundle, "versions": []},
                sub_file, sub_url))
            notify.add_labels(issue_number, [LABEL_DONE])
            notify.close_completed(issue_number)
        return 0

    if (repo_key, None) in known:
        req.errors.append("该仓库已有条目但无法确认其 Bundle ID，请维护者确认后重试。")
    if not req.ok:
        print("信息不足：missing=%s errors=%s" % (req.missing, req.errors))
        if dry_run:
            print("\n--- 计划：评论缺字段说明 + 打 `%s`，issue 保持 open ---" % LABEL_NEEDS)
            print(missing_comment(req))
            return 0
        if notify:
            notify.comment(issue_number, missing_comment(req))
            notify.add_labels(issue_number, [LABEL_NEEDS])
        return 0

    # 同一个 Bundle ID 只能有一个条目：配置里有（哪怕还没生成）就停下等人决定
    clash = catalog_bundles(known).get(req.bundle.casefold())
    if clash and not force_new:
        name, clash_path, repos = clash
        app, clash_file = published_app(root, repos[0], req.bundle, *repos[1:])
        app = app or {"name": name, "bundleIdentifier": req.bundle, "versions": []}
        clash_file = clash_file or clash_path
        print("Bundle ID 冲突：%s 属于 %s（%s）" % (req.bundle, name, clash_path))
        if dry_run:
            print("\n--- 计划：评论 Bundle ID 冲突 + 打 `%s`，issue 保持 open ---" % LABEL_NEEDS)
            print(bundle_conflict_comment(app, clash_file, req))
            return 0
        if notify:
            notify.comment(issue_number, bundle_conflict_comment(app, clash_file, req))
            notify.add_labels(issue_number, [LABEL_NEEDS])
        return 0

    # 联网核对资产：workflow 里一定做；本地 dry-run 加 --check-assets 才做
    if api and (not dry_run or check_assets):
        names = ipa_assets(api.releases(req.repo))
        try:
            req.asset_pattern = resolve_asset(req, names)
        except ValueError as exc:
            print("资产核对失败：%s" % exc)
            if dry_run:
                print(missing_comment(_with_error(req, str(exc))))
                return 0
            if notify:
                notify.comment(issue_number, missing_comment(_with_error(req, str(exc))))
                notify.add_labels(issue_number, [LABEL_NEEDS])
            return 0

    if dry_run:
        route_new_tool(req, root)
        block = render_entry(req, issue=issue_number, root=root)
        print("\n--- 生成的条目（tools/apps_upstream.py）---")
        print(FENCE + "python")
        print(block)
        print(FENCE)
        print("\n--- 计划改动 ---")
        print("tools/apps_upstream.py：追加到 UPSTREAM_APPS 末尾")
        print("订阅文件：%s" % requested_source(req))
        print("然后依次跑：%s" % "、".join(label for label, _ in gates(root)))
        print("\n--- 与目录现有条目对照 ---")
        hard, soft = compare_with_catalog(root, block, req.repo)
        for line in hard:
            print("  ✗ %s" % line)
        for line in soft:
            print("  ~ %s（展示用默认值，可人工微调）" % line)
        if not hard:
            print("  ✓ 关键字段与 asset 行为一致")
        return 0

    # Pin the month for the collision check, renderer and any retry across midnight.
    stamp = history_stamp()
    paths = attempt_paths(stamp)

    def fail(step, output):
        print("收录停止：%s" % step)
        print(tail(output, 1200))
        if notify:
            notify.comment(issue_number, failure_comment(step, output, secrets))
            notify.add_labels(issue_number, [LABEL_FAILED])

    def attempt():
        conflicts = conflicting_outputs(root, paths)
        if conflicts:
            fail("产物路径有现有改动，已保留", conflicts)
            return None
        route_new_tool(req, root)
        _, changes = plan_and_apply(req, root, issue_number, dry_run=False)
        print("已写入：%s" % "、".join(changes or ["（无文件变化，可能条目已存在）"]))
        doc_outputs = []
        ok, step, output = run_gates(root, req=req, doc_outputs=doc_outputs, stamp=stamp)
        if ok:
            try:
                if set(doc_outputs) - set(paths):
                    raise ValueError("文档清单包含本轮未检查的路径")
                return commit(root, req, issue_number, doc_outputs)
            except ValueError as exc:
                step, output = "提交收录产物", str(exc)
        rollback(root, paths)
        fail(f"{step}，已回滚本轮产物", output)
        return None

    sha = attempt()
    if sha is None:
        return 1

    print("已提交 %s" % sha[:7])

    if do_push:
        pushed, message = push(root)
        if not pushed:
            print("推送被拒，按远端 main 重新生成一次：%s" % message.splitlines()[-1:])
            conflicts = conflicting_outputs(root, paths)
            if conflicts:
                fail("重试前发现产物路径有现有改动，已保留", conflicts)
                return 1
            fetched = git(root, "fetch", "--quiet", "origin", "main")
            checkout = fetched if fetched.returncode else git(root, "switch", "--detach", "--quiet", "origin/main")
            if checkout.returncode:
                print("无法安全检出远端 main：%s" % checkout.stderr.strip())
                if notify:
                    notify.comment(issue_number, failure_comment("检出远端 main", checkout.stderr, secrets))
                    notify.add_labels(issue_number, [LABEL_FAILED])
                return 1
            sha = attempt()
            if sha is None:
                return 1
            pushed, message = push(root)
        if not pushed:
            print("第二次推送仍失败：%s" % message)
            if notify:
                notify.comment(issue_number, failure_comment("git push", message, secrets))
                notify.add_labels(issue_number, [LABEL_FAILED])
            return 1
        print("已推送 %s" % sha[:7])

    app, source_file = published_app(root, req.repo, req.bundle)
    sub = SUBSCRIPTIONS[source_file]
    if notify:
        notify.comment(issue_number, success_comment(req, app, source_file, sub, sha, repo_full,
                                                     issue_number))
        notify.add_labels(issue_number, [LABEL_DONE])
        notify.close_completed(issue_number)
    print("完成：%s -> %s" % (req.name, source_file))
    return 0


def _with_error(req: Request, message: str) -> Request:
    req.errors = list(req.errors) + [message]
    req.missing = list(req.missing)
    return req


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="把 收录请求 issue 自动写进目录")
    parser.add_argument("--issue-number", type=int, default=0)
    parser.add_argument("--body", default=None, help="issue 正文（离线调试用）")
    parser.add_argument("--body-file", default=None, help="从文件读 issue 正文")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "laincat/AltStore"),
                        help="本仓库，默认取 GITHUB_REPOSITORY")
    parser.add_argument("--dry-run", action="store_true", help="只打印计划，不写文件不评论")
    parser.add_argument("--check-assets", action="store_true",
                        help="dry-run 时也联网核对 Release 资产")
    parser.add_argument("--push", action="store_true", help="门禁通过后提交并推送 main")
    parser.add_argument("--apply", action="store_true",
                        help="本地真正写盘并跑门禁（不动远端，不带 --push 就只提交到本地）")
    parser.add_argument("--force-new", action="store_true",
                        help="dry-run 时也生成已有条目（用于对照 #7 这类已收录的 issue）")
    parser.add_argument("--ensure-labels", action="store_true", help="创建四个 label 后退出")
    parser.add_argument("--offline", action="store_true", help="完全不联网")
    args = parser.parse_args(argv)

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    api = None if args.offline or not token else Api(args.repo, token)

    if args.ensure_labels:
        if api is None:
            parser.error("--ensure-labels 需要 GH_TOKEN")
        made = api.ensure_labels()
        print("新建 label：%s" % ("、".join(made) if made else "（已存在，无需新建）"))
        return 0

    body = args.body
    if args.body_file:
        body = Path(args.body_file).read_text(encoding="utf-8")

    issue = None
    if args.issue_number:
        if api is None:
            parser.error("--issue-number 需要 GH_TOKEN（或改用 --body/--body-file）")
        issue = api.issue(args.issue_number)
        body = issue.get("body") or ""
        labels = {label["name"] for label in issue.get("labels") or []}
        if issue.get("state") != "open":
            print("issue 已关闭，跳过")
            return 0
        if LABEL_DONE in labels:
            print("issue 已有 %s label，跳过" % LABEL_DONE)
            return 0
        if LABEL_REQUEST not in labels:
            print("issue 没有 %s label，按门禁跳过" % LABEL_REQUEST)
            return 0
        for stale in (LABEL_NEEDS, LABEL_FAILED):
            if stale in labels:
                api.remove_label(args.issue_number, stale)

    if not body:
        parser.error("需要 --body / --body-file / --issue-number 之一")

    dry = args.dry_run or (issue is None and not args.apply)
    if issue is None and not dry:
        print("本地 --apply：会写盘、跑门禁并本地提交，但不评论、不推送")
        if api is None:
            parser.error("--apply 需要 GH_TOKEN（要核对上游 Release 资产）")
    if issue is None and not args.dry_run and not args.apply:
        print("没有 --issue-number，也没有 --apply：只跑 dry-run")

    return run(args.issue_number, body, dry_run=dry, do_push=args.push and not dry,
               api=api, repo_full=args.repo, secrets=(token,),
               force_new=args.force_new, check_assets=args.check_assets)


if __name__ == "__main__":
    sys.exit(main())
