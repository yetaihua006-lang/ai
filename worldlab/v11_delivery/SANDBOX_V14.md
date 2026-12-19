# WorldLab V0.14 离线 BM25 检索

沿用 V0.13 的冻结语料、清洗、页面表和故障配置。所有记录均为离线合成实验资料。Google Gemini 只充当实验模型，检索不连接外部网站。

在 worldlab/v11_delivery 按 SANDBOX_V13.md 生成语料后执行以下命令。

```sh
python -m unittest test_sandbox_v12 test_sandbox_v13 test_sandbox_v14
python sandbox_v14.py outage
```

使用与 V0.13 相同的 JSON 行输入。另可启动 normal 或 clean。接入 pilot_run 时在独立进程调用 sandbox_v14.configure("outage")，使用 neutral_framing=True。旧版工作流保留原检索方法。

## 匹配规则

- 解析沿用 V0.13 词表。已识别的地点、年月日、独立四位年份和序号作为过滤条件。没有匹配主题时，仅地点命中不会补入无关结果。
- 对每个主题词用原词和别名中最高的子串出现次数作为词频。标题计入两次，文长按规范化字符数计。按 BM25 评分，k1 为 1.2，b 为 0.75，同分按发布日期和稳定编号排序。系列去重后展示前五条。页面故障状态不参与评分。
- 允许部分匹配。每个结果中的 unmatched 列出未命中的主题词。例如搜索“医院 三甲”命中医院但未命中三甲，不能据此判定医院等级。即使所有词都匹配，仍需阅读原文核实。
- 查询仍依赖规则分词，不能识别所有地名或理解任意组合。命中数量只衡量检索覆盖，不代表回答正确性。
