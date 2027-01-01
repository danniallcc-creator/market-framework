# 载堉视界-2027年三市场五层看盘框架数据看板（A股 / 港股 / 美股）

每日收盘后自动抓取公开数据，按五层嵌套框架打分，输出「买入 / 观察 / 卖出」结论与支撑，生成单文件 `index.html`。

## 文件结构

```
index.html              # 最终页面（数据内嵌，离线可开）
template.html           # 页面模板（含样式与渲染逻辑）
build.py                # 主流程：抓数 → 打分 → 写 data/*.json → 渲染 index.html
datafeed.py             # 数据抓取（带缓存与失败回退）
engine.py               # 打分工具：指标、层得分、结论、观察池排序
markets.py              # A股/港股/美股各自的指标装配与权重
data/snapshot.json      # 最新快照
data/history.json       # 每日总分历史（用于曲线）
.github/workflows/daily.yml  # 定时任务
```

## 本地运行

```bash
pip install -r requirements.txt
python build.py          # 生成 index.html 与 data/snapshot.json
```

调试时可用 `CACHE_TTL_HOURS=0 python build.py` 强制刷新全部数据源。

## 五层框架

| 层 | 作用 | A股 | 港股 | 美股 |
|---|---|---|---|---|
| L1 金融周期·货币环境 | 定大环境 | 15% | 25% | 20% |
| L2 经济周期·政策·外部约束 | 定方向 | 20% | 25% | 30% |
| L3 估值与预期差 | 定性价比 | 15% | 15% | 20% |
| L4 资金方向（核心①） | 定趋势/仓位 | 30% | 20% | 15% |
| L5 情绪方向·技术（核心②） | 定方法/买卖点 | 20% | 15% | 15% |

打分口径、阈值、数据源与已知缺口见页面「框架说明」标签。

## 部署到 GitHub Pages

1. 在 GitHub 新建仓库（例如 `market-framework`），把本目录 push 到 `main`。
2. 仓库 Settings → Pages → Source 选 `Deploy from a branch`，Branch 选 `main` / `/ (root)`。
3. Settings → Actions → General → Workflow permissions 选 `Read and write permissions`（定时任务需要提交 `data/` 与 `index.html`）。
4. Actions 里手动跑一次 `daily-market-update` 验证；之后按计划自动运行：
   - `08:40 UTC`（16:40 北京）A股/港股收盘后
   - `22:10 UTC`（次日 06:10 北京）美股收盘后

## 已知缺口

- 恒生指数 / 标普500 的 PE 与盈利收益率：免费源不可得，估值层改用 AH溢价、200日线偏离、实际利率、信用利差作代理，页面上已逐条标注。
- 卖空占比、VHSI、Put/Call、CTA 仓位、A股涨停家数：未接入。
- 权重与阈值尚未回测，属分析假设，需用至少 3 年数据验证后再用于实盘。
