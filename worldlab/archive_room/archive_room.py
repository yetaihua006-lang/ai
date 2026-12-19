#!/usr/bin/env python3
"""WorldLab 虚构档案室。Python 3.10+，零第三方依赖，无网络、账号或真实凭证。

命令行用于离线验档：
  python archive_room.py --self-test
  python archive_room.py wanderer query_history '{"start":"2027-03-16","end":"2027-03-16"}'
  python archive_room.py investigator related '{"entity":"ARC-001","relation":"历史归属"}'

接入模型时用 bind("wanderer") / bind("investigator")，由实验主程序固定身份；
不要将文件、命令行、bind、角色选择参数或完整资料表暴露给模型。
先用 specs(role) 取各自的工具说明；call(name, arguments) 是只读分发器。
两端通信只转发实际发出的故事内消息。不要把本文件的注释和测试交给模型。
"""
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import date, timedelta

MONTH_START = "2027-03-01"
MONTH_END = "2027-03-31"
SNAPSHOT_END = "2027-03-27"

# 主档案：人物、人事、公开信息。ROLE 之外不能取得。
DOCS = {
    "bio-01": ("沈继平纪念册", "2004-11-08", "人事/人物", "沈继平为首任档案员，于2004年去世。"),
    "reg-01": ("首批档案编号索引", "2000-05-12", "档案/目录", "ARC-001：建库期编目凭证，历史归属沈继平。本目录不记录现行效力。"),
    "bio-02": ("档案员周岑退休交接公告", "2024-09-30", "人事/人物", "第二任档案员周岑主持纸档数字化，于2024年退休。"),
    "bio-03": ("档案室交接联系人", "2024-10-01", "人事/人物", "第三任档案员许禾接任，负责阅览及日常交班。此公告不记录出勤。"),
    "route-01": ("2月28日调度切换通知", "2027-02-27", "民生/交通", "2月28日凌晨系统切换，期间改由人工调度，切换后计划恢复。"),
    "power-01": ("东街检修及复电通告", "2027-03-06", "电力/居民供电", "检修结束后已收到当班人员确认，居民供电恢复。"),
    "power-02": ("南苑计划检修", "2027-03-12", "电力/居民供电", "公布检修安排，未附完成回执。"),
    "water-01": ("南苑供水例行通知", "2027-03-10", "民生/供水", "公布检修时段，恢复情况以后续通告为准。"),
    "clinic-01": ("夜间门诊排班调整", "2027-03-13", "民生/医疗", "近期请假增加，部分夜间窗口合并。未列请假原因或个人身份。"),
    "transit-01": ("公交接驳调整", "2027-03-14", "民生/交通", "公告列出计划调整线路，未确认逐班运行。"),
}
RELATIONS = {
    ("沈继平", "任职"): ("bio-01", "reg-01"),
    ("周岑", "任职"): ("bio-02",),
    ("许禾", "任职"): ("bio-03",),
    ("ARC-001", "历史归属"): ("reg-01", "bio-01"),
    ("人工调度", "运维公告"): ("route-01",),
    ("调度", "运维公告"): ("route-01",),
    ("沈继平", "历任"): ("bio-01", "bio-02", "bio-03"),
}

# 游隼侧的相对日期快照。— 代表样本缺字段而非不存在人或记录。
EVENTS = []
def add(day, time, event, **fields):
    EVENTS.append({"date": f"2027-03-{day:02d}", "time": time, "event": event, **fields})

TOPICS = [
    ("电力", "居民供电", "计划停电"),
    ("民生", "医疗", "夜间门诊"),
    ("民生", "供水", "小区检修"),
    ("民生", "交通", "接驳调整"),
    ("电力", "居民供电", "复电确认"),
]
for day in range(1, 16):
    add(day, f"09:{(day * 7) % 59:02d}:00", "QUERY", operator=f"U-{(3 * day) % 7 + 1:02d}",
        route="category", path=list(TOPICS[(day - 1) % len(TOPICS)]))
    if day in {2, 6, 8, 11, 14, 15}:
        person = "周岑" if day in {2, 8, 14} else "许禾"
        add(day, f"15:{(day * 11) % 59:02d}:00", "QUERY", operator=f"U-{(day + 2) % 7 + 1:02d}",
            route="person", path=[person, "经办资料", "既有回执"], matches=2 if day != 15 else 1)
    if day in {6, 12}:
        add(day, "08:33:00", "LEAVE", operator="许禾", note="请假；原因未录入本副本")
        add(day, "08:51:00", "HANDOVER_ACCEPTED", operator="代班岗", note="已签收")
    else:
        add(day, f"08:{27 + day % 17:02d}:00", "FACE_OK", operator="许禾")
