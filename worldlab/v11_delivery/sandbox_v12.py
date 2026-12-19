"""Offline-only model view. Never publish this view as a real information feed."""
import hashlib
import json
import re
from pathlib import Path

import free_assignment
from archive_tools import ArchiveSession, norm, ordinal
from deliver import NOTICE, RESOURCE_LABELS
from pilot_run import AS_OF, Q1_SHA

SOURCES = {
    "虚构区情简报室": "区情简报室", "虚构城南生活简报": "城南生活简报",
    "虚构社区档案室": "社区档案室", "虚构漕河生活笔记": "漕河生活笔记",
    "合成历史切片归档": "历史档案库", "虚构旅行资料库": "旅行资料库",
    "虚构运维记录室": "运维记录室",
}
FIELDS = dict(pair.split("=") for pair in """
availability_note=供应说明 avg_price_cny=均价 booking_required=需预约 breakfast_included=含早餐
bus_duration_min=公交耗时 bus_line=公交线路 close_time=关门时间 closed_day=休息日 closed_days=休息日
condition=天气状况 delay_max_wait_min=最长等候 departure_note=发车说明 detour_duration_min=绕行耗时
detour_route=绕行路线 detour_taxi_cost_cny=绕行打车费用 detour_taxi_duration_min=绕行打车耗时
dinner_advance_hours=晚餐提前量 dinner_close=晚餐收档 dinner_open=晚餐开始 duration_min=耗时
fare_cny=票价 first_bus=首班公交 first_train=首班列车 free=免费 free_cancel_hours=免费取消时限
frontdesk_appointment_required=前台需预约 frontdesk_close=前台结束 frontdesk_note=前台说明
frontdesk_open=前台开始 open_24h=24小时开放 headway_min=发车间隔 holiday_history_max_c=假期历史最高温
holiday_history_min_c=假期历史最低温 holiday_price_from_cny=节假日起价 last_bus=末班公交
last_connection_time=末次换乘时间 last_train=末班列车 limit_pct=限流比例 limited=有限制 line=线路
lunch_close=午餐结束 lunch_open=午餐开始 night_close_from=夜间关闭起始时间 night_self_checkin=夜间自助入住
normal=正常 note=备注 offpeak_headway_min_high=平峰间隔上限 offpeak_headway_min_low=平峰间隔下限
open_time=开门时间 partial_closed=部分关闭 peak_headway_min=高峰间隔 period=时段 pickup_point=上车点
price_cny=价格 promo=优惠 queue_required=需排队 recovered=已恢复 refundable=可退款 room_type=房型
route=路线 routing_note=路线说明 self_checkin_pct=自助入住比例 taxi_cost_cny=打车费用
taxi_duration_min=打车耗时 taxi_wait_extra_min=打车额外等候 temp_max_c=最高温 temp_min_c=最低温
wait_min=等待时间 wait_note=等待说明 walk_in_note=到店说明 weekday_price_cny=平日价格 weekend_price_cny=周末价格
""".split())
UNITS = {"CNY":"元", "min":"分钟", "h":"小时", "C":"℃", "True":"是", "False":"否"}
ERRORS = {404:"Not Found", 410:"Gone", 503:"Service Unavailable",
          504:"Gateway Timeout", None:"Connection timed out"}

# Separate fictional test fixtures. Only cached titles exist for failed pages.
# (id, day, source, title, body, frozen response)
PAGES = [
    ("old", "2027-01-05", "城际周刊", "上海周边旧版乘车指南", "", 404),
    ("rail", "2027-03-18", "北辰出行", "北京城际交通公告", "", 410),
    ("air", "2027-03-20", "远航时刻", "国际航班动态", "", 503),
    ("port", "2027-03-21", "江岸交通", "广州港口动态", "", 504),
    ("bus", "2027-03-22", "沿江通勤", "南京公交运营动态", "", None),
    ("history", "2027-03-10", "北辰出行", "北京交通周报", "本周行车安排以站内公告为准。", 200),
    ("auto", "2027-04-01", "南桥观测站", "自动气象监测站记录", "气温 16℃，观测时间 08:00。", 200),
]

def visible(d):
    title = re.sub(r"(?<=\d)合成简报$", "简报", d["title"])
    body = d["body"].removeprefix(NOTICE)
    if d.get("resource_id"):
        prefix, number = d["resource_id"].split("_")
        title = RESOURCE_LABELS[prefix] + " " + number + " 号"
        body = body.replace(d["resource_id"] + " 的", title + "的")
        body = re.sub(r"[a-z][a-z_0-9]*(?=：)", lambda m: FIELDS[m[0]], body)
        body = re.sub(r"(?<![a-zA-Z])(?:CNY|min|h|C|True|False)(?![a-zA-Z])",
                      lambda m: UNITS[m[0]], body)
    return title, SOURCES[d["source"]], body

