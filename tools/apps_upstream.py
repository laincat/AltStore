# -*- coding: utf-8 -*-
"""补充应用的上游配置：每个条目只依赖自己的 GitHub repo，不依赖第三方聚合源。

字段说明：
  asset        —— 从该 repo 的 Release 资产名归纳，数字段通配以跟随版本更新
  iconURL      —— 上游仓库自有图标；无合格图标时回退到 owner 头像（build_source 默认）
  screenshots  —— 上游仓库自有截图，逐条实测 200 后才写入；拿不到就不填
  installNotes —— 从上游公开资料核对的签名/JIT/Bundle ID 约束，附证据链接
  appPermissions —— 已核实的权限声明；默认空
  releaseNotes —— 可选的本地版本说明，替代上游正文展示
  sourceGroup  —— 可选的浏览分源；与客户端显示的 category 独立
  releaseTagPattern —— 可选的发行标签全匹配规则，用于同名 IPA 的不同轨道
"""
import re


def apollo_asset(name):
    # 4.2.1 起原 GLASS 包改用无后缀的文件名。更早的无后缀包是另一种构建。
    match = re.fullmatch(r'Apollo-Reborn-([0-9]+(?:\.[0-9]+)*)(-GLASS)?\.ipa', name)
    if not match:
        return False
    version = tuple(map(int, match[1].split('.')))
    return match[2] == ('-GLASS' if version < (4, 2, 1) else None)


