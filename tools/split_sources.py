"""Publish three browsing sources from the existing, validated iOS catalog."""
import argparse
import json
from pathlib import Path

from verify_source import validate

ROOT = Path(__file__).resolve().parents[1]

# Use app names from the catalog. Several upstreams use broad categories such as
# `entertainment` for music and utilities, and Kazumi-Swift is tagged `utilities`.
ACG_AND_VIDEO = frozenset({
    # Anime, comics, novels, illustrations and video.
    "Aidoku", "AniBaka", "AniCh", "AnimeFlow", "Animeko", "AvPlay", "Breeze", "CupO-X",
    "EhPanda", "HentaiPark", "HGhubX", "INSAV", "Kazumi", "Kazumi-Swift",
    "LightNovelShelf", "MoviePilot", "MoviePilotLite", "Nekularity", "One",
    "Opaline", "PicaComic", "PicaX", "PiliPlus", "PixAP", "Pixiv-SwiftUI", "SceneBox",
    "Tsumiru", "Venera Prime", "Venera-SSR", "VeneraNext", "VeneraX",
    "YouProEXTRA", "真果鉴", "小果影视",
    # Music players.
    "KMusic", "Kumone", "MeloX", "Mornye", "Musly",
    # 自动收录（tools/auto_intake.py）加入；确认归属后可手工并入上面的分组。
    'AniBee',
    # 自动收录（tools/auto_intake.py）加入；确认归属后可手工并入上面的分组。
    'ReelFlow',
    # 自动收录（tools/auto_intake.py）加入；确认归属后可手工并入上面的分组。
    'MarcoMovie',
    # 自动收录（tools/auto_intake.py）加入；确认归属后可手工并入上面的分组。
    'i短剧',
})


# Some emulators and launchers have a legacy entertainment category.
GAMES_AND_EMULATORS = frozenset({
    "ARMSX2 Nightly", "ARMSX3", "BCD", "DolphiniOS", "DukeX", "Fathom", "iDeck",
    "Iridium", "Madeira", "ManicEMU", "Playport", "Provenance", "PSX3IOS", "RewindBox",
    "Rush Hours", "UTM", "大富翁4重制版",
})


def split_sources(source):
    acg, games, other = [], [], []
    for app in source["apps"]:
        if app["category"] == "games" or app["name"] in GAMES_AND_EMULATORS:
            games.append(app)
        elif app["name"] in ACG_AND_VIDEO:
            acg.append(app)
        else:
            other.append(app)

    parts = {}
    for suffix, label, summary, apps in (
        ("acg", "ACG、影视与音乐", "动画、漫画、轻小说、影视与音乐应用", acg),
        ("games", "游戏与模拟器", "游戏、模拟器与游戏启动器", games),
        ("other", "工具与其他", "实用工具、远程桌面、社交及其他应用", other),
    ):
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
    args = parser.parse_args()
    source = json.loads(args.file.read_text(encoding="utf-8"))
    parts = split_sources(source)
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