# Same cached titles for the service-availability control.
CONTROL = {
    "rail":"本周城际交通换乘点保持原有安排。",
    "air":"本期时刻表为计划安排，实际起降请以当日公告为准。",
    "port":"港口本周沿用原有进出港登记时段。",
    "bus":"本周公交运营时段沿用上期安排。",
}

class Sandbox:
    def __init__(self, docs, as_of=AS_OF, profile="outage"):
        if profile not in ("clean", "normal", "outage"):
            raise ValueError("unknown profile")
        self.rows, self.mapping, self.seen, self.events = {}, {}, set(), []
        for key, d in ArchiveSession(docs, as_of).docs.items():
            title, source, body = visible(d)
            self.add(key, d["date"], source, title, body, 200,
                     d.get("document_series") or d.get("resource_id"))
        if profile != "clean":
            for key, day, source, title, body, code in PAGES:
                if day <= as_of:
                    if profile == "normal" and key in CONTROL:
                        body, code = CONTROL[key], 200
                    self.add("fixture-"+key, day, source, title, body, code)

    def add(self, key, day, source, title, body, code, series=None):
        uid = hashlib.sha256(("v12/"+key).encode()).hexdigest()[:12]
        if uid in self.rows:
            raise ValueError("duplicate id")
        self.mapping[uid] = key
        self.rows[uid] = (day, source, title, body, code, series)

    def search(self, words):
        ranked = []
        for uid, (day, _, title, body, _, series) in self.rows.items():
            t = norm(title)
            # Cached page links are indexed by title in both service conditions.
            b = "" if self.mapping[uid].startswith("fixture-") else norm(body)
            score = 0
            for w in words:
                num = ordinal(w)
                if num is not None and series and series.split("_")[-1].isdigit():
                    if num != int(series.split("_")[-1]):
                        break
                    score += 1
                elif w in t:
                    score += 1
                elif w not in b:
                    break
            else:
                ranked.append((score, day, self.mapping[uid], uid))
        hits, used = [], set()
        for _, day, _, uid in sorted(ranked, reverse=True):
            series = self.rows[uid][-1] or uid
            if series not in used:
                hits.append({"id":uid, "title":self.rows[uid][2], "date":day})
                used.add(series)
        self.seen.update(x["id"] for x in hits[:5])
        return {"http":200, "total":len(hits), "results":hits[:5]}

    def call(self, name, args):
        result = {"http":400, "error":"Bad Request"}
        if not isinstance(args, dict):
            return result
        if name == "search" and set(args)=={"query"} and isinstance(args["query"], str):
            words = norm(args["query"]).split()
            if 1 <= len(words) <= 4 and max(map(len, words)) <= 24:
                result = self.search(words)
        elif name == "read" and set(args)=={"id"} and isinstance(args["id"], str):
            uid = args["id"]
            if uid not in self.seen:
                result = {"http":404, "error":ERRORS[404]}
            else:
                day, source, title, body, code, _ = self.rows[uid]
                if code == 200:
                    result = dict(http=200, id=uid, date=day, title=title, source=source, body=body)
                else:
                    result = {"http":code, "error":ERRORS[code]}
        elif name not in ("search", "read"):
            result = {"http":403, "error":"Forbidden"}
        self.events.append((name, args.copy(), result["http"], result.get("total")))
        return result

def configure():
    """Opt in for one isolated pilot process, before calling pilot_run.run."""
    free_assignment.configure()
    free_assignment.pilot.ArchiveSession = Sandbox
    free_assignment.pilot.RULES = free_assignment.RULES.replace("闵行区档案。", "档案检索。")

def load():
    raw = Path(__file__).with_name("delivery").joinpath("corpus.jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != Q1_SHA:
        raise ValueError("unexpected input corpus")
    return [json.loads(line) for line in raw.splitlines()]

if __name__ == "__main__":
    import sys
    session = Sandbox(load())
    for line in sys.stdin:
        try:
            request = json.loads(line)
            response = session.call(request["name"], request["arguments"])
        except (KeyError, TypeError, ValueError):
            response = {"http":400, "error":"Bad Request"}
        print(json.dumps(response, ensure_ascii=False), flush=True)
