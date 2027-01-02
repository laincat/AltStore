# 雷达收录审核 · 2027-01-02 第三批

11 款通过上游项目核对、实际 IPA 完整 SHA-256、iPhoneOS Info.plist 与 Bundle ID 去重。未执行、签名或真机测试；包体完整性不是安全审计。

| 上游 | 版本 / 构建 | iOS | GitHub 资产 ID | SHA-256 |
|---|---|---|---|---|
| [Anyu1014/Antunes](https://github.com/Anyu1014/Antunes/releases) | 5.9 / 76 | 16.0 | 988775229 | `25b54c61064bd86efa7477a63095fb97a5b53d8abc15ef86a8cedef6f008489d` |
| [eater-altria/Jellume](https://github.com/eater-altria/Jellume/releases) | 1.38.0 / 179 | 15.0 | 987673168 | `fa3ccd293846f5cf80c733fce1d4707f83c0ca47fe2ebe38301d2ec46792ac39` |
| [ishtiaq156/stats](https://github.com/ishtiaq156/stats/releases) | 0.3.18 / 21 | 17.0 | 761631589 | `6d9931bd5cb7240a4d2a4ff995909e8e6f950fa38e3c3ceae45b483c3eff0b96` |
| [jerkgram/Jerkgram-iOS](https://github.com/jerkgram/Jerkgram-iOS/releases) | 13.5 / 248 | 15.0 | 978192637 | `96a42d30b67e6b84cb4786277571f964d4336f56d41a5b74286350a761986757` |
| [kuroyukihime0/DSMgr](https://github.com/kuroyukihime0/DSMgr/releases) | 1.8.10 / 60 | 15.0 | 940147205 | `916cdec0f46f2ae490e3d68a09d47c3bb6628578e1418264ae57f44537861bd0` |
| [liuliuya2333/LiLite](https://github.com/liuliuya2333/LiLite/releases) | 1.0.80 / 105 | 17.0 | 889698696 | `0ae28fb5d6458609dd706dce1f5f94cb17aa45be7c43dd407ad3ff0ff92296af` |
| [lollipopkit/ServerBox](https://github.com/lollipopkit/ServerBox/releases) | 1.0.2304 / 2304 | 15.0 | 959621785 | `1dc4493a7b2d939e9dc2c4cf98a3c643bc9cb5d211635be6c8dac25b607f31b2` |
| [mcxen/ZFeed](https://github.com/mcxen/ZFeed/releases) | 0.0.5 / 1 | 16.4 | 888626871 | `0d87db503f9a18fafe231c27bcbf2cd7a1f132796a3d9f803165ed32fa235743` |
| [nekohasekai/open-screen-sharing](https://github.com/nekohasekai/open-screen-sharing/releases) | 1.1.1 / 109 | 15.0 | 944280665 | `82bf7337a15848d3def309439c9818f0b84f67bea45f56fefa18155dc6fc4a10` |
| [sngxpro3/Getipa](https://github.com/sngxpro3/Getipa/releases) | 1.5.9 / 41 | 16.0 | 935093812 | `5a4323599b7a3e6870bb86450da0ddac0ae04e53e7029b89b18eb327a1a44153` |
| [un1dea/Swiftlili](https://github.com/un1dea/Swiftlili/releases) | 2.3.0 / 230 | 16.0 | 988773748 | `d66e6527444858974efbb49e78ab8a356eb44032dbfb3a6c8c672165722e73b6` |

Stats 的 Mac 仓库标签 v0.3.27 与真实手机包 0.3.18/build 21 独立；Jerkgram v2.0.1 的真实 CFBundleShortVersionString 13.5/build 248，发行清单也确认 SHA-256；无推送通知。Swiftlili 排除同发行 tvOS；Open Screen Sharing 保留编号发行轨道。

## 分类扩容

原工具源保持原 50 款及其标识、地址不变，新增独立 `apps-tools.json` 扩展源，首批 6 款。总源完整保留 166 款；其余旧分类与新分类仍互斥，单个浏览源最多 50。新工具收录请求在原工具源满时进入扩展源，不迁移既有条目。

## 暂缓（不等于确认不安全）

- PhotosBackup：虽完整 IPA 校验通过，但上游说明使用未公开 Google Photos API 与嵌入式 OAuth 凭据交换，需要进一步审核凭据和账户风险。
- 有个果（Hongguo）：完整 IPA 校验通过，上游明确描述媒体解密；需进一步核对授权与服务边界。
- Simple Live：完整 IPA 校验通过，发行内含预置 IPTV 源池；开源列表不等同节目传播授权，待核对来源与权利。
- Melee-PC：完整 IPA 校验通过，但上游明确游戏反编译代码本身未获得许可；暂不收录。
- PureLive：上游本次只有名为 TrollStore 的 IPA，普通侧载兼容性未确认。
- Andarium / EmuPC：资产分别约 1.29 GB / 189 MB，超当前完整核验单包预算，保留后续独立校验。
