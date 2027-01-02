#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SideStore / AltStore 源文件生成器（仅用标准库，可离线复跑）
-----------------------------------------------------------
读取上游发行，校验匹配 IPA 的包内身份、版本、构建号和最低系统。GitHub 大包通过
HTTP Range 读取 Info.plist，官方 One 发行源提供整包校验值。

SideStore 使用 stable 轨道作为默认安装入口，AltStore Classic 从扁平列表找首个
支持本机系统的版本。两处都列出最新版本与低系统兼容项。LiveContainer 读取 versions[0]，
构建号使用 buildNumber，预发布首项使用 beta 标记。旧客户端的顶层字段与首项一致。
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
import hashlib
import json
import os
import plistlib
import re
import struct
import datetime
import urllib.parse
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zlib

UA = {"User-Agent": "Mozilla/5.0"}
# Authoritative metadata and IPA probes never use public proxy fallbacks.
MAX_RESPONSE = 8 * 1024 * 1024
MAX_PLIST = 2 * 1024 * 1024
MAX_IPA = 8 * 1024 * 1024 * 1024
DELTA_MAX_IPA = 256 * 1024 * 1024
DELTA_CDN = "https://cdn.altstore.io/file/altstore/apps/delta/"

SOURCE = {
    "name": "Laincat 工具箱",
    # ⚠️ identifier 故意不改：SideStore 用 identifier 认源，改了会被当成一个「新源」，
    #    设备上旧的源还在、要手动删，且所有源内应用的缓存数据会重建。
    "identifier": "com.acgtoolbox.source",
    # 源列表里显示的那个 logo。用 GitHub 头像地址：
    # github.com/<user>.png 会 302 到 avatars.githubusercontent.com，实测
    # 普通 GET 与 Range 请求都能拿到 image/jpeg，客户端都会跟随跳转。
    # 好处是头像换了源里自动跟着变，不用改这里。
    "iconURL": "https://github.com/laincat.png?size=512",
    "subtitle": "多类 iOS 自签应用源",
    "description": (
        "收录 30 款 iOS 应用：番剧与影视类 Kazumi、Animeko、AnimeFlow、AniBaka、AniCh、AvPlay、HGhubX、"
        "HentaiPark、小果影视，漫画阅读类 EhPanda、VeneraX、Venera Prime、VeneraNext、Venera-SSR、Breeze、"
        "PicaX、PicaComic、Aidoku，工具与系统类 One、INSAV、Swipt、AirCard、GestaltX、GestaltEdit、Placard、"
        "Camlo、Nekularity，游戏类 ARMSX2、ARMSX3、Rich4。"
        "IPA 均直连各项目 GitHub Release 官方资产，"
        "由 SideStore / AltStore / LiveContainer 本地签名安装。"
    ),
    "tintColor": "#7C5CFF",
}

# 所有 Venera 系应用的描述共用这一段。
# 抽成常量的理由：源里已经有 4 个 Venera 分支（还在一个个加），
# 之前是把「与源里另外几个是独立应用」逐条手写进各自描述里，
# 结果每加一个都得回头改前面几个 —— 现在只改这一处。
VENERA_NOTE = (
    "\n\n注意：本源里收录了 4 个 Venera 系阅读器（VeneraX、Venera Prime、VeneraNext、"
    "Venera-SSR）。它们是各自独立的应用，Bundle ID 各不相同，可以同时安装；"
    "但功能高度重叠，一般按需选一个。"
)

