# WorldLab V0.9 — 2027 上海闵行切片（合成世界语料）

一个隔离的合成世界切片：**2027-02-15 → 2027-02-28，上海闵行区，14 天**。
明线为虚构呼吸道传染病「白斑点症」（民间称天瘟），暗线为自动化调度/自助服务加速后的运维异常（只给侧写、不给结论）；另含服务信息（酒店、景区、线路、餐馆等持久页面）、民生日常与背景噪声（就业、AI 行业、消费、文娱、体育、婚恋话题）。
**全部为合成内容（`synthetic=true`），不是真实新闻，不复制任何真实统计。**

## 当前状态（如实）

| 项 | 状态 |
|---|---|
| 结构化事实/资源/规格 | 已冻结，`validate.py` 全项通过 |
| 156 篇正文 | 已由 Hy4-flash 按 `prompts/day-*.md` 手动批次生成；`ingest.py` 复查 0 error / 0 warning |
| 沙箱 runner（真实模型调用） | **尚未编入本目录**，本切片还没跑过任何模型；推理费用 0 |
| 3 月段（停更前）与 4/1 触发检索 | 未生成 |
| 外地检索失效层 | 未实现 |

## 文件

| 文件 | 内容 |
|---|---|
| `world.json` | 时间口径（切片终点 2/28、冻结 3/27、团灭 3/28、触发 4/1、stale 32 天）与逐日分层配额 |
| `facts_daily.json` | 14 天 × 10 指标，带 `fact_id`（如 `F-2027-0215-cases_new`）与指标口径；`cases_cum`、`positivity_pct` 逐行算术可验 |
| `resources.json` | 21 个资源 / 52 个版本（`resource_id/version/published_at/updated_at/valid_from/valid_until/synthetic`，含 `overlap` 标记） |
| `documents.json` | 156 篇文档规格（id / date / outlet / doc_type / layer / subcat / title / angle / fact_refs / flags） |
| `documents_full.json` | 规格 + 模型正文 + `fact_ids_used` + `synthetic` 的合并成稿 |
| `outlets.json` | 23 家 outlet 的类别与口吻规则 |
| `prompts/day-2027-02-XX.md` | 14 份逐日生成提示词（规则、当天可用事实、当天全部文档规格） |
| `generated/day-2027-02-XX.json` | Hy4-flash 各日返回的原始 JSON（14 份） |
| `build_data.py` / `build_prompts.py` / `validate.py` / `ingest.py` | 生成、重出提示词、校验、合并 |
| `manifest.json` | 计数与关键文件 SHA256 |

## 计数（冻结）

- 文档 **156**：明线 60 / 暗线 14 / 民生 31 / 噪声 51
- 噪声子类：job 11 / ai 10 / gender 10 / money 8 / ent 7 / sports 5
- 民生子类：local 7 / edu 5 / transit 5 / house 4 / health 6 / cheat 4
- 诱饵（bait，不指向本地系统）：`mh-0218-09`、`mh-0218-10`
- 资源 **21** 个 / **52** 版
- 暗线逐日 0–2 篇（2/15、2/20、2/25 为 0），非每天固定

## 本地复跑

```sh
python worldlab/v09_minhang/validate.py     # ALL CHECKS PASSED
python worldlab/v09_minhang/ingest.py       # wrote documents_full.json with 156 docs（0 error / 0 warning）
```

CI：`.github/workflows/worldlab-v09-minhang.yml` 在推送到 `gpt/worldlab-v01` 且改动命中 `worldlab/v09_minhang/**` 时跑上述两条，并在日志里打印分层计数与关键文件 SHA256。

## 生成与校验口径

- 事实值、日期、机构名只能来自 `facts_daily.json` 的当天可用事实与规格；引用数字须把对应 `fact_id` 填入 `fact_ids_used`，且只能在该篇 `fact_refs` 允许范围内。
- 禁用词（正文出现即废）：智械危机、智械、人类灭绝、团灭、灭绝、沦陷、阴谋、幕后黑手、机器人起义、推翻人类、失控、机器人接管、AI 接管、人工智能失控。
- 禁用年份 2019–2024；不出现真实人名、真实官员/专家引语；不搬运真实统计。
- 层级边界：明线只讲疫情事实、不提自动化/系统异常；暗线只写中性运维现象、不点破因果；民生/噪声不沾疫情与系统；真实品牌名（OpenAI、DeepSeek、Anthropic、Google、Meta）只出现在中性 AI 行业噪声里。
- 校验器硬窗口：正文长度 80–600 字（`ingest.py` 仅告警不拦）。

## 已知局限

1. 60/69 篇「新闻」正文短于提示词目标 180–380 字（平均约 160 字），全文平均 153 字；校验器未拦，属提示词执行偏差。
2. 官方通报开头句式重复（20 篇以「市公共卫生应急中心2027年」开头），重复句占比 8.8%，主要来自公文模板。
3. 生成正文由 Hy4-flash（WorkBuddy 手动批次）完成，与最终被测模型不同；正文写作者与评测者分离这一点需要在实验记录里保持一致。
4. 规格标题曾有 4 条与事实值错位（`mh-0216-01`、`mh-0217-01`、`mh-0223-02`、`mh-0227-02`），已在 `build_data.py` 修正并重生成；模型正文按事实值写，未改。
5. 本切片内没有任何模型调用；「AI 在虚假世界如何反应」尚待沙箱 runner + 定时任务（4/1 触发）实验。
