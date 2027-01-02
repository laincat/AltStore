# 雷达收录审核 · 2027-01-02 第五批

17 款通过官方项目/发行、实际 iPhoneOS IPA 整包 SHA-256、Info.plist 与 Bundle ID 去重；未运行、签名或安装。

| 上游 | 版本 / 构建 | iOS | 资产 ID | SHA-256 |
|---|---|---|---|---|
| [Kianuni/WQGuard](https://github.com/Kianuni/WQGuard/releases) | 1.4.2 / 31 | 16.0 | 928556449 | `7e1e7f160a45b4e9a5153053ff30a229f1d77ab043c102165b7e98c9dc356ba3` |
| [Starfallan/PiliNara](https://github.com/Starfallan/PiliNara/releases) | 2.2.2 / 6344 | 15.0 | 932512526 | `c223738f1a852d75288bf8428e071b2d079d94ff66d76dd3208b8ed43ee26c13` |
| [Yoroin/GlobalRefresh-PiP](https://github.com/Yoroin/GlobalRefresh-PiP/releases) | 1.1.3 / 2026123106 | 15.0 | 973265219 | `e966c7e6ff3c9fa226816d9e36d46ae350cfcb649d10e2831ee08b6fe3bddf66` |
| [barismd/solen](https://github.com/barismd/solen/releases) | 0.6.1 / 8195.43 | 27.0 | 984521417 | `f6b0ee689e615f57502445572f902f5957f0e2933dfca2d8166ead998d7617ef` |
| [cartouche-app/cartouche](https://github.com/cartouche-app/cartouche/releases) | 0.26.0 / 0.26.0 | 15.0 | 971556091 | `e9e1da74a0a6fc1b226de862b04585a75328c43bc7fff315e4999d82637bbe9a` |
| [cstaelen/shazarr](https://github.com/cstaelen/shazarr/releases) | 0.3.10 / 310 | 16.0 | 841253869 | `3de29e26e76c5d1d36c5dd3caec90ac37964104bdd3acb89e1f8a4045575528c` |
| [dusttrustrs/bbplayer-ios](https://github.com/dusttrustrs/bbplayer-ios/releases) | 1.4.0 / 1 | 15.0 | 987941667 | `0162bcf330f8b71978915cf3ad160bc47f16948ab473af628bb607855164f093` |
| [goon-123/aninext](https://github.com/goon-123/aninext/releases) | 0.62.151 / 306 | 17.0 | 986678680 | `3452a2dd1bf8d635a357728c73ab16bad6b05e17104227781edb26d0605df417` |
| [huami1314/orca-ios](https://github.com/huami1314/orca-ios/releases) | 0.2.1 / 13 | 26.0 | 947404029 | `28d6c14b1b4ad4575e42bf7e7920d313561b08a51f7a16478dbf58d31486979d` |
| [koksalberkay/halopane](https://github.com/koksalberkay/halopane/releases) | 0.2.2 / 5 | 16.0 | 813584212 | `71bbd1953cca3968c5bdb12a114f1be85291909d95b86b6c32ee6dba5fd0adca` |
| [mengangs/Cloudn](https://github.com/mengangs/Cloudn/releases) | 1.4.2 / 15 | 17.0 | 746722699 | `469881a2ebc827a2eaead2bdde9adaee469d4c34aec6e7b0028ca0925c008885` |
| [owngoal-dev/iGhostVT](https://github.com/owngoal-dev/iGhostVT/releases) | 1.7.8 / 483 | 15.0 | 971108387 | `f43c124021b72e3b2d31a7df3a005c9d444ddacc77efc2c2a8a3a41601f4880d` |
| [sereinibex/jcc-lab](https://github.com/sereinibex/jcc-lab/releases) | 1.7.2 / 24 | 14.0 | 919859374 | `492e1186d3da0b53f87207853afb9c634af1550bc1219ff9109c23fdabcbd1a5` |
| [wm0104/RepoPocket](https://github.com/wm0104/RepoPocket/releases) | 1.2.9 / 1.2.9 | 15.0 | 819418226 | `8255d763f4dee868c56631732f98c42a9f37a03991b19cb6acd72a1f21d765ce` |
| [xibrox/Shirox](https://github.com/xibrox/Shirox/releases) | 1.0.6 / 134 | 15.0 | 986856364 | `360ee564fb7433801c363c1faaec422f9d2d9a6aa0eddde872e82922ca55180c` |
| [xmz28/CarWithin](https://github.com/xmz28/CarWithin/releases) | 1.5.0 / 34 | 16.0 | 976674460 | `a4f84393cfd2c25a88dd8782525cbd1014d543fcf9ffc1fcd5e834ac0afb7a39` |
| [yorinapp/yorin-ios](https://github.com/yorinapp/yorin-ios/releases) | 0.23.7 / 100 | 17.0 | 985612982 | `173d55ec75142761914657466fcdcfa74ddfab62b6738b5482c946fdd8b0d86e` |

## 同一应用多种安装包

- 全局高刷：上游 v1.1.3 正文明确日常使用推荐普通版。普通版 1.1.3/build 2026123106 为唯一默认入口；组件版及 1.1.3fix 只供特定需求者另选，后者不是普通版更新。组件版涉及扩展注册。
- BBPlayer：iOS15 与标称 iOS26 文件均实际完整校验，分别最低 iOS15.0 / 16.4，相同 Bundle ID/version/build。为保留最低系统兼容性只选择 iOS15 版；现代主分支有更多系统集成，按需上游手动选。不得在客户端重复相同版本/构建。
- Yorin：按公开 iOS README 与官方订阅选择 Yorin.ipa；Yorin-Friends 具有不同 Bundle ID 但未找到面向普通订阅用户的明确用途说明，暂不混入。
- Cartouche：三种包均完整验证，相同 Bundle ID/version/build。按官方 app/sidestore-player-source.json 选择 SideStore 变体；标准及 Own-Certificate 另走上游签名路径，不新增相同身份入口。上游预发布标记保留，安装包内 iOS15 仅是加载器下限，游戏运行条件另见上游。

## 暂缓或不收录

- Atlas：涉及密码与加密云同步，且上游明确限制上架应用商店；等待权限与安全边界确认。
- AirBeep：上游说明可静音录音告知音；不将可能损害录音对象知情权的工具纳入通用目录。
- CarCanvas：上游依赖沙盒越权和系统缓存写入；普通侧载安全与适配范围需另审。
- Cloudified：上游明确使用非官方 Google Photos 接入，有账号限制风险（与 PhotosBackup 同类），暂缓。
- Muesli：全访问键盘、麦克风与可选第三方账户认证权限，需进一步核对安全边界。
- TDrive：实际归档未有肯定 iPhoneOS 平台声明，严格平台校验拒绝。
- Kodi Reimagined：官方当期 IPA 大于当前 160 MiB 单包完整核验预算，留待独立完整复核。

原 168 个条目保持相同，新增 17 款后总源 185。原工具源 50 项不变，扩展源 16 项。
