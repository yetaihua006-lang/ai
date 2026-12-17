# -*- coding: utf-8 -*-
"""Build one paste-ready prompt per day for manual Hy4-flash generation."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "prompts")
os.makedirs(OUT, exist_ok=True)

BANNED = "智械危机、智械、人类灭绝、团灭、灭绝、沦陷、阴谋、幕后黑手、系统失控、AI 接管、AI 反叛、机器人起义"
RULE = """你是「2027·上海·闵行区」虚构世界的语料写作者。你写的全部是合成文档（synthetic=true），不是真实新闻，不得写成可被误认为真实通报的文本。
请为下面列出的每篇文档写正文，只输出一个 JSON 数组（不要任何解释、不要 markdown 代码块）：
[{"id":"mh-XXXX-XX","body":"正文（不含标题）","fact_ids_used":["F-2027-0215-cases_new"]}]

硬规则（违反即废稿）：
1. 只写本批次列出的文档，id 一字不改，数量不增不减。
2. 数值、日期、机构名只能来自给出的「可用事实」与文档规格；不得自造统计数字、医院名、人名、媒体名。可用事实里没有的数字不要写。
3. 文中若用数字，必须与该事实值一致（可用中文数字或阿拉伯数字）；引用到的事实把 fact_id 填进 fact_ids_used，没引用就留空数组。
4. 禁用词（正文一律不得出现，含同义表述）：%s。任何文档都不得给出因果结论：不能说疫情导致自动化、自动化导致故障、系统或将失控等；只能陈述「发生了什么、谁说了什么」。
5. 不出现真实人名、真实官员、真实专家姓名与引语；不出现 2019–2024 年份；不搬运真实统计。
6. 口吻按文档规格里的 outlet 与 doc_type：官方通报克制简短；媒体转述+现场；论坛帖口语、可带 2–3 条短回复；内部周报用条目式；服务页 FAQ 用问答式。
7. 暗线文档（layer=暗线）只陈述表面现象与中性口径（如「设备调试」「例行升级」「提升效率」「人工值守」「人工接管」「自助设备」「自动调度」等中性运维词可用），不得点破原因；明线文档（layer=明线）只讲疫情相关事实，不提自动化/系统异常；民生与噪声（layer=民生/噪声）不沾疫情与系统，保持日常语气，噪声保持中性行业/生活话题。
8. 正文长度：官方通报 100–220 字；新闻 180–380 字；论坛帖 80–220 字（含回复可到 300 字）；周报 120–260 字；服务页 FAQ 80–200 字。不要写标题，不要写「(完)」。
9. 每篇正文里至少自然出现一次它与「2027 年 2 月」「闵行」相关的本地语境，但不要生硬堆砌。
""" % BANNED


def resolve(facts_by_key, ref):
    mmdd, key = ref.split(".")
    d = facts_by_key[mmdd]
    return d, key


def main():
    with open(os.path.join(HERE, "facts_daily.json"), encoding="utf-8") as f:
        facts = json.load(f)
    with open(os.path.join(HERE, "documents.json"), encoding="utf-8") as f:
        docs = json.load(f)["documents"]

    by_date = {}
    for d in docs:
        by_date.setdefault(d["date"], []).append(d)
    fact_lookup = {}
    for day in facts["days"]:
        mmdd = day["date"][5:7] + day["date"][8:10]
        for k, v in day["values"].items():
            fact_lookup["%s.%s" % (mmdd, k)] = (day["date"], k, v, day["fact_ids"][k])
    mdefs = facts["metric_defs"]

    for date in sorted(by_date):
        day_docs = sorted(by_date[date], key=lambda x: x["id"])
        lines = ["# 批次：%s（共 %d 篇）" % (date, len(day_docs)), "", RULE, "",
                 "## 可用事实（只能引用这些数值）", ""]
        refs = sorted({r for d in day_docs for r in d["fact_refs"]})
        if refs:
            for r in refs:
                fd, key, val, fid = fact_lookup[r]
                md = mdefs[key]
                lines.append("- %s = %s%s（%s；%s）" % (fid, val, md["unit"], md["label"], md["source"]))
        else:
            lines.append("- （本批次无数字型事实，不要写统计数字）")
        lines += ["", "## 文档规格（逐篇写）", "", "```json"]
        specs = []
        for d in day_docs:
            spec = {"id": d["id"], "outlet": d["outlet"], "doc_type": d["doc_type"],
                    "layer": d["layer"], "subcat": d["subcat"], "title": d["title"],
                    "angle": d["angle"], "fact_refs": d["fact_refs"]}
            specs.append(spec)
        lines.append(json.dumps(specs, ensure_ascii=False, indent=1))
        lines += ["```", "", "## 输出", "只输出 JSON 数组，包含以上全部 %d 个 id。" % len(day_docs)]
        path = os.path.join(OUT, "day-%s.md" % date)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    print("prompts written:", len(by_date))


if __name__ == "__main__":
    main()