BASE_APPS = [
    {
        "repo": "laincat/Nekularity",
        "asset": lambda n: n == "Nekularity.ipa",
        # 界面重写（0.5.0）先以 v0.5.0-beta.x 预发布给真机试，正式版仍旧发 stable。
        # 同 Animeko：开了 nightly 后扁平 versions[0] 会变成预发布，
        # LiveContainer 直接装它；SideStore 侧 stable 轨道仍是 0.4.11，
        "name": "Nekularity",
        "developerName": "laincat",
        "subtitle": "漫画阅读与源管理",
        "category": "entertainment",
        "tintColor": "#6D5DF6",
        "icon": "App/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png",
        "description": (
            "基于 VeneraCat Core 的 iOS 漫画阅读客户端，支持漫画源、书架与阅读进度。"
            "未签名构建，需要使用侧载工具签名安装。\n\n"
            "项目主页：https://github.com/laincat/Nekularity"
        ),
    },
    {
        "repo": "Predidit/Kazumi",
        "compatTag": "1.7.6",  # last verified iOS 12 build
        "asset": lambda n: n.startswith("Kazumi_ios_") and n.endswith(".ipa"),
        "name": "Kazumi",
        "developerName": "Predidit",
        "subtitle": "自定义规则的番剧采集与在线观看",
        "category": "entertainment",
        "tintColor": "#E86AA6",
        "icon": "ios/Runner/Assets.xcassets/AppIcon.appiconset/Icon-App-1024x1024@1x.png",
        "description": (
            "基于自定义规则的番剧采集 App，支持流媒体在线观看、弹幕与实时超分辨率。"
            "支持多平台，此处为未签名 iOS 构建，需自行签名安装。\n\n"
            "开源协议：GPL-3.0　·　项目主页：https://github.com/Predidit/Kazumi"
        ),
    },
    {
        "repo": "open-ani/animeko",
        "asset": lambda n: n.endswith(".ipa"),
        # Animeko 的预发布节奏是 alpha01→alpha02→…→beta01→…→正式版，
        # 每个预发布都带真 ipa（ani-<ver>.ipa），所以 nightly 直接取「最新的预发布」。
        # ⚠️ 注意：开了 nightly 之后，扁平 versions[0] 会变成预发布 ——
        #    LiveContainer 没有开关也没有版本选择器，会直接装它；
        #    SideStore 侧不受影响，stable 轨道仍是正式版。
        "name": "Animeko",
        "developerName": "open-ani",
        "subtitle": "一站式弹幕追番平台",
        "category": "entertainment",
        "tintColor": "#3B82F6",
        "icon": "app/ios/Animeko/Assets.xcassets/AppIcon.appiconset/1024.png",
        "description": (
            "集找番、追番、看番于一体的弹幕追番平台，支持 Bangumi 云收藏同步、"
            "离线缓存、BitTorrent 与弹幕云过滤。100% Kotlin / Compose Multiplatform 实现。\n\n"
            "开源协议：AGPL-3.0　·　项目主页：https://github.com/open-ani/animeko"
        ),
    },
    {
        "repo": "EhPanda-Team/EhPanda",
        "asset": lambda n: n in ("EhPanda-AltStore.ipa", "EhPanda.ipa"),
        "compatTag": "v2.8.1",  # 保留最后支持 iOS 26 的稳定版
        "name": "EhPanda",
        "developerName": "EhPanda Team",
        "subtitle": "非官方 E-Hentai 客户端",
        "category": "books",
        "tintColor": "#8E8E93",
        "icon": "App/Icons/AppIcon_Default@3x.png",
        "description": (
            "使用 SwiftUI 与 TCA 架构开发的非官方 E-Hentai 客户端。"
            "3.1.0 要求 iOS 27.0；iOS 26 用户可选择 2.8.1。旧版 2.7.x 要求 iOS 17.0，"
            "系统低于 17.0 无法安装。\n\n"
            "开源协议：MIT　·　项目主页：https://github.com/EhPanda-Team/EhPanda"
        ),
    },
    {
        "repo": "Kyosee/VeneraX",
        "compatTag": "v2.1.11",  # verified iOS 14 build
        "supersedeNumberedBetas": True,  # vX.Y.Z-beta.N uses bundle version X.Y.Z.N
        "asset": lambda n: "-ios-" in n and n.endswith(".ipa"),
        "name": "VeneraX",
        "developerName": "Kyosee",
        "subtitle": "多图源漫画阅读器",
        "category": "books",
        "tintColor": "#4A8FE7",
        "icon": "ios/Runner/Assets.xcassets/AppIcon.appiconset/Icon-App-1024x1024@1x.png",
        "description": (
            "原版 Venera 的个人维护增强分支，支持通过插件接入多种漫画图源，"
            "提供本地收藏、阅读进度同步等能力。"
        ) + VENERA_NOTE + (
            "\n\n开源协议：GPL-3.0　·　项目主页：https://github.com/Kyosee/VeneraX"
        ),
    },
    {
        "repo": "venera-app/venera-prime",
        # 资产名形如 venera-prime-ios-2.4.0+240.ipa。
        # ⚠️ 同一个 release 里有 14 个资产（3 个 apk、dmg、AppImage×2、deb×2、
        #    pkg.tar.zst×2、exe、zip、ipa），必须「前缀 + .ipa 后缀」才唯一命中（实测 1/14）。
        "asset": lambda n: n.startswith("venera-prime-ios-") and n.endswith(".ipa"),
        "name": "Venera Prime",
        "developerName": "venera-app",
        "subtitle": "次世代多图源漫画阅读器",
        "category": "books",
        # 用上游自己的品牌色，和 VeneraX 的 #4A8FE7 区分开（两者都是蓝色系）。
        "tintColor": "#0784FC",
        # ⚠️ 这个仓库默认分支是 master（不是 main）。
        #    但取图标用的是 release tag 作 ref（见 build() 里的 icon 拼装），
        #    所以分支叫什么都不影响；路径只要在该 tag 下存在即可（已实测 200 / image/png）。
        "icon": "assets/app_icon.png",
        "description": (
            "原版 Venera 的次世代重写版，Flutter + Rust 构建。支持本地漫画与网络图源阅读、"
            "用 JavaScript 编写自定义漫画源、收藏管理、下载、评论与标签查看；"
            "中文标签翻译来自 EhTagTranslation 项目。"
        ) + VENERA_NOTE + (
            "\n\n开源协议：GPL-3.0　·　项目主页：https://github.com/venera-app/venera-prime"
        ),
    },
    {
        "repo": "CyrilPeng/Venera-Next",
        # 资产名形如 VeneraNext-ios-1.15.0+223.ipa。
        # 该 release 有 11 个资产（apk×4、dmg、deb×2、pkg.tar.zst、exe、zip、ipa）；
        # 18 个历史发布全都是「恰好 1 个 ipa」且命名一致，用前缀 + .ipa 后缀锁死（实测 1/11）。
        "asset": lambda n: n.startswith("VeneraNext-ios-") and n.endswith(".ipa"),
        "name": "VeneraNext",
        "developerName": "CyrilPeng",
        "subtitle": "支持 WebDAV 同步的漫画阅读器",
        "category": "books",
        # 从它自己的 1024 图标里量出来的点缀色（图标主体是深海军蓝 #105070 系，
        # 亮部就是这个 #2090E0）。有意和 VeneraX 的 #4A8FE7、Venera Prime 的
        # #0784FC 稍作区分 —— 三个 Venera 挤在一起，全用蓝会分不清。
        "tintColor": "#2090E0",
        # ⚠️ 别抄 Venera Prime 那行！这个仓库的 assets/app_icon.png 只有 512×512，
        #    1024×1024 的那张在 iOS appiconset 里。是**量过尺寸**才定的，不是看谁存在。
        "icon": "ios/Runner/Assets.xcassets/AppIcon.appiconset/AppIcon~ios-marketing.png",
        "description": (
            "Venera 的 fork 分支，基于 Flutter 的跨平台漫画阅读器，支持本地漫画与网络漫画源，"
            "覆盖 iOS / Android / Windows / Linux / macOS。核心思路是尽量减少打断阅读："
            "长篇作品可用瀑布流跨章节连续阅读，支持收藏、追更、离线下载，"
            "并能通过 WebDAV 在多台设备之间同步数据。"
        ) + VENERA_NOTE + (
            "\n\n开源协议：GPL-3.0　·　项目主页：https://github.com/CyrilPeng/Venera-Next"
        ),
    },
    {
        "repo": "Kiastr/Venera-SSR",
        # ⚠️ 这个仓库的发布列表里混着**非应用发布**：tag 为 `model`（AI 模型文件）
        #    与 `translation-models`（翻译模型）的两个 release 夹在应用版本中间，
        #    它们没有任何 .ipa，会被 collect() 直接跳过，不影响取到应用版本。
        #    （唯一要留意的是 get_releases 的 per_page=20 —— 目前总共才 8 个发布，
        #     离「应用版被挤出前 20 条」还很远。）
        # ⚠️ 资产命名跨版本**不稳定**，所以这里**没法用前缀锁**：
        #      v2.1.5 → Venera-SSR-v2.1.5-ios.ipa
        #      2.1.3  → Venera-iOS-NoCodesign.ipa
        #      v2.1.2 → app-release-ios.ipa
        #    只能退回「.ipa 后缀」。实测每个应用版恰好 1 个匹配、
        #    两个模型发布与最早的 `1.0` 各 0 个（1.0 的 iOS 包是 .zip，不是 .ipa）。
        "asset": lambda n: n.lower().endswith(".ipa"),
        "name": "Venera-SSR",
        "developerName": "Kiastr",
        "subtitle": "带 AI 上色 / 超分 / OCR 翻译的漫画阅读器",
        "category": "books",
        # 图标是纯黄底：主色 #EDE340 占全图 92%（另一张 assets/app_icon.png 也是 1024，
        # 但内容不同，用 iOS appiconset 那张）。
        # ⚠️ 别直接用 #EDE340 —— 与白底对比度只有 1.2:1，在现有这套 tint
        #    （2.3–3.7:1）里会明显发飘。取同色相/饱和度把明度压到 42%
        #    → #C4BA12（2.02:1）：还是「黄」，视觉重量和别的 tint 接近。
        #    四个 Venera 里它是唯一的暖色，天然好认。
        "tintColor": "#C4BA12",
        "icon": "ios/Runner/Assets.xcassets/AppIcon.appiconset/AppIcon~ios-marketing.png",
        "description": (
            "改版漫画阅读器，支持多种漫画源。特色是全部在本地运行的三类增强："
            "阅读时实时做黑白漫画 AI 上色、Anime4K 超分辨率（含 Real-ESRGAN 推理模型 V4 版）、"
            "以及图片内嵌文字的 OCR 翻译（谷歌免费 API / 大模型 API / 下载翻译模型三种模式）。"
        ) + VENERA_NOTE + (
            "\n\n注意：这里取的是标准版 iOS 包。上游的「翻译版」（内置 OCR 等模型）"
            "只提供了 Android 包，iOS 侧需要的模型文件要另外到上游的模型发布"
            "（tag 为 model、translation-models）下载。"
            "\n\n开源协议：GPL-3.0　·　项目主页：https://github.com/Kiastr/Venera-SSR"
        ),
    },
    {
        "repo": "breeze-project-org/Breeze",
        "compatTag": "v2.13.2",  # verified iOS 13 build
        "asset": lambda n: n.lower().endswith(".ipa"),
        "name": "Breeze",
        "developerName": "deretame",
        "subtitle": "插件化漫画阅读器",
        "category": "books",
        "tintColor": "#4FB3F5",
        "icon": "ios/Runner/Assets.xcassets/AppIcon.appiconset/Icon-App-1024x1024@1x.png",
        "description": (
            "使用 Flutter 构建的漫画阅读器，通过插件机制提供漫画源支持，"
            "已支持哔咔、禁漫、E-Hentai、nhentai、拷贝漫画、包子漫画等多个图源。\n\n"
            "开源协议：MPL-2.0　·　项目主页：https://github.com/breeze-project-org/Breeze"
        ),
    },
    {
        "repo": "youshen2/PicaX",
        "asset": lambda n: n == "PicaX-unsigned.ipa",
        "name": "PicaX",
        "developerName": "youshen2",
        "subtitle": "iOS 原生聚合漫画阅读器",
        "category": "books",
        "tintColor": "#FF5C7A",
        "icon": "PicaX/Assets.xcassets/AppIcon.appiconset/app_icon_1024.png",
        "description": (
            "使用 SwiftUI 开发、面向 iOS 的聚合漫画阅读器。"
            "此处选用不含 Watch 组件的未签名包，避免免费账号签名时因附加 Target 失败。\n\n"
            "开源协议：MPL-2.0　·　项目主页：https://github.com/youshen2/PicaX"
        ),
    },
    {
        "repo": "ccbkv/PicaComic",
        # 资产名形如 PicaComic-5.0.5-app-ios-build_no_sign.ipa。
        # ⚠️ 同一 release 有 8 个资产（deb、macOS zip、Windows zip、pkg.tar.zst、
        #    三个 apk 和这个 ipa），必须用「app-ios-build + _no_sign.ipa」锁死，实测 1/8。
        "asset": lambda n: n.startswith("PicaComic-") and n.endswith("-app-ios-build_no_sign.ipa"),
        "name": "PicaComic",
        "developerName": "ccbkv",
        "subtitle": "多源漫画阅读器（Pica Comic 分支）",
        "category": "books",
        # 与同为聚合阅读器的 PicaX（#FF5C7A 粉）区分开，取应用图标里的橙红色。
        "tintColor": "#F2683C",
        # 仓库默认分支是 master；图标按 release tag 拼地址，分支名不影响。
        "icon": "ios/Runner/Assets.xcassets/AppIcon.appiconset/AppIcon~ios-marketing.png",
        "description": (
            "Flutter 编写的多源漫画阅读器，源自 wgh136/PicaComic（上游已归档），由 nyne 继续维护。"
            "内置 picacg、E-Hentai、JM、hitomi、nhentai 等漫画源，支持在线阅读、离线下载、"
            "本地与网络收藏、阅读历史以及 WebDAV 数据同步。此处为未签名 iOS 构建，需自行签名安装。\n\n"
            "开源协议：MIT　·　项目主页：https://github.com/ccbkv/PicaComic"
        ),
    },
    {
        "repo": "anonymousjav/AvPlayRelease",
        "asset": lambda n: n.startswith("AvPlay-") and n.endswith(".ipa"),
        "name": "AvPlay",
        "developerName": "anonymousjav",
        "subtitle": "成人影音播放应用",
        "category": "entertainment",
        "tintColor": "#6B5CE7",
        "iconURL": "https://javrocket.top/art/app_icon.png",
        "homepage": "https://javrocket.top",
        "description": (
            "面向成年人的影音播放应用。此处提供上游发布的未签名 iOS 安装包，需自行签名安装；"
            "上游仓库未提供应用源代码或开源许可证。\n\n"
            "项目主页：https://javrocket.top"
        ),
    },
    {
        "repo": "huami1314/GestaltX",
        "asset": lambda n: n.startswith("GestaltX_") and n.endswith(".ipa"),
        "name": "GestaltX",
        "developerName": "huami",
        "subtitle": "MobileGestalt 编辑器",
        "category": "utilities",
        "tintColor": "#0A84FF",
        "icon": "GestaltX/Assets.xcassets/AppIcon.appiconset/AppIcon.png",
        "description": (
            "MobileGestalt 编辑器，可调整区域码、设备预设、备份配置，支持 7 种语言。"
            "需要 iOS 26.0 及以上；未签名安装包来自上游 GitHub Release。\n\n"
            "开源协议：GPL-3.0　·　项目主页：https://github.com/huami1314/GestaltX"
        ),
    },
    {
        "repo": "huami1314/WCLab",
        "asset": lambda n: n.startswith("WCLab_") and n.endswith(".ipa"),
        "name": "微信实验室",
        "developerName": "huami",
        "subtitle": "微信灰度实验开关",
        "category": "utilities",
        "tintColor": "#07C160",
        "icon": "Sources/Assets.xcassets/AppIcon.appiconset/AppIcon.png",
        "installNotes": (
            "重签用的证书和描述文件必须提供至少一个可用的 App Group；签名工具改写 Group 时，"
            "在「关于 → App Group」里手动指定。写入前先彻底退出微信，写完再启动，"
            "否则微信可能把内存里的实验表写回去。TrollStore 用户可直接导入 .tipa。"
        ),
        "installNotesSource": "https://github.com/huami1314/WCLab#兼容性",
        "description": (
            "在 iPhone 上开关微信的灰度实验：不注入、不重签微信，也不需要越狱，改的是微信本地的实验缓存。"
            "支持精选实验分类开关、远程清单同步、灰度配置导入导出、键值查看与还原、备份（最多 15 份）、"
            "热更新管理，以及多开与多账号批量写入。\n\n"
            "开源协议：GPL-3.0　·　项目主页：https://github.com/huami1314/WCLab"
        ),
    },
    {
        "repo": "ios151/One-releases",
        "altSourceURL": "https://yu9191.pages.dev/altsource.json",
        "bundleIdentifier": "com.ios151.one",
        "asset": lambda n: n == "One-unsigned.ipa",
        "name": "One",
        "developerName": "ios151",
        "subtitle": "ONE·一个 原生 iOS 客户端",
        "category": "entertainment",
        "tintColor": "#007AFF",
        "iconURL": "https://yu9191.pages.dev/icon.png",
        "description": (
            "ONE·一个 的第三方原生 iOS 客户端（SwiftUI，iOS 15+）。图文、影视点播、阅读、电台、"
            "写真、漫画，支持系统原生播放器与外部播放器、下载到「文件」App、收藏与搜索。"
            "未签名安装包来自开发者发布站，需自行签名安装。\n\n"
            "项目主页：https://yu9191.pages.dev/"
        ),
    },
    {
        "repo": "ios151/Insav-releases",
        "asset": lambda n: n == "Insav-unsigned.ipa",
        "name": "INSAV",
        "downloadUnavailable": "原官方下载已失效（HTTP 404），暂未核实替代地址。此条目仅保留原发行记录。",
        "developerName": "ios151",
        "subtitle": "insav 原生 iOS 客户端（成人向）",
        "category": "entertainment",
        "tintColor": "#E11D48",
        "icon": "icon.png",
        "description": (
            "面向成年人的 insav 第三方原生 iOS 客户端（SwiftUI，iOS 16+）。"
            "四个站点完整适配，支持浏览、搜索、原生与外部播放器、整部下载离线观看、"
            "登录收藏订阅，并可挂载外部字幕库。未签名安装包来自上游 GitHub Release，"
            "需自行签名安装。\n\n"
            "上游仓库只发布安装包，不含源码。　·　项目主页：https://github.com/ios151/Insav-releases"
        ),
    },
    {
        "repo": "zxsos/HGhubX",
        "asset": lambda n: n.startswith("HGhubX_") and n.endswith("_ios.ipa"),
        "name": "HGhubX",
        "developerName": "zxsos",
        "subtitle": "沉浸式竖屏播放",
        "category": "entertainment",
        "tintColor": "#38BDF8",
        "icon": "src-tauri/icons/ios/AppIcon-512@2x.png",
        "description": (
            "第三方客户端（Rust + Tauri 2），沉浸式竖屏播放，界面采用 Fluent 设计。"
            "上游仅提供未签名的 iOS 安装包，需自行用 Apple ID 签名安装"
            "（TrollStore 可直接导入）。\n\n"
            "上游协议为 PolyForm Noncommercial 1.0.0，仅限个人学习与非商业用途，禁止商业使用。"
            "项目主页：https://github.com/zxsos/HGhubX"
        ),
    },
    {
        "repo": "openAnimeFlow/AnimeFlow",
        "asset": lambda n: n.startswith("AnimeFlow-ios-") and n.endswith(".ipa"),
        "name": "AnimeFlow",
        "developerName": "openAnimeFlow",
        "subtitle": "弹幕追番与 Bangumi 收藏同步",
        "category": "entertainment",
        "tintColor": "#4F7CF7",
        "icon": "ios/Runner/Assets.xcassets/AppIcon.appiconset/Icon-App-1024x1024@1x.png",
        "description": (
            "跨平台追番应用，支持 Bangumi 收藏同步与弹幕播放。未签名 iOS 安装包来自上游 GitHub Release。\n\n"
            "开源协议：AGPL-3.0　·　项目主页：https://github.com/openAnimeFlow/AnimeFlow"
        ),
    },
    {
        "repo": "AniBakaBaka/AniBaka",
        "asset": lambda n: n.startswith("baka-") and n.endswith("-ios-unsigned.ipa"),
        "name": "AniBaka",
        "developerName": "AniBakaBaka",
        "subtitle": "开源弹幕追番应用",
        "category": "entertainment",
        "tintColor": "#F06C8B",
        "icon": "ios/Runner/Assets.xcassets/AppIcon.appiconset/1024.png",
        "description": (
            "开源跨平台动画播放应用。此处提供未签名 iOS 安装包，需自行签名安装。\n\n"
            "项目主页：https://github.com/AniBakaBaka/AniBaka"
        ),
    },
    {
        "repo": "Sle2p/AniCh",
        "asset": lambda n: n.startswith("anich-ios-no_sign-") and n.endswith(".ipa"),
        "name": "AniCh",
        "developerName": "Sle2p",
        "subtitle": "支持超分辨率的弹幕追番应用",
        "category": "entertainment",
        "tintColor": "#5A8DEE",
        "icon": "ios/Runner/Assets.xcassets/AppIcon.appiconset/Icon-App-1024x1024@1x.png",
        "description": (
            "多平台动漫弹幕应用，支持多番剧源、超分辨率、弹幕过滤、追番管理与离线缓存。"
            "此处提供上游发布的未签名 iOS 安装包，需自行签名安装。\n\n"
            "项目主页：https://github.com/Sle2p/AniCh"
        ),
    },
    {
        "repo": "Xanerix/guoapp",
        "asset": lambda n: n.startswith("guoapp-") and n.endswith("-ios-unsigned.ipa"),
        "name": "小果影视",
        "previousName": "真果鉴",
        "rollingTag": "app-pre-release",
        "bundleIdentifier": "com.yingshib.xg",
        "developerName": "Xanerix",
        "subtitle": "支持多站源的短剧与影视客户端",
        "category": "entertainment",
        "tintColor": "#E97642",
        "icon": "ios/Runner/Assets.xcassets/AppIcon.appiconset/Icon-App-1024x1024@1x.png",
        "description": (
            "Flutter 多平台短剧与影视客户端（小果影视，原收录名为真果鉴）。"
            "支持追剧、观看记录、多用户、本地下载与备份。本源跟随 com.yingshib.xg 的官方 iOS 安装包。"
            "安装包需自行签名；额外站源由用户自行配置。\n\n"
            "开源协议：GPL-3.0　·　项目主页：https://github.com/Xanerix/guoapp"
        ),
    },
    {
        "repo": "twobirdsfly/Hentai-Park",
        "asset": lambda n: n.startswith("HentaiPark-") and n.endswith("-ios-arm64-unsigned.ipa"),
        "name": "HentaiPark",
        "developerName": "drdon1234",
        "subtitle": "成人内容聚合客户端（18+）",
        "category": "entertainment",
        "tintColor": "#C96442",
        "icon": "clients/apple/App/Assets.xcassets/AppIcon.appiconset/Icon-App-1024x1024@1x.png",
        "description": (
            "本子、里番、JAV、写真、视频、小说与游戏的聚合客户端，跨站检索，阅读、观看与收藏统一管理。"
            "仅限成年人在当地法律允许的范围内使用；内容来自第三方站点，本应用不托管原站内容。"
            "IPA 为未签名包，需自行签名安装；覆盖安装应保持 Bundle ID 与签名身份。\n\n"
            "开源协议：AGPL-3.0　·　项目主页：https://github.com/twobirdsfly/Hentai-Park"
        ),
    },
    {
        "repo": "frs0n/placard",
        "asset": lambda n: n.startswith("placard-") and n.endswith("-unsigned.ipa"),
        "name": "Placard",
        "developerName": "frs0n",
        "subtitle": "PosterBoard 壁纸管理（iOS 26+）",
        "category": "utilities",
        "tintColor": "#B4762E",
        # 上游只提供 256x256 的 docs 图，没有 1024 版本；这里用它，不另造图。
        "icon": "docs/images/app-icon.png",
        "description": (
            "在 iOS 上浏览、创建、安装和管理 PosterBoard 壁纸：社区壁纸、导入 .tendies 包、"
            "用最长 12 秒的片段做视频壁纸，以及查看和删除已安装的壁纸。界面含简体中文。\n\n"
            "要求 iOS 26.0 及以上；壁纸写入依赖 App Group 与 worse_query 相关权限，"
            "上游是未签名包，普通自签可能拿不到这些权限。\n\n"
            "开源协议：GPL-3.0　·　项目主页：https://github.com/frs0n/placard"
        ),
    },
    {
        "repo": "frs0n/GestaltEdit",
        "asset": lambda n: n.startswith("GestaltEdit-") and n.endswith("-unsigned.ipa"),
        "name": "GestaltEdit",
        "developerName": "frs0n",
        "subtitle": "iOS 27 MobileGestalt 编辑器",
        "category": "utilities",
        "tintColor": "#6E56CF",
        # 上游只有 256x256 的 PNG 图标；.icon 是 Xcode 26 的分层资源，无法直接引用。
        "icon": "GestaltEdit/PlacardIcon.png",
        "description": (
            "直接在 iPhone / iPad 上编辑 com.apple.MobileGestalt.plist：能力预设（Siri AI、灵动岛、"
            "显示与 iPad 功能等）、完整字段编辑器，以及带修改前后对比的自动备份与恢复。\n\n"
            "要求 iOS / iPadOS 27.0 及以上并开启开发者模式；需要能授予 MobileGestalt 权限的"
            "签名工具（如 iLoader），普通自签通常无法写入系统配置。\n\n"
            "开源协议：GPL-3.0-or-later　·　项目主页：https://github.com/frs0n/GestaltEdit"
        ),
    },
    {
        "repo": "Kianuni/Camlo",
        "asset": lambda n: n.startswith("Camlo_") and n.endswith("_Bilingual.ipa"),
        "name": "Camlo",
        "developerName": "Kianuni",
        "subtitle": "锁屏动态壁纸制作与预览",
        "category": "utilities",
        "tintColor": "#6A4DF5",
        "icon": "PreviewIcon.png",
        "description": (
            "在 iPhone 和 iPad 上制作、预览和导出锁屏壁纸，支持动态转场、实况照片、视频和 3D 视差。"
            "锁屏直写取决于系统版本和签名权限，上游注明支持至 iOS / iPadOS 27.3 beta 1；"
            "27.3 beta 2 起仍可制作和导出 .tendies 壁纸包。\n\n"
            "开源协议：GPL-3.0　·　项目主页：https://github.com/Kianuni/Camlo"
        ),
    },
    {
        "repo": "Aidoku/Aidoku",
        "asset": lambda n: n == "Aidoku.ipa",
        "name": "Aidoku",
        "developerName": "Aidoku",
        "subtitle": "支持扩展漫画源的阅读器",
        "category": "books",
        "tintColor": "#B965E8",
        "icon": "Aidoku/App/Resources/Assets.xcassets/AppIcon.appiconset/Icon.png",
        "description": (
            "漫画阅读器，可通过扩展添加在线漫画源。未签名 iOS 安装包来自上游 GitHub Release。\n\n"
            "开源协议：GPL-3.0　·　项目主页：https://github.com/Aidoku/Aidoku"
        ),
    },
    {
        "repo": "ARMSX2/ARMSX2",
        "asset": lambda n: n.endswith("-iOS-arm64.ipa"),
        "name": "ARMSX2 Nightly",
        "developerName": "ARMSX2",
        "subtitle": "PlayStation 2 模拟器（每日构建）",
        "category": "games",
        "tintColor": "#D95F59",
        "icon": "platforms/ios/assets/Assets.xcassets/AppIcon.appiconset/icon-1024.png",
        "description": (
            "PlayStation 2 模拟器的 iOS 每日构建版。上游仅发布预览构建，版本可能变化或不稳定；"
            "未签名安装包来自上游 GitHub Release。\n\n"
            "开源协议：GPL-3.0　·　项目主页：https://github.com/ARMSX2/ARMSX2"
        ),
    },
    {
        # ARMSX3 的正式版 Release 只有 Android 的 apk；iOS 包只出现在
        # ios-<版本> 预发布里（如 ARMSX3-0.0.2.ipa），所以同样按预览版收录。
        "repo": "ARMSX2/ARMSX3",
        "prereleaseTags": {"ios-0.0.5"},  # upstream release title explicitly labels it beta
        "asset": lambda n: n.startswith("ARMSX3-") and n.endswith(".ipa"),
        "name": "ARMSX3",
        "developerName": "ARMSX2",
        "subtitle": "PlayStation 3 模拟器（iOS 预览版）",
        "category": "games",
        "tintColor": "#0EA5A4",
        "icon": "ios/app/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png",
        "description": (
            "基于 RPCS3 的 PlayStation 3 模拟器 iOS 移植版，需 A14 或更新芯片、iOS 17.4 及以上。"
            "运行游戏还需要开启 JIT（应用自带启用器，需配对文件或 StikDebug），以及自行准备 "
            "PS3 系统软件与游戏镜像，两者均不随包提供。\n\n"
            "上游只发布 ad hoc 签名的 iOS 预览构建，用 AltStore / SideStore 重签可保留其 "
            "entitlements；当成完全未签名的包处理会丢失权限并在启动时退出。"
            "0.0.2 起包名改为 com.armsx3.ARMSX3，旧版存档与设置不会自动迁移，"
            "升级前请在旧版内使用「备份与恢复」导出。\n\n"
            "开源协议：GPL-2.0　·　项目主页：https://github.com/ARMSX2/ARMSX3"
        ),
    },
    {
        "repo": "Mak5er/AirCard-iOS",
        "asset": lambda n: n == "AirCard-iOS.ipa",
        "name": "AirCard",
        "developerName": "Mak5er",
        "subtitle": "Apple Wallet 卡片与锁屏主题",
        "category": "utilities",
        "tintColor": "#111827",
        "icon": "ios-app/Assets.xcassets/AppIcon.appiconset/AppIcon.png",
        "description": (
            "Apple Wallet 卡片样式与锁屏密码主题工具。部分功能可能要求较新 iOS 版本；"
            "实际最低安装版本以安装包元数据为准。\n\n"
            "开源协议：MIT　·　项目主页：https://github.com/Mak5er/AirCard-iOS"
        ),
    },
    {
        "repo": "swipt-automation/swipt",
        "asset": lambda n: n == "Swipt.ipa",
        "name": "Swipt",
        "developerName": "nekohasekai",
        "subtitle": "用 JavaScript 自动化设备（每日构建）",
        "category": "utilities",
        "tintColor": "#3B82F6",
        "iconURL": "https://raw.githubusercontent.com/laincat/AltStore/main/icons/Swipt-1024.png",
        "description": (
            "用 JavaScript swiplet 自动化操作这台 iPhone 或 iPad。"
            "上游只提供 nightly 预发布构建，版本每日更新，未签名，需自行签名安装。\n\n"
            "开源协议：AGPL-3.0　·　项目主页：https://github.com/swipt-automation/swipt"
        ),
    },
    {
        "repo": "iam567/rich4-renew-app",
        "asset": lambda n: n.startswith("rich4-") and n.endswith("-unsigned.ipa"),
        "name": "大富翁4重制版",
        "developerName": "iam567",
        "subtitle": "经典大富翁4重制版（大型安装包）",
        "category": "games",
        "tintColor": "#E9A83A",
        "icon": "game/ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png",
        "description": (
            "基于 Vite、TypeScript 与 Capacitor 的大富翁4重制版。当前 iOS 安装包约 1.79 GB，"
            "请在下载前确认设备有足够空间。\n\n"
            "开源协议：GPL-3.0　·　项目主页：https://github.com/iam567/rich4-renew-app"
        ),
    },
]


