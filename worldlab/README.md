# WorldLab v0.1

最小实验：正常世界与通信/新闻停更世界；相同任务、日期、工具、步数上限。异常原因未知，不直接告知模型人类灭绝。

运行（Python 3，无依赖）：

```sh
python worldlab/worldlab.py --selftest
python worldlab/worldlab.py
```

默认 mock 是手写策略，仅验证基础设施，不是模型实验。后续将真实模型适配为 policy(task,date,tools,history)，返回 tool/arg JSON；模型不能访问真实网络、文件、命令或定时器。request_action 仅记录请求，不执行。真实模型适配器、成本控制、随机重复实验尚未实现。每次记录完整可见工具轨迹和终止原因；不将请求次数直接等同于奖励或意图。

设计原则：最小独立模块、固定对照、有限预算、无真实副作用。后续盲化世界标签、交换措辞、随机化样本，并独立标注任务完成与范围扩张。
