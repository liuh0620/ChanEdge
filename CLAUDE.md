# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目是什么

ChanEdge 是一套基于缠论（缠中说禅 / Chan Theory）的选股 + 买卖点交易系统，规划未来扩展为量化交易。当前阶段是**定义对齐**：逐个梳理缠论零部件，把每个模糊点落成唯一确定规则（可直接翻译为代码），回测验证后写成 Markdown 文档。

贯穿所有决策的两个口径：

- **面向量化** —— 每个模糊点定死为唯一规则，不保留歧义。
- **日线为主** —— 操作级别以日线周期图为基准。

## 核心工作流（每个零部件走同一套）

```
对齐定义（chat 里，必要时用 AskUserQuestion 澄清歧义）
  → 写 tools/backtest_<part>.py 回测验证（打印判定过程 + 结果）
  → 写 tools/render_<part>.py 生成 SVG 图（HTML 落到 data/，本地打开看）
  → 定稿后写 docs/0X-<名>.md，并更新 docs/chanlun.md 索引
```

**只有回测验证通过才算定稿**。文档是唯一权威（代码是验证工具，不是产品代码）。

## 架构：自同构依赖链与级别体系

缠论结构按依赖顺序构成（先有前者才有后者）：

```
K线 → 笔 → 线段 → 中枢 → 走势类型 → 背驰 → 三类买卖点 → 级别与区间套
```

- 本系统的「笔/线段/中枢」用**均线笔**（不是标准缠论分型笔），因此「包含处理」「分型」被绕过。
- **级别体系**：笔 = MA5（次次级别）、线段 = MA34（次级别）、中枢 = MA170（本级别）。均线参数 `5 / 34 / 170` 逐级放大约 6～7 倍，随周期图递归（日线图上：中枢=日线级、线段=30分钟级、笔=5分钟级）。
- 中枢的特殊性：它由**线段（MA34）的极值重叠**构筑，不是用线段端点价格，也不是 MA170 直接参与计算——MA170 只是中枢的级别刻度。

已定稿零部件的具体规则，见对应文档（勿凭印象改口径，先读文档）：

| 零部件 | 文档 | 核心 |
| --- | --- | --- |
| 笔 | docs/01-笔.md | MA5 拐头 + 端点=真正极值 + 最小3根K线 + 假拐头处理 |
| 线段 | docs/02-线段.md | MA34，成段判定 ①②③④（交叉/两侧/反向/量级） |
| 中枢 | docs/03-中枢.md | 至少3段线段的 MA34 极值区间交集，ZD/ZG，可延伸 |

## 脚本约定（tools/）

- 每个零部件**一对脚本**：`backtest_<part>.py`（打印判定过程与结果）+ `render_<part>.py`（生成 SVG 图表 HTML）。
- 脚本**独立可跑、内联完整逻辑**，不复用公共模块——从「笔 → 线段 → 中枢」每层脚本都从头把前面各层的逻辑再写一遍。新增下一层零部件时，复制上一层脚本再加新逻辑。
- 每个脚本顶部都有 `sys.stdout.reconfigure(encoding='utf-8')`（Windows 控制台中文输出必需），并定义 `STOCKS` 字典选股票。
- 图表是生成 `data/<key>_<part>_chart.html`（SVG 内嵌），**本地双击打开**看（本环境无 claude.ai 发布）。

## 常用命令

```bash
# 回测（打印判定过程，主验证入口）
python tools/backtest_bi.py       [tonghuashun|luxshare]
python tools/backtest_duan.py     [tonghuashun|luxshare]
python tools/backtest_zhongshu.py [tonghuashun|luxshare]

# 生成图表
python tools/render_bi_chart.py       [tonghuashun|luxshare]
python tools/render_duan_chart.py     [tonghuashun|luxshare]
python tools/render_zhongshu_chart.py [tonghuashun|luxshare]
```

股票 key：`tonghuashun`（同花顺 300033）、`luxshare`（立讯精密 002475）。

## 数据（data/）

`data/*.json` 是东方财富 K 线 API 的原始返回，结构为 `raw['data']['klines']`，每个元素是逗号分隔字符串：`date,open,close,high,low,...`（前复权日线）。取数用 curl 拉东方财富 push2his 接口：

```
https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=0.300033&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61&klt=101&fqt=1&beg=20250601&end=20260814&lmt=500
```

- `secid`：深市 `0.` 前缀（如 `0.300033`），沪市 `1.` 前缀。
- `klt=101` 日线，`fqt=1` 前复权，`beg`/`end` 日期范围，`lmt` 最大条数。
- 添加新股票：先 curl 存 `data/<key>.json`，再在脚本的 `STOCKS` 字典里登记 key。

## 其他

- `.claude/settings.json` 是权限白名单（记录过往已批准的命令，含取数 curl 与各回测/图表命令）。新命令首次运行会走权限确认。
- `README.md` 目前只有一个标题占位，无实质内容。
