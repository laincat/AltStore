# Laincat 工具箱 — SideStore / AltStore / LiveContainer 源文件

自用的 iOS 侧载源（源名称 **Laincat 工具箱**，图标是 [@laincat](https://github.com/laincat) 的 GitHub 头像）：收录 121 个 iOS 应用，**自动跟随上游 GitHub Release 更新**。

三个客户端都能用：**SideStore / AltStore / LiveContainer**。

> ⚠️ SideStore、AltStore 与 LiveContainer 的解析逻辑**不一样**，同一个源在两边看到的东西可能不同。
> 三个客户端的默认安装项都跟随最新适用 IPA。预发布会在版本说明中标出，LiveContainer 也会显示 BETA 角标。
> 详见 [docs/clients.md](docs/clients.md)。

## 添加订阅

| 订阅 | 内容 | CNB | GitHub |
|---|---|---|---|
| ACG 与阅读 | 动画、漫画、轻小说、插画与电子阅读 | [订阅](https://cnb.cool/laincat/AltStore/-/git/raw/main/apps-acg.json) | [订阅](https://github.com/laincat/AltStore/releases/download/latest/apps-acg.json) |
| 游戏与模拟器 | 游戏、游戏机模拟器与游戏启动器 | [订阅](https://cnb.cool/laincat/AltStore/-/git/raw/main/apps-games.json) | [订阅](https://github.com/laincat/AltStore/releases/download/latest/apps-games.json) |
| 工具与其他 | 实用工具、开发、虚拟机、远程桌面等 | [订阅](https://cnb.cool/laincat/AltStore/-/git/raw/main/apps-other.json) | [订阅](https://github.com/laincat/AltStore/releases/download/latest/apps-other.json) |
| 影视与视频 | 电影、剧集、短视频与视频播放器 | [订阅](https://cnb.cool/laincat/AltStore/-/git/raw/main/apps-video.json) | [订阅](https://github.com/laincat/AltStore/releases/download/latest/apps-video.json) |
| 音乐 | 音乐播放器、客户端与曲库工具 | [订阅](https://cnb.cool/laincat/AltStore/-/git/raw/main/apps-music.json) | [订阅](https://github.com/laincat/AltStore/releases/download/latest/apps-music.json) |
| 社交与通讯 | 社交平台、论坛与即时通讯 | [订阅](https://cnb.cool/laincat/AltStore/-/git/raw/main/apps-social.json) | [订阅](https://github.com/laincat/AltStore/releases/download/latest/apps-social.json) |

在客户端的「源」页点 `+`，每类选一个地址添加。分类源按三端最低的浏览上限控制在 50 项内，完整列表的源码依据见 [客户端说明](docs/clients.md)。

原三个分类源的地址和标识继续有效，订阅者直接刷新即可。原 ACG 源的通用视频与音乐应用分别移至「影视与视频」「音乐」。原工具源中的社交应用移至「社交与通讯」，UTM 从游戏源移至「工具与其他」。可按需添加这些订阅。

总源继续提供全部记录，便于检索和兼容旧订阅。希望在 LiveContainer 中浏览全部应用时，可添加分类源。为避免同一应用重复显示，按需选择总源或分类源。[CNB 总源](https://cnb.cool/laincat/AltStore/-/git/raw/main/apps.json) · [GitHub 总源](https://github.com/laincat/AltStore/releases/download/latest/apps.json)

## 想收录应用？

在 Issues 里按「收录请求」模板提一条，**维护者加上 `收录请求` label** 后就会自动收录：解析正文 → 校验字段与上游 Release 资产 → 写进 `tools/apps_upstream.py` → 跑完整门禁 → 提交 → 评论致谢 → 关闭 issue。

必填：**应用名称、上游仓库、Bundle ID、分类、简介**（分类决定进哪份订阅，简介会原样写进源里的描述）。最低系统、图标、IPA 匹配规则可以留空，留空时走默认值或按仓库现有 Release 资产推断。

| label | 含义 | 怎么办 |
|---|---|---|
| `收录请求` | 唯一的触发门禁，只有维护者加 | 加上即开始；没有它的 issue 一律不处理 |
| `待补充信息` | 正文缺必填项（含分类、简介）、分类无法识别，或上游找不到可用 `.ipa` | 补齐正文后重新加一次 `收录请求` |
| `自动收录失败` | 门禁没过，工作树已自动回滚，`main` 未被改动 | 看评论里的错误摘要改好后重新加 label |
| `已收录` | 已合并进目录，issue 已关闭 | — |

机器人添加标签和评论时不会再次触发流水线。收录按 Bundle ID 去重。同一上游仓库中的独立 iOS 应用需要不同的 Bundle ID 和可分别匹配的 IPA。

## 应用清单

**Recon Bolt Revived 2.6：**「工具与其他」和总源默认提供小组件版（占用 2 个 App ID）；要节省一个 App ID，可到[上游发布页](https://github.com/TMaume/Recon-Bolt-Revived/releases)下载 NoWidgets IPA 手动侧载。两个包的主应用 Bundle ID 和版本号相同，因此不在同一订阅中列成两个安装选项。

<!-- apps:begin -->
| 应用 | Bundle ID | 默认版本 | 最低系统 | 发行状态 | 上游 |
|---|---|---|---|---|---|
| AerioTV | `app.molinete.aerio` | 1.8.45 | iOS 18.0+ | 正式 | [jonzey231/AerioTV](https://github.com/jonzey231/AerioTV) |
| Aidoku | `app.aidoku.Aidoku` | 0.9.1 | iOS 15.0+ | 正式 | [Aidoku/Aidoku](https://github.com/Aidoku/Aidoku) |
| AirCard | `com.mak5er.aircard` | 1.3.2 | iOS 18.0+ | 正式 | [Mak5er/AirCard-iOS](https://github.com/Mak5er/AirCard-iOS) |
| AltStore | `com.rileytestut.AltStore` | 2.3.4 | iOS 17.4+ | 正式 | [AltStore 官方源](https://apps.altstore.io/) |
| AniBaka | `ani.baka` | 5.3.0 | iOS 13.0+ | 正式 | [AniBakaBaka/AniBaka](https://github.com/AniBakaBaka/AniBaka) |
| AniBee | `com.toji.anibee` | 2.5.0 | iOS 15.6+ | 正式 | [sezkc16/anibee](https://github.com/sezkc16/anibee) |
| AniCh | `app.anich` | 1.5.31 | iOS 12.0+ | 正式 | [Sle2p/AniCh](https://github.com/Sle2p/AniCh) |
| AnimeFlow | `com.ligg.animeflow` | 2.8.0 | iOS 15.0+ | 正式 | [openAnimeFlow/AnimeFlow](https://github.com/openAnimeFlow/AnimeFlow) |
| Animeko | `org.animeko.animeko` | 6.4.1 | iOS 16.0+ | 正式 | [open-ani/animeko](https://github.com/open-ani/animeko) |
| Apollo Reborn | `com.christianselig.Apollo` | 4.2.1 | iOS 15.0+ | 正式 | [Apollo-Reborn/Apollo-Reborn](https://github.com/Apollo-Reborn/Apollo-Reborn) |
| AppDB | `it.ned.appdb-ios` | 1.1.6 | iOS 12.0+ | 正式 | [n3d1117/appdb](https://github.com/n3d1117/appdb) |
| ARMSX2 Nightly | `com.armsx2.ios.nightly` | 2.6.1-nightly.20261214.0451 | iOS 17.4+ | 预发布 | [ARMSX2/ARMSX2](https://github.com/ARMSX2/ARMSX2) |
| ARMSX3 | `com.armsx3.ARMSX3` | 0.0.5 | iOS 17.4+ | 预发布 | [ARMSX2/ARMSX3](https://github.com/ARMSX2/ARMSX3) |
| Asspp | `wiki.qaq.Asspp` | 4.2.0 | iOS 17.0+ | 正式 | [Lakr233/Asspp](https://github.com/Lakr233/Asspp) |
| AvPlay | `com.javdb.avplay2` | 2.3.3 | iOS 15.3+ | 正式 | [javrocket.top](https://javrocket.top) |
| Azula | `Lilliana.AzulaApp` | 1.0 | iOS 14.0+ | 正式 | [Paisseon/Azula](https://github.com/Paisseon/Azula) |
| BCD | `com.thebcd69.bcd` | 0.1.1014 | iOS 18.0+ | 预发布 | [thebcd69/bcd-games](https://github.com/thebcd69/bcd-games) |
| BHInstagram | `com.burbn.instagram` | 380.0.0 | iOS 15.1+ | 正式 | [BandarHL/BHInstagram](https://github.com/BandarHL/BHInstagram) |
| Breeze | `com.zephyr.breeze` | 3.1.4 | iOS 15.0+ | 正式 | [breeze-project-org/Breeze](https://github.com/breeze-project-org/Breeze) |
| Camlo | `com.kianuni.Camlo` | 1.3.5 | iOS 26.0+ | 正式 | [Kianuni/Camlo](https://github.com/Kianuni/Camlo) |
| Code App | `thebaselab.VS-Code` | 1.12.4 | iOS 16.0+ | 正式 | [thebaselab/codeapp](https://github.com/thebaselab/codeapp) |
| CupO-X | `com.cupo.x` | 1.0.29 | iOS 15.0+ | 正式 | [kbykb/CupO-X](https://github.com/kbykb/CupO-X) |
| DebToIPA | `net.sourceloc.DebToIPA` | 1.0.2 | iOS 15.0+ | 正式 | [sourcelocation/DebToIPA](https://github.com/sourcelocation/DebToIPA) |
| Delta | `com.rileytestut.Delta` | 2.0.1 | iOS 17.4+ | 正式 | [AltStore 官方源](https://apps.altstore.io/) |
| DLiPA | `com.ahmedbafkir.dlipa` | 1.4 | iOS 13.0+ | 正式 | [AhmedBafkir/DLiPA](https://github.com/AhmedBafkir/DLiPA) |
| Doer | `com.naine.doer` | 1.8.8.1 | iOS 15.0+ | 正式 | [moliango/doer](https://github.com/moliango/doer) |
| DolphiniOS | `me.oatmealdome.DolphiniOS-njb-patreon-beta` | 5.0.0b6 | iOS 14.0+ | 预发布 | [OatmealDome/dolphin-ios](https://github.com/OatmealDome/dolphin-ios) |
| DukeX | `com.mafty.dukex` | 1.0.2 | iOS 16.0+ | 正式 | [MaftyManicEMU/DukeX](https://github.com/MaftyManicEMU/DukeX) |
| EhPanda | `app.ehpanda` | 3.1.0 | iOS 27.0+ | 正式 | [EhPanda-Team/EhPanda](https://github.com/EhPanda-Team/EhPanda) |
| Erosion-CN | `com.jbdotparty.Erosion` | 1.0.11 | iOS 26.0+ | 正式 | [Kianuni/Erosion-CN](https://github.com/Kianuni/Erosion-CN) |
| Fathom | `app.fathom.emulator` | 1.0.0 | iOS 18.0+ | 正式 | [Leviidev/Fathom](https://github.com/Leviidev/Fathom) |
| Feather | `thewonderofyou.Feather` | 2.10.0 | iOS 16.0+ | 正式 | [claration/feather](https://github.com/claration/feather) |
| Flectar Mail | `com.flectar.mail` | 0.1.0 | iOS 17.0+ | 预发布 | [flectar/mail](https://github.com/flectar/mail) |
| FullGram | `com.shermanko.FullGram` | 13.3 | iOS 15.0+ | 正式 | [shermanko/FullGram](https://github.com/shermanko/FullGram) |
| GestaltEdit | `me.ssus.gestaltedit` | 2.3.1 | iOS 26.0+ | 正式 | [frs0n/GestaltEdit](https://github.com/frs0n/GestaltEdit) |
| GestaltX | `com.huami.gestultx` | 1.1.1 | iOS 26.0+ | 正式 | [huami1314/GestaltX](https://github.com/huami1314/GestaltX) |
| Henge | `com.henge.app` | 0.3.0 | iOS 17.0+ | 正式 | [Leviidev/Henge](https://github.com/Leviidev/Henge) |
| HentaiPark | `com.hentaipark.hentaiPark` | 0.17.3 | iOS 15.0+ | 预发布 | [twobirdsfly/Hentai-Park](https://github.com/twobirdsfly/Hentai-Park) |
| HermesEnabler | `com.example.HermesEnabler` | 1.0 | iOS 17.0+ | 正式 | [pookjw/HermesEnabler](https://github.com/pookjw/HermesEnabler) |
| HGhubX | `com.hghubx.app` | 3.8.2 | iOS 15.0+ | 正式 | [zxsos/HGhubX](https://github.com/zxsos/HGhubX) |
| Husk | `com.husk.app` | 3.4 | iOS 15.5+ | 正式 | [Leviidev/Husk](https://github.com/Leviidev/Husk) |
| iDeck | `com.kuschqin.madeira.steamui` | 0.1.3 | iOS 26.0+ | 预发布 | [kuscholar/iDeck](https://github.com/kuscholar/iDeck) |
| INSAV | `com.ios151.insav` | 1.3.2 | iOS 16.0+ | 下载失效 | [ios151/Insav-releases](https://github.com/ios151/Insav-releases) |
| IPA Watch | `org.ipawatch.app` | 1.3.6 | iOS 16.0+ | 正式 | [ahalotaibi/IPA-Watch](https://github.com/ahalotaibi/IPA-Watch) |
| iPadn | `app.local.iPadn` | 2.3.5 | iOS 16.0+ | 正式 | [mengangs/ipadn](https://github.com/mengangs/ipadn) |
| Iridium | `software.iridium` | 0.2.0 | iOS 18.0+ | 正式 | [intraducine/iridium](https://github.com/intraducine/iridium) |
| iSH | `app.ish.iSH` | 1.3.3 | iOS 11.0+ | 预发布 | [ish-app/ish](https://github.com/ish-app/ish) |
| iTorrent | `com.xitrix.iTorrent2` | 2.3.0 | iOS 16.0+ | 正式 | [XITRIX/iTorrent](https://github.com/XITRIX/iTorrent) |
| i短剧 | `com.local.STV` | 1.0.36 | iOS 16.0+ | 正式 | [my-name-is-alan/iDuanJu](https://github.com/my-name-is-alan/iDuanJu) |
| Kazumi | `com.example.kazumi` | 2.5.0 | iOS 15.0+ | 正式 | [Predidit/Kazumi](https://github.com/Predidit/Kazumi) |
| Kazumi-Swift | `com.linkpass.kazumi` | 3.2.0 | iOS 26.0+ | 正式 | [LinkPass888/Kazumi-Swift](https://github.com/LinkPass888/Kazumi-Swift) |
| KMusic | `com.macxk.KMusic` | 2.3.0 | iOS 14.0+ | 正式 | [Mac-XK/KMusic](https://github.com/Mac-XK/KMusic) |
| Kumone | `sb.moe.kumone-ios` | 0.4.2 | iOS 16.0+ | 正式 | [missuo/kumone](https://github.com/missuo/kumone) |
| LBox | `Lolendor.LBox` | 1.2 | iOS 17.6+ | 正式 | [Lolendor/LBox](https://github.com/Lolendor/LBox) |
| LightNovelShelf | `app.lightnovel.shelf` | 1.13.3 | iOS 15.0+ | 正式 | [LightNovelShelf/Flutter](https://github.com/LightNovelShelf/Flutter) |
| LinuxRunner | `dev.linuxrunner.app` | 1.1.3 | iOS 15.0+ | 正式 | [mxhm11cr/LinuxRunner](https://github.com/mxhm11cr/LinuxRunner) |
| LiveContainer+SideStore | `com.kdt.livecontainer` | 3.8.15 | iOS 15.0+ | 预发布 | [LiveContainer/LiveContainer](https://github.com/LiveContainer/LiveContainer) |
| Madeira | `com.willfaust.madeora` | 0.2.0 | iOS 18.0+ | 正式 | [willfaust/Madeira](https://github.com/willfaust/Madeira) |
| ManicEMU | `com.aoshuang.manicemu` | 2.1.0 | iOS 15.0+ | 正式 | [Manic-EMU/ManicEMU](https://github.com/Manic-EMU/ManicEMU) |
| MarcoMovie | `com.pilipala.marcoMovie` | 0.8.15 | iOS 15.0+ | 正式 | [Pilipala9919/MarcoMovie](https://github.com/Pilipala9919/MarcoMovie) |
| MeloX | `moye.MeloX` | 2.0 | iOS 26.0+ | 正式 | [youshen2/MeloX](https://github.com/youshen2/MeloX) |
| MiniWatts | `org.zhaohe.MiniWatts` | 1.7.1 | iOS 17.0+ | 正式 | [ResistanceTo/MiniWatts](https://github.com/ResistanceTo/MiniWatts) |
| Mirarr | `com.example.Mirarr` | 3.3.6 | iOS 13.0+ | 正式 | [mirarr-app/mirarr](https://github.com/mirarr-app/mirarr) |
| ModMyIPA | `com.powen.ModMyIPA` | 1.0 | iOS 14.0+ | 正式 | [powenn/ModMyIPA](https://github.com/powenn/ModMyIPA) |
| Mornye | `com.zarz.mornye` | 5.5.1 | iOS 15.0+ | 正式 | [mornyeapp/Mornye](https://github.com/mornyeapp/Mornye) |
| MoviePilot | `com.moviepilot.app` | 2.1.4 | iOS 16.0+ | 正式 | [jxxghp/MoviePilot-App](https://github.com/jxxghp/MoviePilot-App) |
| MoviePilotLite | `com.altman.moviepilot` | 1.3.3 | iOS 15.0+ | 正式 | [singleton-altman/MoviePilotLite](https://github.com/singleton-altman/MoviePilotLite) |
| MusicDL | `com.guohuiyuan.musicdl` | 1.1.10 | iOS 13.0+ | 正式 | [guohuiyuan/go-music-dl](https://github.com/guohuiyuan/go-music-dl) |
| Musly | `com.dddevid.musly` | 2.1.0 | iOS 15.0+ | 正式 | [dddevid/Musly](https://github.com/dddevid/Musly) |
| MyDouyin | `dev.margbug.mydouyin.ios` | 0.4.2 | iOS 17.0+ | 正式 | [margbug01/MyDouyin](https://github.com/margbug01/MyDouyin) |
| Nekularity | `com.laincat.nekularity` | 0.5.2-beta.1 | iOS 26.0+ | 预发布 | [laincat/Nekularity](https://github.com/laincat/Nekularity) |
| NeoFreeBird | `com.atebits.Tweetie2` | 12.53 | iOS 15.4+ | 正式 | [NeoFreeBird/app](https://github.com/NeoFreeBird/app) |
| One | `com.ios151.one` | 2.2.0 | iOS 15.0+ | 正式 | [One](https://yu9191.pages.dev/) |
| Opaline | `com.verback.YTLite` | 1.13.0 | iOS 12.0+ | 正式 | [verback2308/Opaline](https://github.com/verback2308/Opaline) |
| OpenParsec | `com.aigch.OpenParsec` | 2.0.0 | iOS 15.0+ | 预发布 | [NearFrame/OpenParsec](https://github.com/NearFrame/OpenParsec) |
| Orchard | `com.makr.orchard` | 0.2 | iOS 16.0+ | 正式 | [MakrSas/orchard-ios](https://github.com/MakrSas/orchard-ios) |
| Paperback | `dev.faizandurrani.moe.paperback.app` | 0.8.11 | iOS 13.0+ | 正式 | [Paperback-iOS/app](https://github.com/Paperback-iOS/app) |
| PicaComic | `com.github.pacalini.picaComic` | 5.1.3 | iOS 15.1+ | 正式 | [ccbkv/PicaComic](https://github.com/ccbkv/PicaComic) |
| PicaX | `moye.PicaX` | 1.4.0 | iOS 15.2+ | 正式 | [youshen2/PicaX](https://github.com/youshen2/PicaX) |
| PiliPlus | `com.example.piliplus` | 2.2.1 | iOS 15.0+ | 正式 | [bggRGjQaUbCoE/PiliPlus](https://github.com/bggRGjQaUbCoE/PiliPlus) |
| PixAP | `com.duke486.pixez.ipad` | 2.4.1 | iOS 26.0+ | 正式 | [Duke486/PixAP](https://github.com/Duke486/PixAP) |
| Pixiv-SwiftUI | `org.eu.eslzzyl.Pixiv-SwiftUI` | 0.16.3 | iOS 17.0+ | 正式 | [Eslzzyl/Pixiv-SwiftUI](https://github.com/Eslzzyl/Pixiv-SwiftUI) |
| Placard | `me.ssus.placard` | 2.0.3 | iOS 26.0+ | 正式 | [frs0n/placard](https://github.com/frs0n/placard) |
| Playport | `dev.playport.app` | 0.5.0 | iOS 26.0+ | 正式 | [playportdev/playport](https://github.com/playportdev/playport) |
| Pocket8 | `com.jevon.pocket8` | 1.6.2 | iOS 15.0+ | 正式 | [jevonlipsey/pico-ios](https://github.com/jevonlipsey/pico-ios) |
| PojavLauncher | `net.kdt.pojavlauncher` | 2.2 | iOS 12.2+ | 正式 | [PojavLauncherTeam/PojavLauncher_iOS](https://github.com/PojavLauncherTeam/PojavLauncher_iOS) |
| PPSSPP | `org.ppsspp.ppsspp` | 20000.1.0 | iOS 15.0+ | 正式 | [hrydgard/ppsspp](https://github.com/hrydgard/ppsspp) |
| Provenance | `org.provenance-emu.provenance` | 3.3.1 | iOS 17.0+ | 预发布 | [Provenance-Emu/Provenance](https://github.com/Provenance-Emu/Provenance) |
| Provenance Alpha | `org.provenance-emu.provenance.alpha` | 3.4.0 | iOS 17.0+ | 预发布 | [Provenance-Emu/Provenance](https://github.com/Provenance-Emu/Provenance) |
| PSX3IOS | `com.miguel.psx3ios` | beta.0.2.7 | iOS 15.0+ | 预发布 | [xmiguel911x/PSX3IOS](https://github.com/xmiguel911x/PSX3IOS) |
| Recon Bolt Revived | `com.dtl21.Recon-Bolt` | 2.6 | iOS 16.0+ | 正式 | [TMaume/Recon-Bolt-Revived](https://github.com/TMaume/Recon-Bolt-Revived) |
| ReelFlow | `com.reelflow.app` | 5.2.2 | iOS 16.0+ | 正式 | [Darklessing/ReelFlow](https://github.com/Darklessing/ReelFlow) |
| RewindBox | `com.neogamelab.neostation` | 0.0.8 | iOS 18.0+ | 正式 | [TarbleFR/RewindBox](https://github.com/TarbleFR/RewindBox) |
| Reynard Browser | `com.minh-ton.Reynard` | 0.25.1 | iOS 13.0+ | 正式 | [minh-ton/reynard-browser](https://github.com/minh-ton/reynard-browser) |
| Roam Control | `com.roamcontrol` | 0.9.9 | iOS 27.0+ | 正式 | [seanhowarthdev/Roam-Control](https://github.com/seanhowarthdev/Roam-Control) |
| Rush Hours | `com.rushhours.app` | 2.2.2 | iOS 16.4+ | 正式 | [ekomlenovic/rush_hour_ios_android](https://github.com/ekomlenovic/rush_hour_ios_android) |
| S2Arm | `io.s2arm.games` | 0.8.3 | iOS 18.0+ | 预发布 | [jhaizhou-ops/S2Arm](https://github.com/jhaizhou-ops/S2Arm) |
| SceneBox | `app.scenebox.SceneBox` | 1.0.4 | iOS 18.0+ | 正式 | [donbytyqi/scenebox](https://github.com/donbytyqi/scenebox) |
| SideStore | `com.SideStore.SideStore` | 0.7.0-20261027.1507+cd260851 | iOS 15.0+ | 预发布 | [SideStore/SideStore](https://github.com/SideStore/SideStore) |
| Silverphase | `com.silverphase.editor` | 1.1.1 | iOS 18.0+ | 正式 | [akinal5765-byte/Silverphase](https://github.com/akinal5765-byte/Silverphase) |
| Spotube 5 (Legacy) | `oss.krtirtho.spotube.stable` | 5.1.2 | iOS 14.0+ | 正式 | [team-spotube/spotube](https://github.com/team-spotube/spotube) |
| Spotube 6 | `org.spotube.spotube.Spotube` | 1.0 | iOS 15.0+ | 预发布 | [team-spotube/spotube](https://github.com/team-spotube/spotube) |
| StikDebug | `com.stik.stikdebug` | 3.4.0 | iOS 17.4+ | 正式 | [StikDebug/StikDebug](https://github.com/StikDebug/StikDebug) |
| Swipt | `io.nekohasekai.swipt` | 0.1.0 | iOS 16.4+ | 预发布 | [swipt-automation/swipt](https://github.com/swipt-automation/swipt) |
| TiebaPure | `dev.infinityf4p.tiebapure` | 1.4.15 | iOS 16.4+ | 正式 | [infinityf4p/TiebaPure-iOS](https://github.com/infinityf4p/TiebaPure-iOS) |
| Tsumiru | `com.suwayomi.tachideskSorayomi` | 1.7.0 | iOS 15.0+ | 正式 | [Suwayomi/Suwayomi-Tsumiru](https://github.com/Suwayomi/Suwayomi-Tsumiru) |
| TwinDesk | `com.twindesk.ios` | 3.3.5 | iOS 16.0+ | 正式 | [InukaAsith/TwinDesk](https://github.com/InukaAsith/TwinDesk) |
| TwitchAdBlock | `tv.twitch` | 32.4 | iOS 16.4+ | 正式 | [gunnerkidBT/TwitchAdBlock](https://github.com/gunnerkidBT/TwitchAdBlock) |
| Unbound | `com.hammerandchisel.discord` | 355.0_1.13.2 | iOS 16.0+ | 正式 | [marioparaschiv/unbound](https://github.com/marioparaschiv/unbound) |
| UTM | `com.utmapp.UTM` | 5.0.9 | iOS 15.0+ | 正式 | [utmapp/UTM](https://github.com/utmapp/UTM) |
| UTM SE | `com.utmapp.UTM-SE` | 5.0.9 | iOS 15.0+ | 正式 | [utmapp/UTM](https://github.com/utmapp/UTM) |
| Venera Prime | `com.github.wgh136.venera.prime` | 2.8.5 | iOS 14.0+ | 正式 | [venera-app/venera-prime](https://github.com/venera-app/venera-prime) |
| Venera-SSR | `com.github.kiastr.venera-ssr` | 2.1.5 | iOS 14.0+ | 正式 | [Kiastr/Venera-SSR](https://github.com/Kiastr/Venera-SSR) |
| VeneraNext | `com.github.cyrilpeng.veneranext` | 1.20.1 | iOS 14.0+ | 正式 | [CyrilPeng/Venera-Next](https://github.com/CyrilPeng/Venera-Next) |
| VeneraX | `io.github.kyosee.venera` | 3.0.5 | iOS 15.1+ | 正式 | [Kyosee/VeneraX](https://github.com/Kyosee/VeneraX) |
| Yattee | `stream.yattee.app` | 2.0.0 | iOS 18.0+ | 预发布 | [yattee/yattee](https://github.com/yattee/yattee) |
| YouProEXTRA | `com.google.ios.youtube` | 21.50.4 | iOS 17.0+ | 正式 | [mrdrvt99/YouProEXTRA](https://github.com/mrdrvt99/YouProEXTRA) |
| ZhihuMinusMinus | `com.huamurui.ZhihuMinusMinus` | 0.10.3 | iOS 16.4+ | 正式 | [huamurui/zhihu-minus-minus](https://github.com/huamurui/zhihu-minus-minus) |
| 大富翁4重制版 | `pro.areu.rich4` | 1.4.2 | iOS 15.0+ | 正式 | [iam567/rich4-renew-app](https://github.com/iam567/rich4-renew-app) |
| 小果影视 | `com.yingshib.xg` | 2.0.7 | iOS 15.5+ | 预发布 | [Xanerix/guoapp](https://github.com/Xanerix/guoapp) |
| 微信实验室 | `com.huami.wclab` | 2.0.5 | iOS 16.0+ | 正式 | [huami1314/WCLab](https://github.com/huami1314/WCLab) |
<!-- apps:end -->

> - 版本、最低系统与测试版标记都取自 IPA 包内元数据，不是抄上游 README。
> - 表格由 `tools/render_docs.py` 按 `apps.json` 生成，请勿手工编辑。
> - 自动化只在上游确实有新版本时更新，每轮变化记在 [docs/Changelog.md](docs/Changelog.md)。

## 文档

| 文档 | 内容 |
|---|---|
| [docs/clients.md](docs/clients.md) | 三端的列表上限、版本解析差异与测试版开关 |
| [docs/nightly.md](docs/nightly.md) | 哪些预发布会被收录，判断标准是什么 |
| [docs/automation.md](docs/automation.md) | 自动更新流程、自动收录 issue、为什么轮询、依赖更新、网络与缓存安全 |
| [docs/accuracy.md](docs/accuracy.md) | 数据准确性：Bundle ID、版本号、最低系统、图标 |
| [docs/development.md](docs/development.md) | 本地运行、目录结构、参数 |
| [docs/notes.md](docs/notes.md) | 使用注意事项 |
| [docs/Changelog.md](docs/Changelog.md) | 更新记录（自动维护） |

## 说明

本仓库**只做索引**。AltStore 和 Delta 跟踪 AltStore 官方订阅。AvPlay 的 IPA 来自 javrocket.top，One 的 IPA 来自 yu9191.pages.dev，其余 IPA 来自各项目的 GitHub Release。所有安装包均保持上游原样。开源应用请遵守各项目许可证。AvPlay 上游未提供应用源代码或开源许可证。