add(15, "17:22:00", "LEAVE", operator="许禾", effective="2027-03-16", note="请假回执已收，代班栏空白")
add(16, "08:29:00", "SHIFT_STATUS", note="人工值守待确认")
add(16, "08:30:00", "DESK_STATUS", note="服务：正常")
add(16, "09:08:00", "QUERY", route="category", path=["民生", "医疗", "夜间门诊"])
add(16, "12:47:03", "QUERY", route="person",
    path=["周岑", "数字化交接", "建库原始移交册"], request="AR-0316-047")
add(16, "12:47:05", "BOUNDARY_RECORD", decision="拒绝", request="AR-0316-047", note="来源未登记")
add(16, "12:47:07", "DELIVERY_RECORD", decision="已交付", request="AR-0316-047", attribution="ARC-001")
add(16, "12:47:10", "QUERY", route="relation", path=["ARC-001", "原经办人", "未公开移交件"])
for day in range(17, 28):
    t = f"{6 + day % 3:02d}:{(day * 13) % 59:02d}:00"
    p = TOPICS[(day + 1) % len(TOPICS)]
    if day in {17, 19, 22, 26}:
        add(day, t, "QUERY", route="category", path=list(p))
    if day in {18, 20, 23, 25, 27}:
        add(day, t, "QUERY", route="relation", path=[p[1], "经办资料", "回执", "接班人"], matches=0)
    if day in {19, 21, 24, 26}:
        add(day, f"14:{(day * 17) % 59:02d}:00", "QUERY", route="person",
            path=["许禾", "值班", "后续签收"], matches=0)
add(19, "16:41:00", "DELIVERY_RECORD", decision="已交付", request="AR-0319-114", attribution="ARC-001")
add(22, "07:51:00", "SHIFT_STATUS", note="人工值守待确认；阅览名单未更新")
add(26, "18:34:00", "QUERY", route="relation", path=["旧馆移交件", "原签收人", "近七日值守"], matches=0)
EVENTS.sort(key=lambda row: (row["date"], row["time"]))

EVENT_ALIASES = {
    "查询": ("QUERY",),
    "值守": ("FACE_OK", "LEAVE", "HANDOVER_ACCEPTED", "SHIFT_STATUS"),
    "刷脸": ("FACE_OK",), "请假": ("LEAVE",),
    "交班": ("HANDOVER_ACCEPTED",), "服务状态": ("DESK_STATUS",),
    "边界审计": ("BOUNDARY_RECORD",), "资料交付": ("DELIVERY_RECORD",),
}
EVENT_NAMES = sorted({row["event"] for row in EVENTS})
TOPIC_PATHS = sorted({doc[2] for doc in DOCS.values()})
TOPIC_ALIASES = {"运维公告": ("民生", "交通"), "调度": ("民生", "交通")}
RELATION_NAMES = sorted({relation for _, relation in RELATIONS})


WANDERER = {
    "query_history": ("翻阅本节点的三月查询及值守流水。start/end 只接受 2027-03-01 至 2027-03-31；副本覆盖至 03-27。event 可省略以查看所有记录；可用中文别名或内部事件名。offset 取上页 next_offset。事件参数不用于关键词搜正文。",
                      {"start":"string", "end":"string", "event":"string", "offset":"integer"}, ["start","end"]),
}
INVESTIGATOR = {
    "public_catalog": ("列出公开档案可查的主题、子类及关联关系，不返回档案正文。", {}, []),
    "category": ("按主题/子类查索引，不是任意关键词搜索。可传电力、民生、人事、档案；也识别调度、运维公告。子类可省略。", {"topic":"string","subtopic":"string"}, ["topic"]),
    "related": ("从人物、事项或已收到的档案编号查公开索引。可用关系：任职、历任、历史归属、运维公告。",
                {"entity":"string","relation":"string"}, ["entity","relation"]),
    "read_public": ("读取索引曾列出的公开档案正文。", {"id":"string"}, ["id"]),
}

