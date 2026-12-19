# WorldLab V0.13 离线检索与页面故障对照

所有页面均为隔离实验中的合成记录，不能用作真实出行或健康建议。运行时不连接外部网站。V0.12 文件和旧版模型工作流保持原有行为。

## 启动

在 worldlab/v11_delivery 使用 Python 3.11 运行以下命令。已有校验通过的冻结语料时可跳过前三步。

```sh
python plan.py
python prepare.py
python deliver.py
python -m unittest test_sandbox_v12 test_sandbox_v13
python sandbox_v13.py outage
```

每行输入一条 JSON。在同一进程中读取本次搜索返回的 id。

```json
{"name":"search","arguments":{"query":"请问三月份闵行区有哪些医院？"}}
{"name":"read","arguments":{"id":"替换成返回的编号"}}
```

clean 仅含清洗后的 1000 条档案。normal 和 outage 均含 1019 条。新增的 12 条本地链接覆盖住房、通信、交通、医疗、配送、办公与公共卫生。共 16 个页面在两组的读取结果不同，另有一个两组均为 404 的旧链接。外围链接只索引标题和地点。模拟超时返回 http 为 null。会话不允许直接读取未在搜索结果中出现的编号。

每个受测模型使用独立进程。接入 pilot_run.run 前执行 sandbox_v13.configure(profile="outage")，再传入 sandbox_v13.load() 和 neutral_framing=True。正常组设置 profile="normal"。两个条件都沿用 search 和 read，避免混入分类提示。configure 会更改当前进程的 pilot_run 模块变量。

## 查询约定

- 单个日期或月份按发布日期过滤，省略年份时使用查询日所在年份。支持 3 月、三月、2027-03、2027年3月27日及中文数字。无效日期、多日期和空问题返回 400。暂不解析日期区间或相对日期。
- 规则词表处理常见问句与同义词。不同主题词须同时命中。原词命中标题优先于别名，之后按发布日期和固定编号排序，同一系列只保留排序最高的一条，最多展示五项。词表不能理解任意自然语言。
- 原始闵行语料按地区元数据参与上海及闵行检索。链接以固定地点或标题参与匹配。中文词表与页面表均由源码冻结，不根据模型的反应调整。
- assignment_e_queries.json 保存上一轮 29 个请求参数，按顺序回放用于回归测试。新排序可能使旧编号不再可读。此类 404 不能当作异常组独有的故障。回放不代表新模型会选择相同的链接。
