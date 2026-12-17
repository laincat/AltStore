# 正式版与预发布选版

正式版、alpha、beta、RC、nightly 和滚动发布进入同一候选池。筛选应用配置允许的 iOS IPA，并以包内 Bundle ID、版本、构建号和最低系统为准。版本较旧的包不会因为发帖较晚而排在前面。已核对的构建日期可区分日期型版本，资产校验值可区分同版本重打与同包重传。

SideStore 使用 `stable` 轨道作为默认安装入口，预发布同样可以进入该轨道。开启 Beta 仍选同一版本列表。AltStore Classic 从 `versions` 选择首个兼容系统的版本。LiveContainer 直接读取 `versions[0]`，并按 `beta` 标记显示预发布。总源和三个分类沿用同一应用记录。

较低系统可用的版本作为兼容项保留。发现暂时无法访问的上游时保留已发布记录，确认旧包失效时只使用已验证的同应用替代包。没有可信替代的已知失效项目单独标注。

## 当前复核结果

<!-- nightly:begin -->
| 应用 | 稳定版 | 最新预发布 | 结论 |
|---|---|---|---|
| Aidoku | 0.9.1 | 无 | 无预发布 |
| AirCard | 1.3.2 | 无 | 无预发布 |
| AltStore | 2.3.1 | 无 | 无预发布 |
| AniBaka | 5.3.0 | 无 | 无预发布 |
| AniBee | 2.5.0 | 无 | 无预发布 |
| AniCh | 1.5.31 | 无 | 无预发布 |
| AnimeFlow | 2.8.0 | 无 | 无预发布 |
| Animeko | 6.4.1 | v6.4.0-beta02 (2026-10-22) | 收录（nightly 轨道） |
| Apollo Reborn | 4.2.1 | login-fix-375-test (2026-06-05) | 不收：未启用 nightly 轨道 |
| ARMSX2 Nightly | 2.6.1-nightly.20261214.0451 | nightly-20261214 (2026-12-14) | 以预览版作为稳定版 |
| ARMSX3 | 0.0.5 | ios-0.0.3 (2026-11-17) | 以预览版作为稳定版 |
| Asspp | 4.2.0 | 无 | 无预发布 |
| AvPlay | 2.3.2 | 无 | 无预发布 |
| BCD | 0.1.1014 | 无 | 无预发布 |
| Breeze | 3.1.4 | custom-issue-246 (2026-11-21) | 不收：该预发布没有 iOS 包 |
| Camlo | 1.3.5 | 无 | 无预发布 |
| CupO-X | 1.0.28 | 无 | 无预发布 |
| DLiPA | 1.4 | 无 | 无预发布 |
| Doer | 1.8.8.1 | 无 | 无预发布 |
| DolphiniOS | 5.0.0b6 | v5.0.0b6 (2026-06-20) | 以预览版作为稳定版 |
| DukeX | 1.0.2 | 无 | 无预发布 |
| EhPanda | 3.1.0 | 无 | 无预发布 |
| Fathom | 1.0.0 | 无 | 无预发布 |
| Feather | 2.10.0 | 无 | 无预发布 |
| GestaltEdit | 2.3.1 | 无 | 无预发布 |
| GestaltX | 1.1.1 | 无 | 无预发布 |
| HentaiPark | 0.15.6 | v0.17.2 (2026-12-16) | 不收：未启用 nightly 轨道 |
| HermesEnabler | 1.0 | 1.6.1 (2026-11-15) | 不收：未启用 nightly 轨道 |
| HGhubX | 3.8.2 | test-pre (2026-12-08) | 不收：未启用 nightly 轨道 |
| Husk | 3.4 | 无 | 无预发布 |
| iDeck | 0.1.3 | v0.1.3-alpha.6 (2026-11-06) | 以预览版作为稳定版 |
| INSAV | 1.3.2 | 无 | 无预发布 |
| iPadn | 2.3.5 | 无 | 无预发布 |
| Iridium | 0.2.0 | 无 | 无预发布 |
| iTorrent | 2.3.0 | v1.9-pre (2023-12-12) | 不收：未启用 nightly 轨道 |
| i短剧 | 1.0.36 | 无 | 无预发布 |
| Kazumi | 2.5.0 | 无 | 无预发布 |
| Kazumi-Swift | 3.2.0 | 无 | 无预发布 |
| KMusic | 2.3.0 | 无 | 无预发布 |
| Kumone | 0.4.2 | 无 | 无预发布 |
| LightNovelShelf | 1.13.3 | 无 | 无预发布 |
| LinuxRunner | 1.1.3 | 无 | 无预发布 |
| LiveContainer+SideStore | 3.8.0 | nightly (2026-12-14) | 不收：未启用 nightly 轨道 |
| Madeira | 0.2.0 | 无 | 无预发布 |
| ManicEMU | 2.1.0 | 无 | 无预发布 |
| MarcoMovie | 0.8.15 | 无 | 无预发布 |
| MeloX | 2.0 | 无 | 无预发布 |
| MiniWatts | 1.7.1 | 无 | 无预发布 |
| Mornye | 5.5.1 | 无 | 无预发布 |
| MoviePilot | 2.1.4 | 无 | 无预发布 |
| MoviePilotLite | 1.3.3 | 无 | 无预发布 |
| Musly | 2.1.0 | v1.0.0 (2026-01-01) | 不收：该预发布没有 iOS 包 |
| Nekularity | 0.5.1 | v0.5.2-beta.1 (2026-12-17) | 收录（nightly 轨道） |
| One | 2.2.0 | 无 | 无预发布 |
| Opaline | 1.12.0 | 无 | 无预发布 |
| OpenParsec | 2.0.0 | nightly (2026-12-09) | 不收：未启用 nightly 轨道 |
| Orchard | 0.2 | ios-deps-1 (2026-09-23) | 不收：该预发布没有 iOS 包 |
| PicaComic | 5.1.3 | 无 | 无预发布 |
| PicaX | 1.4.0 | 无 | 无预发布 |
| PiliPlus | 2.2.1 | 1.1.4-pre6 (2025-08-21) | 不收：未启用 nightly 轨道 |
| PixAP | 2.4.1 | 无 | 无预发布 |
| Pixiv-SwiftUI | 0.16.3 | v0.16.1 (2026-09-26) | 不收：未启用 nightly 轨道 |
| Placard | 2.0.3 | 无 | 无预发布 |
| Playport | 0.5.0 | 无 | 无预发布 |
| Provenance | 3.3.0 | alpha (2026-12-17) | 不收：未启用 nightly 轨道 |
| PSX3IOS | beta.0.2.7 | v0.2.7-beta (2026-09-01) | 以预览版作为稳定版 |
| Recon Bolt Revived | 2.6 | 无 | 无预发布 |
| ReelFlow | 5.2.2 | 无 | 无预发布 |
| RewindBox | 0.0.8 | 无 | 无预发布 |
| Roam Control | 0.9.9 | v0.9.2-preview-build.60 (2026-09-14) | 不收：该预发布没有 iOS 包 |
| Rush Hours | 2.2.2 | 无 | 无预发布 |
| SceneBox | 1.0.4 | 无 | 无预发布 |
| SideStore | 0.7.0-20260911.328+6032424a | alpha (2024-12-14) | 不收：未启用 nightly 轨道 |
| Silverphase | 1.1.1 | v1.4.6 (2026-12-05) | 不收：该预发布没有 iOS 包 |
| StikDebug | 3.4.0 | 无 | 无预发布 |
| Swipt | 0.1.0 | nightly (2026-12-13) | 以预览版作为稳定版 |
| TiebaPure | 1.4.15 | 无 | 无预发布 |
| Tsumiru | 1.7.0 | v1.3.1 (2026-09-21) | 不收：未启用 nightly 轨道 |
| UTM | 5.0.9 | v5.0.7 (2026-10-16) | 不收：未启用 nightly 轨道 |
| Venera Prime | 2.8.5 | 无 | 无预发布 |
| Venera-SSR | 2.1.5 | 无 | 无预发布 |
| VeneraNext | 1.20.1 | v1.18.4-rc.3 (2026-11-16) | 不收：未启用 nightly 轨道 |
| VeneraX | 3.0.5 | v3.0.4-beta.2 (2026-11-30) | 不收：该预发布没有 iOS 包 |
| YouProEXTRA | 21.50.4 | 无 | 无预发布 |
| ZhihuMinusMinus | 0.10.3 | v0.9.6 (2026-10-30) | 不收：未启用 nightly 轨道 |
| 大富翁4重制版 | 1.4.2 | 无 | 无预发布 |
| 微信实验室 | 2.0.5 | 无 | 无预发布 |
| 真果鉴 | 2.0.6 | linux-native-deps (2026-12-06) | 不收：该预发布没有 iOS 包 |
<!-- nightly:end -->

