# 雷达收录审核 · 2027-01-02 第六批

11 款通过官方项目/发行、完整 IPA SHA-256、真实 iPhoneOS Info.plist 与 Bundle ID 去重。未执行 IPA、真实账户登录、签名或安装。

| 上游 | 版本 / 构建 | iOS | 资产 ID | SHA-256 |
|---|---|---|---|---|
| [Absenti/iBuilder](https://github.com/Absenti/iBuilder/releases) | 0.2.8 / 202612301618 | 17.0 | 973175520 | `c37106164e9d9643f01c7f36778489ce313d232cd32fad5f23011da4cebb5f42` |
| [ChrisMack32/Locus](https://github.com/ChrisMack32/Locus/releases) | 1.0.3 / 4 | 18.0 | 777841152 | `2af370f6222b00509a89cb8d6db409753b805644d0e5bede8cade9ef6e673b8c` |
| [NexSideloading/iRAM-Plus](https://github.com/NexSideloading/iRAM-Plus/releases) | 1.0.0 / 5 | 16.0 | 981074416 | `dfed2713e0a01c24bc9c54530f308fcd4feb5221a75974f0d0fb1b0721d7b61f` |
| [abooodix0/SysMetricMeasurement](https://github.com/abooodix0/SysMetricMeasurement/releases) | 0.1.0 / 1 | 26.0 | 839049085 | `2545c5da7401dd94252eaee31361809215c7a356a98387efb275413c5e05dd11` |
| [copymuse/iReloc](https://github.com/copymuse/iReloc/releases) | 1.1.0 / 10 | 16.0 | 860295091 | `4e2f6de6094b714fdfedfa8fe96e727113119e69827262a8657aa75ea6bff8b3` |
| [faroukbmiled/RyukSign](https://github.com/faroukbmiled/RyukSign/releases) | 4.8.0 / 2dbf78cc8947292c963bcef71fbde7ffad2180b4 | 16.0 | 937152292 | `cdf0549c20e3b88e425a150da4ab6cde58d7bbd48a1d36f6d52c210b2c2efc43` |
| [imxieyi/Kernarium](https://github.com/imxieyi/Kernarium/releases) | 1.4 / 27 | 26.0 | 941740437 | `ae05d8d8f17a6c5afa3148ec611a6e625a6dd6acea8bfbb55a814d9e16a8dbd5` |
| [suversal/WrapPin](https://github.com/suversal/WrapPin/releases) | 1.0.30 / 123 | 18.0 | 956033294 | `ea73936f6dda5d4afaffd85feef581cf06c13a21a293294938ca595deb42baf2` |
| [therenery/ipafetch](https://github.com/therenery/ipafetch/releases) | 1.0 / 1 | 15.0 | 981587919 | `0e1ac21df6a1c508b4d9165bf1a452613d5c0c7f7f795eeb1351f222fa34e180` |
| [yabdelsa2862-lab/EmuPC](https://github.com/yabdelsa2862-lab/EmuPC/releases) | 2.1.5 / 51 | 17.0 | 979721893 | `0921e562a37e4d452fcc464466815d7f80e4ae68bd5111452d0f670b67af5b49` |
| [yangokok886/dylix](https://github.com/yangokok886/dylix/releases) | 1.1.4 / 284 | 15.0 | 778263945 | `c7e7bb2a1f1a2055ee305366307e5f8003e03451bd46c7dac23a72affd8f8e82` |

Andarium（1,288,224,509 字节）及 EmuPC（189,395,620 字节）超常规雷达 160 MiB 单包预算，已独立完整流式复核，未降低一般门禁。iBuilderNX 的包内最低系统与实际游戏运行要求不同；WrapPin 按上游 SideStore 推荐选择 Standard，不混入 Tunnel；IPAFetch v0.6.4/v0.6.5/v0.6.6 的实际版本/构建均为 1.0/1，客户端可能不提示更新，未伪造版本。

NextStore 与现有官方 SideStore 同 Bundle ID；LiveContainer Ultimate 与现有官方 LiveContainer+SideStore 同 Bundle ID，均不新增冲突条目。LSX4 稳定和预览两包均未通过必填 Info.plist 字符串字段校验。

原 185 项保持原样；总源 196，扩展工具源 25 项；原工具源 50 项不变。