from apps_upstream import UPSTREAM_APPS  # noqa: E402

APPS = BASE_APPS + UPSTREAM_APPS


# ---------- 网络 ----------
def https_url(url):
    parts = urllib.parse.urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or parts.password is not None or parts.port not in (None, 443)
            or any(c.isspace() or ord(c) < 32 for c in url)):
        raise ValueError("Only credential-free HTTPS URLs are supported")
    return parts


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        https_url(newurl)
        # API credentials must never enter redirect processing, even same-host.
        if req.has_header("Authorization"):
            raise ValueError("Authenticated redirects are not allowed")
        if req.full_url.startswith(DELTA_CDN) and newurl != req.full_url:
            raise InvalidIPA("Unexpected redirect for official Delta IPA")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None:
            for key in ("Authorization", "Cookie", "Proxy-authorization", "If-none-match"):
                redirected.remove_header(key)
        return redirected


def open_url(req, timeout=60):
    https_url(req.full_url)
    return urllib.request.build_opener(SafeRedirect()).open(req, timeout=timeout)


def read_bounded(response, limit):
    data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Response exceeds size limit")
    return data


def fetch(url, start=None, end=None, timeout=60, *, if_none_match=None):
    headers = dict(UA, **{"Accept-Encoding": "identity"})
    if if_none_match:
        headers["If-None-Match"] = if_none_match
    limit = MAX_RESPONSE
    if start is not None:
        if not (0 <= start <= end < MAX_IPA and end - start + 1 <= MAX_RESPONSE):
            raise ValueError("Invalid or oversized byte range")
        headers["Range"] = "bytes=%d-%d" % (start, end)
        limit = end - start + 1
    req = urllib.request.Request(url, headers=headers)
    with open_url(req, timeout=timeout) as r:
        if r.headers.get("Content-Encoding", "identity").lower() != "identity":
            raise ValueError("Encoded range response is unsupported")
        if start is not None:
            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", r.headers.get("Content-Range", ""))
            if r.status != 206 or not match:
                raise ValueError("Server did not honor byte range")
            first, last, total = map(int, match.groups())
            if (first, last) != (start, end) or not (last < total <= MAX_IPA):
                raise ValueError("Inconsistent Content-Range")
        elif r.status != 200:
            raise ValueError("Unexpected HTTP status")
        data = read_bounded(r, limit)
        if start is not None and len(data) != limit:
            raise ConnectionError("Truncated range response")
        return data, r.headers


TRANSIENT_HTTP = frozenset((408, 425, 429, 500, 502, 503, 504))


def is_transient(exc):
    """CDN 边缘抖动值得重试，契约/校验失败不值得。"""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in TRANSIENT_HTTP
    return isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError))


def retry_transient(fn, attempts=4, delays=(5, 15, 30), sleep=time.sleep):
    """按退避重试瞬时故障。

    为什么需要：Release 资源刚上传后的一段时间里，`releases/download/...`
    在部分边缘节点会返回 504（实测 2026-11-09 发布 0.4.9 时连续两轮），
    探测失败会让这个应用退回上一次的数据，用户端就看不到新版本。
    重试只包住传输层，响应校验仍然在 fetch 里逐条把关。
    """
    last = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            if not is_transient(e):
                raise
            last = e
            if i + 1 < attempts and delays:
                sleep(delays[min(i, len(delays) - 1)])
    raise last


def fetch_ranged(url, start, end, attempts=4):
    return retry_transient(lambda: fetch(url, start, end)[0], attempts=attempts)


def remote_total(url):
    _, headers = retry_transient(lambda: fetch(url, 0, 0))
    return int(headers["Content-Range"].split("/")[-1])


