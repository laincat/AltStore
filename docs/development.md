# 本地运行与目录结构

## 目录结构

```
apps.json                                    # 总源
apps-{acg,games,other,video,music,social}.json  # 浏览分类订阅
.github/workflows/update-source.yml          # 定时更新流水线
.github/workflows/auto-intake.yml            # 收录请求 issue 自动收录
.github/ISSUE_TEMPLATE/app-request.yml       # 收录请求表单（不带 label，label 由维护者加）
.github/dependabot.yml                       # 只盯 github-actions 的版本（本仓库没有别的依赖）
tools/build_source.py                        # 生成脚本（抓 GitHub Release + 探测 IPA 元数据）
tools/split_sources.py                       # 从总源生成分类订阅
tools/verify_source.py                       # 结构校验，提交前的守门人
tools/simulate_client.py                     # 模拟 SideStore、AltStore Classic、LiveContainer
tools/render_docs.py                         # 按 apps.json 刷新 README 清单、追加 Changelog
tools/auto_intake.py                         # 解析收录请求 issue、写条目、跑门禁、评论与关闭
docs/                                        # 拆分后的说明文档
docs/Changelog.md                            # 更新记录（自动维护）
cache/releases.json                          # 各仓库的 Release 列表缓存
cache/probes.json                            # IPA 元数据缓存（绑定资产 ID、更新时间、大小和 digest）
cache/icons.json                             # 图标可达性缓存
```

## 参数

```bash
python tools/build_source.py                 # 用缓存，联网最少
python tools/build_source.py --refresh       # 重新抓 Release 列表
python tools/build_source.py --reprobe       # 连 IPA 元数据也重探（一般不需要）
python tools/build_source.py --versions 4    # 默认轨道保留排在前面的 4 个构建，另保留兼容版
python tools/split_sources.py --list-files    # 列出总源和全部分类源，供验证和发布共用

python tools/auto_intake.py --body-file /tmp/issue.md --dry-run --offline   # 收录请求：只看会生成什么（分类/简介必填，缺了只会提示补）
python tools/auto_intake.py --body-file /tmp/issue.md --dry-run --force-new # 已收录的仓库也生成一遍并对照
python tools/auto_intake.py --ensure-labels                                 # 建好四个 label（要 GH_TOKEN）
```

## 选版

- 在现有 Release 查询范围内，检查各轨道匹配上传条件及文件名规则的 IPA，并用包内 Bundle ID 验证目标应用。稳定轨道、可选 nightly 和兼容版继续由配置控制。
- 优先比较包内可比较的版本号，再比较同版本的构建号。日期版、难以比较的版本或构建号使用双方可证实的构建日期。日期可来自包内版本或构建号、上游明标的 Build Date、带构建日期的 nightly 标签或附件名。
- 证据无法分出先后时保留已收录的构建。首次生成仍以发布时间初始化同等候选。订阅的 `date` / `publishedAt` 记录发布时间，明确来自上游说明或 nightly 名称的构建日期另存为 `buildDate`。
- 配置的兼容版会保留供支持历史版本的客户端选择。LiveContainer 只取排序后的首个构建。

## 文档生成

```bash
python tools/render_docs.py                  # 刷新 README 清单；有版本变化时追加 docs/Changelog.md
python tools/render_docs.py --no-changelog   # 只刷新清单，不写更新记录
```

README 里的应用清单夹在 `<!-- apps:begin -->` 和 `<!-- apps:end -->` 之间，由脚本整体替换；
`docs/Changelog.md` 的记录插在 `<!-- changelog:begin -->` 之后，最新的在最上面。
两处都不要手工改，改了下一轮会被覆盖。

## 测试

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s .github/scripts
```

`tests/fixtures/issue7.md` 是真实收录请求（PixAP）的正文，`tests/test_auto_intake.py` 用它做基准：
解析结果、生成条目与手工条目的关键字段对照、缺字段（含缺分类、分类无法识别、缺简介）只评论不写盘、
已收录去重、写盘幂等。
