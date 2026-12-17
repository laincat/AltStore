# 客户端如何选版本

- **SideStore** 从 `releaseChannels` 的 `stable` 轨道读取默认版本。该轨道表示默认安装入口，可以包含已核验的预发布，Beta 开关不会把用户切回旧包。客户端可从版本列表中选择低系统兼容项。
- **AltStore Classic 2.3** 从 `versions` 按顺序选择首个支持设备系统的版本。
- **LiveContainer** 从扁平 `versions` 读取首项。首项要求更高的系统时不会自动改选兼容版。首项是预发布时显示 BETA 角标，版本说明也标明发行性质。它的源页面最多显示 50 个应用，搜索覆盖完整订阅。
- **旧客户端** 读取顶层 `version`、`downloadURL` 等字段，与两个新版入口的首项一致。

SideStore 对同一版本号仅更换构建号的更新可能不弹提醒。源会列出真实构建号，手动查看安装版本可区分新旧包。
## ⚠️ 为什么 Animeko 写的是 6.2.0，而不是上游的 6.2.0-alpha01

因为**写成 `6.2.0-alpha01` 就一定装不上**。SideStore 安装前会拿声明值和包内真实值逐字核对，
源码 `AltStore/Core/Operations/VerifyAppOperation.swift`：

```swift
// 第 5 步：版本 & build 版本校验
if let buildVersion {
    guard buildVersion == appBundle.buildVersion else {
        throw VerificationError.mismatchedBuildVersion(...)
    }
}
if version != appBundle.version {
    throw VerificationError.mismatchedVersion(...)      // ← 不一致就中止安装
}
```

而 Animeko 的预发布包**里面**写的是：

| 字段 | 包内真实值 | 上游 tag |
|---|---|---|
| `CFBundleShortVersionString` | `6.2.0` | `v6.2.0-alpha01` |
| `CFBundleVersion` | `60201` | ← 预发布序号其实编码在这里（alpha01 → …01） |

所以 `version` **只能**填 `6.2.0`、`buildVersion` 填 `60201`。想一眼看出是哪个预发布，就只能写进**说明文字**——
每条预发布的更新日志开头会自动加一行 `🧪 预发布 <tag>（日期）`。

> 顺带一提：把预发布拆成独立 app 条目、`version` 直接写 tag 串的那种源，在 SideStore 上就是被这一步挡住的。

## 本地就能验证，不用装到手机上

```bash
python tools/simulate_client.py                        # 两个客户端都算
python tools/simulate_client.py --client livecontainer
python tools/simulate_client.py --client sidestore
```

这个脚本把两家客户端的解析逻辑都照抄成了 Python，直接告诉你「谁会看到、会安装哪个版本」。示例输出（2026-09 的 Animeko / EhPanda）：

```
Animeko   (org.animeko.animeko)
   SideStore · 关 Beta → ['6.1.0']
   SideStore · 开 Beta → ['6.2.0']
      ⚠️ ['6.2.0'] 只有开了 Beta 开关才可见
   LiveContainer       → 会安装 6.2.0 (60201)  [BETA 角标]   [来源：扁平 versions[0]]
```

它还会报告「两个客户端结论分歧」的条目 —— 万一以后扁平 `versions` 忘了放测试版，这里会立刻报出来。

## ⚠️ 为什么不用「拆成两个 app 条目」的做法

有些源（例如 `maxchang3/ani-altstore-source`）把测试版拆成**独立的 app 条目**（`Animeko` + `Animeko (Pre-Release)`）。它的 `versions` 是**不带 `releaseChannels` 的扁平列表**，所以预发布在两边都会一直显示、不需要任何开关。

看起来省事，但代价是拆出来的条目**必须编造一个 Bundle ID**（参考源写的是 `org.animeko.animeko.beta`），而 Animeko 测试包内的真实 ID 是 `org.animeko.animeko`：

| 约束 / 校验 | 出处 | 后果 |
|---|---|---|
| `StoreApp` 唯一约束 `(sourceIdentifier, bundleIdentifier)` | CoreData 模型 | 同一源内两个条目**不能共用 Bundle ID**，否则会被合并成一个 |
| 于是测试版条目只能**编造 ID** | 参考源写的是 `org.animeko.animeko.beta` | 与包内真实 ID 不符 |
| `verifyApp` 要求源声明 ID **必须等于** IPA 内真实 ID | `VerifyAppOperation.swift` | 安装时抛 `mismatchedBundleIdentifiers` |
| 该步骤是**安装流水线第 2 步** | `OperationStepDefinition.install` | 默认就在流程里 |
| 校验开关 `isBundleIDVerificationEnabled` 默认 **true** | `UserDefaults+AltStore.swift` | 且**设置界面里没有这个开关** |

**结论**：拆条目的做法在 SideStore 上是「看得见、装不上」。本仓库不这么做——保留规范的 `releaseChannels` 轨道，**同时**用扁平 `versions` 照顾 LiveContainer，两边都看得见、也都装得上。