UPSTREAM_APPS = [
    {
        "bundleIdentifier": 'com.rileytestut.AltStore',
        "repo": 'altstoreio/AltStore',
        "altSourceURL": "https://apps.altstore.io/",
        "asset": lambda n: re.fullmatch(r'(?:(?:AltStore_Classic_Notarized_)[0-9A-Za-z._+-]+|[0-9]+(?:_[0-9]+){1,2})\.ipa', n) is not None,
        "name": 'AltStore',
        "developerName": 'altstoreio',
        "subtitle": '实用工具 · 上游 altstoreio',
        "category": 'utilities',
        "tintColor": '#CFA94A',
        "installNotes": '官方上游（altstoreio/AltStore），Bundle ID com.rileytestut.AltStore 属实，与已安装的官方 AltStore 同 ID。上游说明它是普通沙盒 App，不需特殊 entitlements。若设备上已装官方 AltStore，本条目会覆盖同一 ID。',
        "installNotesSource": 'https://github.com/altstoreio/AltStore#minimum-project-requirements',
        "description": (
            'AltStore is an iOS application that allows you to sideload other apps (.ipa files) onto your iOS device with just your Apple ID.…'
            "\n\n上游项目：https://github.com/altstoreio/AltStore"
            "\nIPA 来自 AltStore Classic 官方订阅或 GitHub Release。"
        ),
    },
    {
        "bundleIdentifier": 'com.christianselig.Apollo',
        "repo": 'Apollo-Reborn/Apollo-Reborn',
        "asset": apollo_asset,
        "name": 'Apollo Reborn',
        "developerName": 'Apollo-Reborn',
        "subtitle": '影音娱乐 · 上游 Apollo-Reborn',
        "category": 'entertainment',
        "tintColor": '#B655CE',
        "iconURL": 'https://raw.githubusercontent.com/Apollo-Reborn/Apollo-Reborn/main/Resources/apollo-reborn-options-icon.png',
        "screenshots": ['https://raw.githubusercontent.com/Apollo-Reborn/Apollo-Reborn/main/Resources/ApolloRebornPreviewBanner.jpg', 'https://raw.githubusercontent.com/Apollo-Reborn/Apollo-Reborn/main/Resources/screenshots/banned-profile-ui/compact-card.png', 'https://raw.githubusercontent.com/Apollo-Reborn/Apollo-Reborn/main/Resources/screenshots/banned-profile-ui/long-press-peek.png'],
        "installNotes": '本源提供含扩展的 Apollo Reborn，4.2.1 起原 GLASS 包沿用标准版文件名。主应用沿用 com.christianselig.Apollo。4.2.1 含 7 个扩展，全部保留时连同主应用共需 8 个 App ID。免费 Apple ID 每 7 天可注册 10 个 App ID，名额不足时可从上游另选只需 1 个 App ID 的 No Extensions 版。Reddit API Key 和推送权限要求见上游说明。',
        "installNotesSource": 'https://github.com/Apollo-Reborn/Apollo-Reborn#which-build-should-i-install',
        "description": (
            'iOS tweak for Apollo for Reddit app that lets you continue using Apollo with your own API keys after its shutdown in June 2023. The tweak also unlocks several Ultra features and includes several enhancements and fixes'
            "\n\n上游项目：https://github.com/Apollo-Reborn/Apollo-Reborn"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'wiki.qaq.Asspp',
        "repo": 'Lakr233/Asspp',
        "asset": lambda n: re.match('^Asspp\\.ipa$', n) is not None,
        "name": 'Asspp',
        "developerName": 'Lakr233',
        "subtitle": '实用工具 · 上游 Lakr233',
        "category": 'utilities',
        "tintColor": '#D043B2',
        "iconURL": 'https://raw.githubusercontent.com/Lakr233/Asspp/main/Asspp/App/AppIcon.icon/Assets/pineapple.png',
        "screenshots": ['https://raw.githubusercontent.com/Lakr233/Asspp/main/Resources/Screenshots/Apptisan_Asspp.png'],
        "description": (
            'The Ultimate Multi-Region App Store Manager'
            "\n\n上游项目：https://github.com/Lakr233/Asspp"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.thebcd69.bcd',
        "repo": 'thebcd69/bcd-games',
        "prereleaseTags": {"v0.1.1014"},  # upstream release title explicitly labels it beta
        "asset": lambda n: re.match('^BCD\\.ipa$', n) is not None,
        "name": 'BCD',
        "developerName": 'thebcd69',
        "subtitle": '影音娱乐 · 上游 thebcd69',
        "category": 'entertainment',
        "tintColor": '#32D2CD',
        "iconURL": 'https://raw.githubusercontent.com/thebcd69/bcd-games/main/assets/readme/icon.png',
        "screenshots": ['https://raw.githubusercontent.com/thebcd69/bcd-games/main/assets/readme/4937d84c7571.jpg', 'https://raw.githubusercontent.com/thebcd69/bcd-games/main/assets/readme/4be504c431c8.jpg', 'https://raw.githubusercontent.com/thebcd69/bcd-games/main/assets/readme/908d936c7497.jpg'],
        "installNotes": '需 JIT。免费 Apple ID 同时只能保持 3 个侧载 App；上游给出的组合是 LiveContainer + StikDebug 提供 JIT + GetMoreRam 提供 Increased Memory Limit entitlement，再把 BCD 放进 LiveContainer 运行。',
        "installNotesSource": 'https://github.com/thebcd69/bcd-games',
        "description": (
            'A fast, controller-friendly launcher with Steam, GOG and Epic Games built in'
            "\n\n上游项目：https://github.com/thebcd69/bcd-games"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.ahmedbafkir.dlipa',
        "repo": 'AhmedBafkir/DLiPA',
        "asset": lambda n: re.match('^DLiPA_v[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'DLiPA',
        "developerName": 'AhmedBafkir',
        "subtitle": '实用工具 · 上游 AhmedBafkir',
        "category": 'utilities',
        "tintColor": '#44CFAA',
        "iconURL": 'https://raw.githubusercontent.com/AhmedBafkir/DLiPA/main/images/icon.png',
        "screenshots": ['https://raw.githubusercontent.com/AhmedBafkir/DLiPA/main/images/1.PNG', 'https://raw.githubusercontent.com/AhmedBafkir/DLiPA/main/images/2.PNG', 'https://raw.githubusercontent.com/AhmedBafkir/DLiPA/main/images/3.PNG'],
        "description": (
            'An iOS app inspired by the ipatool project. It allows users to download, install, and share App Store applications using their Apple ID, with support for downloading older versions — no jailbreak required'
            "\n\n上游项目：https://github.com/AhmedBafkir/DLiPA"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.naine.doer',
        "repo": 'moliango/doer',
        "asset": lambda n: re.match('^doer\\-unsigned\\.ipa$', n) is not None,
        "name": 'Doer',
        "developerName": 'moliango',
        "subtitle": '实用工具 · 上游 moliango',
        "category": 'utilities',
        "tintColor": '#3D4FC2',
        "iconURL": 'https://raw.githubusercontent.com/moliango/doer/main/Doer/AppIcon.icon/Assets/DoerIcon.png',
        "description": (
            'Doer follows a thin ViewController / fat ViewModel pattern with iOS 15-compatible observation. Since the project sets SWIFTDEFAULTACTORISOLATION = MainActor, all UI-adjacent code runs on the main actor by default'
            "\n\n上游项目：https://github.com/moliango/doer"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'me.oatmealdome.DolphiniOS-njb-patreon-beta',
        "repo": 'OatmealDome/dolphin-ios',
        "asset": lambda n: re.match('^Non\\-Jailbroken\\.ipa$', n) is not None,
        # 该 repo 的 release 全部是 prerelease，只能把预发布当稳定轨道。
        "name": 'DolphiniOS',
        "developerName": 'OatmealDome',
        "subtitle": '影音娱乐 · 上游 OatmealDome',
        "category": 'entertainment',
        "tintColor": '#B33BCE',
        "description": (
            'DolphiniOS is a port of the Dolphin Emulator to iOS and iPadOS. For installation instructions and downloads, check our website'
            "\n\n上游项目：https://github.com/OatmealDome/dolphin-ios"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.mafty.dukex',
        "repo": 'MaftyManicEMU/DukeX',
        "asset": lambda n: re.match('^DukeX\\.v[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'DukeX',
        "developerName": 'MaftyManicEMU',
        "subtitle": '影音娱乐 · 上游 MaftyManicEMU',
        "category": 'entertainment',
        "tintColor": '#3A41CF',
        "iconURL": 'https://raw.githubusercontent.com/MaftyManicEMU/DukeX/master/altsource/assets/dukex-icon.png',
        "screenshots": ['https://raw.githubusercontent.com/MaftyManicEMU/DukeX/master/altsource/assets/carousel-screenshots.png', 'https://raw.githubusercontent.com/MaftyManicEMU/DukeX/master/altsource/assets/landscape-screenshots.png'],
        "installNotes": 'xemu 前端，TCG 带 version-aware JIT；iOS 26+ 走 StikDebug 的 Universal.js JIT 交接。上游说明不含 Xbox 系统文件与游戏镜像，兼容性与性能依设备/iOS 版本而异。',
        "installNotesSource": 'https://github.com/MaftyManicEMU/DukeX',
        "description": (
            'DukeX is an experimental iOS and macOS frontend for xemu'
            "\n\n上游项目：https://github.com/MaftyManicEMU/DukeX"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'app.fathom.emulator',
        "repo": 'Leviidev/Fathom',
        "asset": lambda n: re.match('^Fathom\\.ipa$', n) is not None,
        "name": 'Fathom',
        "developerName": 'Leviidev',
        "subtitle": '影音娱乐 · 上游 Leviidev',
        "category": 'entertainment',
        "tintColor": '#52DA84',
        "installNotes": 'x86-64 PC 模拟器，上游明确需要 get-task-allow 与 dynamic-codesigning 等 entitlements 才能让 JIT 写可执行内存；签名工具不给这些权限时无法运行。',
        "installNotesSource": 'https://github.com/Leviidev/Fathom',
        "description": (
            'An x86-64 PC emulator for iOS. Fathom runs x86-64 Linux programs on an iPhone or iPad by'
            "\n\n上游项目：https://github.com/Leviidev/Fathom"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.jbdotparty.Erosion',
        "repo": 'Kianuni/Erosion-CN',
        "asset": lambda n: re.fullmatch(r'Erosion_v[0-9]+\.[0-9]+\.[0-9]+_Bilingual\.ipa', n) is not None,
        "name": 'Erosion-CN',
        "developerName": 'Kianuni',
        "subtitle": 'iOS / iPadOS 系统配置工具 · 中英双语',
        "category": 'utilities',
        "tintColor": '#CF7D46',
        "iconURL": 'https://raw.githubusercontent.com/Kianuni/Erosion-CN/main/PreviewIcon.png',
        "appPermissions": {"entitlements": ['com.apple.security.application-groups'], "privacy": {}},
        "installNotes": '作者声明签名需保留 App Groups 权限。',
        "installNotesSource": 'https://github.com/Kianuni/Erosion-CN/releases',
        "releaseNotes": '版本变更见作者发布页。安装门槛和功能支持范围见应用简介。',
        "description": (
            'Kianuni 维护的中英双语系统配置工具。当前构建最低可安装于 iOS / iPadOS 26.0。'
            '按作者说明，26.x 仅部分功能可用，27.0 至 27.2.1 及 27.3 beta 1 功能完整，'
            '27.3 beta 2 起核心配置读写受限。修改系统配置可能导致设备异常或数据丢失，请先备份。'
            '软件无法为缺少 eSIM 硬件的设备增加 eSIM 支持。'
        ),
    },
    {
        "bundleIdentifier": 'thewonderofyou.Feather',
        "repo": 'claration/feather',
        "asset": lambda n: re.match('^Feather\\.ipa$', n) is not None,
        "name": 'Feather',
        "developerName": 'claration',
        "subtitle": '实用工具 · 上游 claration',
        "category": 'utilities',
        "tintColor": '#ACCD4C',
        "iconURL": 'https://raw.githubusercontent.com/claration/feather/main/Feather/Resources/AppIcon.icon/Assets/feather%205.png',
        "description": (
            'Sideloading app meant for developer certificates'
            "\n\n上游项目：https://github.com/claration/feather"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.example.HermesEnabler',
        "repo": 'pookjw/HermesEnabler',
        "asset": lambda n: re.match('^HermesEnabler\\.ipa$', n) is not None,
        "name": 'HermesEnabler',
        "developerName": 'pookjw',
        "subtitle": '实用工具 · 上游 pookjw',
        "category": 'utilities',
        "tintColor": '#4A57CF',
        "screenshots": ['https://raw.githubusercontent.com/pookjw/HermesEnabler/main/image.png'],
        "description": (
            'English · 한국어 · 简体中文 · 繁體中文 · 日本語 · Español · Français · Deutsch · Português'
            "\n\n上游项目：https://github.com/pookjw/HermesEnabler"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.husk.app',
        "repo": 'Leviidev/Husk',
        "asset": lambda n: re.match('^Husk\\.ipa$', n) is not None,
        "name": 'Husk',
        "developerName": 'Leviidev',
        "subtitle": '实用工具 · 上游 Leviidev',
        "category": 'utilities',
        "tintColor": '#2C62CE',
        "screenshots": ['https://raw.githubusercontent.com/Leviidev/Husk/main/Screenshots/beach-buggy-racing-2.jpeg', 'https://raw.githubusercontent.com/Leviidev/Husk/main/Screenshots/game-settings.png', 'https://raw.githubusercontent.com/Leviidev/Husk/main/Screenshots/geometry-dash.jpeg'],
        "installNotes": '游戏需要 JIT；上游给出的无 JIT 替代方案是导入安装证书后走 Play without JIT。',
        "installNotesSource": 'https://github.com/Leviidev/Husk',
        "description": (
            'Add an APK, tap it, and it opens full-screen'
            "\n\n上游项目：https://github.com/Leviidev/Husk"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.kuschqin.madeira.steamui',
        "repo": 'kuscholar/iDeck',
        "asset": lambda n: re.match('^iDeck\\-[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        # 该 repo 的 release 全部是 prerelease，只能把预发布当稳定轨道。
        "name": 'iDeck',
        "developerName": 'kuscholar',
        "subtitle": '影音娱乐 · 上游 kuscholar',
        "category": 'entertainment',
        "tintColor": '#945ACE',
        "iconURL": 'https://raw.githubusercontent.com/kuscholar/iDeck/main/docs/assets/ideck/icon.png',
        "installNotes": '把 Steam Big Picture 带到 iOS，需 JIT 且签名要保留 development debugging 权限 （get-task-allow）；上游强调「签名本身不会启用 JIT」，还需 StikDebug 之类的调试器附加。',
        "installNotesSource": 'https://github.com/kuscholar/iDeck',
        "description": (
            "iDeck brings Valve's real Steam client in Big Picture to your iPhone and iPad,"
            "\n\n上游项目：https://github.com/kuscholar/iDeck"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'app.local.iPadn',
        "repo": 'mengangs/ipadn',
        "asset": lambda n: re.fullmatch(r'iPadn-[0-9A-Za-z._+-]+-lite-unsigned\.ipa', n) is not None,
        "name": 'iPadn',
        "developerName": 'mengangs',
        "subtitle": '实用工具 · 上游 mengangs',
        "category": 'utilities',
        "tintColor": '#D4532B',
        "iconURL": 'https://raw.githubusercontent.com/mengangs/ipadn/main/docs/images/icon.png',
        "description": (
            '在 iPhone 和 iPad 上搜索、下载、安装你拥有的 App。本源跟随开发者公开发布的 Lite 版。'
            "\n\n上游项目：https://github.com/mengangs/ipadn"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'software.iridium',
        "repo": 'intraducine/iridium',
        "asset": lambda n: re.match('^Iridium\\-unsigned\\.ipa$', n) is not None,
        "name": 'Iridium',
        "developerName": 'intraducine',
        "subtitle": '影音娱乐 · 上游 intraducine',
        "category": 'entertainment',
        "tintColor": '#6F44D5',
        "iconURL": 'https://raw.githubusercontent.com/intraducine/iridium/main/iridium-fex-ios/Source/Tools/FEXConfig/icon.png',
        "installNotes": 'Windows/主机游戏运行前端，部分游戏需按上游文档配置 JIT（仓库内有 builtin-stikjit 文档）。',
        "installNotesSource": 'https://github.com/intraducine/iridium',
        "description": (
            'Play Windows and console games on iPhone and iPad. Import games you own into one'
            "\n\n上游项目：https://github.com/intraducine/iridium"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.xitrix.iTorrent2',
        "repo": 'XITRIX/iTorrent',
        "asset": lambda n: re.match('^iTorrent\\.ipa$', n) is not None,
        "name": 'iTorrent',
        "developerName": 'XITRIX',
        "subtitle": '影音娱乐 · 上游 XITRIX',
        "category": 'entertainment',
        "tintColor": '#5437D7',
        "description": (
            '[AltStore Classic Button]: https://img.shields.io/badge/Download-AltStoreClassic-green?style=flat'
            "\n\n上游项目：https://github.com/XITRIX/iTorrent"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.linkpass.kazumi',
        "repo": 'LinkPass888/Kazumi-Swift',
        "asset": lambda n: re.match('^Kazumi_ios_[0-9A-Za-z._+-]+_no_sign\\.ipa$', n) is not None,
        "name": 'Kazumi-Swift',
        "developerName": 'LinkPass888',
        "subtitle": '实用工具 · 上游 LinkPass888',
        "category": 'utilities',
        "tintColor": '#DB4DAE',
        "iconURL": 'https://raw.githubusercontent.com/LinkPass888/Kazumi-Swift/main/assets/images/logo/app-icon.png',
        "screenshots": ['https://raw.githubusercontent.com/LinkPass888/Kazumi-Swift/main/static/screenshot/01-recommend.png', 'https://raw.githubusercontent.com/LinkPass888/Kazumi-Swift/main/static/screenshot/02-detail.png', 'https://raw.githubusercontent.com/LinkPass888/Kazumi-Swift/main/static/screenshot/03-player.png'],
        "description": (
            '基于自定义规则的番剧采集与在线观看客户端，带弹幕。'
            "\n\n上游项目：https://github.com/LinkPass888/Kazumi-Swift"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.macxk.KMusic',
        "repo": 'Mac-XK/KMusic',
        "asset": lambda n: re.match('^_[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'KMusic',
        "developerName": 'Mac-XK',
        "subtitle": '影音娱乐 · 上游 Mac-XK',
        "category": 'entertainment',
        "tintColor": '#A2D142',
        "description": (
            '一款基于 SwiftUI 开发的多源音乐聚合播放器，支持 iOS/macOS 平台。'
            "\n\n上游项目：https://github.com/Mac-XK/KMusic"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'sb.moe.kumone-ios',
        "repo": 'missuo/kumone',
        "asset": lambda n: re.match('^Kumone\\-iOS\\-[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'Kumone',
        "developerName": 'missuo',
        "subtitle": '影音娱乐 · 上游 missuo',
        "category": 'entertainment',
        "tintColor": '#C253D5',
        "iconURL": 'https://raw.githubusercontent.com/missuo/kumone/main/AppIcon.icon/Assets/Background.png',
        "screenshots": ['https://raw.githubusercontent.com/missuo/kumone/main/docs/screenshot-daily.png', 'https://raw.githubusercontent.com/missuo/kumone/main/docs/screenshot-home.png', 'https://raw.githubusercontent.com/missuo/kumone/main/docs/screenshot-lyrics.png'],
        "installNotes": 'CarPlay 为可选功能，需 Apple 特批的 CarPlay audio entitlement，绝大多数账号拿不到；默认构建里该功能是关闭的。',
        "installNotesSource": 'https://github.com/missuo/kumone',
        "description": (
            '雲の音 — A native music player for macOS and iOS'
            "\n\n上游项目：https://github.com/missuo/kumone"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'app.lightnovel.shelf',
        "repo": 'LightNovelShelf/Flutter',
        "asset": lambda n: re.match('^app\\-ios\\-unsigned\\.ipa$', n) is not None,
        "name": 'LightNovelShelf',
        "developerName": 'LightNovelShelf',
        "subtitle": '阅读 · 上游 LightNovelShelf',
        "category": 'books',
        "tintColor": '#3CC350',
        "description": (
            '轻书架官方 Flutter 客户端。目前面向 Android 与 iOS 平台进行测试，macOS / Windows / Linux 需要自行编译测试。'
            "\n\n上游项目：https://github.com/LightNovelShelf/Flutter"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'dev.linuxrunner.app',
        "repo": 'mxhm11cr/LinuxRunner',
        "asset": lambda n: re.match('^LinuxRunner\\-[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'LinuxRunner',
        "developerName": 'mxhm11cr',
        "subtitle": '影音娱乐 · 上游 mxhm11cr',
        "category": 'entertainment',
        "tintColor": '#3BC431',
        "iconURL": 'https://raw.githubusercontent.com/mxhm11cr/LinuxRunner/main/app/Icons/icon1337.png',
        "screenshots": ['https://raw.githubusercontent.com/mxhm11cr/LinuxRunner/main/assets/screenshots/applications/firefox-github.jpg', 'https://raw.githubusercontent.com/mxhm11cr/LinuxRunner/main/assets/screenshots/applications/freecad-metal-iphone.jpg', 'https://raw.githubusercontent.com/mxhm11cr/LinuxRunner/main/assets/screenshots/applications/vesktop-redacted.png'],
        "installNotes": 'ARM64 Linux 用户态，JIT 是可选加速，上游明确说明「安装和使用都不需要 JIT」；解释器路径始终可用。安装时需与所用工具匹配的签名/描述文件。',
        "installNotesSource": 'https://github.com/mxhm11cr/LinuxRunner',
        "description": (
            'LinuxRunner brings ARM64 Linux userspace to iPhone and iPad through a custom instruction interpreter, an optional JIT engine and a Linux compatibility layer. Run Linux applications, explore desktop environments and take your workspace to an external display'
            "\n\n上游项目：https://github.com/mxhm11cr/LinuxRunner"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.kdt.livecontainer',
        "repo": 'LiveContainer/LiveContainer',
        "asset": lambda n: re.match('^LiveContainer\\+SideStore\\.ipa$', n) is not None,
        "name": 'LiveContainer+SideStore',
        "developerName": 'LiveContainer',
        "subtitle": '影音娱乐 · 上游 LiveContainer',
        "category": 'entertainment',
        "tintColor": '#C65A3F',
        "iconURL": 'https://raw.githubusercontent.com/LiveContainer/LiveContainer/main/Resources/AppIconGrey60x60%402x.png',
        "screenshots": ['https://raw.githubusercontent.com/LiveContainer/LiveContainer/main/screenshots/livecontainer_icon.png', 'https://raw.githubusercontent.com/LiveContainer/LiveContainer/main/screenshots/release.png'],
        "installNotes": 'App 容器和启动器。上游提供不同的设备兼容与签名要求，请以项目说明为准。',
        "installNotesSource": 'https://github.com/LiveContainer/LiveContainer#important-notice-regarding-third-party-builds-of-livecontainer',
        "description": (
            'Crowdin Project: ![Crowdin](https://crowdin.com/project/livecontainer) &nbsp;| &nbsp; Documentation:livecontainer.github.io'
            "\n\n上游项目：https://github.com/LiveContainer/LiveContainer"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.willfaust.madeora',
        "repo": 'willfaust/Madeira',
        "asset": lambda n: re.match('^Madeira\\-[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'Madeira',
        # Preserve a verified continuing disclosure separately from per-build cautions.
        "releaseNoteDisclosures": {
            'Game logs are sent to the Madeira team after each run. To stop that: Settings > Logs > Send crash reports.':
                '上游提醒：每次运行游戏后会向 Madeira 团队发送游戏日志；如不希望发送，在 Settings → Logs 关闭 Send crash reports。',
        },
        "releaseNotePrefixes": {
            ('v0.3.0', '233'): (
                '上游提醒（0.3.0 / build 233）：'
                '\n- 每次运行游戏后会向 Madeira 团队发送游戏日志；如不希望发送，在 Settings → Logs 关闭 Send crash reports。'
                '\n- 已安装 nightly build 234、235 或 236 的用户请保留现有版本，无需换装较旧的 build 233。'
            ),
            ('v0.3.6', '306'): (
                '上游提醒：每次运行游戏后会向 Madeira 团队发送游戏日志；如不希望发送，在 Settings → Logs 关闭 Send crash reports。'
            ),
            ('v0.3.3', '236'): (
                '上游提醒（0.3.3 / build 236）：'
                '\n- 每次运行游戏后会向 Madeira 团队发送游戏日志；如不希望发送，在 Settings → Logs 关闭 Send crash reports。'
                '\n- 此版本与 camhoc/Madeira 的 nightly 0.2.236 为同一构建；已安装该 nightly 的用户无需重复安装。'
            ),
        },
        "developerName": 'willfaust',
        "subtitle": '影音娱乐 · 上游 willfaust',
        "category": 'entertainment',
        "tintColor": '#BF3B84',
        "installNotes": 'JIT 需要调试器附加（iOS 只在调试时允许），上游建议用 StikDebug 自动模式；因 JIT 限制无法上架 App Store。免费 Apple ID 可签名，但需按周期续签。',
        "installNotesSource": 'https://github.com/willfaust/Madeira/blob/main/docs/JIT.md',
        "description": (
            'Madeira runs Windows PC games on an iPhone, with no jailbreak. Games run as they'
            "\n\n上游项目：https://github.com/willfaust/Madeira"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.aoshuang.manicemu',
        "repo": 'Manic-EMU/ManicEMU',
        "asset": lambda n: re.match('^ManicEMU\\.v[0-9A-Za-z._+-]+\\.SideloadJIT\\.ipa$', n) is not None,
        "name": 'ManicEMU',
        "developerName": 'Manic-EMU',
        "subtitle": '影音娱乐 · 上游 Manic-EMU',
        "category": 'entertainment',
        "tintColor": '#A346DD',
        "iconURL": 'https://raw.githubusercontent.com/Manic-EMU/ManicEMU/main/System.core/RomPatcher/webapp/app_icon_192.png',
        "screenshots": ['https://raw.githubusercontent.com/Manic-EMU/ManicEMU/main/images_manicemu_ver5_a01.jpg', 'https://raw.githubusercontent.com/Manic-EMU/ManicEMU/main/images_manicemu_ver5_a02.jpg', 'https://raw.githubusercontent.com/Manic-EMU/ManicEMU/main/images_manicemu_ver5_a03.jpg'],
        "installNotes": '多主机模拟器，上游说明 App Store 版与侧载版在 JIT 可用性上可能不同，功能随 JIT 变化。',
        "installNotesSource": 'https://github.com/Manic-EMU/ManicEMU',
        "description": (
            'Manic EMU is an all-in-one retro game emulator for iOS. It brings console,'
            "\n\n上游项目：https://github.com/Manic-EMU/ManicEMU"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'moye.MeloX',
        "repo": 'youshen2/MeloX',
        "asset": lambda n: re.match('^MeloX\\-iOS\\-unsigned\\.ipa$', n) is not None,
        "name": 'MeloX',
        "developerName": 'youshen2',
        "subtitle": '影音娱乐 · 上游 youshen2',
        "category": 'entertainment',
        "tintColor": '#DA7752',
        "screenshots": ['https://raw.githubusercontent.com/youshen2/MeloX/main/docs/screenshots/0.png', 'https://raw.githubusercontent.com/youshen2/MeloX/main/docs/screenshots/1.png', 'https://raw.githubusercontent.com/youshen2/MeloX/main/docs/screenshots/10.png'],
        "description": (
            '面向 iPhone、iPad、Mac 与 Apple Watch，使用原生 SwiftUI 构建的第三方网易云音乐播放器'
            "\n\n上游项目：https://github.com/youshen2/MeloX"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'org.zhaohe.MiniWatts',
        "repo": 'ResistanceTo/MiniWatts',
        "asset": lambda n: re.match('^MiniWatts\\-unsigned\\.ipa$', n) is not None,
        "name": 'MiniWatts',
        "releaseNotePrefixes": {
            ('v1.8.0', '30'): (
                '上游提醒：电池档案为可选功能，普通充电记录无需开启「共享 iPhone 分析」。'
                '开启该系统选项会向 Apple 共享设备分析数据；MiniWatts 仅在本机保存从日志提取的电池读数。'
                '档案导入目前仅用一台 iPhone Air（iOS 27）的真实日志验证过，请仅导入本机生成的日志。'
            ),
        },
        "developerName": 'ResistanceTo',
        "subtitle": '阅读 · 上游 ResistanceTo',
        "category": 'books',
        "tintColor": '#9C3CC8',
        "iconURL": 'https://raw.githubusercontent.com/ResistanceTo/MiniWatts/master/docs/icon.png',
        "screenshots": ['https://raw.githubusercontent.com/ResistanceTo/MiniWatts/master/docs/screenshots/history.jpg', 'https://raw.githubusercontent.com/ResistanceTo/MiniWatts/master/docs/screenshots/power.jpg', 'https://raw.githubusercontent.com/ResistanceTo/MiniWatts/master/docs/screenshots/thermal.jpg'],
        "installNotes": '使用私有 API，只能侧载、无法上架；免费 Apple ID 可用。放进 LiveContainer 时无法运行 App Extension，widget 会消失。',
        "installNotesSource": 'https://github.com/ResistanceTo/MiniWatts',
        "description": (
            "An iPhone and iPad battery and charging monitor built on Apple's private APIs. It reads the"
            "\n\n上游项目：https://github.com/ResistanceTo/MiniWatts"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.zarz.mornye',
        "repo": 'mornyeapp/Mornye',
        "asset": lambda n: re.match('^Mornye\\-v[0-9A-Za-z._+-]+\\-ios\\-unsigned\\.ipa$', n) is not None,
        "name": 'Mornye',
        "developerName": 'mornyeapp',
        "subtitle": '实用工具 · 上游 mornyeapp',
        "category": 'utilities',
        "tintColor": '#CC385D',
        "iconURL": 'https://raw.githubusercontent.com/mornyeapp/Mornye/main/icon.png',
        "screenshots": ['https://raw.githubusercontent.com/mornyeapp/Mornye/main/assets/readme/showcase-dark.png', 'https://raw.githubusercontent.com/mornyeapp/Mornye/main/assets/readme/showcase-light.png'],
        "description": (
            'Full-screen cover art, a detailed audio quality label, queue'
            "\n\n上游项目：https://github.com/mornyeapp/Mornye"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'me.rrmm.hongguo',
        "repo": '81199000/GuoDuo',
        "asset": lambda n: re.fullmatch(r'GuoDuo-[0-9][0-9A-Za-z._+-]*-unsigned\.ipa', n) is not None,
        "name": '果多',
        "developerName": '81199000',
        "subtitle": '红果短剧第三方 iOS 客户端',
        "category": 'entertainment',
        "sourceGroup": 'video',
        "tintColor": '#EE3B45',
        "icon": 'docs/brand/app-icon.png',
        "appPermissions": {
            "entitlements": [],
            "privacy": {
                "NSCameraUsageDescription": '扫电视上的二维码，连接果多 TV 遥控。',
                "NSLocalNetworkUsageDescription": '果多需要访问本地网络，才能找到你家里的电视、安装果多 TV 和用手机遥控。',
            },
        },
        "description": (
            '果多是使用 SwiftUI 开发的非官方红果短剧客户端，适配 iPhone 和 iPad，支持竖滑追剧、弹幕和投屏。'
            '\n\n上游项目：https://github.com/81199000/GuoDuo'
            '\n官网：https://oneduo.app'
            '\nIPA 直连项目的 GitHub Release，需自行签名安装。'
        ),
    },
    {
        "bundleIdentifier": 'app.vesper',
        "repo": 'DjangoCustard225/Vesper',
        "asset": lambda n: n == 'Vesper.ipa',
        # Build 51 used 0.51 for 0.5.1 and was superseded by build 52.
        "releaseTagPattern": r'(?!v0\.51$).+',
        "name": 'Vesper',
        "developerName": 'DjangoCustard225',
        "subtitle": '支持扩展的 iPhone 与 iPad 媒体播放器',
        "category": 'entertainment',
        "sourceGroup": 'video',
        "tintColor": '#7C8494',
        "iconURL": 'https://raw.githubusercontent.com/DjangoCustard225/Vesper/main/docs/app-icon.png',
        "appPermissions": {
            "entitlements": ['com.apple.security.application-groups'],
            "privacy": {
                "NSLocalNetworkUsageDescription": 'Vesper connects to add-ons and video sources on your local network.',
            },
        },
        "description": (
            'Vesper 是用 Swift 开发的 iPhone 与 iPad 媒体播放器，支持通过 Stremio 扩展或自备 Usenet 服务播放和离线下载，'
            '并可用 Trakt 或 SIMKL 同步观看记录。应用本身不提供片源。'
            '\n\n上游项目：https://github.com/DjangoCustard225/Vesper'
            '\nIPA 直连项目的 GitHub Release，需自行签名安装。'
        ),
    },
    {
        "bundleIdentifier": 'com.moviepilot.app',
        "repo": 'jxxghp/MoviePilot-App',
        # Only the standard iOS IPA is installable from the subscription.
        "asset": lambda n: re.fullmatch(r'MoviePilot-[0-9A-Za-z._+-]+-ios-unsigned\.ipa', n) is not None,
        "strictAssetSelection": True,
        "singleInstallVersion": True,  # Older systems use the current upstream legacy package manually.
        "name": 'MoviePilot',
        "moviePilotManualLegacyNote": True,  # Verify the same-release compatibility IPA for notes only.
        "developerName": 'jxxghp',
        "subtitle": '影音娱乐 · 上游 jxxghp',
        "category": 'entertainment',
        "tintColor": '#46DDCE',
        "description": (
            'MoviePilot 的 iOS 客户端。使用系统原生导航、搜索和快捷面板，业务页面、弹窗内容和插件界面继续复用 MoviePilot-Frontend。'
            "\n\n本源默认收录标准 iOS IPA；较旧系统如不满足最低要求，请到对应上游 Release 手动下载 legacy 兼容包（若提供），以该版本官方系统要求为准。"
            "\n兼容包及发行说明：https://github.com/jxxghp/MoviePilot-App/releases"
            "\n\n上游项目：https://github.com/jxxghp/MoviePilot-App"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.altman.moviepilot',
        "repo": 'singleton-altman/MoviePilotLite',
        "asset": lambda n: re.match('^ios\\-v[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'MoviePilotLite',
        "developerName": 'singleton-altman',
        "subtitle": '影音娱乐 · 上游 singleton-altman',
        "category": 'entertainment',
        "tintColor": '#6030D9',
        "iconURL": 'https://raw.githubusercontent.com/singleton-altman/MoviePilotLite/master/assets/icon.png',
        "description": (
            '基于 MoviePilot 的 Flutter 跨端客户端，对接 MoviePilot v2 API，在手机上完成订阅、搜索、下载、整理与系统运维等常用操作。'
            "\n\n上游项目：https://github.com/singleton-altman/MoviePilotLite"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.dddevid.musly',
        "repo": 'dddevid/Musly',
        "asset": lambda n: re.match('^musly\\-ios\\.ipa$', n) is not None,
        "name": 'Musly',
        "developerName": 'dddevid',
        "subtitle": '影音娱乐 · 上游 dddevid',
        "category": 'entertainment',
        "tintColor": '#AD40CE',
        "iconURL": 'https://raw.githubusercontent.com/dddevid/Musly/master/android/fastlane/metadata/android/en-US/images/icon.png',
        "description": (
            'A free, cross-platform music player and streaming client for self-hosted libraries, web streams, and local audio files'
            "\n\n上游项目：https://github.com/dddevid/Musly"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.verback.YTLite',
        "repo": 'verback2308/Opaline',
        "asset": lambda n: re.match('^Opaline_[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'Opaline',
        "developerName": 'verback2308',
        "subtitle": '影音娱乐 · 上游 verback2308',
        "category": 'entertainment',
        "tintColor": '#694ECA',
        "iconURL": 'https://raw.githubusercontent.com/verback2308/Opaline/main/Opaline/AltIcons/AppIconClearDark%402x.png',
        "screenshots": ['https://raw.githubusercontent.com/verback2308/Opaline/main/screenshots/app/ipad/dark/channel.jpeg', 'https://raw.githubusercontent.com/verback2308/Opaline/main/screenshots/app/ipad/dark/player.jpeg', 'https://raw.githubusercontent.com/verback2308/Opaline/main/screenshots/app/ipad/dark/recommendations.jpeg'],
        "description": (
            'A lightweight, native YouTube client for iOS 12+. No ads, no tracking, no dependencies'
            "\n\n上游项目：https://github.com/verback2308/Opaline"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.aigch.OpenParsec',
        "repo": 'NearFrame/OpenParsec',  # The upstream moved; authenticated API calls reject redirects.
        "previousRepo": 'hugeBlack/OpenParsec',
        "asset": lambda n: re.match('^OpenParsec\\.ipa$', n) is not None,
        "name": 'OpenParsec',
        "developerName": 'hugeBlack',
        "iconURL": 'https://github.com/hugeBlack.png?size=460',
        "subtitle": '实用工具 · 上游 hugeBlack',
        "category": 'utilities',
        "tintColor": '#CC6C38',
        "description": (
            'OpenParsec is a simple, open-source Parsec client for iOS/iPadOS written in Swift using the SwiftUI framework and the Parsec SDK'
            "\n\n上游项目：https://github.com/NearFrame/OpenParsec"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.makr.orchard',
        "repo": 'MakrSas/orchard-ios',
        "asset": lambda n: re.match('^Orchard\\.ipa$', n) is not None,
        "name": 'Orchard',
        "developerName": 'MakrSas',
        "subtitle": '实用工具 · 上游 MakrSas',
        "category": 'utilities',
        "tintColor": '#CD379B',
        "installNotes": '需 JIT（StikDebug 附加调试器）且签名工具必须加上 Increased Memory Limit capability；上游实测无该能力时 iOS 在约 3 GB 就会杀掉进程。',
        "installNotesSource": 'https://github.com/MakrSas/orchard-ios',
        "description": (
            'Apple Silicon macOS, running inside an iPhone app'
            "\n\n上游项目：https://github.com/MakrSas/orchard-ios"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.example.piliplus',
        "repo": 'bggRGjQaUbCoE/PiliPlus',
        "asset": lambda n: re.match('^PiliPlus_ios_[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'PiliPlus',
        "developerName": 'bggRGjQaUbCoE',
        "subtitle": '影音娱乐 · 上游 bggRGjQaUbCoE',
        "category": 'entertainment',
        "tintColor": '#2833CC',
        "screenshots": ['https://raw.githubusercontent.com/bggRGjQaUbCoE/PiliPlus/main/assets/screenshots/174shots_so.png', 'https://raw.githubusercontent.com/bggRGjQaUbCoE/PiliPlus/main/assets/screenshots/510shots_so.png', 'https://raw.githubusercontent.com/bggRGjQaUbCoE/PiliPlus/main/assets/screenshots/850shots_so.png'],
        "description": (
            '可以从 Releases 下载，或克隆仓库拉取代码后在本地编译。'
            "\n\n上游项目：https://github.com/bggRGjQaUbCoE/PiliPlus"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.duke486.pixez.ipad',
        "repo": 'Duke486/PixAP',
        "asset": lambda n: re.match('^PixAP\\-iOS\\.ipa$', n) is not None,
        "name": 'PixAP',
        "developerName": 'Duke486',
        "subtitle": '插画 · 上游 Duke486',
        "category": 'books',
        "tintColor": '#F26D9C',
        "iconURL": 'https://raw.githubusercontent.com/Duke486/PixAP/main/docs/posters/pixap-logo.png',
        "installNotes": '第三方 Pixiv 客户端：需 iOS / iPadOS 26.0 或更高版本。Bundle ID com.duke486.pixez.ipad 与上游一致，若设备上已装同 ID 应用会互相覆盖。',
        "installNotesSource": 'https://github.com/Duke486/PixAP',
        "description": (
            '纯 Swift 编写的原生 Pixiv 客户端，支持插画、漫画、动图、轻小说双语阅读与 Pixivision 专栏。'
            "\n\n开源协议：GPL-3.0　·　上游项目：https://github.com/Duke486/PixAP"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'org.eu.eslzzyl.Pixiv-SwiftUI',
        "repo": 'Eslzzyl/Pixiv-SwiftUI',
        "asset": lambda n: re.match('^Pixiv\\-SwiftUI\\.ipa$', n) is not None,
        "name": 'Pixiv-SwiftUI',
        "developerName": 'Eslzzyl',
        "subtitle": '阅读 · 上游 Eslzzyl',
        "category": 'books',
        "tintColor": '#C43695',
        "iconURL": 'https://raw.githubusercontent.com/Eslzzyl/Pixiv-SwiftUI/master/Pixiv-SwiftUI/AppIcon.icon/Assets/AppIcon_1024%202.png',
        "description": (
            '项目同时支持 iOS、iPadOS 和 macOS。'
            "\n\n上游项目：https://github.com/Eslzzyl/Pixiv-SwiftUI"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'dev.playport.app',
        "repo": 'playportdev/playport',
        "asset": lambda n: re.match('^Playport\\-[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'Playport',
        "developerName": 'playportdev',
        "subtitle": '影音娱乐 · 上游 playportdev',
        "category": 'entertainment',
        "tintColor": '#4D66D5',
        "iconURL": 'https://raw.githubusercontent.com/playportdev/playport/main/app/Icon/AppIcon-dev.png',
        "screenshots": ['https://raw.githubusercontent.com/playportdev/playport/main/site/screenshots/downloads.webp', 'https://raw.githubusercontent.com/playportdev/playport/main/site/screenshots/game-page.webp', 'https://raw.githubusercontent.com/playportdev/playport/main/site/screenshots/hollow-knight.webp'],
        "installNotes": '一次性配对后可用内置 JIT helper，也可由 StikDebug / LiveContainer 提供 JIT；IPA 为 ad hoc 签名（无证书）并请求 Increased Memory Limit。安装时若签名工具询问是否保留 App Extension，请选择保留（JIT helper 依赖它）。',
        "installNotesSource": 'https://github.com/playportdev/playport',
        "description": (
            'PC games on your iPhone. Natively, no streaming'
            "\n\n上游项目：https://github.com/playportdev/playport"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.miguel.psx3ios',
        "repo": 'xmiguel911x/PSX3IOS',
        "asset": lambda n: re.match('^PSX3IOS\\-beta\\.[0-9A-Za-z._+-]+\\-unsigned\\.ipa$', n) is not None,
        # 该 repo 的 release 全部是 prerelease，只能把预发布当稳定轨道。
        "name": 'PSX3IOS',
        "developerName": 'xmiguel911x',
        "subtitle": '影音娱乐 · 上游 xmiguel911x',
        "category": 'entertainment',
        "tintColor": '#BCC62F',
        "installNotes": 'PS3 模拟器，有/无 JIT 都能跑，但上游推荐开 JIT 以获得可用性能。侧载版需 StikDebug + LocalDevVPN 启用 JIT；另有 TrollStore .tipa 变体（iOS 15–17.0）。',
        "installNotesSource": 'https://github.com/xmiguel911x/PSX3IOS',
        "description": (
            'Status: beta 0.5. Real games boot and play. This is not a'
            "\n\n上游项目：https://github.com/xmiguel911x/PSX3IOS"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.neogamelab.neostation',
        "repo": 'TarbleFR/RewindBox',
        "asset": lambda n: re.match('^RewindBox\\-[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'RewindBox',
        "developerName": 'TarbleFR',
        "subtitle": '影音娱乐 · 上游 TarbleFR',
        "category": 'entertainment',
        "tintColor": '#456DC9',
        "iconURL": 'https://raw.githubusercontent.com/TarbleFR/RewindBox/main/tools/neoplay-receiver/neoplay-icon.png',
        "screenshots": ['https://raw.githubusercontent.com/TarbleFR/RewindBox/main/assets/readme/neostation-ios-preview.png', 'https://raw.githubusercontent.com/TarbleFR/RewindBox/main/assets/system_art/rewindbox-glacier/preview.webp'],
        "installNotes": '内嵌 MeloNX 等运行时，需 StikJIT 且上游明确「不支持 LiveContainer」。IPA 里的 entitlement 声明本身不等于已获授权，仍需签名/描述文件配合。',
        "installNotesSource": 'https://github.com/TarbleFR/RewindBox',
        "description": (
            'Download 0.0.11 · Build 721 · IPA download · SideStore / AltStore source · Credits and licenses'
            "\n\n上游项目：https://github.com/TarbleFR/RewindBox"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.roamcontrol',
        "repo": 'seanhowarthdev/Roam-Control',
        "asset": lambda n: re.match('^RoamControl\\-[0-9A-Za-z._+-]+\\-Build105\\.ipa$', n) is not None,
        "name": 'Roam Control',
        "developerName": 'seanhowarthdev',
        "subtitle": '实用工具 · 上游 seanhowarthdev',
        "category": 'utilities',
        "tintColor": '#6335C0',
        "iconURL": 'https://raw.githubusercontent.com/seanhowarthdev/Roam-Control/main/Documentation/Images/RoamControl-AppIcon-v2-source.png',
        "screenshots": ['https://raw.githubusercontent.com/seanhowarthdev/Roam-Control/main/Documentation/Images/README/roam-walking-preview.png'],
        "installNotes": '放进 LiveContainer 时，必须在首次运行前打开 Fix Local Notifications，否则配对通知无法送达。',
        "installNotesSource": 'https://github.com/seanhowarthdev/Roam-Control',
        "description": (
            "Choose, test and move an iPhone's reported location from one clean Apple Maps interface"
            "\n\n上游项目：https://github.com/seanhowarthdev/Roam-Control"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.rushhours.app',
        "repo": 'ekomlenovic/rush_hour_ios_android',
        "asset": lambda n: re.match('^rush\\-hours\\-unsigned\\.ipa$', n) is not None,
        "name": 'Rush Hours',
        "developerName": 'ekomlenovic',
        "subtitle": '影音娱乐 · 上游 ekomlenovic',
        "category": 'entertainment',
        "tintColor": '#CAA953',
        "iconURL": 'https://raw.githubusercontent.com/ekomlenovic/rush_hour_ios_android/main/assets/icon.png',
        "screenshots": ['https://raw.githubusercontent.com/ekomlenovic/rush_hour_ios_android/main/assets/android-icon-background.png', 'https://raw.githubusercontent.com/ekomlenovic/rush_hour_ios_android/main/assets/android-icon-foreground.png'],
        "installNotes": '免费 Apple 账号的 Home Screen Widget 是独立 App Extension，会额外占 1 个 App ID（每周上限 10 个）；若 SideStore 询问是否移除扩展，想保留 widget 就选保留。超出 SideStore 3 应用限制时可用 LiveContainer 装载。',
        "installNotesSource": 'https://github.com/ekomlenovic/rush_hour_ios_android',
        "description": (
            'Version française plus bas'
            "\n\n上游项目：https://github.com/ekomlenovic/rush_hour_ios_android"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'app.scenebox.SceneBox',
        "repo": 'donbytyqi/scenebox',
        "asset": lambda n: re.fullmatch(r'SceneBox-\d+\.\d+\.\d+\.ipa', n) is not None,
        "name": 'SceneBox',
        "developerName": 'donbytyqi',
        "subtitle": '影音娱乐 · 上游 donbytyqi',
        "category": 'entertainment',
        "tintColor": '#38C244',
        "description": (
            'Torrent streaming client for iOS, iPadOS, tvOS and Mac (Catalyst), written in SwiftUI'
            "\n\n上游项目：https://github.com/donbytyqi/scenebox"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.SideStore.SideStore',
        "repo": 'SideStore/SideStore',
        "asset": lambda n: re.match('^SideStore\\.ipa$', n) is not None,
        "name": 'SideStore',
        "developerName": 'SideStore',
        "subtitle": '实用工具 · 上游 SideStore',
        "category": 'utilities',
        "tintColor": '#81C039',
        "installNotes": '官方上游（SideStore/SideStore），Bundle ID com.SideStore.SideStore 属实。沿用 SideStore.ipa 官方发布包，并跟踪夜间构建。免电脑续签依赖 LocalDevVPN（需额外 entitlements 的 App Store App）。',
        "installNotesSource": 'https://sidestore.io/apps-v2.json/',
        "description": (
            'SideStore is an iOS application that allows you to sideload apps onto your iOS device with just your Apple ID.…'
            "\n\n上游项目：https://github.com/SideStore/SideStore"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.silverphase.editor',
        "repo": 'akinal5765-byte/Silverphase',
        "asset": lambda n: re.match('^Silverphase\\-[0-9A-Za-z._+-]+\\-iOS\\-unsigned\\.ipa$', n) is not None,
        "name": 'Silverphase',
        "developerName": 'akinal5765-byte',
        "subtitle": '影音娱乐 · 上游 akinal5765-byte',
        "category": 'entertainment',
        "tintColor": '#5F47CD',
        "iconURL": 'https://raw.githubusercontent.com/akinal5765-byte/Silverphase/main/screenshots/app-icon.png',
        "installNotes": '真机描述文件需包含项目请求的 Increased Memory Limit 能力；模拟器构建不需开发者签名。',
        "installNotesSource": 'https://github.com/akinal5765-byte/Silverphase',
        "description": (
            '面向 macOS、iPhone 与 iPad 的原生胶片工艺模拟器'
            "\n\n上游项目：https://github.com/akinal5765-byte/Silverphase"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.stik.stikdebug',
        "repo": 'StikDebug/StikDebug',
        "asset": lambda n: re.match('^StikDebug\\-[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "name": 'StikDebug',
        "developerName": 'StikDebug',
        "subtitle": '实用工具 · 上游 StikDebug',
        "category": 'utilities',
        "tintColor": '#CD5B65',
        "screenshots": ['https://raw.githubusercontent.com/StikDebug/StikDebug/main/assets/StikDebug_26.icon/Assets/STIKCOIN-10-removebg-preview.png', 'https://raw.githubusercontent.com/StikDebug/StikDebug/main/assets/StikDebug_26.icon/Assets/STIKCOIN-8-removebg-preview.png'],
        "installNotes": 'iOS 17.4+ 的机内调试器 / JIT 启用器，为带 get-task-allow entitlement 的侧载 App 打开 JIT。本应用是前面多个模拟器的前置依赖，不是独立游戏。',
        "installNotesSource": 'https://github.com/StikDebug/StikDebug',
        "description": (
            'See Officially Supported Apps for the apps supported by the StikDebug team and their bundled scripts'
            "\n\n上游项目：https://github.com/StikDebug/StikDebug"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'dev.infinityf4p.tiebapure',
        "repo": 'infinityf4p/TiebaPure-iOS',
        "asset": lambda n: re.match('^TiebaPure\\-v[0-9A-Za-z._+-]+\\-unsigned\\.ipa$', n) is not None,
        "name": 'TiebaPure',
        "developerName": 'infinityf4p',
        "subtitle": '影音娱乐 · 上游 infinityf4p',
        "category": 'entertainment',
        "tintColor": '#4757D1',
        "screenshots": ['https://raw.githubusercontent.com/infinityf4p/TiebaPure-iOS/main/docs/images/home-light.png', 'https://raw.githubusercontent.com/infinityf4p/TiebaPure-iOS/main/docs/images/search-light.png', 'https://raw.githubusercontent.com/infinityf4p/TiebaPure-iOS/main/docs/images/thread-guest-light.png'],
        "description": (
            '基于 SwiftUI 的第三方百度贴吧客户端，支持 iOS 16.4 及更高版本。'
            "\n\n上游项目：https://github.com/infinityf4p/TiebaPure-iOS"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.suwayomi.tachideskSorayomi',
        "repo": 'Suwayomi/Suwayomi-Tsumiru',
        "asset": lambda n: re.match('^tsumiru\\-v[0-9A-Za-z._+-]+\\-ios\\.ipa$', n) is not None,
        "name": 'Tsumiru',
        "developerName": 'Suwayomi',
        "subtitle": '阅读 · 上游 Suwayomi',
        "category": 'books',
        "tintColor": '#9A33D7',
        "iconURL": 'https://raw.githubusercontent.com/Suwayomi/Suwayomi-Tsumiru/main/web/icons/Icon-192.png',
        "installNotes": '构建未签名，必须侧载；上游 README 里也给出了自己的 AltStore 源地址。',
        "installNotesSource": 'https://github.com/Suwayomi/Suwayomi-Tsumiru',
        "description": (
            "Tsumiru is a client for Suwayomi-Server, so you'll need a server running first. Your library and reading progress are stored on the server, and Tsumiru reads them on Android, iOS, Linux, Windows, macOS or the web. Guides and the FAQ are at tsumiru.app"
            "\n\n上游项目：https://github.com/Suwayomi/Suwayomi-Tsumiru"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.utmapp.UTM',
        "repo": 'utmapp/UTM',
        "asset": lambda n: re.match('^UTM\\.ipa$', n) is not None,
        "name": 'UTM',
        "developerName": 'utmapp',
        "subtitle": '影音娱乐 · 上游 utmapp',
        "category": 'entertainment',
        "tintColor": '#B3D256',
        "screenshots": ['https://raw.githubusercontent.com/utmapp/UTM/main/Icons/AIX.png', 'https://raw.githubusercontent.com/utmapp/UTM/main/Icons/IOS.png', 'https://raw.githubusercontent.com/utmapp/UTM/main/Icons/amigaos.png'],
        "installNotes": 'UTM/QEMU 依赖动态代码生成（JIT）达到可用性能；上游说明 iOS 上的 JIT 需要越狱或针对特定 iOS 版本的 workaround。UTM SE（slow edition）用线程解释器，不需要 JIT。',
        "installNotesSource": 'https://github.com/utmapp/UTM#install',
        "description": (
            'UTM is a full featured system emulator and virtual machine host for iOS, macOS, and visionOS. It is based off of QEMU. In short, it allows you to run Windows, Linux, and more on your Mac, iPhone, and iPad.…'
            "\n\n上游项目：https://github.com/utmapp/UTM"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.google.ios.youtube',
        "repo": 'mrdrvt99/YouProEXTRA',
        "asset": lambda n: re.match('^YouProExtra_[0-9A-Za-z._+-]+\\.ipa$', n) is not None,
        "compatTag": 'youproextra-ipa2',  # 21.33.6 supports iOS 16; newer upstream builds require iOS 17.
        "name": 'YouProEXTRA',
        "developerName": 'mrdrvt99',
        "subtitle": '影音娱乐 · 上游 mrdrvt99',
        "category": 'entertainment',
        "tintColor": '#36D9AD',
        "installNotes": 'YouTube 改包（YTLite/YouPro），故意使用官方 YouTube 的 Bundle ID com.google.ios.youtube；安装前须先卸载设备上同 ID 的 App，否则上游提示不要直接点 Update，应先删除再全新安装。上游另有自己的官方源 mrdrvt99/Altstore-Repository。README 说明自制构建需自备解密 IPA（作者因法律原因不提供）。',
        "installNotesSource": 'https://github.com/mrdrvt99/YouProEXTRA#main-features',
        "description": (
            'YouTube IPA builder packed with customizable tweaks. Also Known as Youtubemaxxing'
            "\n\n上游项目：https://github.com/mrdrvt99/YouProEXTRA"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.huamurui.ZhihuMinusMinus',
        "repo": 'huamurui/zhihu-minus-minus',
        "asset": lambda n: re.match('^zhihu\\-minus\\-minus\\-v[0-9A-Za-z._+-]+\\-unsigned\\.ipa$', n) is not None,
        "name": 'ZhihuMinusMinus',
        "developerName": 'huamurui',
        "subtitle": '影音娱乐 · 上游 huamurui',
        "category": 'entertainment',
        "tintColor": '#42D142',
        "screenshots": ['https://raw.githubusercontent.com/huamurui/zhihu-minus-minus/main/docs/screenshot/v0.0.2/photo_10_2026-03-09_01-45-47.jpg', 'https://raw.githubusercontent.com/huamurui/zhihu-minus-minus/main/docs/screenshot/v0.0.2/photo_11_2026-03-09_01-45-47.jpg', 'https://raw.githubusercontent.com/huamurui/zhihu-minus-minus/main/docs/screenshot/v0.0.2/photo_12_2026-03-09_01-45-47.jpg'],
        "description": (
            '一款轻量、无广告的第三方知乎客户端，支持 Android 与 iOS。'
            "\n\n上游项目：https://github.com/huamurui/zhihu-minus-minus"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'org.provenance-emu.provenance',
        "repo": 'Provenance-Emu/Provenance',
        "asset": lambda n: re.fullmatch(r"Provenance(?:-[0-9.]+-iOS)?\.ipa", n) is not None,
        "name": 'Provenance',
        "developerName": 'Provenance-Emu',
        "subtitle": '游戏 · 上游 Provenance-Emu',
        "category": 'games',
        "tintColor": '#CFA94A',
        "installNotes": '由收录请求 #8 自动添加。Bundle ID org.provenance-emu.provenance 与上游一致，设备上已装同 ID 应用会互相覆盖。',
        "installNotesSource": 'https://github.com/Provenance-Emu/Provenance',
        "description": (
            '开源多平台模拟器前端，覆盖 FC、SFC、N64、PS1、PSP、NDS、街机等大量核心，统一界面并支持手柄'
            "\n\n上游项目：https://github.com/Provenance-Emu/Provenance"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.toji.anibee',
        "repo": 'sezkc16/anibee',
        "asset": lambda n: re.match('^AniBee-[0-9.]+-unsigned\\.ipa$', n) is not None,
        "name": 'AniBee',
        "developerName": 'sezkc16',
        "subtitle": '影音娱乐 · 上游 sezkc16',
        "category": 'entertainment',
        "tintColor": '#36D9AD',
        "installNotes": '由收录请求 #13 自动添加。Bundle ID com.toji.anibee 与上游一致，设备上已装同 ID 应用会互相覆盖。上游标注最低系统 iOS 15.6，源里的真实值以 IPA 内 Info.plist 为准。',
        "installNotesSource": 'https://github.com/sezkc16/anibee',
        "description": (
            '基于 AniList 的动漫客户端，支持搜索、追番进度、字幕与配音切换、种子串流播放和离线下载'
            "\n\n上游项目：https://github.com/sezkc16/anibee"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.cupo.x',
        "repo": 'kbykb/CupO-X',
        "asset": lambda n: re.match('^CupO-X-v[^/]+-ios-unsigned\\.ipa$', n) is not None,
        "name": 'CupO-X',
        "developerName": 'kbykb',
        "subtitle": '影音娱乐 · 上游 kbykb',
        "category": 'entertainment',
        "tintColor": '#4E8DF5',
        "iconURL": 'https://raw.githubusercontent.com/kbykb/CupO-X/v1.0.20/ios/Runner/Assets.xcassets/AppIcon.appiconset/Icon-App-1024x1024%401x.png',
        "installNotes": '由收录请求 #18 自动添加。Bundle ID com.cupo.x 与上游一致，设备上已装同 ID 应用会互相覆盖。上游标注最低系统 iOS 15.0，源里的真实值以 IPA 内 Info.plist 为准。',
        "installNotesSource": 'https://github.com/kbykb/CupO-X',
        "description": (
            '跨平台影视与直播播放器，支持导入自定义影视订阅及 M3U、TXT 直播列表，并提供多音轨、字幕和断点续播。公开版不内置影视或直播源'
            "\n\n上游项目：https://github.com/kbykb/CupO-X"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.reelflow.app',
        "repo": 'Darklessing/ReelFlow',
        "asset": lambda n: re.match('^ReelFlow-.*\\.ipa$', n) is not None,
        "name": 'ReelFlow',
        "developerName": 'Darklessing',
        "subtitle": '影音娱乐 · 上游 Darklessing',
        "category": 'entertainment',
        "tintColor": '#32D2CD',
        "installNotes": '由收录请求 #16 自动添加。Bundle ID com.reelflow.app 与上游一致，设备上已装同 ID 应用会互相覆盖。上游标注最低系统 iOS 16.0，源里的真实值以 IPA 内 Info.plist 为准。',
        "installNotesSource": 'https://github.com/Darklessing/ReelFlow',
        "description": (
            'reelflow player'
            "\n\n上游项目：https://github.com/Darklessing/ReelFlow"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.pilipala.marcoMovie',
        "repo": 'Pilipala9919/MarcoMovie',
        "asset": lambda n: re.match('^MarcoMovie-[0-9]+\\.[0-9]+\\.[0-9]+-ios-iphone-ipad-unsigned\\.ipa$', n) is not None,
        "name": 'MarcoMovie',
        "developerName": 'Pilipala9919',
        "subtitle": '影音娱乐 · 上游 Pilipala9919',
        "category": 'entertainment',
        "tintColor": '#D043B2',
        "installNotes": '由收录请求 #17 自动添加。Bundle ID com.pilipala.marcoMovie 与上游一致，设备上已装同 ID 应用会互相覆盖。上游标注最低系统 iOS 15.0，源里的真实值以 IPA 内 Info.plist 为准。',
        "installNotesSource": 'https://github.com/Pilipala9919/MarcoMovie',
        "description": (
            '由 Pilipala 开发的多端自适应播放器（支持 Android 电视/手机/平板、Apple TV、HarmonyOS NEXT、iOS/iPadOS、Windows、macOS）。仅提供工具，不含影视资源；内容和配置由用户自行合法获取'
            "\n\n上游项目：https://github.com/Pilipala9919/MarcoMovie"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.dtl21.Recon-Bolt',
        "repo": 'TMaume/Recon-Bolt-Revived',
        "asset": lambda n: re.match('^Recon_Bolt-v.*-Widgets\\.ipa$', n) is not None,
        "name": 'Recon Bolt Revived',
        "developerName": 'TMaume',
        "subtitle": '实用工具 · 上游 TMaume',
        "category": 'utilities',
        "tintColor": '#42D142',
        "iconURL": 'https://raw.githubusercontent.com/TMaume/Recon-Bolt-Revived/main/Shared/BundledAssets/app%20icons/AppIconTacticalHeatmap.png',
        "installNotes": '小组件版占用 2 个 App ID；无小组件版占 1 个，可从上游发布页手动下载。两版主应用 Bundle ID 相同，切换可能覆盖当前安装。最低系统以 IPA 内 Info.plist 为准。',
        "installNotesSource": 'https://github.com/TMaume/Recon-Bolt-Revived',
        "description": (
            '《无畏契约》的第三方 iOS 伴侣，提供战绩、段位历史和商店轮换查看。'
            "\n\n安装选项：订阅默认下载带主屏幕和锁屏小组件的版本，占用 2 个 App ID。想节省一个 App ID，可到上游发布页下载 NoWidgets IPA 手动侧载：https://github.com/TMaume/Recon-Bolt-Revived/releases"
            "\n两版使用相同的主应用 Bundle ID，不能作为两个独立应用并装；切换可能覆盖当前安装。此应用非 Riot 官方产品，登录前请自行核对 Riot 的第三方应用政策。"
            "\n\n上游项目：https://github.com/TMaume/Recon-Bolt-Revived"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.local.STV',
        "repo": 'my-name-is-alan/iDuanJu',
        "asset": lambda n: re.match('^STV-[0-9]+\\.[0-9]+\\.[0-9]+b[0-9]+-unsigned\\.ipa$', n) is not None,
        "name": 'i短剧',
        "developerName": 'my-name-is-alan',
        "subtitle": '影音娱乐 · 上游 my-name-is-alan',
        "category": 'entertainment',
        "tintColor": '#D043B2',
        "installNotes": '由收录请求 #20 自动添加。Bundle ID com.local.STV 与上游一致，设备上已装同 ID 应用会互相覆盖。上游标注最低系统 iOS 16.0，源里的真实值以 IPA 内 Info.plist 为准。',
        "installNotesSource": 'https://github.com/my-name-is-alan/iDuanJu',
        "description": (
            '支持 iPhone 和 iPad 的短剧播放与阅读框架，可导入自有插件与配置，支持画中画、倍速和断点续播。应用不内置片源或插件'
            "\n\n上游项目：https://github.com/my-name-is-alan/iDuanJu"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },

    # 按各应用维护方单独跟踪的公开发行。
    {
        "bundleIdentifier": 'app.molinete.aerio',
        "repo": 'jonzey231/AerioTV',
        "asset": lambda name: re.fullmatch(r'^Aerio_iOS_[^/]+\.ipa$', name) is not None,
        "name": 'AerioTV',
        "developerName": 'jonzey231',
        "subtitle": 'IPTV 播放器',
        "category": 'entertainment',
        "sourceGroup": 'video',
        "tintColor": '#BB674C',
        "iconURL": 'https://github.com/jonzey231.png',
        "description": '播放用户自行配置的 IPTV 服务和播放列表。\n\n上游项目：https://github.com/jonzey231/AerioTV',
    },
    {
        "bundleIdentifier": 'it.ned.appdb-ios',
        "repo": 'n3d1117/appdb',
        "asset": lambda name: re.fullmatch(r'^appdb-v[^/]+-stev3fvcks\.ipa$', name) is not None,
        "name": 'AppDB',
        "developerName": 'n3d1117',
        "subtitle": '非官方 AppDB 客户端',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/n3d1117.png',
        "description": '用于浏览和管理 AppDB 软件目录；服务及目录内容由其各维护方提供。该客户端长期未发布新版，服务端变动可能影响连接。\n\n上游项目：https://github.com/n3d1117/appdb',
    },
    {
        "bundleIdentifier": 'Lilliana.AzulaApp',
        "repo": 'Paisseon/Azula',
        "asset": lambda name: re.fullmatch(r'^Azula\.ipa$', name) is not None,
        "name": 'Azula',
        "developerName": 'Paisseon',
        "subtitle": 'IPA 调整工具',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/Paisseon.png',
        "description": '面向开发和测试的本地 IPA 调整工具；改动会使原有签名失效。\n\n上游项目：https://github.com/Paisseon/Azula',
    },
    {
        "bundleIdentifier": 'com.burbn.instagram',
        "repo": 'BandarHL/BHInstagram',
        "asset": lambda name: re.fullmatch(r'^bhinsta_sideloaded\.ipa$', name) is not None,
        "name": 'BHInstagram',
        "developerName": 'BandarHL',
        "subtitle": '社区改版 Instagram 客户端',
        "category": 'entertainment',
        "sourceGroup": 'social',
        "tintColor": '#4963BD',
        "iconURL": 'https://github.com/BandarHL.png',
        "description": '由 BandarHL 维护的 Instagram 修改版，加入界面调整与媒体功能；登录第三方改包有账号和隐私风险。\n\n上游项目：https://github.com/BandarHL/BHInstagram',
    },
    {
        "bundleIdentifier": 'thebaselab.VS-Code',
        "repo": 'thebaselab/codeapp',
        "asset": lambda name: re.fullmatch(r'^Code\.ipa$', name) is not None,
        "name": 'Code App',
        "developerName": 'thebaselab',
        "subtitle": '移动代码编辑器',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/thebaselab.png',
        "description": '提供代码编辑、终端和本地语言运行环境，适合 iPhone 和 iPad 上的开发工作。\n\n上游项目：https://github.com/thebaselab/codeapp',
    },
    {
        "bundleIdentifier": 'net.sourceloc.DebToIPA',
        "repo": 'sourcelocation/DebToIPA',
        "asset": lambda name: re.fullmatch(r'^DebToIPA(?:-[^/]+)?\.ipa$', name) is not None,
        "name": 'DebToIPA',
        "developerName": 'sourcelocation',
        "subtitle": '安装包格式转换',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/sourcelocation.png',
        "description": '将兼容的 Debian 软件包转换为 IPA，供检查和整理软件包使用。\n\n上游项目：https://github.com/sourcelocation/DebToIPA',
    },
    {
        "bundleIdentifier": 'com.rileytestut.Delta',
        "repo": 'rileytestut/Delta',
        "asset": lambda name: re.fullmatch(r'^(?:Delta[-_][0-9_-]+|[0-9]+(?:_[0-9]+){1,2})\.ipa$', name) is not None,
        "name": 'Delta',
        "developerName": 'Riley Testut',
        "subtitle": '复古游戏模拟器',
        "category": 'games',
        "sourceGroup": 'games',
        "tintColor": '#8458BB',
        "iconURL": 'https://cdn.altstore.io/file/altstore/images/delta/Delta4.png',
        "description": '模拟多款任天堂掌机与主机，支持存档同步；需自行准备有权使用的游戏文件。安装包来自 AltStore 官方订阅。\n\n上游项目：https://github.com/rileytestut/Delta',
        "altSourceURL": 'https://apps.altstore.io/',
        "altStoreAssetPath": 'delta',
    },
    {
        "bundleIdentifier": 'com.flectar.mail',
        "repo": 'flectar/mail',
        "asset": lambda name: re.fullmatch(r'^flectar-mail-[^/]+-ios-arm64\.ipa$', name) is not None,
        "name": 'Flectar Mail',
        "releaseNotePrefixes": {
            ('v0.1.0-beta.2', '1001002'): (
                '上游提醒：Beta 2 首次启动会升级本机数据库；Beta 1 无法打开升级后的数据库。'
                '若考虑回退，请先查阅上游发行说明。'
            ),
        },
        "developerName": 'Flectar',
        "subtitle": '邮件客户端测试版',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/flectar.png',
        "description": 'Flectar 的 iOS 邮件客户端预览版。用于实际邮箱前请核对上游支持和隐私说明。\n\n上游项目：https://github.com/flectar/mail',
    },
    {
        "bundleIdentifier": 'com.shermanko.FullGram',
        "repo": 'shermanko/FullGram',
        "asset": lambda name: re.fullmatch(r'^Telegram\.ipa$', name) is not None,
        "name": 'FullGram',
        "developerName": 'shermanko / FullGram',
        "subtitle": '非官方 Telegram 客户端',
        "category": 'entertainment',
        "sourceGroup": 'social',
        "tintColor": '#4963BD',
        "iconURL": 'https://github.com/shermanko.png',
        "description": 'FullGram 社区维护的 Telegram 客户端；登录前请考虑会话数据与账号安全。\n\n上游项目：https://github.com/shermanko/FullGram',
    },
    {
        "bundleIdentifier": 'com.henge.app',
        "repo": 'Leviidev/Henge',
        "asset": lambda name: re.fullmatch(r'^Henge\.ipa$', name) is not None,
        "name": 'Henge',
        "developerName": 'Leviidev',
        "subtitle": 'macOS 虚拟机',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/Leviidev.png',
        "description": '在 iPhone 或 iPad 上运行 macOS 虚拟环境；资源占用较高。\n\n上游项目：https://github.com/Leviidev/Henge',
    },
    {
        "bundleIdentifier": 'org.ipawatch.app',
        "repo": 'ahalotaibi/IPA-Watch',
        "asset": lambda name: re.fullmatch(r'^IPA-Watch-[^/]+-unsigned\.ipa$', name) is not None,
        "name": 'IPA Watch',
        "developerName": 'Amer Alotaibi',
        "subtitle": 'IPA 发布跟踪',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://raw.githubusercontent.com/ahalotaibi/IPA-Watch/v1.3.1/ios/Sources/Assets.xcassets/AppIcon.appiconset/AppIcon.png',
        "description": '订阅 GitHub Releases，跟踪所选 iOS 应用的 IPA 发布。\n\n上游项目：https://github.com/ahalotaibi/IPA-Watch',
    },
    {
        "bundleIdentifier": 'app.ish.iSH',
        "repo": 'ish-app/ish',
        "asset": lambda name: re.fullmatch(r'^iSH\.ipa$', name) is not None,
        "name": 'iSH',
        "developerName": 'iSH contributors',
        "subtitle": 'Alpine Linux 终端',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/ish-app.png',
        "description": '通过用户态 x86 模拟提供 Alpine Linux 命令行。\n\n上游项目：https://github.com/ish-app/ish',
    },
    {
        "bundleIdentifier": 'Lolendor.LBox',
        "repo": 'Lolendor/LBox',
        "asset": lambda name: re.fullmatch(r'^LBox\.ipa$', name) is not None,
        "name": 'LBox',
        "developerName": 'Lolendor',
        "subtitle": 'LiveContainer 源管理',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/Lolendor.png',
        "description": '管理 LiveContainer 的应用源和订阅，需要搭配 LiveContainer 使用。\n\n上游项目：https://github.com/Lolendor/LBox',
    },
    {
        "bundleIdentifier": 'com.example.Mirarr',
        "repo": 'mirarr-app/mirarr',
        "asset": lambda name: re.fullmatch(r'^mirarr\.ipa$', name) is not None,
        "name": 'Mirarr',
        "developerName": 'Mirarr App',
        "subtitle": '电影与剧集浏览',
        "category": 'entertainment',
        "sourceGroup": 'video',
        "tintColor": '#BB674C',
        "iconURL": 'https://github.com/mirarr-app.png',
        "description": '用于浏览电影和剧集信息及管理观看记录；内容可用性由所接入服务决定。\n\n上游项目：https://github.com/mirarr-app/mirarr',
    },
    {
        "bundleIdentifier": 'com.powen.ModMyIPA',
        "repo": 'powenn/ModMyIPA',
        "asset": lambda name: re.fullmatch(r'^ModMyIPA(?:-[^/]+)?\.ipa$', name) is not None,
        "name": 'ModMyIPA',
        "developerName": 'powenn',
        "subtitle": 'IPA 包管理工具',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/powenn.png',
        "description": '可调整 IPA 的应用标识等信息，修改后可能影响登录、扩展和数据共享。\n\n上游项目：https://github.com/powenn/ModMyIPA',
    },
    {
        "bundleIdentifier": 'com.guohuiyuan.musicdl',
        "repo": 'guohuiyuan/go-music-dl',
        "asset": lambda name: re.fullmatch(r'^music-dl-ios-unsigned\.ipa$', name) is not None,
        "name": 'MusicDL',
        "developerName": 'guohuiyuan',
        "subtitle": '音乐搜索与下载',
        "category": 'entertainment',
        "sourceGroup": 'music',
        "tintColor": '#B45384',
        "iconURL": 'https://raw.githubusercontent.com/guohuiyuan/go-music-dl/main/internal/web/templates/static/images/icon.png',
        "description": '提供多来源音乐搜索与下载，请仅获取获授权的内容。\n\n上游项目：https://github.com/guohuiyuan/go-music-dl',
    },
    {
        "bundleIdentifier": 'dev.margbug.mydouyin.ios',
        "repo": 'margbug01/MyDouyin',
        "asset": lambda name: re.fullmatch(r'^mydouyin-ios-[^/]+-unsigned\.ipa$', name) is not None,
        "name": 'MyDouyin',
        "developerName": 'margbug01',
        "subtitle": '抖音内容浏览',
        "category": 'entertainment',
        "sourceGroup": 'video',
        "tintColor": '#BB674C',
        "iconURL": 'https://github.com/margbug01.png',
        "description": 'margbug01 维护的抖音内容浏览客户端；服务变化可能影响功能。\n\n上游项目：https://github.com/margbug01/MyDouyin',
        "rollingTag": 'mobile-latest',
    },
    {
        "bundleIdentifier": 'com.atebits.Tweetie2',
        "repo": 'NeoFreeBird/app',
        "asset": lambda name: re.fullmatch(r'^NeoFreeBird-sideloaded-X_7\.[0-9.]+_[0-9.]+\.ipa$', name) is not None,
        "name": 'NeoFreeBird',
        "developerName": 'NeoFreeBird contributors',
        "subtitle": '社区改版 X 客户端',
        "category": 'entertainment',
        "sourceGroup": 'social',
        "tintColor": '#4963BD',
        "iconURL": 'https://github.com/NeoFreeBird.png?size=460',
        "description": 'NeoFreeBird 团队维护的 X 修改版，带界面调整与媒体功能；登录第三方修改包存在账号和隐私风险。跟踪上游 X 外观的 v7 分支；与官方 X 和其他同标识改包互相覆盖。\n\n上游项目：https://github.com/NeoFreeBird/app',
    },
    {
        "bundleIdentifier": 'dev.faizandurrani.moe.paperback.app',
        "repo": 'Paperback-iOS/app',
        "asset": lambda name: re.fullmatch(r'^Paperback\.ipa$', name) is not None,
        "name": 'Paperback',
        "developerName": 'Paperback-iOS',
        "subtitle": '漫画阅读器',
        "category": 'books',
        "sourceGroup": 'acg',
        "tintColor": '#B7556D',
        "iconURL": 'https://github.com/Paperback-iOS.png',
        "description": '支持以扩展添加内容源、下载离线阅读和同步阅读进度。\n\n上游项目：https://github.com/Paperback-iOS/app',
    },
    {
        "bundleIdentifier": 'com.jevon.pocket8',
        "repo": 'jevonlipsey/pico-ios',
        "asset": lambda name: re.fullmatch(r'^pocket8\.ipa$', name) is not None,
        "name": 'Pocket8',
        "developerName": 'Jevon Lipsey',
        "subtitle": 'PICO-8 卡带播放器',
        "category": 'games',
        "sourceGroup": 'games',
        "tintColor": '#8458BB',
        "iconURL": 'https://github.com/jevonlipsey.png',
        "description": '在 iOS 上浏览和运行 PICO-8 虚拟主机卡带。\n\n上游项目：https://github.com/jevonlipsey/pico-ios',
    },
    {
        "bundleIdentifier": 'net.kdt.pojavlauncher',
        "repo": 'PojavLauncherTeam/PojavLauncher_iOS',
        "asset": lambda name: re.fullmatch(r'^net\.kdt\.pojavlauncher-[0-9.]+(?:-ios)?\.ipa$', name) is not None,
        "name": 'PojavLauncher',
        "developerName": 'PojavLauncherTeam',
        "subtitle": 'Java 版 Minecraft 启动器',
        "category": 'games',
        "sourceGroup": 'games',
        "tintColor": '#8458BB',
        "iconURL": 'https://github.com/PojavLauncherTeam.png',
        "description": '启动 Minecraft Java 版，需要有权使用的游戏账号；性能与设备和 JIT 条件有关。原项目已进入维护尾声，继任 Amethyst 的 iOS 开发包另由其团队发布。\n\n上游项目：https://github.com/PojavLauncherTeam/PojavLauncher_iOS',
    },
    {
        "bundleIdentifier": 'org.ppsspp.ppsspp',
        "repo": 'hrydgard/ppsspp',
        "asset": lambda name: re.fullmatch(r'^PPSSPP-iOS-v[^/]+\.ipa$', name) is not None,
        "name": 'PPSSPP',
        "developerName": 'Henrik Rydgård',
        "subtitle": 'PSP 模拟器',
        "category": 'games',
        "sourceGroup": 'games',
        "tintColor": '#8458BB',
        "iconURL": 'https://github.com/hrydgard.png',
        "description": '运行自备的 PSP 游戏，支持分辨率增强、外接手柄和即时存档。\n\n上游项目：https://github.com/hrydgard/ppsspp',
    },
    {
        "bundleIdentifier": 'org.provenance-emu.provenance.alpha',
        "repo": 'Provenance-Emu/Provenance',
        "asset": lambda name: re.fullmatch(r'^Provenance-iOS-NoExtensions\.ipa$', name) is not None,
        "name": 'Provenance Alpha',
        "developerName": 'Provenance Emu',
        "subtitle": '多系统模拟器预览版',
        "category": 'games',
        "sourceGroup": 'games',
        "tintColor": '#8458BB',
        "iconURL": 'https://github.com/Provenance-Emu.png',
        "description": 'Provenance 的 Alpha 构建，采用独立 Bundle ID 的无扩展 iOS 包；预览版可能出现回归。\n\n上游项目：https://github.com/Provenance-Emu/Provenance',
        "rollingTag": 'alpha',
    },
    {
        "bundleIdentifier": 'com.minh-ton.Reynard',
        "repo": 'minh-ton/reynard-browser',
        "asset": lambda name: re.fullmatch(r'^Reynard\.ipa$', name) is not None,
        "name": 'Reynard Browser',
        "developerName": 'minh-ton',
        "subtitle": 'Gecko 浏览器',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/minh-ton.png',
        "description": '基于 Gecko 的 iOS 浏览器，部分站点或系统集成功能可能受限。\n\n上游项目：https://github.com/minh-ton/reynard-browser',
    },
    {
        "bundleIdentifier": 'io.s2arm.games',
        "repo": 'jhaizhou-ops/S2Arm',
        "asset": lambda name: re.fullmatch(r'^S2Arm\.ipa$', name) is not None,
        "name": 'S2Arm',
        "developerName": 'jhaizhou-ops',
        "subtitle": 'Switch 模拟器测试版',
        "category": 'games',
        "sourceGroup": 'games',
        "tintColor": '#8458BB',
        "iconURL": 'https://github.com/jhaizhou-ops.png',
        "description": '用于运行自备的 Switch 游戏；兼容性因游戏和设备而异。\n\n上游项目：https://github.com/jhaizhou-ops/S2Arm',
        "prereleaseTags": {'v0.8.3'},
    },
    {
        "bundleIdentifier": 'oss.krtirtho.spotube.stable',
        "repo": 'team-spotube/spotube',
        "asset": lambda name: re.fullmatch(r'^Spotube-iOS\.ipa$', name) is not None,
        "name": 'Spotube 5 (Legacy)',
        "developerName": 'KRTirtho / Spotube Team',
        "subtitle": '旧版开源音乐客户端',
        "category": 'entertainment',
        "sourceGroup": 'music',
        "tintColor": '#B45384',
        "iconURL": 'https://github.com/KRTirtho.png',
        "description": '保留 Spotube 5 系列的 iOS 版本，适合旧系统；上游服务或插件变更可能影响使用。\n\n上游项目：https://github.com/team-spotube/spotube',
    },
    {
        "bundleIdentifier": 'org.spotube.spotube.Spotube',
        "repo": 'team-spotube/spotube',
        "asset": lambda name: re.fullmatch(r'^Spotube-ios\.ipa$', name) is not None,
        "name": 'Spotube 6',
        "developerName": 'Spotube Team',
        "subtitle": '开源音乐客户端',
        "category": 'entertainment',
        "sourceGroup": 'music',
        "tintColor": '#B45384',
        "iconURL": 'https://github.com/team-spotube.png',
        "description": 'Spotube 6 系列客户端，可按需使用插件连接音乐服务；可用性取决于插件与服务。部分版本在包内统一标为 1.0（构建 1），具体发行标签见版本说明。\n\n上游项目：https://github.com/team-spotube/spotube',
        "rollingTag": 'nightly',
        "releaseNotes": '上游在 IPA 中使用固定的版本与构建字段。发行轨道、标签和时间以本版的上游记录为准。',
    },
    {
        "bundleIdentifier": 'com.twindesk.ios',
        "repo": 'InukaAsith/TwinDesk',
        "asset": lambda name: re.fullmatch(r'^TwinDesk\.ipa$', name) is not None,
        "name": 'TwinDesk',
        "releaseNotePrefixes": {
            ('v3.5.1', '177'): (
                '上游提醒：此为 iPhone/iPad 版。免蓝牙通话音频转接仅适用于 Android 13 及以上（需无线调试或 USB 连接），不适用于 iPhone/iPad。'
                '部分 Android 设备也可能无法提供通话音频。'
            ),
        },
        "developerName": 'InukaAsith',
        "subtitle": '跨设备桌面协作',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/InukaAsith.png',
        "description": '连接 iPhone 与自己的电脑，以便在设备间协作；请只连接可信设备。\n\n上游项目：https://github.com/InukaAsith/TwinDesk',
    },
    {
        "bundleIdentifier": 'tv.twitch',
        "repo": 'gunnerkidBT/TwitchAdBlock',
        "asset": lambda name: re.fullmatch(r'^tv\.twitch-.*-TwitchAdBlock-.*-no-?plugins\.ipa$', name) is not None,
        "name": 'TwitchAdBlock',
        "developerName": 'gunnerkidBT / TwitchAdBlock contributors',
        "subtitle": '社区改版 Twitch 客户端',
        "category": 'entertainment',
        "sourceGroup": 'video',
        "tintColor": '#BB674C',
        "iconURL": 'https://github.com/gunnerkidBT.png',
        "description": 'TwitchAdBlock 维护者发布的无额外插件修改版；使用第三方改包登录有账号及隐私风险。\n\n上游项目：https://github.com/gunnerkidBT/TwitchAdBlock',
    },
    {
        "bundleIdentifier": 'com.hammerandchisel.discord',
        "repo": 'marioparaschiv/unbound',
        "asset": lambda name: re.fullmatch(r'^Unbound\.ipa$', name) is not None,
        "name": 'Unbound',
        "developerName": 'marioparaschiv / Unbound contributors',
        "subtitle": '社区改版 Discord 客户端',
        "category": 'entertainment',
        "sourceGroup": 'social',
        "tintColor": '#4963BD',
        "iconURL": 'https://github.com/marioparaschiv.png',
        "description": 'Unbound 维护方提供的 Discord 修改版，与原客户端使用同一个应用标识；可能触发平台风控。收录维护方公开的常规 iOS Loader。\n\n上游项目：https://github.com/marioparaschiv/unbound',
        "rollingTag": 'loader-latest',
        "releaseTagPattern": '(?:loader-latest|discord-[0-9.]+-ios)',
    },
    {
        "bundleIdentifier": 'com.utmapp.UTM-SE',
        "repo": 'utmapp/UTM',
        "asset": lambda name: re.fullmatch(r'^UTM-SE\.ipa$', name) is not None,
        "name": 'UTM SE',
        "developerName": 'UTM Team',
        "subtitle": '无需 JIT 的虚拟机',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://github.com/utmapp.png',
        "description": '通过解释执行运行虚拟机，适合无法使用 JIT 的设备；运行速度低于标准 UTM。\n\n上游项目：https://github.com/utmapp/UTM',
    },
    {
        "bundleIdentifier": 'stream.yattee.app',
        "repo": 'yattee/yattee',
        "asset": lambda name: re.fullmatch(r'^Yattee-[^/]+-iOS\.ipa$', name) is not None,
        "name": 'Yattee',
        "developerName": 'Yattee contributors',
        "subtitle": '开源视频客户端',
        "category": 'entertainment',
        "sourceGroup": 'video',
        "tintColor": '#BB674C',
        "iconURL": 'https://github.com/yattee.png',
        "description": '连接兼容的视频前端服务观看影片；功能取决于配置的服务实例。\n\n上游项目：https://github.com/yattee/yattee',
    },
    {
        "bundleIdentifier": "com.E5N97.helix",
        "repo": "E5N97/helix",
        "asset": lambda n: n == "Helix.ipa",
        "name": "Helix",
        "developerName": "E5N97",
        "subtitle": "游戏库与 iOS 应用运行器",
        "category": "games",
        "sourceGroup": "games",
        "tintColor": "#F2C46D",
        "iconURL": "https://raw.githubusercontent.com/E5N97/helix/main/docs/source-icon.png",
        "screenshots": [
            "https://raw.githubusercontent.com/E5N97/helix/main/docs/screenshots/ipad-console.jpg",
            "https://raw.githubusercontent.com/E5N97/helix/main/docs/screenshots/ipad-cartridges.jpg",
            "https://raw.githubusercontent.com/E5N97/helix/main/docs/screenshots/iphone-cartridges.jpg",
        ],
        "appPermissions": {
            "entitlements": [
                "com.apple.security.application-groups",
                "keychain-access-groups",
                "com.apple.developer.kernel.increased-memory-limit",
                "get-task-allow",
            ],
            "privacy": {
                "NSBluetoothAlwaysUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NFCReaderUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSSensorKitUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSSiriUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSCameraUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSNearbyInteractionAllowOnceUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSFallDetectionUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSIdentityUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSGKFriendListUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSHealthClinicalHealthRecordsShareUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSHealthUpdateUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSUserTrackingUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSMotionUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSBluetoothPeripheralUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSPhotoLibraryAddUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSLocalNetworkUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSHealthShareUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSRemindersFullAccessUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSAppleMusicUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSAlarmKitUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSSpeechRecognitionUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSLocationUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSMicrophoneUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSLocationWhenInUseUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSCalendarsWriteOnlyAccessUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSFaceIDUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSLocationAlwaysAndWhenInUseUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSHomeKitUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSCalendarsFullAccessUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSContactsUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSNearbyInteractionUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
                "NSPhotoLibraryUsageDescription": "Only asked when a game or app you run inside Helix needs it. Helix itself doesn't use it.",
            },
        },
        "installNotes": (
            "正式包最低要求 iOS / iPadOS 27.0，需保留 App Extensions（Use Main Profile）才能使用完整功能。"
            "内置 JIT 需要开发者模式以及 WireGuard 或 LocalDevVPN；权限声明来自作者官方 SideStore 源。"
            "上游另有 ios26-experimental 测试包，虽包内最低系统为 26.0，但作者明确要求测试者手动安装且官方源不收录，"
            "本源遵循正式版优先规则排除该预发布包。"
        ),
        "installNotesSource": "https://raw.githubusercontent.com/E5N97/helix/main/source.json",
        "description": (
            "Helix 是面向 iPhone 与 iPad 的游戏库和 iOS 应用运行器，支持游戏卡带式管理、横屏界面、窗口、控制器、"
            "备份、内置 JIT 以及局域网或 Tailscale 联机。应用基于 LiveContainer，开源协议为 AGPL-3.0。"
            "需要用户自行提供并信任要运行的 IPA。"
            "\n\n上游项目：https://github.com/E5N97/helix"
            "\nIPA 直连上游 GitHub Release 正式资产，需自行签名安装。"
        ),
    },

    {
        "bundleIdentifier": 'com.sociart.fpsync',
        "repo": 'soci-art/3uFPSync-iOS',
        "asset": lambda name: re.fullmatch(r'^3uFPSync-iOS-[0-9A-Za-z._+-]+-unsigned\.ipa$', name) is not None,
        "name": '3uFPSync-iOS',
        "developerName": 'soci-art',
        "subtitle": '3u 设备授权与 IPA 安装工具',
        "category": 'utilities',
        "sourceGroup": 'other',
        "tintColor": '#367C83',
        "iconURL": 'https://raw.githubusercontent.com/soci-art/3uFPSync-iOS/main/docs/icon.png',
        "appPermissions": {
            "entitlements": [
                'com.apple.developer.networking.networkextension',
                'com.apple.developer.networking.vpn.api',
            ],
            "privacy": {
                "NSLocalNetworkUsageDescription": '用于无线配对、连接本机设备服务，并完成应用授权同步与安装。',
            },
        },
        "installNotes": '上游发布的是未签名 IPA。重签名时主 App 需要注入 FPSync.entitlements，PlugIns/FPSyncTunnel.appex 需要注入 FPSyncTunnel.entitlements；两个文件只用于签名配置，不作为应用资产收录。应用包含 Network Extension packet-tunnel 回环，可读取用户导入的配对文件和 IPA，并按上游流程处理 3u/c1f2 加密包及 Apple ID/FairPlay credential。请仅使用自己有权处理的文件和凭据。',
        "installNotesSource": 'https://github.com/soci-art/3uFPSync-iOS#ipa-安装与签名',
        "description": 'iOS 上的 3uFPSync 客户端，提供无线或配对文件配对、内置 packet-tunnel 回环、3u AirFair 授权同步和 3u/c1f2 加密 IPA 安装。功能涉及本地网络、Network Extension、钥匙串中的本地源凭证以及用户导入的配对文件和 IPA。无线自配对等能力按上游说明依赖 iOS 27，安装包本身最低系统以包内元数据为准。\n\n上游项目：https://github.com/soci-art/3uFPSync-iOS\nIPA 直连该项目 GitHub Release 官方未签名资产，需自行签名安装。',
    },
    {
        "bundleIdentifier": 'top.jtmonster.jhentai',
        "repo": 'jiangtian616/JHenTai',
        "asset": lambda n: re.match('^JHenTai_[0-9]+\\.[0-9]+\\.[0-9]+\\+[0-9]+\\.ipa$', n) is not None,
        "name": 'JHenTai',
        "developerName": 'jiangtian616',
        "subtitle": '阅读 · 上游 jiangtian616',
        "category": 'books',
        "sourceGroup": 'acg',
        "tintColor": '#4E8DF5',
        "iconURL": 'https://raw.githubusercontent.com/jiangtian616/JHenTai/master/ios/Runner/Assets.xcassets/AppIcon.appiconset/Icon-App-1024x1024@1x.png',
        "installNotes": '由收录请求 #35 自动添加。Bundle ID top.jtmonster.jhentai 与上游一致，设备上已装同 ID 应用会互相覆盖。上游标注最低系统 iOS / iPadOS 15.0，源里的真实值以 IPA 内 Info.plist 为准。',
        "installNotesSource": 'https://github.com/jiangtian616/JHenTai',
        "description": (
            '一款由Flutter构建、专为E-Hentai与ExHentai打造的跨平台漫画应用'
            "\n\n上游项目：https://github.com/jiangtian616/JHenTai"
            "\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。"
        ),
    },
    {
        "bundleIdentifier": 'com.armsx.armsx1',
        "repo": 'ARMSX2/ARMSX1',
        "releaseTagPattern": r'ios-\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?',
        "asset": lambda name: name == 'ArmSX1-unsigned.ipa',
        "strictAssetSelection": True,
        "name": 'ARMSX1',
        "developerName": 'ARMSX2',
        "subtitle": 'PlayStation 模拟器',
        "category": 'games',
        "sourceGroup": 'games',
        "tintColor": '#4877CD',
        "icon": 'icons/AppIconLarge.png',
        "installNotes": '仅收录 iPhone/iPad 官方未签名 IPA，需自行签名；Apple TV 版独立发布，不在本源中。需自行准备有权使用的 PlayStation BIOS 和游戏。iOS 不支持 Android 版使用的更快 CPU 重编译器，性能因设备及游戏而异。',
        "installNotesSource": 'https://github.com/ARMSX2/ARMSX1/releases/tag/ios-0.4.0',
        "description": (
            'ARMSX2 团队开发的 PlayStation 模拟器，支持 iPhone/iPad、手柄、大屏界面、即时存档与多种游戏镜像格式。'
            '只跟踪 Apple iOS 发行标签中的 iPhone/iPad 官方安装包。\n\n'
            '上游项目：https://github.com/ARMSX2/ARMSX1\nIPA 直连官方 GitHub Release，需自行签名安装。'
        ),
    },
    {
        'bundleIdentifier': 'com.mikevillarroel.layers',
        'repo': 'mikevillarroel/layers',
        'name': 'Layers',
        'developerName': 'mikevillarroel',
        'subtitle': '主屏幕壁纸编辑',
        'category': 'utilities',
        'sourceGroup': 'other',
        'tintColor': '#4E8DF5',
        'strictAssetSelection': True,
        'installNotes': '上游提供未签名包；处理的是导出的壁纸图片，并不直接覆盖主屏幕。',
        'installNotesSource': 'https://github.com/mikevillarroel/layers/releases/tag/v1.0.7',
        'description': '将图标边框、阴影及 Dock 色调等效果合成到壁纸。\n\n上游项目：https://github.com/mikevillarroel/layers\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Layers-\\d+(?:\\.\\d+)+\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.tendiemaker.app',
        'repo': 'mikevillarroel/tendiemaker',
        'name': 'TendieMaker',
        'developerName': 'mikevillarroel',
        'subtitle': '动态锁屏壁纸制作',
        'category': 'utilities',
        'sourceGroup': 'other',
        'tintColor': '#F26D9C',
        'strictAssetSelection': True,
        'installNotes': '上游提供未签名包；壁纸导入与应用效果受系统版本及设备限制。',
        'installNotesSource': 'https://github.com/mikevillarroel/tendiemaker/releases/tag/v1.1.2',
        'description': '将用户提供的视频制作为动态锁屏壁纸包。\n\n上游项目：https://github.com/mikevillarroel/tendiemaker\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('TendieMaker-\\d+(?:\\.\\d+)+\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.mikevillarroel.tunnelspike',
        'repo': 'mikevillarroel/tunnelbox',
        'name': 'TunnelBox',
        'developerName': 'mikevillarroel',
        'subtitle': '本机回环隧道',
        'category': 'utilities',
        'sourceGroup': 'other',
        'tintColor': '#36D9AD',
        'strictAssetSelection': True,
        'installNotes': '上游明确要求开发者证书签名才能运行隧道，安装不代表隧道功能可用。',
        'installNotesSource': 'https://github.com/mikevillarroel/tunnelbox/releases/tag/v1.0.8',
        'description': '在 iPhone 上创建本机回环隧道，查看连接状态及日志。\n\n上游项目：https://github.com/mikevillarroel/tunnelbox\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('TunnelBox-\\d+(?:\\.\\d+)+\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.vsvirskyi.phoneshare',
        'repo': 'viktor-svirsky/tether',
        'name': 'Tether',
        'developerName': 'viktor-svirsky',
        'subtitle': '网络共享工具',
        'category': 'utilities',
        'sourceGroup': 'other',
        'tintColor': '#B655CE',
        'strictAssetSelection': True,
        'installNotes': 'iOS 26+；上游支持 SideStore/AltStore 自签。更新前退出 Tether；请遵守运营商套餐及网络使用规则。',
        'installNotesSource': 'https://github.com/viktor-svirsky/tether/releases/tag/v1.19.0',
        'description': '通过 WireGuard 或代理为其他设备提供网络共享。\n\n上游项目：https://github.com/viktor-svirsky/tether\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Tether\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'app.polaris.ios',
        'repo': 'capbeard/polaris',
        'name': 'Polaris',
        'developerName': 'capbeard',
        'subtitle': '侧载应用发现雷达',
        'category': 'utilities',
        'sourceGroup': 'other',
        'tintColor': '#CFA94A',
        'strictAssetSelection': True,
        'installNotes': '仅收录上游 iOS 未签名包；第三方发现结果仍需自行判断来源。',
        'installNotesSource': 'https://github.com/capbeard/polaris/releases/tag/ipa-v0.8.1',
        'description': '浏览开源 iOS 应用、搜索 IPA 发行、跟踪收藏及更新。\n\n上游项目：https://github.com/capbeard/polaris\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        'releaseTagPattern': 'ipa-v\\d+(?:\\.\\d+)+',
        "asset": lambda n: re.fullmatch('polaris-v\\d+(?:\\.\\d+)+-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'nl.jknaapen.fladder',
        'repo': 'DonutWare/Fladder',
        'name': 'Fladder',
        'developerName': 'DonutWare',
        'subtitle': 'Jellyfin 客户端',
        'category': 'entertainment',
        'sourceGroup': 'video',
        'tintColor': '#42D142',
        'strictAssetSelection': True,
        'installNotes': '需要自己的 Jellyfin 服务；此处仅跟踪编号正式发行，不混入 nightly 构建。',
        'installNotesSource': 'https://github.com/DonutWare/Fladder/releases/tag/v0.12.1',
        'description': '跨平台 Jellyfin 媒体客户端。\n\n上游项目：https://github.com/DonutWare/Fladder\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        'releaseTagPattern': 'v\\d+(?:\\.\\d+)+',
        "asset": lambda n: re.fullmatch('Fladder-iOS-\\d+(?:\\.\\d+)+\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.nuvio.media',
        'repo': 'NuvioMedia/NuvioMobile',
        'name': 'Nuvio',
        'developerName': 'NuvioMedia',
        'subtitle': '媒体库播放器',
        'category': 'entertainment',
        'sourceGroup': 'video',
        'tintColor': '#32D2CD',
        'strictAssetSelection': True,
        'installNotes': '仅提供官方 iOS full 发行包；需要用户自己的合法媒体来源。',
        'installNotesSource': 'https://github.com/NuvioMedia/NuvioMobile/releases/tag/1.1.0',
        'description': '跨平台媒体播放器，整理用户自己的媒体来源、字幕及进度。\n\n上游项目：https://github.com/NuvioMedia/NuvioMobile\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        'releaseTagPattern': '\\d+(?:\\.\\d+)+(?:-beta\\.\\d+)?',
        "asset": lambda n: re.fullmatch('nuvio-\\d+(?:\\.\\d+)+(?:-beta\\.\\d+)?-full-release\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.kyumin.Music.Luma',
        'repo': 'GimGyumin/Luma-Music',
        'name': 'Luma Music',
        'developerName': 'GimGyumin',
        'subtitle': '自托管音乐播放器',
        'category': 'entertainment',
        'sourceGroup': 'music',
        'tintColor': '#D043B2',
        'strictAssetSelection': True,
        'installNotes': '需要用户自己的音乐服务器。当前为 RC 预览，iOS/iPadOS 18.6+；IPA 不包含 Apple Watch 客户端。',
        'installNotesSource': 'https://github.com/GimGyumin/Luma-Music/releases/tag/v1.0.0-rc4',
        'description': '用于 Navidrome、OpenSubsonic 与 Jellyfin 自托管音乐库的原生 iOS 播放器。\n\n上游项目：https://github.com/GimGyumin/Luma-Music\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Luma-\\d+(?:\\.\\d+)+(?:-\\.?RC\\d+)?\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.md3music.md3music',
        'repo': 'EPXiaohua/MD3Music-iOS',
        'name': 'MD3Music',
        'developerName': 'EPXiaohua',
        'subtitle': 'Material Design 音乐播放器',
        'category': 'entertainment',
        'sourceGroup': 'music',
        'tintColor': '#4E8DF5',
        'strictAssetSelection': True,
        'installNotes': '收录标准版，不与 3D 封面版混用；上游说明 AltStore 等签名工具主应用可用但小组件可能不刷新，升级后需重新添加小组件。',
        'installNotesSource': 'https://github.com/EPXiaohua/MD3Music-iOS/releases/tag/v6.4.1%2B56',
        'description': 'MD3Music 的 iOS 移植，支持本地曲库与播放管理。\n\n上游项目：https://github.com/EPXiaohua/MD3Music-iOS\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('MD3Music-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.weiranzhang.Hackers',
        'repo': 'weiran/Hackers',
        'name': 'Hackers',
        'developerName': 'weiran',
        'subtitle': 'Hacker News 客户端',
        'category': 'entertainment',
        'sourceGroup': 'social',
        'tintColor': '#F26D9C',
        'strictAssetSelection': True,
        'installNotes': '上游 IPA 需自行签名；登录及小组件功能未做真机验证。',
        'installNotesSource': 'https://github.com/weiran/Hackers/releases/tag/v5.7.0%2B183',
        'description': '原生 Swift Hacker News 阅读和讨论客户端。\n\n上游项目：https://github.com/weiran/Hackers\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Hackers\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.epiboly.legado',
        'repo': 'Aminark/legado-ios',
        'name': '小浣熊阅读',
        'developerName': 'Aminark',
        'subtitle': '小说与电子书阅读器',
        'category': 'books',
        'sourceGroup': 'acg',
        'tintColor': '#36D9AD',
        'strictAssetSelection': True,
        'installNotes': '使用自己有权访问的书源；官方提供 iOS/iPadOS 未签名 IPA。',
        'installNotesSource': 'https://github.com/Aminark/legado-ios/releases/tag/v0.1.30',
        'description': '支持阅读书源、本地 TXT/EPUB、离线阅读与 WebDAV 同步。\n\n上游项目：https://github.com/Aminark/legado-ios\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('legado-ios-v\\d+(?:\\.\\d+)+-build\\d+-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.maskarauder.micdrop',
        'repo': 'maskarauder/MicDrop',
        'name': 'MicDrop',
        'developerName': 'maskarauder',
        'subtitle': '无线音频桥接',
        'category': 'utilities',
        'sourceGroup': 'other',
        'tintColor': '#B655CE',
        'strictAssetSelection': True,
        'installNotes': '需桌面端配合，并按实际用途授予麦克风及本地网络权限。',
        'installNotesSource': 'https://github.com/maskarauder/MicDrop/releases/tag/v0.1.10',
        'description': '通过 Wi-Fi 和 WebRTC 在手机与桌面电脑之间桥接扬声器与麦克风音频。\n\n上游项目：https://github.com/maskarauder/MicDrop\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('MicDrop-\\d+(?:\\.\\d+)+-ios-arm64-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.moffatman.chan',
        'repo': 'moffatman/chan',
        'name': 'Chance',
        'developerName': 'moffatman',
        'subtitle': '图片论坛客户端',
        'category': 'entertainment',
        'sourceGroup': 'social',
        'tintColor': '#CFA94A',
        'strictAssetSelection': True,
        'installNotes': '上游 v1.2.9+126 变更数据库格式，降级前需事先备份；使用第三方论坛须注意内容与隐私。',
        'installNotesSource': 'https://github.com/moffatman/chan/releases/tag/v1.2.9%2B126-forked-engine',
        'description': 'Flutter 图片论坛浏览器，支持多栏、媒体浏览与收藏。\n\n上游项目：https://github.com/moffatman/chan\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        'releaseTagPattern': 'v\\d+(?:\\.\\d+)+\\+\\d+-forked-engine',
        "asset": lambda n: re.fullmatch('Chance\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'MikeMichael225.qBitControl',
        'repo': 'Michael-128/qBitControl',
        'name': 'qBitControl',
        'developerName': 'Michael-128',
        'subtitle': 'qBittorrent 远程管理',
        'category': 'utilities',
        'sourceGroup': 'other',
        'tintColor': '#42D142',
        'strictAssetSelection': True,
        'installNotes': '需自行配置有权管理的 qBittorrent Web UI；当前最新 IPA 为预发布构建。',
        'installNotesSource': 'https://github.com/Michael-128/qBitControl/releases/tag/build-ci-1.4.2-22',
        'description': '从 iOS 管理用户自己的 qBittorrent 服务。\n\n上游项目：https://github.com/Michael-128/qBitControl\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('qBitControl\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.kaichuan.bilifast',
        'repo': 'KaiC5504/BiliFast',
        'name': 'BiliFast',
        'developerName': 'KaiC5504',
        'subtitle': '原生 B 站客户端',
        'category': 'entertainment',
        'sourceGroup': 'video',
        'tintColor': '#4E8DF5',
        'strictAssetSelection': True,
        'installNotes': 'iOS/iPadOS 26+；需自行签名，登录为可选第三方服务操作。',
        'installNotesSource': 'https://github.com/KaiC5504/BiliFast/releases/tag/v1.7.0-1',
        'description': '第三方 Bilibili iOS/iPadOS 视频浏览客户端。\n\n上游项目：https://github.com/KaiC5504/BiliFast\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('BiliFast-\\d+(?:\\.\\d+)+\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'dev.bilisail.bilisail',
        'repo': 'CKopoer/BiliSail',
        'name': '哔帆 BiliSail',
        'developerName': 'CKopoer',
        'subtitle': '跨平台 B 站客户端',
        'category': 'entertainment',
        'sourceGroup': 'video',
        'tintColor': '#F26D9C',
        'strictAssetSelection': True,
        'installNotes': '仅 iOS ARM64 未签名包；默认读取剪贴板识别播放链接，可在设置关闭。',
        'installNotesSource': 'https://github.com/CKopoer/BiliSail/releases/tag/v1.3.5%2B4',
        'description': '支持多标签、弹幕、播放、下载及投屏的开源第三方客户端。\n\n上游项目：https://github.com/CKopoer/BiliSail\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('BiliSail-\\d+(?:\\.\\d+)+\\+\\d+-ios-arm64-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.rayc.cilicili',
        'repo': 'Rone89/cilicili',
        'name': 'cilicili',
        'developerName': 'Rone89',
        'subtitle': 'SwiftUI B 站客户端',
        'category': 'entertainment',
        'sourceGroup': 'video',
        'tintColor': '#36D9AD',
        'strictAssetSelection': True,
        'installNotes': '需自行签名；遵守平台服务条款，登录未做真机验证。',
        'installNotesSource': 'https://github.com/Rone89/cilicili/releases/tag/v2.3.2',
        'description': '原生 SwiftUI 的第三方 Bilibili 浏览、动态、视频与弹幕客户端。\n\n上游项目：https://github.com/Rone89/cilicili\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('bili-release-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.huami.awe',
        'repo': 'huami1314/Awe',
        'name': 'Awe',
        'developerName': 'huami1314',
        'subtitle': '第三方抖音客户端',
        'category': 'entertainment',
        'sourceGroup': 'video',
        'tintColor': '#B655CE',
        'strictAssetSelection': True,
        'installNotes': '上游标明 iOS 26+；非抖音官方客户端，互动需账号登录。',
        'installNotesSource': 'https://github.com/huami1314/Awe/releases/tag/v1.1.2',
        'description': '原生 iOS 抖音视频浏览及互动客户端。\n\n上游项目：https://github.com/huami1314/Awe\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Awe\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'me.rrmm.douduo',
        'repo': '81199000/DouDuo',
        'name': '抖多',
        'developerName': '81199000',
        'subtitle': '第三方抖音客户端',
        'category': 'entertainment',
        'sourceGroup': 'video',
        'tintColor': '#CFA94A',
        'strictAssetSelection': True,
        'installNotes': '仅上游未签名 IPA，非官方客户端；按需使用自己有权访问的内容与账号。',
        'installNotesSource': 'https://github.com/81199000/DouDuo/releases/tag/v3.4.0',
        'description': '原生 SwiftUI 的短视频、评论、直播及私信客户端。\n\n上游项目：https://github.com/81199000/DouDuo\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('DouDuo-\\d+(?:\\.\\d+)+-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.music.bitchord',
        'repo': 'maanya145/BitChord-iOS',
        'name': 'BitChord',
        'developerName': 'maanya145',
        'subtitle': 'YouTube Music 客户端',
        'category': 'entertainment',
        'sourceGroup': 'music',
        'tintColor': '#42D142',
        'strictAssetSelection': True,
        'installNotes': '第三方客户端，不含音乐版权授权；请使用合法曲库与服务。',
        'installNotesSource': 'https://github.com/maanya145/BitChord-iOS/releases/tag/v1.3.1',
        'description': 'BitChord 的 iOS 移植，支持本地音乐文件及网络共享曲库。\n\n上游项目：https://github.com/maanya145/BitChord-iOS\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('BitChord-\\d+(?:\\.\\d+)+-\\d+\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.beans.app',
        'repo': 'XIaodou0416/Beans-Music',
        'name': 'Beans Music',
        'developerName': 'XIaodou0416',
        'subtitle': '第三方音乐播放器',
        'category': 'entertainment',
        'sourceGroup': 'music',
        'tintColor': '#32D2CD',
        'strictAssetSelection': True,
        'installNotes': '上游仅供学习；请使用有权访问的音乐资源。',
        'installNotesSource': 'https://github.com/XIaodou0416/Beans-Music/releases/tag/v1.6.6',
        'description': 'iOS 液态玻璃风格第三方音乐播放器。\n\n上游项目：https://github.com/XIaodou0416/Beans-Music\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Beans-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'io.github.vrcmteam.vrcm',
        'repo': 'vrcm-team/VRCM',
        'name': 'VRCM',
        'developerName': 'vrcm-team',
        'subtitle': 'VRChat 社交伴侣',
        'category': 'entertainment',
        'sourceGroup': 'social',
        'tintColor': '#D043B2',
        'strictAssetSelection': True,
        'installNotes': '需自行登录 VRChat；上游新增使用统计，可在隐私与数据中关闭。',
        'installNotesSource': 'https://github.com/vrcm-team/VRCM/releases/tag/1.1.7',
        'description': '跨平台 VRChat 好友与社区信息管理客户端。\n\n上游项目：https://github.com/vrcm-team/VRCM\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('VRCM-v\\d+(?:\\.\\d+)+\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'ani.aayush262.dartotsu',
        'repo': 'aayush2622/Dartotsu',
        'name': 'Dartotsu',
        'developerName': 'aayush2622',
        'subtitle': '动漫与漫画追踪',
        'category': 'books',
        'sourceGroup': 'acg',
        'tintColor': '#4E8DF5',
        'strictAssetSelection': True,
        'installNotes': '第三方扩展和媒体来源需用户自行审核并合法使用。',
        'installNotesSource': 'https://github.com/aayush2622/Dartotsu/releases/tag/v1.2.2',
        'description': '基于 Dantotsu 的多平台追踪和浏览客户端。\n\n上游项目：https://github.com/aayush2622/Dartotsu\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Dartotsu-iOS-v\\d+(?:\\.\\d+)+\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.coolapk.desktop',
        'repo': 'coolapk-desktop/coolapk-desktop',
        'name': '酷安跨平台版',
        'developerName': 'coolapk-desktop',
        'subtitle': '第三方酷安客户端',
        'category': 'entertainment',
        'sourceGroup': 'social',
        'tintColor': '#F26D9C',
        'strictAssetSelection': True,
        'installNotes': '本源仅 iPhone/iPad ARM64 未签名 IPA；当前为预发布，账号凭据由用户自行管理。',
        'installNotesSource': 'https://github.com/coolapk-desktop/coolapk-desktop/releases/tag/v1.53.0-beta.3',
        'description': '跨平台非官方酷安社区客户端。\n\n上游项目：https://github.com/coolapk-desktop/coolapk-desktop\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('coolapk-v\\d+(?:\\.\\d+)+(?:-beta\\.\\d+)?-ios-arm64-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'app.asxw.s001.ios',
        'repo': 'AsrielXuwu/swift-c001apk',
        'name': 'Swift C001APK',
        'developerName': 'AsrielXuwu',
        'subtitle': '原生酷安客户端',
        'category': 'entertainment',
        'sourceGroup': 'social',
        'tintColor': '#36D9AD',
        'strictAssetSelection': True,
        'installNotes': '仅跟踪带版本号的官方未签名资产，不重收同 SHA 的固定别名；不与其他酷安客户端混用账户凭据。',
        'installNotesSource': 'https://github.com/AsrielXuwu/swift-c001apk/releases/tag/v3.0.0',
        'description': 'SwiftUI 原生第三方酷安客户端。\n\n上游项目：https://github.com/AsrielXuwu/swift-c001apk\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Swift-C001APK-v\\d+(?:\\.\\d+)+-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'io.github.johnny901901901.applesauce',
        'repo': '0xjohnnydev/Applesauce',
        'name': 'Applesauce',
        'developerName': '0xjohnnydev',
        'subtitle': '32 位 iPhone 游戏模拟器',
        'category': 'entertainment',
        'sourceGroup': 'games',
        'tintColor': '#B655CE',
        'strictAssetSelection': True,
        'installNotes': '收录普通未签名版，不包含 TrollStore 或永久 JIT 版。包内最低 iOS 15，正常运行需 JIT，iOS 17.4+ 可用上游文档中的侧载路线；较老系统限制见上游。游戏需自备有权使用的副本。',
        'installNotesSource': 'https://github.com/0xjohnnydev/Applesauce/releases/tag/ios-v0.4.2-touch-fix',
        'description': 'touchHLE/HyperHLE 的独立 iOS 移植，运行支持的旧款 32 位 iPhone 游戏。\n\n上游项目：https://github.com/0xjohnnydev/Applesauce\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        'releaseTagPattern': 'ios-v\\d+(?:\\.\\d+)+(?:-[A-Za-z0-9-]+)?',
        "asset": lambda n: re.fullmatch('Applesauce-iOS-(?!.*trollstore)(?:(?:\\d+(?:\\.\\d+)+)(?:-[A-Za-z0-9-]+)?-)?unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'dev.twilitrealm.dusk',
        'repo': 'TwilitRealm/dusklight',
        'name': 'Dusklight',
        'developerName': 'TwilitRealm',
        'subtitle': '经典冒险游戏移植',
        'category': 'entertainment',
        'sourceGroup': 'games',
        'tintColor': '#CFA94A',
        'strictAssetSelection': True,
        'installNotes': '仅收录官方 iOS ARM64 发行；游戏资源须自行准备有权使用的副本。',
        'installNotesSource': 'https://github.com/TwilitRealm/dusklight/releases/tag/v2.0.4',
        'description': '跨平台经典冒险游戏引擎移植。\n\n上游项目：https://github.com/TwilitRealm/dusklight\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Dusklight-v\\d+(?:\\.\\d+)+-ios-arm64\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.ephone.app',
        'repo': 'ePhone-ios/ePhone',
        'name': 'ePhone',
        'developerName': 'ePhone-ios',
        'subtitle': '手机系统模拟器',
        'category': 'utilities',
        'sourceGroup': 'other',
        'tintColor': '#42D142',
        'strictAssetSelection': True,
        'installNotes': '官方 ad-hoc IPA 仍需自行签名；系统镜像需另行准备并遵守其授权，JIT 为可选加速，实际性能与储存需求因系统而异。',
        'installNotesSource': 'https://github.com/ePhone-ios/ePhone/releases/tag/v2.2.18-build.85',
        'description': '在 iPhone/iPad 上运行虚拟手机与移动操作系统。\n\n上游项目：https://github.com/ePhone-ios/ePhone\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('ePhone-\\d+(?:\\.\\d+)+-adhoc\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.iky.dsmgr',
        'repo': 'kuroyukihime0/DSMgr',
        'name': 'DSMgr',
        'developerName': 'kuroyukihime0',
        'subtitle': '群晖 NAS 管理',
        'category': 'utilities',
        'sourceGroup': 'tools',
        'tintColor': '#4E8DF5',
        'strictAssetSelection': True,
        'installNotes': '官方未签名 IPA；仅连接自己有权管理的 NAS，妥善保护管理员凭据。',
        'installNotesSource': 'https://github.com/kuroyukihime0/DSMgr/releases/tag/v1.8.10',
        'description': '面向 Synology DSM 的跨平台 NAS 管理客户端，支持文件、照片、容器和服务器状态。\n\n上游项目：https://github.com/kuroyukihime0/DSMgr\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('DSMgr-\\d+(?:\\.\\d+)+\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.lollipopkit.toolbox',
        'repo': 'lollipopkit/ServerBox',
        'name': 'ServerBox',
        'developerName': 'lollipopkit',
        'subtitle': '服务器运维工具',
        'category': 'utilities',
        'sourceGroup': 'tools',
        'tintColor': '#F26D9C',
        'strictAssetSelection': True,
        'installNotes': '仅官方 NoSign 包；远程操作须有授权，保护 SSH 密钥及服务器凭据。',
        'installNotesSource': 'https://github.com/lollipopkit/ServerBox/releases/tag/v1.0.2304',
        'description': '跨平台服务器监控、SSH/Mosh、SFTP、容器管理客户端。\n\n上游项目：https://github.com/lollipopkit/ServerBox\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('ServerBox_v\\d+(?:\\.\\d+)+_NoSign\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.ishtiaqsyed.StatsForIOS',
        'repo': 'ishtiaq156/stats',
        'name': 'Stats',
        'developerName': 'ishtiaq156',
        'subtitle': 'Mac 系统监控',
        'category': 'utilities',
        'sourceGroup': 'tools',
        'tintColor': '#36D9AD',
        'strictAssetSelection': True,
        'installNotes': '需安装配套 Mac 客户端；上游称 iPhone 预览版，iPad 原生支持未完成，配对协议未独立安全审计。仓库发行标签与移动端实际版本独立。',
        'installNotesSource': 'https://github.com/ishtiaq156/stats/releases/tag/v0.3.27',
        'description': '通过本地配对查看 Mac CPU、内存与活动。\n\n上游项目：https://github.com/ishtiaq156/stats\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Stats-v\\d+(?:\\.\\d+)+-iOS\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'io.nekohasekai.screensharing',
        'repo': 'nekohasekai/open-screen-sharing',
        'name': 'Open Screen Sharing',
        'developerName': 'nekohasekai',
        'subtitle': '远程桌面客户端',
        'category': 'utilities',
        'sourceGroup': 'tools',
        'tintColor': '#B655CE',
        'strictAssetSelection': True,
        'installNotes': '仅编号发行版，不混用独立 nightly 轨道；连接自己有权访问的设备。',
        'installNotesSource': 'https://github.com/nekohasekai/open-screen-sharing/releases/tag/v1.1.1',
        'description': '跨平台远程桌面及屏幕共享客户端。\n\n上游项目：https://github.com/nekohasekai/open-screen-sharing\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        'releaseTagPattern': 'v\\d+(?:\\.\\d+)+',
        "asset": lambda n: re.fullmatch('OpenScreenSharing\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.sngx.getipa',
        'repo': 'sngxpro3/Getipa',
        'name': 'Getipa',
        'developerName': 'sngxpro3',
        'subtitle': 'IPA 发行浏览',
        'category': 'utilities',
        'sourceGroup': 'tools',
        'tintColor': '#CFA94A',
        'strictAssetSelection': True,
        'installNotes': '上游提供未签名 IPA；第三方下载与签名工具的来源及权限需自行核对。',
        'installNotesSource': 'https://github.com/sngxpro3/Getipa/releases/tag/v1.5.9',
        'description': '从 GitHub Release 浏览并下载 IPA、跟踪更新。\n\n上游项目：https://github.com/sngxpro3/Getipa\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Getipa-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.mcxen.ZFeed',
        'repo': 'mcxen/ZFeed',
        'name': '知新 ZFeed',
        'developerName': 'mcxen',
        'subtitle': 'RSS 阅读器',
        'category': 'utilities',
        'sourceGroup': 'tools',
        'tintColor': '#42D142',
        'strictAssetSelection': True,
        'installNotes': '支持本地无需登录；如使用第三方同步服务，应妥善保护账户凭据。',
        'installNotesSource': 'https://github.com/mcxen/ZFeed/releases/tag/v0.0.5',
        'description': '支持本地 RSS、Atom、JSON Feed、Feedly 及 Inoreader 的阅读器。\n\n上游项目：https://github.com/mcxen/ZFeed\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('zfeed-v\\d+(?:\\.\\d+)+-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.liuliuya.PiliNative',
        'repo': 'liuliuya2333/LiLite',
        'name': '轻哩 LiLite',
        'developerName': 'liuliuya2333',
        'subtitle': '原生 B 站播放器',
        'category': 'entertainment',
        'sourceGroup': 'video',
        'tintColor': '#32D2CD',
        'strictAssetSelection': True,
        'installNotes': 'PolyForm Noncommercial 1.0.0；此处仅直连上游公开未签名资产，不重打包。第三方账号登录需谨慎。',
        'installNotesSource': 'https://github.com/liuliuya2333/LiLite/releases/tag/v1.0.80',
        'description': '支持 mpv/AVPlayer、弹幕及原生 iOS/iPadOS 界面的非官方 B 站客户端。\n\n上游项目：https://github.com/liuliuya2333/LiLite\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('LiLite-\\d+(?:\\.\\d+)+-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'life.vae.Swiftlili',
        'repo': 'un1dea/Swiftlili',
        'name': 'Swiftlili',
        'developerName': 'un1dea',
        'subtitle': '非官方 B 站客户端',
        'category': 'entertainment',
        'sourceGroup': 'video',
        'tintColor': '#D043B2',
        'strictAssetSelection': True,
        'installNotes': '仅 iPhoneOS 版；不混入同发行的 tvOS/macOS 资产。请遵守平台服务条款。',
        'installNotesSource': 'https://github.com/un1dea/Swiftlili/releases/tag/v2.3.0',
        'description': '原生 SwiftUI/UIKit 视频及弹幕客户端，支持 iPhone 和 iPad。\n\n上游项目：https://github.com/un1dea/Swiftlili\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Swiftlili-\\d+(?:\\.\\d+)+-iOS\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'app.altriayu.jellume',
        'repo': 'eater-altria/Jellume',
        'name': 'Jellume',
        'developerName': 'eater-altria',
        'subtitle': '自托管媒体播放器',
        'category': 'entertainment',
        'sourceGroup': 'video',
        'tintColor': '#4E8DF5',
        'strictAssetSelection': True,
        'installNotes': '需自行配置有权访问的服务器；仅 direct 发行轨道的 iOS 未签名包。',
        'installNotesSource': 'https://github.com/eater-altria/Jellume/releases/tag/direct-v1.38.0%2B179-g1f70840be093',
        'description': '播放 Jellyfin、Emby、WebDAV 与 SMB 媒体库。\n\n上游项目：https://github.com/eater-altria/Jellume\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        'releaseTagPattern': 'direct-v\\d+(?:\\.\\d+)+\\+\\d+-g[0-9a-f]+',
        "asset": lambda n: re.fullmatch('Jellume-\\d+(?:\\.\\d+)+-ios-unsigned\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.antunes.app',
        'repo': 'Anyu1014/Antunes',
        'name': 'Antunes',
        'developerName': 'Anyu1014',
        'subtitle': '聚合音乐客户端',
        'category': 'entertainment',
        'sourceGroup': 'music',
        'tintColor': '#F26D9C',
        'strictAssetSelection': True,
        'installNotes': '第三方客户端、自行签名；请使用有权访问的音乐和服务，妥善保护账号凭据。',
        'installNotesSource': 'https://github.com/Anyu1014/Antunes/releases/tag/5.9',
        'description': '支持多个音乐服务、自有曲库、歌单与播放管理。\n\n上游项目：https://github.com/Anyu1014/Antunes\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Antunes-\\d+(?:\\.\\d+)+\\.ipa', n) is not None,
    },
    {
        'bundleIdentifier': 'com.jerkgram.ios',
        'repo': 'jerkgram/Jerkgram-iOS',
        'name': 'Jerkgram',
        'developerName': 'jerkgram',
        'subtitle': '独立 Telegram 客户端',
        'category': 'entertainment',
        'sourceGroup': 'social',
        'tintColor': '#36D9AD',
        'strictAssetSelection': True,
        'installNotes': '当前发布 2.0.1 实际包内 Telegram 版本 13.5/build 248；上游明确不含推送通知，需自行签名，注意第三方账号及隐私。',
        'installNotesSource': 'https://github.com/jerkgram/Jerkgram-iOS/releases/tag/v2.0.1',
        'description': '独立 iOS Telegram 客户端，支持消息浏览和界面自定义。\n\n上游项目：https://github.com/jerkgram/Jerkgram-iOS\nIPA 直连该项目 GitHub Release 官方资产，需自行签名安装。',
        "asset": lambda n: re.fullmatch('Jerkgram-\\d+(?:\\.\\d+)+(?:-Build\\d+)?\\.ipa', n) is not None,
    },
    {
        "repo": "ltchipotle/LemoNX.Binaries",
        "authorFeed": "https://ltchipotle.codeberg.page/LemoNX.Binaries/source.json",
        "bundleIdentifier": "com.ltchipotle.LemoNX",
        "asset": lambda n: re.fullmatch(r"LemoNX-\d{4}\.\d{2}\.\d{2}-\d+\.ipa", n) is not None,
        "name": "LemoNX",
        "developerName": "ltchipotle",
        "subtitle": "Nintendo Switch 模拟器",
        "description": "面向 iPhone / iPad 的 Switch 模拟器。IPA 直连作者 Codeberg 版本化发行，需使用有权使用的游戏及固件。\n\n上游：https://codeberg.org/ltchipotle/LemoNX.Binaries",
        "category": "games",
        "sourceGroup": "games",
        "tintColor": "#D8C24C",
        "iconURL": "https://github.com/laincat.png?size=512",
        "installNotes": "作者发布的 IPA 需自行签名；JIT、游戏数据与固件要求参见作者说明。仅核验实际设备包和 SHA-256，不代表真机兼容或游戏可运行。",
        "installNotesSource": "https://ltchipotle.codeberg.page/LemoNX.Binaries/source.json",
        "strictAssetSelection": True,
    },
    {
        "repo": "mikevillarroel/mikebuilds-source",
        "authorFeed": "https://mikevillarroel.github.io/mikebuilds-source/source.json",
        "bundleIdentifier": "com.mikevillarroel.buildbox",
        "asset": lambda n: re.fullmatch(r"BuildBox-\d+(?:\.\d+)+\.ipa", n) is not None,
        "name": "BuildBox",
        "developerName": "MikeBuilds",
        "subtitle": "本机 IPA 构建及签名工具",
        "description": "作者提供的编译、签名、管理 IPA 工具。安装包固定到经核验的上游 Git 提交，不使用 mutable main 下载直链。",
        "category": "utilities",
        "sourceGroup": "tools",
        "tintColor": "#2F7CF6",
        "iconURL": "https://mikevillarroel.github.io/mikebuilds-source/icons/buildbox.png",
        "installNotes": "签名工具涉及开发者证书、描述文件、Apple ID 和配对数据；仅使用自己有权管理的账号及文件，不向不可信服务交付凭据。本源未验证实际登录、签名或安装功能。",
        "installNotesSource": "https://mikevillarroel.github.io/mikebuilds-source/source.json",
        "strictAssetSelection": True,
    },
]