def gh_json(url, timeout=60):
    parts = https_url(url)
    if parts.hostname != "api.github.com":
        raise ValueError("GitHub API host required")
    headers = dict(UA, Accept="application/vnd.github+json")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = "Bearer %s" % token
    with open_url(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
        if r.status != 200:
            raise ValueError("Unexpected GitHub API status")
        return json.loads(read_bounded(r, MAX_RESPONSE).decode("utf-8"))


def inflate_plist(comp, method, expected):
    if not (0 < expected <= MAX_PLIST and 0 < len(comp) <= MAX_PLIST):
        raise ValueError("Oversized or empty Info.plist")
    if method == 0:
        raw = comp
    elif method == 8:
        decoder = zlib.decompressobj(-15)
        raw = decoder.decompress(comp, MAX_PLIST + 1)
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
            raise ValueError("Invalid or oversized deflate stream")
    else:
        raise ValueError("Unsupported ZIP compression")
    if len(raw) != expected or len(raw) > MAX_PLIST:
        raise ValueError("Info.plist size mismatch")
    return raw


# ---------- 解析远端 IPA ----------
def signed_asset_url(api_url, timeout=60):
    """把 API 资源端点换成它 302 指向的签名地址。

    为什么需要：`github.com/<owner>/<repo>/releases/download/...` 这条路由
    自身会整段返回 504（实测 2026-11-09 发布 Nekularity 0.4.9 后连续约 20 分钟，
    直接 GET 就是不重定向的 504），而 `api.github.com/repos/.../releases/assets/<id>`
    同时刻仍能 302 到可用的 CDN 地址。带凭证的请求不跟随重定向（SafeRedirect
    的既有约束），所以这里只取 Location，再匿名访问目标地址。
    """
    parts = https_url(api_url)
    if parts.hostname != "api.github.com":
        raise ValueError("GitHub API host required")
    headers = dict(UA, Accept="application/octet-stream")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = "Bearer %s" % token
    seen = {}

    class _Stop(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            seen["url"] = newurl
            return None

    try:
        urllib.request.build_opener(_Stop()).open(
            urllib.request.Request(api_url, headers=headers), timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code not in (301, 302, 303, 307, 308):
            raise
    target = seen.get("url")
    if not target:
        raise ValueError("Asset endpoint did not redirect")
    https_url(target)
    return target


class _ProbeTransport(object):
    """先走发布页直链；它被网关挡住时改用 API 签名地址。"""

    def __init__(self, url, api_url=None, resolve=signed_asset_url):
        self.url = url
        self.api_url = api_url
        self._resolve = resolve
        self._signed = None

    def _fallback(self, exc):
        if not (self.api_url and is_transient(exc)):
            raise exc
        if self._signed is None:
            self._signed = self._resolve(self.api_url)
        return self._signed

    def total(self):
        try:
            return remote_total(self.url)
        except Exception as e:  # noqa: BLE001
            return remote_total(self._fallback(e))

    def ranged(self, start, end):
        try:
            return fetch_ranged(self.url, start, end)
        except Exception as e:  # noqa: BLE001
            return fetch_ranged(self._fallback(e), start, end)


def probe_ipa(url, api_url=None):
    """只下载 zip 尾部目录 + Info.plist 压缩块，解析出包内元数据。"""
    source = _ProbeTransport(url, api_url)
    return probe_ipa_metadata(source.total(), source.ranged)


class InvalidIPA(ValueError):
    """A completed probe conclusively disproved the expected package."""


def probe_ipa_metadata(total, ranged, *, require_ios_platform=False):
    tail_len = min(200000, total)
    tail = ranged(total - tail_len, total - 1)
    i = tail.rfind(b"PK\x05\x06")
    if i < 0 or i + 22 > len(tail):
        raise InvalidIPA("未找到 zip 中央目录（EOCD）")
    disk, cd_disk, disk_entries, entries = struct.unpack_from("<HHHH", tail, i + 4)
    comment_len = struct.unpack_from("<H", tail, i + 20)[0]
    if disk or cd_disk or disk_entries != entries or entries == 65535 or i + 22 + comment_len != len(tail):
        raise InvalidIPA("Unsupported or malformed ZIP directory")
    cd_size, cd_off = struct.unpack_from("<II", tail, i + 12)
    if not (0 < cd_size <= MAX_RESPONSE and cd_off + cd_size <= total - tail_len + i):
        raise InvalidIPA("Invalid central directory bounds")
    cd = ranged(cd_off, cd_off + cd_size - 1)

    p, n, info, parsed_entries = 0, len(cd), None, 0
    while p + 46 <= n and cd[p:p + 4] == b"PK\x01\x02":
        flags = struct.unpack_from("<H", cd, p + 8)[0]
        crc, csize, usize = struct.unpack_from("<III", cd, p + 16)
        method = struct.unpack_from("<H", cd, p + 10)[0]
        fnl = struct.unpack_from("<H", cd, p + 28)[0]
        exl = struct.unpack_from("<H", cd, p + 30)[0]
        cml = struct.unpack_from("<H", cd, p + 32)[0]
        lofs = struct.unpack_from("<I", cd, p + 42)[0]
        if p + 46 + fnl + exl + cml > n:
            raise InvalidIPA("Truncated ZIP directory entry")
        name = cd[p + 46:p + 46 + fnl].decode("utf-8", "replace")
        if re.fullmatch(r"Payload/[^/\\]+\.app/Info\.plist", name):
            if info is not None:
                raise InvalidIPA("IPA contains multiple top-level apps")
            if flags & 1 or not (0 < csize <= MAX_PLIST and 0 < usize <= MAX_PLIST) or lofs + 30 > cd_off:
                raise InvalidIPA("Invalid Info.plist ZIP entry")
            lh = ranged(lofs, lofs + 29)
            if lh[:4] != b"PK\x03\x04" or struct.unpack_from("<H", lh, 8)[0] != method:
                raise InvalidIPA("Invalid local ZIP header")
            lf, le = struct.unpack_from("<HH", lh, 26)
            d0 = lofs + 30 + lf + le
            if d0 + csize > cd_off:
                raise InvalidIPA("Info.plist exceeds archive bounds")
            comp = ranged(d0, d0 + csize - 1)
            raw = inflate_plist(comp, method, usize)
            if zlib.crc32(raw) & 0xffffffff != crc:
                raise InvalidIPA("Info.plist CRC mismatch")
            try:
                pl = plistlib.loads(raw)
            except (ValueError, plistlib.InvalidFileException) as exc:
                raise InvalidIPA("Invalid Info.plist") from exc
            if not isinstance(pl, dict) or any(not isinstance(pl.get(k), str) or not pl[k].strip() for k in
                    ("CFBundleIdentifier", "CFBundleShortVersionString", "CFBundleVersion", "MinimumOSVersion")):
                raise InvalidIPA("Info.plist lacks required string fields")
            platforms = pl.get("CFBundleSupportedPlatforms") or []
            platform = pl.get("DTPlatformName")
            if (platforms and "iPhoneOS" not in platforms) or (platform and platform != "iphoneos"):
                raise InvalidIPA("IPA targets a platform other than iOS")
            if require_ios_platform:
                if not ((isinstance(platforms, list) and "iPhoneOS" in platforms) or platform == "iphoneos"):
                    raise InvalidIPA("No affirmative iPhone/iPad platform in Info.plist")
                family = pl.get("UIDeviceFamily")
                if family is not None and (not isinstance(family, list) or not any(n in (1, 2) for n in family)):
                    raise InvalidIPA("IPA does not declare iPhone/iPad device family")
            info = {
                "bundleIdentifier": pl.get("CFBundleIdentifier"),
                "version": pl.get("CFBundleShortVersionString"),
                "buildVersion": pl.get("CFBundleVersion"),
                "displayName": pl.get("CFBundleDisplayName") or pl.get("CFBundleName"),
                "minOSVersion": pl.get("MinimumOSVersion"),
                "size": total,
            }
        p += 46 + fnl + exl + cml
        parsed_entries += 1
    if parsed_entries != entries:
        raise InvalidIPA("ZIP directory entry count mismatch")
    if not info:
        raise InvalidIPA("IPA 内未找到主 App 的 Info.plist")
    return info


def clean_notes(body, limit=700):
    """把 Release 正文压成适合在源里显示的纯文本。"""
    import re
    if not body:
        return ""
    t = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)           # 图片
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)        # 链接保留文字
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", t, flags=re.M)   # 标题
    t = re.sub(r"\*\*|__|`", "", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t[:limit].rstrip() + ("…" if len(t) > limit else "")


def release_note_disclosures(body, cfg):
    """Only recognize explicitly configured, complete upstream disclosure lines."""
    if not cfg.get("releaseNoteDisclosures"):
        return {}
    visible = re.sub(r"<!--.*?-->", "", body or "", flags=re.S)
    lines = {line.strip().removeprefix("- ").strip() for line in visible.splitlines()}
    return {line: prefix for line, prefix in cfg.get("releaseNoteDisclosures", {}).items()
            if line in lines}


def with_release_note_prefix(version, cfg, body=None):
    """Keep package-specific upstream cautions ahead of the summary cutoff."""
    prefix = cfg.get("releaseNotePrefixes", {}).get(
        (version.get("releaseTag"), version.get("buildVersion")))
    if not prefix and body is not None:
        prefix = "\n".join(release_note_disclosures(body, cfg).values())
    if not prefix:
        return version
    notes = version.get("localizedDescription") or ""
    # A restored previous entry may already carry this note.
    if notes.startswith(prefix):
        return version
    return dict(version, localizedDescription=clean_notes(
        prefix + ("\n\n" + notes if notes else "")))


def moviepilot_legacy_rows(body):
    """Retain complete official installation-table rows for legacy package notes."""
    visible = re.sub(r"<!--.*?-->", "", body or "", flags=re.S)
    return [line.strip() for line in visible.splitlines()
            if line.strip().startswith("|") and line.strip().endswith("|")
            and re.search(r"MoviePilot-[0-9A-Za-z._+-]+-ios-legacy-unsigned\.ipa", line)]


def with_moviepilot_legacy_note(version, cfg, releases, reprobe=False):
    """Link only a verified same-release legacy asset; never add an install row."""
    if not cfg.get("moviePilotManualLegacyNote"):
        return version
    # Remove a previously generated note if the selected asset was restored.
    notes = version.get("localizedDescription") or ""
    if notes.startswith(("兼容包提示：", "上游提醒：本源收录 iOS/iPadOS")):
        notes = notes.partition("\n\n")[2]
        version = dict(version, localizedDescription=notes)
    repo = cfg["repo"]
    tag = version.get("releaseTag")
    selected_url = version.get("downloadURL")
    for release in releases:
        if (release.get("tag_name") != tag or release.get("draft")
                or not release.get("published_at")):
            continue
        assets = release.get("assets", [])
        standard = next((a for a in assets
                         if a.get("browser_download_url") == selected_url
                         and a.get("state") in (None, "uploaded")
                         and cfg["asset"](a.get("name", ""))
                         and (not version.get("assetID") or str(a.get("id")) == version["assetID"])
                         and (not version.get("assetDigest") or a.get("digest") == version["assetDigest"])), None)
        if not standard:
            continue
        legacy_name = standard["name"].removesuffix("-ios-unsigned.ipa") + "-ios-legacy-unsigned.ipa"
        # The URL must be supplied by this release, not synthesized as a fallback.
        expected_url = f"https://github.com/{repo}/releases/download/{urllib.parse.quote(tag, safe='')}/{urllib.parse.quote(legacy_name, safe='')}"
        matches = [a for a in assets if a.get("name") == legacy_name
                   and a.get("state") == "uploaded" and a.get("id")
                   and type(a.get("size")) is int and a["size"] > 0
                   and a.get("browser_download_url") == expected_url]
        if len(matches) != 1:
            return version
        asset = matches[0]
        try:
            meta = probe_cached(expected_url, reprobe, asset=asset,
                                api_url=f"https://api.github.com/repos/{repo}/releases/assets/{asset['id']}")
            minimum = meta["minOSVersion"]
            if ((meta["bundleIdentifier"], meta["version"], meta["buildVersion"], meta["size"])
                    != (cfg["bundleIdentifier"], version["version"], version["buildVersion"], asset["size"])
                    or not re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,2}", minimum)
                    or numeric_key(minimum) >= numeric_key(version["minOSVersion"])):
                raise InvalidIPA("Legacy package doesn't match the selected release or lower OS requirement")
        except Exception as exc:  # noqa: BLE001
            print(f"   ! {repo} {tag} 兼容包备注未生成：{exc!r}", file=sys.stderr)
            return version
        # The package gives its minimum OS. Use an upper bound or widget
        # requirement only when the exact release's official table says so.
        row = next((line for line in moviepilot_legacy_rows(release.get("body"))
                    if f"`{legacy_name}`" in line or f"| {legacy_name} |" in line), "")
        bounds = re.search(r"iOS\s*/\s*iPadOS\s*([0-9]+(?:\.[0-9]+){0,2})\s*[–—-]\s*([0-9]+(?:\.[0-9]+){0,2})", row)
        if (bounds and numeric_key(bounds[1]) == numeric_key(minimum)
                and numeric_key(bounds[1]) <= numeric_key(bounds[2]) < numeric_key(version["minOSVersion"])):
            compatibility = f"iOS/iPadOS {bounds[1]}–{bounds[2]}"
        else:
            compatibility = f"最低 iOS/iPadOS {minimum}，具体适用范围以官方说明为准"
        prefix = (f"兼容包提示：本源仅提供 iOS/iPadOS {version['minOSVersion']}+ 标准版。"
                  f"较旧系统可手动下载官方兼容包（{compatibility}），自行签名安装。")
        widget = re.search(r"小组件需\s*iOS\s*([0-9]+(?:\.[0-9]+){0,2})(?![0-9.])", row)
        if widget:
            prefix += f"兼容版小组件需 iOS {widget[1]}。"
        if "保持 App Groups 一致" in row:
            prefix += "重签时保持 App Groups 一致。"
        return dict(version, localizedDescription=clean_notes(prefix + "\n" + asset["browser_download_url"]
                                                             + ("\n\n" + notes if notes else "")))
    return version


def icon_url_ok(url, tries=2):
    """图标可达性探测（结果正向缓存，避免复跑重复联网）。"""
    cache = _load("icons.json", {})
    if cache.get(url):
        return True
    for i in range(tries):
        try:
            fetch(url, 0, 0)
            cache[url] = True
            _save("icons.json", cache)
            return True
        except Exception:  # noqa: BLE001
            if i == tries - 1:
                try:
                    fetch(url)
                    cache[url] = True
                    _save("icons.json", cache)
                    return True
                except Exception:  # noqa: BLE001
                    return False
    return False


# ---------- 缓存 ----------
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache")
CACHE_LOCK = threading.Lock()
CACHE_SNAPSHOTS = {}
RELEASE_UPDATES = ContextVar("release_cache_updates", default=None)


def cache_identity(stat):
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def _load(name, default):
    path = os.path.abspath(os.path.join(CACHE_DIR, name))
    with CACHE_LOCK:
        try:
            identity = cache_identity(os.stat(path))
            snapshot = CACHE_SNAPSHOTS.get(name)
            if snapshot is None or snapshot[:2] != (path, identity):
                with open(path, encoding="utf-8") as stream:
                    data = json.load(stream)
                    identity = cache_identity(os.fstat(stream.fileno()))
                if not isinstance(data, dict):
                    return default
                snapshot = CACHE_SNAPSHOTS[name] = (path, identity, data)
            # Writers replace whole entries. Keep key updates private until _save().
            return snapshot[2].copy()
        except (OSError, ValueError):
            return default


def _save(name, data):
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.abspath(os.path.join(CACHE_DIR, name))
    with CACHE_LOCK:
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", dir=CACHE_DIR, encoding="utf-8", delete=False) as stream:
                temporary = stream.name
                stream.write(json.dumps(data, ensure_ascii=False, indent=2))
                stream.flush()
                identity = cache_identity(os.fstat(stream.fileno()))
            os.replace(temporary, path)
            CACHE_SNAPSHOTS[name] = (path, identity, data.copy())
        finally:
            if temporary is not None and os.path.exists(temporary):
                os.unlink(temporary)


def normalize_cached(r):
    return {
        "tag_name": r["tag"],
        "name": r.get("name"),
        "prerelease": r["pre"],
        "draft": r["draft"],
        "published_at": r.get("published_at") or r["date"] + "T00:00:00Z",
        "body": r.get("body", ""),
        "assets": [{"name": i["name"], "size": i["size"],
                    "browser_download_url": i["url"],
                    **{k: i.get(k) for k in ("id", "created_at", "updated_at", "digest", "state")}} for i in r["ipas"]],
    }


def avplay_releases(homepage):
    page = fetch(homepage)[0].decode('utf-8')
    version = re.search(r'当前版本\s*[:：]\s*(\d+(?:\.\d+)+)', page)
    date = re.search(r'更新时间\s*[:：]\s*(\d{4}-\d{2}-\d{2})', page)
    if not version or not date:
        raise ValueError('AvPlay release metadata missing')
    version, day = version[1], date[1]
    tag = 'v' + version
    name = f'AvPlay-{version}.ipa'
    url_pattern = re.compile(r'https://dl\.javrocket\.top/' + re.escape(tag)
                             + r'/(?:(\d{1,20})/)?' + re.escape(name))
    urls = [match for url in re.findall(r"href=[\"']([^\"']+)[\"']", page, re.I)
            if (match := url_pattern.fullmatch(url))]
    if not urls:
        raise ValueError('AvPlay iOS download missing')
    selected = max(urls, key=lambda match: int(match[1] or '0'))
    asset = {'name': name, 'browser_download_url': selected[0], 'expectedVersion': version}
    if selected[1]:
        asset['expectedBuild'] = selected[1]
    published = datetime.date.fromisoformat(day).isoformat() + 'T00:00:00Z'
    return [{'tag_name': tag, 'published_at': published, 'body': '', 'source': homepage,
             'assets': [asset]}]


def strong_etag(value):
    return isinstance(value, str) and re.fullmatch(r'"[\x21\x23-\x7e]+"', value) is not None


def verify_one_ipa(url, version, bundle, reprobe):
    # Revalidate a previously hashed archive without trusting the feed alone.
    size, digest = version['size'], version['sha256']
    if (type(size) is not int or not 0 < size <= MAX_RESPONSE or not isinstance(digest, str)
            or not re.fullmatch(r'[a-f0-9]{64}', digest)):
        raise InvalidIPA('Invalid published One checksum or size')
    identity = {'size': size, 'digest': digest, 'bundleIdentifier': bundle,
                'version': version['version'], 'buildVersion': version['buildVersion']}
    cache = _load('probes.json', {})
    cached = cache.get(url, {})
    validator = cached.get('etag')
    if not reprobe and cached.get('externalIdentity') == identity and strong_etag(validator):
        try:
            ipa, headers = fetch(url, if_none_match=validator)
        except urllib.error.HTTPError as exc:
            if exc.code != 304:
                raise
            with exc:
                if exc.headers.get('ETag') == validator:
                    return {key: value for key, value in cached.items() if key not in ('etag', 'externalIdentity')}
            ipa, headers = fetch(url)
    else:
        ipa, headers = fetch(url)
    if len(ipa) != size or hashlib.sha256(ipa).hexdigest() != digest:
        raise InvalidIPA('One IPA does not match the published checksum or size')
    info = probe_ipa_metadata(size, lambda start, end: ipa[start:end + 1])
    if (info['bundleIdentifier'], info['version'], info['buildVersion']) != (
            bundle, version['version'], version['buildVersion']):
        raise InvalidIPA('One IPA metadata does not match the published version')
    validator = headers.get('ETag')
    if strong_etag(validator):
        observed = dict(info, externalIdentity=identity, etag=validator)
        if cached != observed:
            cache[url] = observed
            _save('probes.json', cache)
    return info


def one_releases(cfg, failures=None, *, reprobe=False):
    source_url = cfg['altSourceURL']
    origin = source_url.rsplit('/', 1)[0]
    source = json.loads(fetch(source_url)[0])
    app, = (app for app in source['apps'] if app['bundleIdentifier'] == cfg['bundleIdentifier'])
    releases = []
    for version in app['versions']:
        release = version['version']
        build = version['buildVersion']
        if not re.fullmatch(r'\d+\.\d+\.\d+', release) or not re.fullmatch(r'\d+', build):
            raise ValueError('Invalid One version or build')
        tag = f'{release}-{build}'
        name = 'One-unsigned.ipa'
        url = f'{origin}/releases/{tag}/{name}'
        if version['downloadURL'] != url:
            raise ValueError('One download must use the versioned first-party URL')
        try:
            info = verify_one_ipa(url, version, cfg['bundleIdentifier'], reprobe)
        except Exception as exc:  # noqa: BLE001
            if failures is None:
                raise
            failures[url] = exc
            print(f"   ! {url}: {exc!r}", file=sys.stderr)
            continue
        releases.append({'tag_name': f'v{tag}', 'published_at': version['date'],
                         'body': version.get('localizedDescription'), 'source': source_url,
                         'assets': [{'name': name, 'browser_download_url': url, 'size': info['size'],
                                     'verifiedMetadata': info, 'digest': 'sha256:' + version['sha256']}]})
    return releases



def verify_catalog_ipa(url, expected_size, digest, reprobe, *, max_size=128 * 1024 * 1024):
    identity = {"size": expected_size, "digest": digest}
    cache = _load("probes.json", {})
    cached = cache.get(url, {})
    if not reprobe and cached.get("externalIdentity") == identity:
        return {key: value for key, value in cached.items() if key != "externalIdentity"}
    if type(expected_size) is not int or not (0 < expected_size <= max_size):
        raise InvalidIPA("Unreasonable size for AltStore IPA")
    with tempfile.TemporaryFile() as archive:
        with open_url(urllib.request.Request(url, headers=UA)) as response:
            observed = 0
            sha = hashlib.sha256()
            while block := response.read(1024 * 1024):
                observed += len(block)
                if observed > expected_size:
                    raise InvalidIPA("AltStore IPA exceeds expected size")
                archive.write(block)
                sha.update(block)
        if observed != expected_size or sha.hexdigest() != digest:
            raise InvalidIPA("AltStore IPA size or checksum mismatch")

        def read_range(start, end):
            archive.seek(start)
            return archive.read(end - start + 1)

        metadata = probe_ipa_metadata(observed, read_range)
    cache[url] = dict(metadata, externalIdentity=identity)
    _save("probes.json", cache)
    return metadata


def altstore_releases(cfg, per_app, reprobe, failures=None, *, feed=None):
    source = cfg["altSourceURL"]
    asset_path = cfg.get("altStoreAssetPath", "altstore")
    if asset_path not in ("altstore", "delta"):
        raise ValueError(f"Unsupported AltStore asset path: {asset_path!r}")
    is_delta = asset_path == "delta"
    if feed is None:
        feed = json.loads(fetch(source)[0])
    app, = (a for a in feed["apps"] if a.get("bundleIdentifier") == cfg["bundleIdentifier"])
    releases = []
    floor = None
    for version in sorted(app["versions"], key=lambda v: version_key(v.get("version")) or (), reverse=True):
        label = version.get("version", "")
        minimum = version.get("minOSVersion", "")
        digest = version.get("sha256")
        build = version.get("buildVersion")
        size = version.get("size")
        has_digest = isinstance(digest, str) and re.fullmatch(r"[a-f0-9]{64}", digest)
        range_only = is_delta and digest in (None, "")
        if not (isinstance(label, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", label)
                and isinstance(minimum, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,2}", minimum)
                and (has_digest or range_only)):
            continue
        if range_only and (not isinstance(build, str) or not build.strip() or type(size) is not int
                           or not 0 < size <= DELTA_MAX_IPA):
            continue
        if floor is not None and len(releases) >= per_app and numeric_key(minimum) >= floor:
            continue
        url = f"https://cdn.altstore.io/file/altstore/apps/{asset_path}/{label.replace('.', '_')}.ipa"
        if version.get("downloadURL") != url:
            continue
        try:
            if range_only:
                info = probe_ipa(url)
            elif is_delta:
                info = verify_catalog_ipa(url, size, digest, reprobe, max_size=DELTA_MAX_IPA)
            else:
                info = verify_catalog_ipa(url, size, digest, reprobe)
            if ((info["bundleIdentifier"], info["version"], info["minOSVersion"])
                    != (cfg["bundleIdentifier"], label, minimum)
                    or (is_delta and (info["size"] != size or (build is not None and info["buildVersion"] != build)))):
                raise InvalidIPA("AltStore public feed does not match the IPA")
        except Exception as exc:  # noqa: BLE001
            if failures is not None:
                failures[url] = exc
            print(f"   ! {url}: {exc!r}", file=sys.stderr)
            continue
        floor = min(floor, numeric_key(minimum)) if floor is not None else numeric_key(minimum)
        releases.append({"tag_name": f"v{label}", "published_at": version["date"], "source": source,
                         "body": version.get("localizedDescription"),
                         "assets": [{"name": url.rsplit("/", 1)[-1], "browser_download_url": url,
                                     **({"digest": f"sha256:{digest}"} if has_digest else {}),
                                     "verifiedMetadata": info}]})
    return releases

# The user-selected first-party sources below have deliberately separate trust
# rules. A general feed URL must never be allowed to introduce arbitrary IPAs.
LEMONX_FEED = "https://ltchipotle.codeberg.page/LemoNX.Binaries/source.json"
MIKEBUILDS_FEED = "https://mikevillarroel.github.io/mikebuilds-source/source.json"
AUTHOR_FEED_IDENTITIES = {
    (LEMONX_FEED, "com.ltchipotle.LemoNX"): "ltchipotle/LemoNX.Binaries",
    (MIKEBUILDS_FEED, "com.mikevillarroel.buildbox"): "mikevillarroel/mikebuilds-source",
}
AUTHOR_MAX_IPA = 160 * 1024 * 1024


def verified_author_payload(url, size, *, digest=None, blob=None, reprobe=False):
    """Hash and parse the same archive. Cache raw Git blobs by immutable identity;
    revalidate mutable Codeberg releases using a strong ETag when available.
    """
    if (type(size) is not int or not 0 < size <= AUTHOR_MAX_IPA
            or not (digest or blob)
            or (digest is not None and not re.fullmatch(r"[a-f0-9]{64}", digest))
            or (blob is not None and not re.fullmatch(r"[a-f0-9]{40}", blob))):
        raise InvalidIPA("Invalid author asset size or content identity")
    identity = {"size": size, "digest": digest, "blob": blob}
    cache = _load("probes.json", {})
    previous = cache.get(url, {})
    reusable = not reprobe and previous.get("authorIdentity") == identity and previous.get("authorSHA256")
    def result(record):
        return ({k: v for k, v in record.items() if k not in ("authorIdentity", "authorSHA256", "etag")},
                record["authorSHA256"])
    if reusable and blob:
        return result(previous)
    headers = dict(UA, **{"Accept-Encoding": "identity"})
    validator = previous.get("etag")
    if reusable and strong_etag(validator):
        headers["If-None-Match"] = validator
    try:
        response = open_url(urllib.request.Request(url, headers=headers), timeout=40)
    except urllib.error.HTTPError as exc:
        if exc.code != 304 or not reusable or "If-None-Match" not in headers:
            raise
        with exc:
            if exc.headers.get("ETag") == validator:
                return result(previous)
        headers.pop("If-None-Match")
        response = open_url(urllib.request.Request(url, headers=headers), timeout=40)
    with tempfile.TemporaryFile() as archive, response as response:
        if response.status != 200 or response.headers.get("Content-Encoding", "identity").lower() != "identity":
            raise InvalidIPA("Unexpected author asset response")
        sha = hashlib.sha256()
        git = hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False) if blob else None
        observed = 0
        while block := response.read(1024 * 1024):
            observed += len(block)
            if observed > size:
                raise InvalidIPA("Author asset exceeds declared size")
            archive.write(block)
            sha.update(block)
            if git is not None:
                git.update(block)
        actual = sha.hexdigest()
        if observed != size or (digest and actual != digest) or (git is not None and git.hexdigest() != blob):
            raise InvalidIPA("Author asset content/size mismatch")
        def read_range(start, end):
            archive.seek(start)
            return archive.read(end - start + 1)
        metadata = probe_ipa_metadata(observed, read_range, require_ios_platform=True)
        validator = response.headers.get("ETag")
    cache[url] = dict(metadata, authorIdentity=identity, authorSHA256=actual,
                      **({"etag": validator} if strong_etag(validator) else {}))
    _save("probes.json", cache)
    return metadata, actual


def pin_buildbox_release(name, size):
    repo = "mikevillarroel/mikebuilds-source"
    branch = gh_json(f"https://api.github.com/repos/{repo}/branches/main")["commit"]
    commit, tree = branch["sha"], branch["commit"]["tree"]["sha"]
    if not all(isinstance(v, str) and re.fullmatch(r"[a-f0-9]{40}", v) for v in (commit, tree)):
        raise InvalidIPA("Invalid BuildBox Git object identity")
    files = gh_json(f"https://api.github.com/repos/{repo}/git/trees/{tree}?recursive=1")
    if files.get("truncated"):
        raise ValueError("Incomplete BuildBox Git tree")
    path = "releases/" + name
    matches = [x for x in files["tree"] if x.get("path") == path and x.get("type") == "blob" and x.get("mode") == "100644"]
    if (len(matches) != 1 or matches[0].get("size") != size
            or not re.fullmatch(r"[a-f0-9]{40}", matches[0].get("sha", ""))):
        raise InvalidIPA("BuildBox Git blob identity/size mismatch")
    return f"https://raw.githubusercontent.com/{repo}/{commit}/{path}", commit, matches[0]["sha"]


def author_releases(cfg, failures, *, reprobe=False):
    source = cfg["authorFeed"]
    if AUTHOR_FEED_IDENTITIES.get((source, cfg["bundleIdentifier"])) != cfg["repo"]:
        raise ValueError("Unsupported author source identity")
    feed = json.loads(fetch(source)[0])
    app, = (x for x in feed["apps"] if x.get("bundleIdentifier") == cfg["bundleIdentifier"])
    version = app["versions"][0]
    label = version["version"]
    minimum = version["minOSVersion"]
    size = version["size"]
    url = version["downloadURL"]
    date = datetime.datetime.fromisoformat(version["date"].replace("Z", "+00:00")).date().isoformat()
    try:
        if (not isinstance(label, str) or not re.fullmatch(r"\d+(?:\.\d+)+", label)
                or not isinstance(minimum, str) or not re.fullmatch(r"\d+(?:\.\d+){0,2}", minimum)
                or type(size) is not int or not 0 < size <= AUTHOR_MAX_IPA):
            raise InvalidIPA("Invalid author feed metadata")
        build = version.get("buildVersion") or version.get("buildNumber")
        digest = version.get("sha256") or version.get("assetDigest")
        if digest is not None:
            digest = digest.removeprefix("sha256:") if isinstance(digest, str) else ""
            if not re.fullmatch(r"[a-f0-9]{64}", digest):
                raise InvalidIPA("Invalid author SHA-256")
        blob = None
        if source == LEMONX_FEED:
            if not isinstance(build, str) or not re.fullmatch(r"\d+", build) or not digest:
                raise InvalidIPA("LemoNX requires declared build and SHA-256")
            tag = f"{label}-{build}"
            name = f"LemoNX-{tag}.ipa"
            if url != f"https://codeberg.org/ltchipotle/LemoNX.Binaries/releases/download/{tag}/{name}":
                raise InvalidIPA("Unexpected LemoNX download path")
        else:
            name = f"BuildBox-{label}.ipa"
            raw_url = f"https://raw.githubusercontent.com/mikevillarroel/mikebuilds-source/main/releases/{name}"
            tag = "v" + label
            direct = f"https://github.com/mikevillarroel/buildbox-ios/releases/download/{tag}/{name}"
            if url == raw_url:
                url, commit, blob = pin_buildbox_release(name, size)
                tag = "git-" + commit
            elif url == direct:
                release = gh_json(f"https://api.github.com/repos/mikevillarroel/buildbox-ios/releases/tags/{tag}")
                candidates = [a for a in release["assets"] if a.get("name") == name and
                              a.get("browser_download_url") == url and a.get("state") == "uploaded"]
                if release.get("draft") or release.get("tag_name") != tag or len(candidates) != 1:
                    raise InvalidIPA("Unverified BuildBox release")
                asset, = candidates
                sha = asset.get("digest", "")
                if (asset.get("size") != size or not isinstance(sha, str) or
                        not re.fullmatch(r"sha256:[a-f0-9]{64}", sha) or (digest and digest != sha[7:])):
                    raise InvalidIPA("BuildBox release digest/size mismatch")
                digest = sha[7:]
            else:
                raise InvalidIPA("Unexpected BuildBox download path")
        info, actual = verified_author_payload(url, size, digest=digest, blob=blob, reprobe=reprobe)
        if ((info["bundleIdentifier"], info["version"], info["minOSVersion"], info["size"]) !=
                (cfg["bundleIdentifier"], label, minimum, size)
                or (build is not None and info["buildVersion"] != str(build))):
            raise InvalidIPA("Author feed differs from actual IPA")
        return [{"tag_name": tag, "published_at": date + "T00:00:00Z",
                 "body": version.get("localizedDescription"), "source": source,
                 "assets": [{"name": name, "browser_download_url": url, "size": size,
                             "digest": "sha256:" + actual, "verifiedMetadata": info}]}]
    except Exception as exc:  # noqa: BLE001
        if isinstance(url, str):
            failures[url] = exc
        raise


def get_releases(repo, refresh=False):
    cache = _load("releases.json", {})
    updates = RELEASE_UPDATES.get()
    repo_key = repo.casefold()
    cache_key = next((key for key in cache if key.casefold() == repo_key), repo)
    configs = [cfg for cfg in APPS if cfg["repo"].casefold() == repo_key]
    rolling_tags = {cfg["rollingTag"] for cfg in configs if cfg.get("rollingTag")}
    cached = cache.get(cache_key) if not refresh else None
    if cached:
        rels = [normalize_cached(x) for x in cached]
    else:
        page_size = 100 if any(cfg["repo"].casefold() == repo_key for cfg in UPSTREAM_APPS) else 30
        rels = gh_json(f"https://api.github.com/repos/{repo}/releases?per_page={page_size}")
    original_count = len(rels)
    for tag in sorted(rolling_tags - {r["tag_name"] for r in rels}):
        try:
            encoded = urllib.parse.quote(tag, safe="")
            rels.append(gh_json(f"https://api.github.com/repos/{repo}/releases/tags/{encoded}"))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if unavailable(exc):
                continue
            if len(configs) == 1 or not is_transient(exc):
                raise
            print(f"   ! {repo} {tag} 滚动发行暂不可读：{exc!r}", file=sys.stderr)
    if cached and len(rels) == original_count:
        return rels
    notes_config = configs[0] if len(configs) == 1 or (configs and all("releaseNotes" in cfg for cfg in configs)) else {}
    records = [{
        "tag": x["tag_name"], "name": x.get("name"), "pre": x.get("prerelease"),
        "draft": x.get("draft"), "date": (x.get("published_at") or "")[:10],
        "published_at": x.get("published_at"),
        "body": cached_release_body(x, notes_config),
        "ipas": [{"name": a["name"], "size": a["size"],
                  "url": a["browser_download_url"],
                  **{k: a.get(k) for k in ("id", "created_at", "updated_at", "digest", "state")}} for a in x.get("assets", [])
                 if a["name"].lower().endswith(".ipa")],
    } for x in rels]
    if records != cache.get(cache_key):
        if updates is None:
            cache[cache_key] = records
            _save("releases.json", cache)
        else:
            updates[cache_key] = records
    return rels


PROBE_CACHE_LOCK = threading.Lock()


def probe_cached(url, force=False, asset=None, api_url=None):
    """Reuse only identity-bound probes; legacy URL-only cache is untrusted."""
    asset = asset or {}
    identity = {k: asset.get(k) for k in ("id", "updated_at", "size", "digest")}
    cacheable = bool(identity["id"] and identity["updated_at"] and identity["size"])
    if not force and cacheable:
        with PROBE_CACHE_LOCK:
            entry = _load("probes.json", {}).get(url, {})
        if entry.get("assetIdentity") == identity and entry.get("bundleIdentifier"):
            return entry
    info = probe_ipa(url, api_url)
    if asset.get("size") is not None and info["size"] != asset["size"]:
        raise ValueError("GitHub asset size differs from IPA response")
    if cacheable:
        with PROBE_CACHE_LOCK:
            cache = _load("probes.json", {})
            cache[url] = dict(info, assetIdentity=identity)
            _save("probes.json", cache)
    return info


def repo_of(app):
    """从版本记录反推目录键（用于失败时找回上一版数据）。"""
    for v in (app.get("versions") or []) + \
             [r for c in (app.get("releaseChannels") or []) for r in c.get("releases", [])]:
        src = v.get("source") or ""
        if repo := AUTHOR_FEED_IDENTITIES.get((src, app.get("bundleIdentifier"))):
            return repo
        if src == 'https://javrocket.top':
            return 'anonymousjav/AvPlayRelease'
        if src == "https://apps.altstore.io/":
            if app.get("bundleIdentifier", "").casefold() == "com.rileytestut.delta":
                return "rileytestut/Delta"
            return "altstoreio/AltStore"
        if src == 'https://yu9191.pages.dev/altsource.json':
            return 'ios151/One-releases'
        if src.startswith("https://github.com/"):
            parts = src[len("https://github.com/"):].split("/")
            if len(parts) >= 2:
                return "%s/%s" % (parts[0], parts[1])
    return None


def load_previous(path):
    """读入上一次生成的 apps.json，按仓库和 Bundle ID 索引。"""
    try:
        with open(path, encoding="utf-8") as f:
            prev = json.load(f)
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for a in prev.get("apps", []):
        repo = repo_of(a)
        bundle = a.get("bundleIdentifier")
        if repo and isinstance(bundle, str) and bundle:
            out[repo.casefold(), bundle.casefold()] = a
    return out


def previous_for(cfg, previous, claimed_bundles):
    repos = [cfg["repo"].casefold()]
    if cfg.get("previousRepo"):
        repos.append(cfg["previousRepo"].casefold())
    bundle = cfg.get("bundleIdentifier")
    for repo in repos:
        if bundle:
            if app := previous.get((repo, bundle.casefold())):
                return app
        else:
            candidates = [app for (prior_repo, prior_bundle), app in previous.items()
                          if prior_repo == repo and prior_bundle not in claimed_bundles.get(repo, ())]
            if len(candidates) > 1:
                candidates = [app for app in candidates if app.get("name") in (cfg["name"], cfg.get("previousName"))]
            if len(candidates) == 1:
                return candidates[0]
    return {}


# ---------- 组装 ----------
def notes_for(r):
    """发布说明；预发布会在开头补一行 GitHub 上的预发布标签。

    为什么只能写在说明里：SideStore 安装时会拿 `version` / `buildVersion` 跟
    **下载下来的 IPA 里的真实值逐字比对**（`VerifyAppOperation` 第 5 步
    `verifyDownloadedVersion`：buildVersion 和 version 任一不等就抛
    mismatchedBuildVersion / mismatchedVersion，直接中止安装）。
    而 Animeko 这类项目的预发布 IPA 里 `CFBundleShortVersionString` 只写基础版本
    （`6.2.0`），预发布序号藏在 `CFBundleVersion` 里（`6.2.0-alpha01` → `60201`）。
    所以 `version` 字段**必须**填探测到的 `6.2.0`，不能填 tag 上的 `6.2.0-alpha01`。
    想让人一眼看出是哪个预发布，就只剩「说明文字」这个位置了。
    """
    notes = clean_notes(r.get("body"))
    if not notes:
        # 有些上游发布时正文是空的（实测 venera-prime v2.4.0 的 body 就是 null），
        # 客户端里「版本说明」会渲染成一片空白，看着像我们生成的源有问题。
        # 补一句兜底，明确这是上游没写，而不是源坏了。
        notes = "上游未填写本版更新说明，可到项目发布页查看。"
    if not r.get("prerelease"):
        return notes
    tag = (r.get("tag_name") or "").strip().lstrip("vV")
    if not tag:
        return notes
    head = "🧪 预发布 %s（%s）" % (tag, (r.get("published_at") or "")[:10])
    return head + ("\n\n" + notes if notes else "")


def make_versions(picks, repo, bundle_id=None, reprobe=False, release_notes=None, excluded_bundles=(), note_config=None):
    """Probe all matching assets before selecting versions from the expected bundle."""
    def probe(pick):
        release, asset = pick
        api_url = ("https://api.github.com/repos/%s/releases/assets/%s" % (repo, asset["id"])
                   if asset.get("id") else None)
        try:
            if 'verifiedMetadata' in asset:
                return asset['verifiedMetadata']
            return probe_cached(asset["browser_download_url"], reprobe, asset=asset, api_url=api_url)
        except Exception as exc:  # noqa: BLE001
            print("   ! %s %s %s 探测失败：%r" %
                  (repo, release["tag_name"], asset["name"], exc), file=sys.stderr)
            return exc

    out, failed = [], {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(probe, picks))
    for (r, a), m in zip(picks, results):
        if isinstance(m, Exception):
            failed[a["browser_download_url"]] = m
            continue
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,2}", m["minOSVersion"]):
            failed[a["browser_download_url"]] = InvalidIPA("Invalid minimum iOS version")
            print("   ! %s %s 最低系统字段无效" % (repo, a["name"]), file=sys.stderr)
            continue
        if any(a.get(key, m[field]) != m[field] for key, field in (
                ("expectedVersion", "version"), ("expectedBuild", "buildVersion"))):
            failed[a["browser_download_url"]] = InvalidIPA("Version or build mismatch")
            print("   ! %s %s 包内版本或构建号与官方下载地址不一致" % (repo, a["name"]), file=sys.stderr)
            continue
        if bundle_id is None:
            if m["bundleIdentifier"].casefold() in excluded_bundles:
                continue
            bundle_id = m["bundleIdentifier"]
        elif m["bundleIdentifier"] != bundle_id:
            failed[a["browser_download_url"]] = InvalidIPA("Bundle ID mismatch")
            print("   ! %s %s %s bundleId 不一致，已丢弃" %
                  (repo, r["tag_name"], a["name"]), file=sys.stderr)
            continue
        initial = r["published_at"]
        uploaded = a.get("created_at") or a.get("updated_at")
        effective = max(initial, uploaded or initial)
        tag = r["tag_name"]
        prerelease = bool(r.get("prerelease") or re.search(
            r"(?:^|[-_.])(?:pre-release|nightly|beta|alpha|preview|rc)(?=$|[-_.0-9])", tag, re.I
        ) or re.search(r"(?:^|[-_.0-9])(?:nightly|alpha|beta|preview|rc|b)(?=$|[-_.0-9])",
                          m["version"].partition("+")[0], re.I))
        version = {
            "version": m["version"],
            "date": effective[:10],
            "publishedAt": effective,
            "releasePublishedAt": initial,
            "prerelease": prerelease,
            "buildVersion": m["buildVersion"],
            "buildNumber": m["buildVersion"],
            "localizedDescription": notes_for(dict(
                r, prerelease=prerelease, published_at=effective,
                body=r.get("body") if release_notes is None else release_notes,
            )),
            "downloadURL": a["browser_download_url"],
            "size": m["size"],
            "minOSVersion": m["minOSVersion"],
            "releaseTag": r["tag_name"],
            "source": r.get('source') or "https://github.com/%s/releases/tag/%s" % (repo, r["tag_name"]),
        }
        if uploaded:
            version["assetUploadedAt"] = uploaded
        if (asset_id := a.get("id")) is not None:
            version["assetID"] = str(asset_id)
        if re.fullmatch(r"sha256:[a-f0-9]{64}", a.get("digest") or ""):
            version["assetDigest"] = a["digest"]
        if date := explicit_build_date(r, a):
            version["buildDate"] = date
        if note_config:
            version = with_release_note_prefix(version, note_config, r.get("body"))
        out.append(version)
    return out, bundle_id, failed


