# 客户端如何浏览及选版本

[安装与使用](README.md) · [首页](../../README.md)

## 浏览上限

分类源最多收录 **50 项**。允许第 50 项，达到 51 项时生成器会报错并提示按用途细分。`apps.json` 保留全部应用，可继续用于检索和原有订阅。原 `apps-acg.json`、`apps-games.json`、`apps-other.json` 及标识继续有效，分类迁移和订阅地址见 [订阅入口](../../README.md#添加订阅)。

| 客户端 | 完整列表 | 源码依据 |
|---|---|---|
| LiveContainer | 先搜索完整源，再渲染匹配结果的前 50 项。无搜索条件时直接显示前 50 项。 | [源列表](https://github.com/LiveContainer/LiveContainer/blob/5c4900e1f20d802c043646f55c93c66dcd131db0/LiveContainerSwiftUI/Views/LCAltStoreSourcesView.swift#L655-L661) · [渲染上限](https://github.com/LiveContainer/LiveContainer/blob/5c4900e1f20d802c043646f55c93c66dcd131db0/LiveContainerSwiftUI/Views/LCAltStoreSourcesView.swift#L930-L944) |
| SideStore | 源详情精选至多 5 项。「View All Apps」按源和可见性筛选，读取全部匹配结果。 | [精选](https://github.com/SideStore/SideStore/blob/cd260851ae99bf1fc946b123db24e89c8cd21dc6/AltStore/Sources/SourceDetailContentViewController.swift#L213-L216) · [View All 跳转](https://github.com/SideStore/SideStore/blob/cd260851ae99bf1fc946b123db24e89c8cd21dc6/AltStore/Sources/SourceDetailContentViewController.swift#L279-L295) · [完整列表](https://github.com/SideStore/SideStore/blob/452e5f97796e8feae1725e7b15f4b1b0923c8a08/AltStore/Browse/BrowseViewController.swift#L191-L247) · [默认无抓取上限](https://github.com/SideStore/SideStore/blob/452e5f97796e8feae1725e7b15f4b1b0923c8a08/AltStore/Core/DataSources/FetchedResultsDataSource.swift#L154-L165) |
| AltStore Classic 2.3 | 源详情精选至多 5 项。「View All Apps」按源和可见性筛选，读取全部匹配结果。 | [精选](https://github.com/altstoreio/AltStore/blob/04311c072d3f587a93335235d324a9fafca8ecf9/AltStore/Sources/SourceDetailContentViewController.swift#L214-L217) · [View All 跳转](https://github.com/altstoreio/AltStore/blob/04311c072d3f587a93335235d324a9fafca8ecf9/AltStore/Sources/SourceDetailContentViewController.swift#L296-L312) · [完整列表](https://github.com/altstoreio/AltStore/blob/04311c072d3f587a93335235d324a9fafca8ecf9/AltStore/Browse/BrowseViewController.swift#L188-L244) · [Roxas 数据源](https://github.com/rileytestut/Roxas/blob/0c7d89f6314b7e3a5de9dd5a75457818f11b8f33/Roxas/RSTFetchedResultsDataSource.m#L134-L140) |

上表依据对应版本的公开源码。仓库的 Python 模拟检查订阅和版本选择。

- **SideStore** 从 `releaseChannels` 的 `stable` 轨道读取默认版本。该轨道表示默认安装入口，可以包含已核验的预发布，Beta 开关不会把用户切回旧包。客户端可从版本列表中选择低系统兼容项。
- **AltStore Classic 2.3** 从 `versions` 按顺序选择首个支持设备系统的版本。
- **LiveContainer** 从扁平 `versions` 读取首项。首项要求更高的系统时不会自动改选兼容版。首项是预发布时显示 BETA 角标，版本说明也标明发行性质。它的源页面最多显示 50 个应用，搜索覆盖完整订阅。
- **旧客户端** 读取顶层 `version`、`downloadURL` 等字段，与两个新版入口的首项一致。

SideStore 对同版本更换构建号的更新可能不弹提醒。可在版本详情中比较构建号。

## 包内版本与安装条件

SideStore 校验订阅声明的 Bundle ID、版本和构建号与 IPA 主包的一致性。订阅为同一 Bundle ID 保留一个应用条目，使用包内版本号和构建号，并在版本说明标明预发布标签。实际安装也受设备系统、签名与上游下载状态影响。 [选版规则](versions.md) · [安装注意事项](notes.md)

## 本地验证

```bash
python tools/simulate_client.py apps.json --client all
```

模拟结果显示三个客户端读取的默认项和可选兼容版本。可以把 `apps.json` 换成任一分类文件。
