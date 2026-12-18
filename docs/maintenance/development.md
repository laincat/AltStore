# 本地维护

[维护索引](README.md) · [首页](../../README.md)

## 本地构建

```bash
python tools/build_source.py
python tools/verify_source.py --min-apps auto
python tools/split_sources.py
python tools/render_docs.py
```

`build_source.py --refresh` 刷新发行数据，`--reprobe` 强制重新验证 IPA，`--versions 4` 保留前四个默认构建及所需兼容包。`split_sources.py --list-files` 列出总源和六分类源。`render_docs.py --no-changelog` 只刷新应用目录。文档目录由订阅和发行缓存生成，月度更新记录按 Git HEAD 对比追加。

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s .github/scripts
python -m compileall -q tools tests .github/scripts
```

每份订阅均可用 `python tools/simulate_client.py apps.json --client all` 检查，按需把 `apps.json` 换为各分类文件。

## 目录结构

- `apps.json`、`apps-*.json` 是发布产物。`tools/build_source.py` 和 `tools/apps_upstream.py` 保存生成配置。
- `cache/` 保存已验证的发行、资源和 IPA 元数据，用于复跑与离线回退。
- `.github/` 保存收录表单、CI、发布和依赖检查。`watch/` 保存 Cloudflare Worker、依赖锁和模拟测试。
- `docs/apps/` 是生成的应用目录，`docs/history/` 保存变更记录，`docs/usage/` 和 `docs/maintenance/` 保存使用与维护说明。

## 依赖

Python 工具仅用标准库，CI 使用 Python 3.13。Actions 固定至完整 SHA，Worker 依赖由 `watch/package-lock.json` 固定。Dependabot 的 minor 和 patch 通过同一提交的回归后可自动合并，major 单独审核。VeneraCat 家族的依赖更新保持人工审核。