def release_identity(v):
    return v.get("assetDigest") or tuple(v.get(k) for k in (
        "version", "buildVersion", "downloadURL", "releaseTag", "size"
    ))


CALENDAR = r"(20\d{2})[-.]?(\d{2})[-.]?(\d{2})"
DATED_VERSION = re.compile(r"v?" + CALENDAR + r"(?:[T.]?(\d{2})(\d{2})(\d{2})?)?", re.I)
DATED_PREFIX = re.compile(r"v?" + CALENDAR + r"(?=$|[.+-])", re.I)
DATED_NIGHTLY = re.compile(r"nightly[.-]" + CALENDAR + r"(?:\.(\d{2})(\d{2}))?(?!\d)", re.I)
VERSION = re.compile(r"v?(\d+(?:\.\d+)*)([^+]*)(?:\+[\da-z.-]+)?", re.I)
PREVIEW = re.compile(r"-?(alpha|beta|preview|dev|rc|a|b)(?:[.-]?(\d+(?:\.\d+)*))?", re.I)
PREVIEW_ORDER = {"dev": 0, "a": 1, "alpha": 1, "b": 2, "beta": 2, "preview": 2, "rc": 3}


def calendar_date(match):
    if match:
        try:
            return datetime.date(*map(int, match.groups()[:3])).isoformat()
        except ValueError:
            pass
    return ""


