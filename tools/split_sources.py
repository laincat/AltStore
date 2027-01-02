"""Publish browsing sources from the full iOS catalog."""
import argparse
import json
from pathlib import Path

from verify_source import validate

ROOT = Path(__file__).resolve().parents[1]

# Use the lowest complete-list limit across the supported clients.
BROWSE_LIMIT = 50
GROUPS = {
    "acg": ("ACG 与阅读", "动画、漫画、轻小说、插画与电子阅读应用"),
    "games": ("游戏与模拟器", "游戏、游戏机模拟器与游戏启动器"),
    "other": ("工具与其他", "实用工具、开发、虚拟机、远程桌面与其他应用"),
    "tools": ("工具与其他 · 扩展", "新增实用工具、服务器管理、远程访问及其他工具；原工具源保持原条目"),
    "video": ("影视与视频", "电影、剧集、短视频与视频播放器"),
    "music": ("音乐", "音乐播放器、客户端与曲库工具"),
    "social": ("社交与通讯", "社交平台、论坛与即时通讯客户端"),
}
SOURCE_FILES = ("apps.json", *(f"apps-{group}.json" for group in GROUPS))

# These apps predate sourceGroup. Their client-facing category is retained.
LEGACY_GROUPS = {
    "acg": frozenset({"AniBaka", "AniBee", "AniCh", "AnimeFlow", "Animeko", "HentaiPark",
                      "Kazumi", "Kazumi-Swift", "Nekularity", "One"}),
    "games": frozenset({"BCD", "DolphiniOS", "DukeX", "Fathom", "iDeck", "Iridium", "Madeira",
                        "ManicEMU", "Playport", "PSX3IOS", "RewindBox", "Rush Hours"}),
    "video": frozenset({"AvPlay", "CupO-X", "HGhubX", "INSAV", "MarcoMovie", "MoviePilot",
                        "MoviePilotLite", "Opaline", "PiliPlus", "ReelFlow", "SceneBox",
                        "YouProEXTRA", "i短剧", "真果鉴", "小果影视"}),
    "music": frozenset({"KMusic", "Kumone", "MeloX", "Mornye", "Musly"}),
    "other": frozenset({"MiniWatts"}),  # Battery monitor with a legacy books category.
    "social": frozenset({"Apollo Reborn", "TiebaPure", "ZhihuMinusMinus"}),
}
CATEGORY_GROUPS = {"books": "acg", "games": "games", "music": "music", "social": "social"}


def source_group(app):
    explicit = app.get("sourceGroup")
    if explicit is not None:
        if explicit not in GROUPS:
            raise ValueError(f"{app['name']}: 未知分类源 {explicit!r}")
        return explicit
    for group, names in LEGACY_GROUPS.items():
        if app["name"] in names:
            return group
    return CATEGORY_GROUPS.get(app["category"], "other")


def split_sources(source):
    groups = {group: [] for group in GROUPS}
    for app in source["apps"]:
        groups[source_group(app)].append(app)

    parts = {}
    for suffix, (label, summary) in GROUPS.items():
        apps = groups[suffix]
        if len(apps) > BROWSE_LIMIT:
            raise ValueError(f"{label}有 {len(apps)} 项，超过浏览上限 {BROWSE_LIMIT}，请按用途再细分")
        ids = {app["bundleIdentifier"] for app in apps}
        part = {
            **source,
            "name": f"{source['name']} · {label}",
            "identifier": f"{source['identifier']}.{suffix}",
            "subtitle": label,
            "description": f"收录 {len(apps)} 款 iOS 应用，涵盖{summary}。",
            "apps": apps,
            "featuredApps": [identifier for identifier in source.get("featuredApps", []) if identifier in ids],
            "news": [
                item if "appID" in item else {
                    **item,
                    "identifier": f"{item['identifier']}-{suffix}",
                    "caption": f"{label}源收录 {len(apps)} 款 iOS 应用。",
                }
                for item in source.get("news", []) if "appID" not in item or item["appID"] in ids
            ],
        }
        parts[f"apps-{suffix}.json"] = part
    return parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=ROOT / "apps.json")
    parser.add_argument("--list-files", action="store_true", help="列出总源和所有分类源文件名")
    args = parser.parse_args()
    if args.list_files:
        print("\n".join(SOURCE_FILES))
        return
    source = json.loads(args.file.read_text(encoding="utf-8"))
    try:
        parts = split_sources(source)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
    for name, part in parts.items():
        errors = validate(part)
        if errors:
            parser.exit(1, f"{name}: {'; '.join(errors)}\n")
    for name, part in parts.items():
        path = args.file.with_name(name)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(part, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
        print(f"{name}: {len(part['apps'])} apps")


if __name__ == "__main__":
    main()