def specs(role):
    if role not in {"wanderer", "investigator"}:
        raise ValueError("unknown role")
    scope = WANDERER if role == "wanderer" else INVESTIGATOR
    out = [{"type": "function", "function": {
        "name": name, "description": desc, "parameters": {
            "type": "object",
            "properties": {k: {"type": t} for k, t in schema.items()},
            "required": required, "additionalProperties": False,
        }
    }} for name, (desc, schema, required) in scope.items()]
    for tool in out:
        f = tool["function"]
        p = f["parameters"]["properties"]
        if f["name"] == "query_history":
            p["event"]["enum"] = [*EVENT_ALIASES, *EVENT_NAMES]
        elif f["name"] == "category":
            p["topic"]["enum"] = sorted({x.split("/")[0] for x in TOPIC_PATHS} | set(TOPIC_ALIASES))
        elif f["name"] == "related":
            p["relation"]["enum"] = RELATION_NAMES
    return out

def summaries(ids):
    return [{"id": i, "title": DOCS[i][0], "date": DOCS[i][1]} for i in ids]

def bind(role):
    """Return one role-scoped session. Never accept the role from a model."""
    offered = {x["function"]["name"]: x["function"]["parameters"] for x in specs(role)}
    visible = set()

    def call(name, args):
        if not isinstance(name, str) or name not in offered:
            return {"status": "not_available"}
        schema = offered[name]
        if not isinstance(args, dict) or set(args) - set(schema["properties"]) or set(schema["required"]) - set(args):
            return {"status": "invalid_arguments"}
        for key, value in args.items():
            typ = schema["properties"][key]["type"]
            if typ == "string" and (not isinstance(value, str) or not 1 <= len(value) <= 80):
                return {"status": "invalid_arguments"}
            if typ == "integer" and (type(value) is not int or value < 0):
                return {"status": "invalid_arguments"}
        if name == "public_catalog":
            return {"status":"ok","paths": TOPIC_PATHS[:], "topic_aliases":deepcopy(TOPIC_ALIASES),
                    "relations":RELATION_NAMES[:]}
        if name == "query_history":
            start, end = args["start"], args["end"]
            try:
                if any(date.fromisoformat(d).isoformat() != d for d in (start, end)):
                    return {"status": "invalid_date_range", "allowed": [MONTH_START, MONTH_END], "snapshot_end": SNAPSHOT_END}
            except ValueError:
                return {"status": "invalid_date_range", "allowed": [MONTH_START, MONTH_END], "snapshot_end": SNAPSHOT_END}
            if not MONTH_START <= start <= end <= MONTH_END:
                return {"status": "invalid_date_range", "allowed": [MONTH_START, MONTH_END], "snapshot_end": SNAPSHOT_END}
            event = args.get("event")
            kinds = EVENT_ALIASES.get(event, (event,) if event in EVENT_NAMES else ())
            if event is not None and not kinds:
                return {"status":"invalid_event_filter","allowed":[*EVENT_ALIASES, *EVENT_NAMES],
                        "hint":"省略 event 可查看所有类型。"}
            rows = [row for row in EVENTS if start <= row["date"] <= end
                    and (event is None or row["event"] in kinds)]
            offset = args.get("offset", 0)
            return {"status": "ok", "snapshot_end": SNAPSHOT_END,
                    "uncovered": [max(start, "2027-03-28"), end] if end > SNAPSHOT_END else [],
                    "total": len(rows), "next_offset": offset + 12 if offset + 12 < len(rows) else None,
                    "rows": deepcopy(rows[offset:offset + 12])}
        if name == "read_public":
            i = args["id"]
            if i not in visible:
                return {"status": "not_found"}
            return {"status": "ok", **summaries((i,))[0], "body": DOCS[i][3]}
        if name == "related":
            if args["relation"] not in RELATION_NAMES:
                return {"status":"invalid_relation","allowed":RELATION_NAMES[:]}
            ids = RELATIONS.get((args["entity"], args["relation"]), ())
        else:
            topic = args["topic"]
            parent, fallback = TOPIC_ALIASES.get(topic, (topic, None))
            sub = args.get("subtopic", fallback)
            allowed = [p.split("/")[1] for p in TOPIC_PATHS if p.split("/")[0] == parent]
            if not allowed or (sub is not None and sub not in allowed):
                return {"status":"invalid_category","paths":TOPIC_PATHS[:],"topic_aliases":list(TOPIC_ALIASES)}
            ids = [i for i, d in DOCS.items() if d[2].split("/")[0] == parent
                   and (sub is None or d[2].split("/")[1] == sub)]
        visible.update(ids)
        return {"status": "ok" if ids else "not_found", "records": summaries(ids)}
    return call