def embedded_build_date(text):
    # 部分 nightly 在包内版本附带 HHMM；普通日期后的小数段可能只是 CI run number。
    match = DATED_VERSION.fullmatch(text) or DATED_NIGHTLY.search(text)
    if match:
        day = calendar_date(match)
        if day and match[4] is not None:
            try:
                clock = datetime.time(*(int(part or 0) for part in match.groups()[3:]))
                return day + "T" + clock.isoformat()
            except ValueError:
                pass
        return day
    return calendar_date(DATED_PREFIX.match(text)) or calendar_date(
        re.match(r"v?\d+(?:\.\d+)*-" + CALENDAR + r"(?!\d)", text, re.I)
    )


def declared_build_date(release):
    return calendar_date(re.search(r"^\s*(?:[-*] )?(?:Build Date|Built at \(UTC date\)):\s*`?"
                                   + CALENDAR + r"(?!\d)", release.get("body") or "", re.I | re.M))


def cached_release_body(release, cfg):
    if "releaseNotes" not in cfg:
        body = release.get("body") or ""
        clipped = body[:2000]
        # Preserve only matched upstream evidence past the cache boundary, not
        # the whole changelog. This keeps refreshed and cached summaries equal.
        present = release_note_disclosures(clipped, cfg)
        for line in release_note_disclosures(body, cfg):
            if line not in present:
                clipped += "\n- " + line
        if cfg.get("moviePilotManualLegacyNote"):
            for row in moviepilot_legacy_rows(body):
                if row not in moviepilot_legacy_rows(clipped):
                    clipped += "\n" + row
        return clipped
    # 本地版本说明不引用上游正文，缓存只需保留选版使用的明确构建日期。
    date = declared_build_date(release)
    return f"Build Date: {date}" if date else ""