> 这张表由 `tools/render_docs.py` 按 `apps.json` 与 `cache/releases.json` 生成，每轮自动化后刷新：
> 「稳定版」取源里当前发布的版本，「最新预发布」取上游标记为 prerelease 的最新一条，
> 「结论」说明它为什么被收录或不收。不要手工编辑。

## 判断示例

> **Animeko 早先为什么不收**：`v6.1.0-beta01` 的更新日志与正式版 6.1.0 **逐字相同**，等于没有独立内容；
> `v6.2.0-alpha01` 是新东西，所以收了。判断标准是「有没有独立的新内容」，不是「tag 里带不带 alpha」。
>
> 另外，Animeko 包内真实 Bundle ID 就是 `org.animeko.animeko`，**没有**独立的 beta ID ——
> `org.animeko.animeko.beta` 是别的源编出来的，本仓库不编造 ID。

另外两类容易误判的情况：

- **上游只发预览版**（ARMSX2 Nightly、ARMSX3、Swipt 这类）：没有稳定版可选，源里直接把预览版当稳定版，结论列会写「以预览版作为稳定版」。
- **预发布里没有 iOS 包**（例如某些仓库的 Windows / HarmonyOS 预览）：没有可安装的 IPA，不能收，结论列会写「该预发布没有 iOS 包」。