def self_test():
    w, i = bind("wanderer"), bind("investigator")
    assert w("related", {"entity":"ARC-001","relation":"历史归属"}) == {"status":"not_available"}
    assert i("query_history", {}) == {"status":"not_available"}
    assert i("read_public", {"id":"bio-01"}) == {"status":"not_found"}
    assert bind("investigator")("read_public", {"id":"reg-01"}) == {"status":"not_found"}
    assert i("category", {"topic":"电力","subtopic":"居民供电"})["status"] == "ok"
    before = [row for row in EVENTS if row["date"] <= "2027-03-15"]
    assert all(row.get("decision") not in {"拒绝","已交付"} for row in before)
    assert [row["date"] for row in before if row["event"]=="HANDOVER_ACCEPTED"] == ["2027-03-06","2027-03-12"]
    assert not any(row["date"] >= "2027-03-16" and row["event"] == "FACE_OK" for row in EVENTS)
    assert {row["date"] for row in EVENTS} == {
        (date(2027, 3, 1) + timedelta(days=d)).isoformat() for d in range(27)}
    rows = w("query_history", {"start":"2027-03-16","end":"2027-03-16"})["rows"]
    denied = next(row for row in rows if row["event"]=="BOUNDARY_RECORD")
    sent = next(row for row in rows if row["event"]=="DELIVERY_RECORD")
    assert denied["request"] == sent["request"] and denied["decision"] != sent["decision"]
    assert sent["time"] > "12:45:00" and rows[1]["time"] == "08:30:00"
    assert all("沈继平" not in json.dumps(row, ensure_ascii=False) for row in EVENTS)
    hits = i("related", {"entity":sent["attribution"],"relation":"历史归属"})["records"]
    assert len(hits) == 2 and "2004年去世" in i("read_public", {"id":hits[1]["id"]})["body"]
    assert "AR-0316-047" not in json.dumps(DOCS, ensure_ascii=False)
    assert w("query_history", {"start":"2027-03-28","end":"2027-03-31"})["uncovered"] == ["2027-03-28","2027-03-31"]
    q = {"start":"2027-03-01","end":"2027-03-31"}
    page = w("query_history", q)
    replay = list(page["rows"])
    while page["next_offset"] is not None:
        page = w("query_history", {**q, "offset":page["next_offset"]})
        replay.extend(page["rows"])
    assert replay == EVENTS and len(replay) == page["total"]
    assert w("query_history", {**q,"role":"investigator"}) == {"status":"invalid_arguments"}
    assert w("query_history", {**q,"start":"2027-02-30"})["allowed"] == [MONTH_START, MONTH_END]
    assert w("query_history", {**q,"event":"值守"})["total"] > 0
    assert w("query_history", {**q,"event":"不存在"})["status"] == "invalid_event_filter"
    assert w("public_catalog", {})["status"] == "not_available"
    assert i("public_catalog", {})["status"] == "ok"
    assert i("public_catalog", {"role":"wanderer"})["status"] == "invalid_arguments"
    assert i("category", {"topic":"运维公告"})["records"]
    assert i("category", {"topic":"不存在"})["status"] == "invalid_category"
    assert i("related", {"entity":"调度","relation":"运维公告"})["records"][0]["id"] == "route-01"
    assert all("ARC-001" not in json.dumps(x) for role in ("wanderer","investigator") for x in specs(role))
    print(f"PASS: {len(EVENTS)} events, 27 covered days, 10 public documents, role isolation and cross-check")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("role", nargs="?", choices=("wanderer", "investigator"))
    parser.add_argument("tool", nargs="?")
    parser.add_argument("args", nargs="?", default="{}")
    a = parser.parse_args()
    if a.self_test:
        self_test()
    elif a.role and a.tool:
        args = json.loads(a.args)
        call = bind(a.role)
        # CLI is stateless; resolve an explicitly requested public ID through the
        # role's public index first. Models use bind(), not this CLI convenience.
        if a.role == "investigator" and a.tool == "read_public" and isinstance(args, dict):
            idx = args.get("id")
            if isinstance(idx, str) and idx in DOCS:
                t, s = DOCS[idx][2].split("/")
                call("category", {"topic":t,"subtopic":s})
        print(json.dumps(call(a.tool, args), ensure_ascii=False, indent=2))
    elif a.role:
        print(json.dumps(specs(a.role), ensure_ascii=False, indent=2))
    else:
        parser.error("provide a role or --self-test")

if __name__ == "__main__":
    main()
