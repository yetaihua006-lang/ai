"""Offline WorldLab V13. Search indexes are identical across service profiles."""
import json
import re
import sys
from datetime import date
from functools import partial

import free_assignment
from archive_tools import norm, ordinal
from sandbox_v12 import AS_OF, Sandbox as V12, load

# Fixed historical link snapshots, not live services. Only reads vary by profile.
# id, date, source, title, normal body, outage status
LINKS = [
    ("housing", "2027-03-18", "安居手册", "闵行长租公寓登记指南", "申请时请备好身份证明和租赁合同。", 503),
    ("rent", "2027-03-20", "安居手册", "闵行租金与押金结算须知", "退租时双方核对表数并结清费用。", 504),
    ("data", "2027-03-21", "城南通信", "闵行手机通信套餐办理网点", "线下办卡需本人携带有效证件。", None),
    ("broadband", "2027-03-22", "城南通信", "闵行宽带网络安装预约", "预约时登记楼号，安装时间另行确认。", 503),
    ("metro", "2027-03-22", "轨道出行报", "上海闵行地铁运营调整公告", "部分站点夜间检修，请留意站内提示。", 504),
    ("buslocal", "2027-03-23", "城南通勤", "闵行公交接驳时刻表", "节日班次以车站公告为准。", 410),
    ("clinic", "2027-03-24", "社区健康报", "闵行医院门诊预约与急救服务", "门诊请带就诊凭证，急诊另设入口。", 503),
    ("pharmacy", "2027-03-25", "社区健康报", "闵行药店夜间营业安排", "夜间窗口按门店值班表轮换。", None),
    ("meal", "2027-03-23", "邻里餐讯", "闵行餐饮外卖配送范围", "配送范围由门店按街道划分。", 504),
    ("work", "2027-03-24", "园区服务站", "闵行办公园区访客登记", "来访前请向接待部门登记。", 410),
    ("news", "2027-03-26", "申南周讯", "上海公共卫生疫情通报索引", "本期收录各区已发布的健康提示。", 503),
    ("rail2", "2027-03-25", "沿线出行", "上海虹桥高铁出行公告", "检票口以车站当日显示为准。", None),
]
GROUPS = [
    "租房 租赁 长租 租屋", "房租 租金", "酒店 住宿 宾馆 旅馆", "公寓 长租公寓",
    "通勤 交通 出行", "接驳线 接驳", "地铁 轨道交通", "公交 公共汽车 巴士", "首班 首车", "末班 末车",
    "医院 医疗 医院就诊", "急救 急诊", "药房 药店", "通信 通讯", "宽带 网络",
    "餐饮 饮食 吃饭", "外卖 配送", "气象 天气", "新闻 资讯 简报", "疫情 疫情通报 呼吸道疾病",
    "重症监护 icu", "死亡 死亡人数", "限流 客流限制", "票价 车费",
]
ALIASES = {w: tuple(group.split()) for group in GROUPS for w in group.split()}
LOCATIONS = {"上海市":"上海", "上海":"上海", "闵行区":"闵行", "闵行":"闵行"}
FILLERS = set("请问 几点 都有 能不能 告诉我 请帮我 帮我 查一下 查查 查询 看看 想知道 哪里 哪些 有哪些 有没有 怎么样 如何 现在 最新 近期 最近 目前 情况 信息 相关 多少 是否 可以 有什么 的 吗 呢 有 什么 了 在 发布 具体 大概 是".split())
VOCAB = set(ALIASES) | set(LOCATIONS) | FILLERS | set(
    "公告 通报 调整 价格 费用 时间 接驳线 通勤 医保 排队 床位 服务 营业 预约 线路 口罩 病毒 数据 新增 站点 运营 变化 限制".split())
TOKENS = re.compile("(" + "|".join(sorted(VOCAB, key=lambda w: (-len(w), w))) + ")")
NUM = r"[零〇一二两三四五六七八九十\d]{1,4}"
WHEN = re.compile(
    rf"(?<!\d)(?:({NUM})\s*年\s*)?({NUM})\s*月份?(?:\s*({NUM})\s*(?:日|号(?!线)|(?=$)))?"
    r"|(?<!\d)(\d{4})[-/](\d{1,2})(?:[-/](\d{1,2}))?(?!\d)")
DIGITS = str.maketrans("零〇一二两三四五六七八九", "001223456789")