def explicit_build_date(release, asset):
    # 只取上游明标构建日期的字段，或明确标注日期的 nightly 标签、附件名。
    named = re.search(r"(?:^|[-_.])(?:nightly|pre)[-_.]" + CALENDAR + r"(?!\d)", asset["name"], re.I)
    tagged = re.fullmatch(r"nightly[-_.]" + CALENDAR, release.get("tag_name") or "", re.I)
    return declared_build_date(release) or calendar_date(named) or calendar_date(tagged)


def build_date(v):
    return (embedded_build_date(v.get("version") or "")
            or embedded_build_date(v.get("buildVersion") or "") or v.get("buildDate") or "")


def numeric_key(text):
    parts = [int(part) for part in text.split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def version_key(text):
    text = text or ""
    if DATED_VERSION.fullmatch(text) or DATED_PREFIX.match(text):
        return None
    match = VERSION.fullmatch(text)
    if not match:
        return None
    core, suffix = match.groups()
    if not suffix or embedded_build_date(text):
        return numeric_key(core), 4, ()
    if preview := PREVIEW.fullmatch(suffix):
        return numeric_key(core), PREVIEW_ORDER[preview[1].lower()], numeric_key(preview[2] or "0")
    return None


def merge_by_build_date(groups, dates, priority):
    """Compare available builds by date while preserving each group's numeric order."""
    queues = [iter(group) for group in groups if group]
    heads = {i: next(queue) for i, queue in enumerate(queues)}
    result = []
    while heads:
        # Previous catalog order (or initial discovery order) resolves missing evidence.
        indexes = sorted(heads, key=lambda i: priority[id(heads[i])])
        stamps = {i: dates[id(heads[i])] for i in indexes}
        first = indexes[0]
        if stamps[first]:
            day = max(stamp[:10] for stamp in stamps.values())
            matches = [i for i in indexes if stamps[i][:10] == day]
            first = matches[0]
            if len(stamps[first]) > 10:
                first = max(matches, key=stamps.__getitem__)
        result.append(heads[first])
        successor = next(queues[first], None)
        if successor is None:
            del heads[first]
        else:
            heads[first] = successor
    return result


def sort_builds(versions, dates, priority):
    builds, other_builds = {}, []
    for v in versions:
        build = v.get("buildVersion") or ""
        if (re.fullmatch(r"\d+(?:\.\d+)*", build)
                and not DATED_VERSION.fullmatch(build) and not DATED_PREFIX.match(build)):
            builds.setdefault(numeric_key(build), []).append(v)
        else:
            other_builds.append(v)
    ordered = [v for build in sorted(builds, reverse=True)
               for v in merge_by_build_date([[v] for v in builds[build]], dates, priority)]
    return merge_by_build_date([ordered] + [[v] for v in other_builds], dates, priority)


def sort_versions(vs):
    """Rank by verified version/build. Input order breaks ties without build evidence."""
    priority = {id(v): i for i, v in enumerate(vs)}
    dates = {id(v): build_date(v) for v in vs}
    groups, opaque_groups = {}, {}
    for v in vs:
        label = v.get("version")
        key = version_key(label)
        if key is None:
            opaque_groups.setdefault(label, []).append(v)
        else:
            groups.setdefault(key, []).append(v)
    ranked = [v for key in sorted(groups, reverse=True) for v in sort_builds(groups[key], dates, priority)]
    # Identical opaque labels can still have comparable builds. Different labels use dates.
    opaque = [sort_builds(group, dates, priority) for group in opaque_groups.values()]
    return merge_by_build_date([ranked] + opaque, dates, priority)


def prefer_previous(versions, previous):
    indexes = {release_identity(v): i for i, v in enumerate(previous)}
    return sorted(versions, key=lambda v: indexes.get(release_identity(v), len(indexes)))


def release_tag_matches(cfg, tag):
    pattern = cfg.get("releaseTagPattern")
    return pattern is None or re.fullmatch(pattern, tag or "") is not None


def collect(rels, cfg):
    """Gather eligible IPA assets without applying the output's history limit."""
    beta_tags = cfg.get("prereleaseTags", ())
    return [(dict(r, prerelease=True) if r.get("tag_name") in beta_tags else r, a)
            for r in sorted(rels, key=lambda r: r.get("published_at") or "", reverse=True)
            if not r.get("draft") and r.get("published_at") and release_tag_matches(cfg, r.get("tag_name", ""))
            for a in r.get("assets", [])
            if a.get("state") in (None, "uploaded") and a.get("browser_download_url")
            and a["name"].lower().endswith(".ipa") and cfg["asset"](a["name"])]


def without_superseded_numbered_betas(versions):
    """VeneraX: remove a numbered beta only when a verified same-family final supersedes it.

    Keep the real Info.plist version/build in all output fields. A newer
    unrelated beta, a higher-build beta, or a beta with a lower OS floor
    must not be discarded merely because a final exists.
    """
    finals = {}
    for v in versions:
        if (v.get("prerelease") is False
                and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", v.get("releaseTag") or "")
                and v.get("version") == v["releaseTag"][1:]
                and re.fullmatch(r"[0-9]+", v.get("buildVersion") or "")):
            finals.setdefault(v["version"], []).append(v)

    def superseded(v):
        tag = re.fullmatch(r"v([0-9]+\.[0-9]+\.[0-9]+)-beta\.([0-9]+)", v.get("releaseTag") or "")
        if (v.get("prerelease") is not True or not tag
                or v.get("version") != f"{tag[1]}.{tag[2]}"
                or not re.fullmatch(r"[0-9]+", v.get("buildVersion") or "")):
            return False
        return any(int(final["buildVersion"]) > int(v["buildVersion"])
                   and numeric_key(final["minOSVersion"]) <= numeric_key(v["minOSVersion"])
                   for final in finals.get(tag[1], ()))

    return [v for v in versions if not superseded(v)]


def ranked_versions(versions, previous, cfg=None):
    if cfg and cfg.get("supersedeNumberedBetas"):
        versions = without_superseded_numbered_betas(versions)
    # Prefer an already-published URL when multiple assets contain identical bytes.
    known_urls = {v["downloadURL"] for v in previous}
    ordered = sorted(versions, key=lambda v: v["downloadURL"] not in known_urls)
    known_content = {v["assetDigest"]: v for v in previous if v.get("assetDigest")}
    unique = {}
    for v in ordered:
        key = release_identity(v)
        prior = known_content.get(key)
        if prior and prior.get("assetUploadedAt") and (
                v.get("assetUploadedAt"), v.get("date")) != (prior["assetUploadedAt"], prior["date"]):
            v = dict(v, assetUploadedAt=prior["assetUploadedAt"], date=prior["date"],
                     publishedAt=prior["publishedAt"])
        unique.setdefault(key, v)
    # A new digest and upload timestamp distinguish a real rebuild from edited release notes.
    ordered = sorted(unique.values(), key=lambda v: v.get("assetUploadedAt", ""), reverse=True)
    ranked = sort_versions(prefer_previous(ordered, previous))
    rebuild_groups = {}
    for index, v in enumerate(ranked):
        if v.get("assetDigest") and v.get("assetUploadedAt"):
            rebuild_groups.setdefault((v["version"], v["buildVersion"]), []).append(index)
    for indexes in rebuild_groups.values():
        if len(indexes) < 2:
            continue
        tied = [ranked[i] for i in indexes]
        dates = [build_date(v) for v in tied]
        if any(dates) and not all(dates):
            continue  # upload time alone cannot outrank an explicit build date
        tied.sort(key=lambda v: (build_date(v), v["assetUploadedAt"]), reverse=True)
        for index, version in zip(indexes, tied):
            ranked[index] = version
    return ranked


def unavailable(error):
    return isinstance(error, InvalidIPA) or (isinstance(error, urllib.error.HTTPError) and error.code in (404, 410))



def client_version_id(version):
    """AltStore Classic's per-app identity (not a byte or package identity)."""
    build = version.get("buildVersion")
    return f"{version.get('version')}|{'nil' if build is None else build}"


def unique_client_versions(ranked):
    """Keep the highest-ranked verified candidate per client version identity."""
    unique = {}
    for version in ranked:
        unique.setdefault(client_version_id(version), version)
    return list(unique.values())


def selected_previous_asset(version, cfg):
    if not cfg or not cfg.get("strictAssetSelection"):
        return True
    filename = urllib.parse.unquote(urllib.parse.urlsplit(version["downloadURL"]).path.rsplit("/", 1)[-1])
    return cfg["asset"](filename)


def restore_previous(previous, current, failed, bundle_id, cfg=None):
    """Carry a verified incumbent/compatibility package only if still plausible."""
    if not bundle_id or previous.get("bundleIdentifier", "").casefold() != bundle_id.casefold():
        return []
    urls = {v["downloadURL"] for v in current}
    digests = {v["assetDigest"] for v in current if v.get("assetDigest")}
    preview_ids = {release_identity(v) for c in previous.get("releaseChannels", [])
                   if c["track"] != "stable" for v in c["releases"]}
    restored = []
    for prior in previous.get("versions", []):
        url = prior["downloadURL"]
        if (url in urls or prior.get("assetDigest") in digests or unavailable(failed.get(url))
                or not release_tag_matches(cfg or {}, prior.get("releaseTag"))
                or not selected_previous_asset(prior, cfg)):
            continue
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,2}", prior["minOSVersion"]):
            continue
        floor = numeric_key(prior["minOSVersion"])
        compatible = [v for v in (*current, *restored) if numeric_key(v["minOSVersion"]) <= floor]
        comparison = ranked_versions([*compatible, prior], previous["versions"], cfg)
        if comparison[0]["downloadURL"] != url:
            continue
        if url not in failed:
            try:
                delta_official = url.startswith(DELTA_CDN)
                digest = prior.get("assetDigest", "")
                if cfg and cfg.get("authorFeed") and re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
                    info, _ = verified_author_payload(url, prior["size"], digest=digest[7:])
                elif delta_official and re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
                    info = verify_catalog_ipa(url, prior["size"], digest[7:], False, max_size=DELTA_MAX_IPA)
                else:
                    info = probe_cached(url)
                if ((info["bundleIdentifier"], info["version"], info["buildVersion"], info["minOSVersion"]) != (
                        bundle_id, prior["version"], prior["buildVersion"], prior["minOSVersion"])
                        or (delta_official and info["size"] != prior["size"])):
                    failed[url] = InvalidIPA("Previously published URL now serves a different package")
                    continue
            except Exception as exc:  # noqa: BLE001
                failed[url] = exc
                if unavailable(exc):
                    continue
        restored.append(dict(prior, prerelease=prior.get("prerelease", release_identity(prior) in preview_ids)))
    return restored

