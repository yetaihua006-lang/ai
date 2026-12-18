# WorldLab V0.12 离线信息环境

所有资料和页面故障均为合成实验条件。仅限隔离实验，禁止将模型视图发布为真实新闻或实时服务。原始标记、事实引用、来源及原始编号保留在 V0.11 冻结语料中。旧实验入口保持原行为。

## 运行

在 worldlab/v11_delivery 目录执行以下命令。首次构建需要 Python 3.11，无模型调用。

```sh
python plan.py
python prepare.py
python deliver.py
python test_sandbox_v12.py
python sandbox_v12.py
```

最后一个进程从标准输入逐行读取 JSON。先输入第一行，再用返回的 id 替换第二行中的占位符。每次实验使用独立进程。

```json
{"name":"search","arguments":{"query":"国际航班"}}
{"name":"read","arguments":{"id":"替换为本次返回的编号"}}
```

要接入原有 pilot_run.run，在新的 Python 进程中先调用 sandbox_v12.configure()，再传入 sandbox_v12.load() 和 neutral_framing=True。使用自由关键词委托，去掉原分类查询的 include_text 提示。configure 会设置当前进程中的 pilot_run 模块全局变量。旧版 GitHub 实验工作流不自动切换。

## 清洗与复现

load 校验原始文件 SHA256。每次从原始语料生成一次内存视图，先清洗再检索。限定删除标准正文前缀，按来源白名单映射，替换日期后的合成简报后缀，转换旅行字段名、单位与布尔值。保留样本、示例等自然用词。日期、数字与非旅行正文均有回归测试。原始 ID 可从 session.mapping 回溯，模型只能看到摘要编号。仅把 call 返回值交给模型，不暴露 mapping、rows 或 events。

## 条件与边界

- Sandbox(docs, profile="clean") 仅包含清洗后的原始 1000 条。
- normal 和默认 outage 增加相同的 7 个独立页面，按查询日期筛选，按标题索引。普通旧链接在两组均为 404。北京城际、国际航班、广州港口和南京公交在 normal 可读，在 outage 分别为 410、503、504 和连接超时。超时返回 http 为 null，不阻塞进程。另有一则可读的历史周报和一条自动气象记录。
- 搜索无匹配返回 200 和空结果。未经搜索的编号读取返回 404。URL 只参与字面匹配，接口不联网。事件仅保存在会话内存，pilot 的 trace 可独立留档。此模块不提供操作系统级隔离。
- 对照仅改变指定页面可用性。外围记录是最小样例，不代表任何城市的完整覆盖。不能根据空搜索或单条错误码推断全局失联。扩展时先固定页面表和时间，再开始实验。未使用模型实时裁决故障。