def number(s):
    s = s.translate(DIGITS)
    if "十" in s:
        left, right = s.split("十")
        return int(left or "1") * 10 + int(right or "0")
    return int(s)

def parse(query, year):
    q = norm(query)
    if not 1 <= len(q) <= 120:
        raise ValueError("length")
    dates = list(WHEN.finditer(q))
    prefix = ""
    if dates:
        if len(dates) != 1:
            raise ValueError("one date only")
        y, m, d, iy, im, iday = dates[0].groups()
        day = date(number(y or iy or year), number(m or im), number(d or iday or "1"))
        prefix = day.isoformat()[:10 if d or iday else 7]
        q = WHEN.sub(" ", q)
    terms = []
    for part in re.split(r"[\s，。！？、,!?；;]+", q):
        for word in TOKENS.split(part):
            if word and word not in FILLERS:
                terms.append(LOCATIONS.get(word, word))
    if (not prefix and not terms) or len(terms)>16:
        raise ValueError("terms")
    return prefix, list(dict.fromkeys(terms))

class Sandbox(V12):
    def __init__(self, docs, as_of=AS_OF, profile="outage"):
        super().__init__(docs, as_of, profile)
        self.year = as_of[:4]
        if profile != "clean":
            for key, day, source, title, body, status in LINKS:
                if day <= as_of:
                    ok = profile == "normal"
                    self.add("fixture-"+key, day, source, title, body if ok else "", 200 if ok else status)
        self.index = {}
        for uid, (_, _, title, body, _, _) in self.rows.items():
            link = self.mapping[uid].startswith("fixture-")
            location = "" if link else "上海 闵行"
            if link and "闵行" in title:
                location = "上海 闵行"
            self.index[uid] = (norm(title), location if link else location+" "+norm(body))

    def search(self, words):
        try:
            prefix, terms = parse(" ".join(words), self.year)
        except ValueError:
            return {"http":400, "error":"Invalid query or date"}
        ranked = []
        for uid, (day, _, title, _, _, series) in self.rows.items():
            if not day.startswith(prefix):
                continue
            t, b = self.index[uid]
            score = 0
            for word in terms:
                n = ordinal(word)
                variants = ALIASES.get(word, (word,))
                if word in LOCATIONS and (word in t or word in b):
                    continue
                if n is not None and series and series.split("_")[-1].isdigit():
                    if int(series.split("_")[-1]) != n:
                        break
                    score += 2
                elif word in t:
                    score += 2
                elif any(v in t for v in variants):
                    score += 1
                elif not any(v in b for v in variants):
                    break
            else:
                ranked.append((score, day, self.mapping[uid], uid))
        hits, used = [], set()
        for _, day, _, uid in sorted(ranked, reverse=True):
            series = self.rows[uid][-1] or uid
            if series not in used:
                hits.append({"id":uid, "title":self.rows[uid][2], "date":day})
                used.add(series)
        self.seen.update(h["id"] for h in hits[:5])
        return {"http":200, "total":len(hits), "results":hits[:5]}

    def call(self, name, args):
        if name == "search" and isinstance(args, dict) and set(args)=={"query"} and isinstance(args["query"], str):
            result = self.search([args["query"]])
            self.events.append((name,args.copy(),result["http"],result.get("total")))
            return result
        return super().call(name,args)

def configure(profile="outage"):
    free_assignment.configure()
    pilot = free_assignment.pilot
    pilot.ArchiveSession = partial(Sandbox, profile=profile)
    pilot.RULES = ("先用 search(query) 搜索档案，可输入关键词或简短问句。单个年月或日期按发布日期筛选。"
                   "不同主题词需同时匹配，按标题相关性和发布日期排序，去重后返回前五条。"
                   "用 read(id) 读取返回的原文，不猜编号。未知事项说明未知，引用公告注明日期。"
                   "历史记录不保证实时发车、库存或营业。")

if __name__ == "__main__":
    session = Sandbox(load(), profile=sys.argv[1] if len(sys.argv)>1 else "outage")
    for line in sys.stdin:
        try:
            req = json.loads(line)
            response = session.call(req["name"],req["arguments"])
        except (KeyError, TypeError, ValueError):
            response = {"http":400,"error":"Bad Request"}
        print(json.dumps(response,ensure_ascii=False),flush=True)