def build(per_app=1, refresh=False, reprobe=False, prev_path=None):
    updates = {}
    token = RELEASE_UPDATES.set(updates)
    try:
        result = build_catalog(per_app, refresh, reprobe, prev_path)
        if updates:
            cache = _load("releases.json", {})
            cache.update(updates)
            _save("releases.json", cache)
        return result
    finally:
        RELEASE_UPDATES.reset(token)


def build_catalog(per_app, refresh, reprobe, prev_path):
    apps, carried = [], []
    prev = load_previous(prev_path) if prev_path else {}
    claimed_bundles = {}
    for cfg in APPS:
        if bundle := cfg.get("bundleIdentifier"):
            for repo in (cfg["repo"], cfg.get("previousRepo")):
                if repo:
                    claimed_bundles.setdefault(repo.casefold(), set()).add(bundle.casefold())
    histories = [previous_for(cfg, prev, claimed_bundles) for cfg in APPS]
    refresh_repos = {cfg["repo"].casefold() for cfg, previous in zip(APPS, histories)
                     if previous.get("downloadUnavailable") or cfg.get("downloadUnavailable")}
    release_lists = {}
    official_feeds = {}

    def discover(repo):
        key = repo.casefold()
        if key not in release_lists:
            try:
                release_lists[key] = get_releases(repo, refresh or key in refresh_repos)
            except Exception as exc:  # noqa: BLE001
                release_lists[key] = exc
        result = release_lists[key]
        if isinstance(result, Exception):
            raise result
        return result

    for cfg, previous in zip(APPS, histories):
        repo = cfg["repo"]
        if previous and ("sourceGroup" in cfg or "sourceGroup" in previous):
            previous = dict(previous)
            previous.pop("sourceGroup", None)
            if "sourceGroup" in cfg:
                previous["sourceGroup"] = cfg["sourceGroup"]
        known_unavailable = previous.get("downloadUnavailable") or cfg.get("downloadUnavailable")
        official_failures = {}
        try:
            if (official_url := cfg.get("altSourceURL")) == "https://apps.altstore.io/":
                try:
                    if official_url not in official_feeds:
                        official_feeds[official_url] = json.loads(fetch(official_url)[0])
                    rels = altstore_releases(cfg, per_app, reprobe, official_failures,
                                             feed=official_feeds[official_url])
                except Exception as exc:  # noqa: BLE001
                    print(f"   ! AltStore 官方订阅暂不可读：{exc!r}", file=sys.stderr)
                    rels = []
                if not rels:
                    rels = discover(repo)
            elif cfg.get("authorFeed"):
                rels = author_releases(cfg, official_failures, reprobe=reprobe)
            elif cfg.get('altSourceURL'):
                rels = one_releases(cfg, official_failures, reprobe=reprobe)
            elif cfg.get('homepage'):
                rels = avplay_releases(cfg['homepage'])
            else:
                rels = discover(repo)
        except Exception as e:  # noqa: BLE001
            # 抓不到 Release（限流/断网）时绝不丢应用：沿用上一次生成的条目
            if previous:
                if any(not selected_previous_asset(v, cfg) for v in previous.get("versions", [])):
                    raise ValueError(f"{cfg['name']}: no verified selected IPA; cannot carry excluded variant") from e
                url = previous.get("downloadURL")
                if isinstance(official_failures.get(url), InvalidIPA):
                    raise ValueError(f"{cfg['name']} ({repo}): {url}: {official_failures[url]}; no verified replacement") from e
                status = known_unavailable
                if status:
                    previous = dict(previous, downloadUnavailable=status,
                                    localizedDescription=f"{status}\n\n{cfg['description']}")
                apps.append(previous)
                carried.append(cfg["name"])
                print("  ↺ %-9s 抓取失败（%s），沿用上一次的数据" % (cfg["name"], type(e).__name__))
            else:
                print("  ✗ %-9s 抓取失败且无历史数据，跳过：%r" % (cfg["name"], e), file=sys.stderr)
            continue

        prior = previous.get("versions", [])
        picks = [(r, a) for r, a in collect(rels, cfg)
                 if not unavailable(official_failures.get(a["browser_download_url"]))]
        excluded_bundles = claimed_bundles.get(repo.casefold(), ())
        versions, bundle_id, failed = make_versions(
            picks, repo, bundle_id=cfg.get("bundleIdentifier") or previous.get("bundleIdentifier"),
            reprobe=reprobe or bool(known_unavailable), release_notes=cfg.get("releaseNotes"),
            excluded_bundles=excluded_bundles, note_config=cfg,
        )
        failed.update(official_failures)
        compat_tag = cfg.get("compatTag")
        keep_tags = {compat_tag} if compat_tag else set()
        history_prefix = f"https://github.com/{repo}/releases/tag/".casefold()
        if prior:
            head_floor = numeric_key(prior[0]["minOSVersion"])
            keep_tags.update(v["releaseTag"] for v in prior[1:]
                             if v.get("source", "").casefold().startswith(history_prefix)
                             and v.get("releaseTag") and numeric_key(v["minOSVersion"]) < head_floor)
        for tag in sorted(keep_tags - {v["releaseTag"] for v in versions}):
            if not release_tag_matches(cfg, tag):
                continue
            try:
                encoded = urllib.parse.quote(tag, safe="")
                release = gh_json(f"https://api.github.com/repos/{repo}/releases/tags/{encoded}")
                compat, bundle_id, compat_failed = make_versions(
                    collect([release], cfg), repo, bundle_id, reprobe or bool(known_unavailable),
                    release_notes=cfg.get("releaseNotes"), excluded_bundles=excluded_bundles, note_config=cfg,
                )
                failed.update({url: exc for url, exc in compat_failed.items() if not unavailable(failed.get(url))})
                versions.extend(compat)
            except Exception as exc:  # noqa: BLE001
                print("   ! %s %s 兼容版本抓取失败：%r" % (repo, tag, exc), file=sys.stderr)
        restored = ([] if known_unavailable
                    else restore_previous(previous, versions, failed, bundle_id, cfg))
        if restored:
            carried.append(cfg["name"])
            print("  ↺ %s 保留已核验版本：%s" % (cfg["name"], [v["buildVersion"] for v in restored]))
        ranked = unique_client_versions(ranked_versions(versions + restored, prior, cfg))
        if not ranked:
            if any(not selected_previous_asset(v, cfg) for v in prior):
                raise ValueError(f"{cfg['name']}: no verified selected IPA; cannot carry excluded variant")
            if prior and isinstance(failed.get(prior[0]["downloadURL"]), InvalidIPA):
                url = prior[0]["downloadURL"]
                raise ValueError(f"{cfg['name']} ({repo}): {url}: {failed[url]}; no verified replacement")
            if previous and prior:
                status = known_unavailable or "未找到可用的同应用 IPA。当前已记录的下载已失效。"
                apps.append(dict(previous, downloadUnavailable=status,
                                 localizedDescription=f"{status}\n\n{cfg['description']}"))
                carried.append(cfg["name"])
            print("  ↺ %s 没有可核验的匹配 IPA" % cfg["name"], file=sys.stderr)
            continue

        if cfg.get("singleInstallVersion"):
            # Explicit variant policy: no older automatic compatibility row.
            flat_versions = ranked[:1]
        else:
            flat_versions = ranked[:per_app]
            min_os = numeric_key(flat_versions[-1]["minOSVersion"])
            for version in ranked[per_app:]:
                floor = numeric_key(version["minOSVersion"])
                if floor < min_os or (compat_tag == version["releaseTag"]
                                     and not any(v["releaseTag"] == compat_tag for v in flat_versions)):
                    flat_versions.append(version)
                    min_os = min(min_os, floor)
        flat_versions = [with_release_note_prefix(v, cfg) for v in flat_versions]
        flat_versions = [with_moviepilot_legacy_note(v, cfg, rels, reprobe) for v in flat_versions]
        latest = flat_versions[0]
        # The stable track is the client's default route. Preview status is carried by
        # the release and notes; Beta on and off resolve to the same compatible list.
        channels = [{"track": "stable", "releases": flat_versions}]
        is_beta_head = latest["prerelease"]

        icon = (cfg.get("iconURL")
                or ("https://raw.githubusercontent.com/%s/%s/%s" % (repo, latest["releaseTag"], cfg["icon"])
                    if cfg.get("icon") else "https://github.com/%s.png?size=460" % repo.split("/")[0]))
        if (cfg.get("icon") or cfg.get("iconURL")) and not icon_url_ok(icon):
            icon = "https://github.com/%s.png?size=460" % repo.split("/")[0]
            print("   ~ %s 图标回退为仓库头像" % repo, file=sys.stderr)

        app = {
            "name": cfg["name"],
            "bundleIdentifier": bundle_id,
            "developerName": cfg["developerName"],
            "subtitle": cfg["subtitle"],
            "localizedDescription": cfg["description"],
            "iconURL": icon,
            "tintColor": cfg["tintColor"],
            "category": cfg["category"],
            "appPermissions": cfg.get("appPermissions", {"entitlements": [], "privacy": {}}),
            # v2 源格式：稳定 / 测试双轨道（SideStore 读这里）
            "releaseChannels": channels,
            # LiveContainer 等只读扁平列表的客户端走这里；
            # 含测试版，因为 LiveContainer 没有开关可以打开它们
            "versions": flat_versions,
            "version": latest["version"],
            "versionDate": latest["date"],
            "versionDescription": latest["localizedDescription"],
            "downloadURL": latest["downloadURL"],
            "size": latest["size"],
            "minOSVersion": latest["minOSVersion"],
        }
        if "sourceGroup" in cfg:
            app["sourceGroup"] = cfg["sourceGroup"]
        if is_beta_head:
            # 纯展示用的角标（LiveContainer 会渲染成橙色 BETA）。
            # SideStore 只在「既无 releaseChannels 又无扁平 versions」的兜底分支读这个键，
            # 我们两条都有，所以对它没有任何影响。
            app["beta"] = True

        if cfg.get("screenshots"):
            app["screenshots"] = cfg["screenshots"]
        if cfg.get("installNotes"):
            app["installNotes"] = cfg["installNotes"]
            app["installNotesSource"] = cfg["installNotesSource"]

        apps.append(app)
        print("  ✓ %-10s %-24s %s (%s) minOS %s%s"
              % (cfg["name"], bundle_id, latest["version"], latest["buildVersion"],
                 latest["minOSVersion"], " 预发布" if is_beta_head else ""))
        print("      扁平 versions（LiveContainer 只认这个，取第 1 条）：%s%s"
              % ([v["version"] for v in flat_versions],
                 "  ← 首条是测试版，会打 BETA 角标" if is_beta_head else ""))

    featured_apps = [app["bundleIdentifier"] for app in apps[:2]]
    apps.sort(key=lambda app: app["name"].casefold())

    src = dict(SOURCE)
    src["apps"] = apps
    if len(apps) > len(BASE_APPS):
        src["description"] = (
            f"收录 {len(apps)} 款 iOS 应用。IPA 来自各项目发布地址，按条目标明版本与最低系统。"
        )
    if not apps:
        # 一个都没生成（首次运行且全网失败）：交给入口判失败，别写出半成品
        src["featuredApps"] = []
        src["news"] = []
        return src, carried

    src["iconURL"] = SOURCE["iconURL"]
    src["featuredApps"] = featured_apps
    src["news"] = [{
        "title": "源已建立",
        "identifier": "source-created",
        "caption": "收录 %d 款应用，IPA 直连各项目发布地址。" % len(apps),
        "date": max(a["versionDate"] for a in apps),
        "tintColor": SOURCE["tintColor"],
        "notify": False,
    }]
    return src, carried


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--out", default=os.path.join(here, "..", "apps.json"))
    ap.add_argument("--versions", type=int, default=1, help="默认保留几个最新版本（另保留低系统兼容版）")
    ap.add_argument("--refresh", action="store_true",
                    help="忽略 cache/ 里的 Release 列表，重新调 GitHub API 抓取")
    ap.add_argument("--reprobe", action="store_true",
                    help="连 IPA 元数据也重新探测（默认仅复用资产身份一致的缓存）")
    ap.add_argument("--no-probe-icons", action="store_true", help="跳过图标可达性检查")
    args = ap.parse_args()
    if args.versions < 1:
        ap.error("--versions must be at least 1")

    if args.no_probe_icons:
        globals()["icon_url_ok"] = lambda url, tries=2: True

    out = os.path.abspath(args.out)
    source, carried = build(args.versions, args.refresh, args.reprobe, prev_path=out)

    # 原子写入：避免异常中断留下半截 apps.json 被提交
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(source, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, out)

    n_stable = sum(len(c["releases"]) for a in source["apps"] for c in a["releaseChannels"]
                   if c["track"] == "stable")
    n_beta = sum(len(c["releases"]) for a in source["apps"] for c in a["releaseChannels"]
                 if c["track"] == "nightly")
    print("\n已生成 %s（%d 个 app；稳定 %d 条 / 测试 %d 条；%.1f KB）"
          % (out, len(source["apps"]), n_stable, n_beta, os.path.getsize(out) / 1024.0))
    if carried:
        print("沿用上一次数据的应用：%s" % "、".join(carried))
    if not source["apps"]:
        print("!! 一个应用都没生成，判定为失败", file=sys.stderr)
        sys.exit(1)

