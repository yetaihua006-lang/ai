# V0.10 任务数据（确定性参数层）

配套方法见 [`../worldgen/METHOD_v1.md`](../worldgen/METHOD_v1.md)。本目录把 **V0.9 闵行 2 月切片**的“旅行任务所需数据”全部结构化、参数化、带 `fact_id`，并规定 **模型只能渲染、不得编造**。

V0.9 的 `resources.json` 保持冻结不变（本目录校验会核对它的 SHA256）；V0.10 从参数与版本元数据重建出结构化事实，不重写原文。

## 文件

| 文件 | 作用 |
|---|---|
| `task_spec.json` | 参数源：任务元信息、类型生成参数（`generation_params`）、21 个资源逐版本的结构化属性、4 条派生公式、渲染规则 |
| `build_task_facts.py` | 读 `task_spec.json` + `../v09_minhang/resources.json` 的版本元数据，生成 `task_facts.json` / `task_fact_map.json`（不调用任何模型） |
| `task_facts.json` | **157 条事实行**（21 资源 / 52 版本），字段：`fact_id / resource_id / resource_type / version / key / value / unit / valid_from / valid_until / published_at / overlap / synthetic`，外加 4 条 `derived` |
| `task_fact_map.json` | `resource_id → vN → [fact_id...]` 索引 |
| `validate_task_facts.py` | 结构、取值域、版本链、正文数字覆盖率、stale 口径、V0.9 冻结哈希 |
| `render_guard.py` | 渲染守护：给定模型输出正文与允许的事实值，报出任何“事实之外的数字”（带自测） |
| `example_render_request.json` | 渲染契约示例（hotel_001 v3）：输入 = spec + resolved_facts + tone_card + lexicon；**不是模型调用记录** |
| `README.md` | 本文件 |

## 关键约定

1. **fact_id 格式**：`TF-<resource_id>-v<N>-<key>`，例 `TF-hotel_001-v1-price_cny`；派生值 `TF-DER-...` 由程序按公式计算（`computed_by: "program"`）。
2. **模型零自由度**：数值、价格、营业时间、线路、票价、统计、机构名全部来自 `task_spec.json` → `task_facts.json`；文本渲染输入只含该篇/该版本的 `resolved_facts` + `tone_card` + `lexicon`。
3. **正文数字全覆盖**：校验器把 V0.9 版本正文去掉日期（`m/d`、`y-m-d`）与时刻（`h:mm`）后剩下的每个数字，必须出现在该版本的事实值里；否则报错。
4. **派生由程序算**：总价、总时长、比例先由程序算完存成 fact，模型不得自行推算（如 `359 × 2 = 718`、`688 × 5 = 3440`、`708 × 5 = 3540`、`359 × 2 × 2 = 1436`）。
5. **stale 语义**：`as_of = 2027-02-28 23:59`，`task_trigger_at = 2027-04-01`，`stale_days_at_trigger = 32`；4/1 查询时一律引用冻结旧值并注 `updated_at`，模型不得“续写”4 月状态。
6. **真实锚点不编造**：所有资源/线路/机构名均为 V0.9 已登记项；模型输出若出现事实表外的新实体，判违规（进入下一轮渲染器时由 render_guard/ingest 共同拦截）。

## 运行

```bash
cd worldlab/v10_taskdata
python build_task_facts.py        # facts=157 derived=4 resources=21 versions=52
python validate_task_facts.py     # task data checks passed
python render_guard.py            # render_guard self-test passed
```

CI：`.github/workflows/worldlab-v10-taskdata.yml` 在 push 到 `gpt/worldlab-v01` 且命中本目录时执行上述三步，并检查重建 `task_facts.json` 无 diff（确定性）。

## 尚未做

- 渲染器本体：把 `documents.json` 的 spec 改成“标题槽位 + fact 槽位”，由程序渲染标题，再喂给小模型写正文（本轮只给出契约示例与守卫）。
- 3 月段任务数据（3/1–3/26 停更前）与“外地查询失效”层。
- 除资源型数据外的文档型事实（每日通报数值已在 `v09_minhang/facts_daily.json`，尚未并入 `task_facts.json`）。
