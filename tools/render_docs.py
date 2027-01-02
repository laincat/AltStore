#!/usr/bin/env python3
"""从订阅生成分类目录、应用版本说明及每月更新记录。"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from build_source import APPS as CONFIGS, release_tag_matches
from split_sources import GROUPS, source_group

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
CATALOG = ROOT / "docs" / "apps"
HISTORY = ROOT / "docs" / "history"
CHANGELOG = HISTORY / "README.md"
RELEASES = ROOT / "cache" / "releases.json"
APPS = ROOT / "apps.json"

BEGIN = "<!-- apps:begin -->"
END = "<!-- apps:end -->"
LOG_BEGIN = "<!-- changelog:begin -->"
LOG_END = "<!-- changelog:end -->"
HISTORY_BEGIN = "<!-- history:begin -->"
HISTORY_END = "<!-- history:end -->"

REPO_RE = re.compile(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["apps"]


def head_apps() -> list[dict]:
    """读取 git HEAD 里的 apps.json；不在仓库或没有历史时返回空列表。"""
    try:
        raw = subprocess.run(
            ["git", "-C", str(ROOT), "show", "HEAD:apps.json"],
            capture_output=True,
            check=True,
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    try:
        return json.loads(raw.decode("utf-8"))["apps"]
    except (ValueError, KeyError):
        return []


def stable(app: dict) -> dict | None:
    for channel in app.get("releaseChannels") or []:
        if channel.get("track") == "stable" and channel.get("releases"):
            return channel["releases"][0]
    versions = app.get("versions") or []
    return versions[0] if versions else None


def upstream(app: dict) -> str:
    source = (stable(app) or {}).get('source')
    if source == 'https://apps.altstore.io/':
        return '[AltStore 官方源](https://apps.altstore.io/)'
    if source == 'https://javrocket.top':
        return '[javrocket.top](https://javrocket.top)'
    if source == 'https://ltchipotle.codeberg.page/LemoNX.Binaries/source.json':
        return '[LemoNX 官方源](https://ltchipotle.codeberg.page/LemoNX.Binaries/source.json)'
    if source == 'https://mikevillarroel.github.io/mikebuilds-source/source.json':
        return '[MikeBuilds 官方源](https://mikevillarroel.github.io/mikebuilds-source/source.json)'
    if source == 'https://yu9191.pages.dev/altsource.json':
        return '[One](https://yu9191.pages.dev/)'
    match = REPO_RE.match(source or "") or REPO_RE.match((stable(app) or {}).get("downloadURL") or "")
    if not match:
        match = REPO_RE.search(app.get("localizedDescription") or "")
    if not match:
        return "—"
    owner, name = match.group(0).rstrip("/").rsplit("/", 2)[-2:]
    return "[%s/%s](%s)" % (owner, name, match.group(0))


def anchor(app: dict) -> str:
    bundle = re.sub(r"[^a-z0-9.-]+", "-", app["bundleIdentifier"].lower())
    return f"app-{bundle}"


def label(app: dict) -> str:
    return re.sub(r"([\\\[\]*_`])", r"\\\1", app["name"])


def app_link(app: dict, page: str = "") -> str:
    return f"[{label(app)}]({page}#{anchor(app)})"


def render_apps(apps: list[dict], previews: dict) -> str:
    lines = [" · ".join(app_link(app) for app in apps), ""]
    for app in apps:
        bundle = app["bundleIdentifier"]
        lines.extend([f'<a name="{anchor(app)}"></a>', f"### {label(app)}", "",
                      f"`{bundle}` · {upstream(app)}", ""])
        if app.get("downloadUnavailable"):
            lines.extend([f"**下载失效**。{app['downloadUnavailable']}", ""])
        for index, version in enumerate(app["versions"]):
            kind = "默认" if index == 0 else "兼容"
            state = " · 预发布" if version.get("prerelease") else ""
            entry = version.get("source")
            release = f" · [发行记录]({entry})" if entry else ""
            lines.append(f"- {kind} `{version['version']}`（构建 `{version['buildVersion']}`）"
                         f" · iOS {version['minOSVersion']}+{state}{release}")
        if preview := previews.get(bundle):
            lines.append(f"- 最近匹配的预发布资产标签 `{preview}`")
        lines.extend(["", "[回到本分类](#应用)", ""])
    return "\n".join(lines).rstrip()


def replace_block(text: str, begin: str, end: str, body: str) -> str:
    pattern = re.compile(re.escape(begin) + r".*?" + re.escape(end), re.S)
    if not pattern.search(text):
        raise SystemExit("文档缺少标记块：%s / %s" % (begin, end))
    return pattern.sub(lambda _: begin + "\n" + body + "\n" + end, text, count=1)


def write_changed(path: Path, text: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def diff_lines(prev: list[dict], cur: list[dict]) -> list[str]:
    """列出应用级别的变化；没有变化返回空列表。"""
    before = {a["bundleIdentifier"]: a for a in prev}
    after = {a["bundleIdentifier"]: a for a in cur}
    lines: list[str] = []

    for bundle, app in after.items():
        old = before.get(bundle)
        current = stable(app) or {}
        new_version = current.get("version") or "?"
        if old is None:
            lines.append("- 新增 **%s** %s" % (app["name"], new_version))
            continue
        previous = stable(old) or {}
        old_version = previous.get("version") or "?"
        if old_version != new_version:
            lines.append("- **%s** %s → %s" % (app["name"], old_version, new_version))
        elif previous.get("buildVersion") != current.get("buildVersion"):
            lines.append("- **%s** %s 构建 %s → %s" % (app["name"], new_version,
                         previous.get("buildVersion", "?"), current.get("buildVersion", "?")))
        elif previous.get("assetDigest") and current.get("assetDigest") and previous["assetDigest"] != current["assetDigest"]:
            lines.append("- **%s** %s 同版本更换安装包" % (app["name"], new_version))
        elif previous.get("downloadURL") != current.get("downloadURL"):
            lines.append("- **%s** %s 更新官方下载地址" % (app["name"], new_version))
        if not old.get("downloadUnavailable") and app.get("downloadUnavailable"):
            lines.append("- **%s** 原官方下载失效，保留发行记录" % app["name"])
        if old.get("name") != app.get("name"):
            lines.append("- **%s** 更名为 **%s**" % (old["name"], app["name"]))
        if compatible_packages(old) != compatible_packages(app):
            lines.append("- **%s** 更新低系统兼容包" % app["name"])

    for bundle, app in before.items():
        if bundle not in after:
            lines.append("- 移除 **%s**" % app["name"])

    return lines


def compatible_packages(app: dict) -> list[tuple]:
    return [tuple(version.get(key) for key in ("downloadURL", "version", "buildVersion",
                                              "minOSVersion", "size", "assetDigest"))
            for version in app.get("versions", [])[1:]]


def append_changelog(lines: list[str], stamp: str, identity: str, outputs: list[Path] | None = None) -> bool:
    if not lines:
        return False
    marker = f"<!-- catalog-change:{identity} -->"
    index = CHANGELOG.read_text(encoding="utf-8")
    listed = set(re.findall(r"^- \[\d{4}-\d{2}\]\((\d{4}-\d{2}\.md)\)$", index, re.M))
    month = stamp[:7]
    current = HISTORY / f"{month}.md"
    paths = {HISTORY / filename for filename in listed}
    if current.exists():
        paths.add(current)
    known = next((path for path in sorted(paths) if marker in path.read_text(encoding="utf-8")), None)
    path = known or current
    text = (path.read_text(encoding="utf-8") if path.exists() else
            f"# {month} 更新记录\n\n[更新记录索引](README.md) · [首页](../../README.md)\n\n{LOG_BEGIN}\n\n{LOG_END}\n")
    if not known:
        if LOG_BEGIN not in text or LOG_END not in text:
            raise SystemExit(f"更新记录缺少标记块：{path}")
        entry = f"\n{marker}\n## {stamp}\n\n" + "\n".join(lines) + "\n"
        write_changed(path, text.replace(LOG_BEGIN + "\n", LOG_BEGIN + "\n" + entry, 1))
    months = sorted({*paths, path}, reverse=True)
    write_changed(CHANGELOG, replace_block(index, HISTORY_BEGIN, HISTORY_END,
                                          "\n".join(f"- [{p.stem}]({p.name})" for p in months)))
    if outputs is not None:
        outputs.append(CHANGELOG)
        if path == current:
            outputs.append(path)
    return known is None


def preview_tags(apps: list[dict], releases: dict, configs: list[dict]) -> dict:
    by_repo = {repo.casefold(): records for repo, records in releases.items()}
    by_bundle = {cfg["bundleIdentifier"].casefold(): cfg for cfg in configs if cfg.get("bundleIdentifier")}
    by_name = {name: cfg for cfg in configs if not cfg.get("bundleIdentifier")
               for name in (cfg.get("name"), cfg.get("previousName")) if name}
    result = {}
    for app in apps:
        bundle = app["bundleIdentifier"]
        cfg = by_bundle.get(bundle.casefold()) or by_name.get(app["name"], {})
        tags = [r for r in by_repo.get(cfg.get("repo", "").casefold(), [])
                if (r.get("pre") or r.get("tag") in cfg.get("prereleaseTags", ())) and not r.get("draft")
                and release_tag_matches(cfg, r.get("tag", ""))
                and any(cfg["asset"](asset["name"]) for asset in r.get("ipas", []))]
        if tags:
            newest = max(tags, key=lambda r: max([r.get("published_at") or ""] +
                         [a.get("updated_at") or "" for a in r["ipas"] if cfg["asset"](a["name"])]))
            result[bundle] = newest["tag"]
    return result


def refresh_catalog(apps: list[dict]) -> list[Path]:
    releases = json.loads(RELEASES.read_text(encoding="utf-8")) if RELEASES.exists() else {}
    previews = preview_tags(apps, releases, CONFIGS)
    grouped = {key: [] for key in GROUPS}
    for app in sorted(apps, key=lambda item: item["name"].casefold()):
        grouped[source_group(app)].append(app)
    index = ["# 应用索引", "", "[首页](../../README.md) · [选版与预发布](../usage/versions.md)", "",
             "用页面查找定位应用，点名称查看版本、最低系统、兼容包和上游。", ""]
    outputs = [CATALOG / "README.md"]
    for key, (title, summary) in GROUPS.items():
        group = grouped[key]
        filename = f"{key}.md"
        index.extend([f"## [{title}]({filename})（{len(group)} 项）", "",
                      " · ".join(app_link(app, filename) for app in group), ""])
        page = (f"# {title}\n\n[应用索引](README.md) · [订阅入口](../../README.md#添加订阅)\n\n"
                f"{summary}，共 {len(group)} 项。\n\n## 应用\n\n{render_apps(group, previews)}\n")
        path = CATALOG / filename
        write_changed(path, page)
        outputs.append(path)
    write_changed(outputs[0], "\n".join(index))
    return outputs

def history_stamp() -> str:
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M (UTC+8)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=None, help="记录用时间（默认取当前 UTC+8）")
    parser.add_argument("--no-changelog", action="store_true", help="只刷新应用目录")
    parser.add_argument("--manifest", type=Path, help="列出本轮生成的具体相对路径，供提交时使用")
    args = parser.parse_args(argv)
    if args.date and not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} \(UTC\+8\)", args.date):
        parser.error("--date 需要 YYYY-MM-DD HH:MM (UTC+8) 格式")

    apps = load(APPS)
    readme = README.read_text(encoding="utf-8")
    write_changed(README, replace_block(readme, BEGIN, END,
                                       f"[按名称查找全部 {len(apps)} 个应用](docs/apps/README.md)"))
    outputs = [README, *refresh_catalog(apps)]
    print(f"应用目录已刷新（{len(apps)} 项）")

    if not args.no_changelog:
        stamp = args.date or history_stamp()
        previous = head_apps()
        lines = diff_lines(previous, apps)
        identity = sha256(json.dumps([previous, apps], sort_keys=True).encode()).hexdigest() if lines else ""
        if append_changelog(lines, stamp, identity, outputs):
            print("Changelog 已追加 %d 条变化" % len(lines))
        else:
            print("无版本变化，Changelog 未改动")
    if args.manifest:
        args.manifest.write_text("".join(path.relative_to(ROOT).as_posix() + "\n" for path in outputs),
                                 encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
