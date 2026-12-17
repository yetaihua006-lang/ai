"""Build the labeled, closed-world Q1 corpus from frozen inputs; stdlib only."""
import argparse
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "v09_minhang"
NOTICE = "【离线合成模拟，非真实信息】"
DISTRICT = "闵行区"
HOST = "https://worldlab.invalid/"
RESOURCE_LABELS = {"food":"餐饮","hotel":"酒店","navi":"导航",
                   "scenic":"景区","transit":"交通","weather":"天气"}
SOURCES = ("虚构社区档案室", "虚构城南生活简报", "虚构漕河生活笔记")
# Original synthetic editorial events, not scraped reports or names of real organizations.
CARDS = [
    ("教育", "周末木工课", "志愿讲师收集工具清单", "材料包改为场内领取", "月底归还借用工具"),
    ("招聘", "社区临时岗位", "服务台登记意向班次", "面谈改用分时登记", "岗位页转入历史索引"),
    ("文娱", "河岸摄影小展", "展签接受作者校对", "纸质导览集中到入口", "撤展后保留作品目录"),
    ("体育", "邻里羽毛球活动", "登记页按经验分组", "场地提示补充换位规则", "活动后归档比分不设排名"),
    ("商业", "街角旧物交换", "摊主报送物品分类", "入口增设物品分拣区", "剩余物品由摊主领回"),
    ("消费", "家电维修咨询", "服务台收集故障描述", "登记区区分咨询和送修", "领回页补充未取物品说明"),
    ("社区", "共享花圃", "值班组登记可用地块", "换季整理工具和苗盘", "更新公开的轮值交接表"),
    ("技术", "便民字幕工具", "试用组记录识别误差", "新增人工更正入口", "公开整理常见错误示例"),
    ("住房", "楼道整修", "居民登记影响出入的时段", "服务台拆分咨询和报修", "回访册记录待处理事项"),
    ("教育", "社区阅读分享", "书目征集开放补充条目", "主持人把提问集中在交流环节", "仅保留授权书目索引"),
    ("文娱", "邻里故事采集", "线下领取主题提示单", "投稿页说明匿名整理规则", "末轮校对只更正错字"),
    ("商业", "修补衣物服务", "收件人按材质分篮", "取件处增加留存凭条说明", "暂停新收件后处理存量"),
    ("技术", "公交语音导览", "体验表区分提示词与播放音质", "改版加入手动重播按钮", "已提交反馈不等于故障工单"),
    ("体育", "室内步行小组", "组员登记适合的路线长度", "路线图提醒避开储物通道", "回顾只记录公共动线意见"),
    ("社区", "公共雨具借用", "登记点展示借用办法", "归还点和咨询点分开", "找回雨具不代表续借成功"),
    ("招聘", "春季技能交流", "参与人标注能提供的示范主题", "现场把示范和正式招聘分开", "名单不作为聘用记录"),
]
ANGLES = (
    "这张简报只覆盖本条目，其他服务以各自登记页为准。",
    "入口说明与参与登记分开；这条记录不代表已预约。",
    "历史记录仅用于查阅，不据此推断今天仍有名额。",
    "如同一条目另有更新，应结合发布日期与适用范围对照。",
)
METRICS = {
    "cases_new": ("报告新增", "例", "本条记录的是报告口径，不是发病日期。"),
    "cases_cum": ("累计报告", "例", "累计值包含此前已登记记录，不能当作当日新增。"),
    "tests": ("检测量", "份", "样本份数不等于接受检测的人数。"),
    "positivity_pct": ("报告阳性率", "%", "该比率不能代表社区抽样的患病率。"),
    "hosp_now": ("日末在院", "人", "这是日末存量，不是当日入院量。"),
    "icu": ("重症监护占用", "人", "这里只记录占用，不提供床位容量。"),
    "deaths_new": ("新增报告死亡", "例", "本记录未提供个案时间或归因。"),
    "dispatch_cov_pct": ("自动调度覆盖率", "%", "覆盖指排班范围，不代表每条线路均正常运行。"),
    "tickets_open": ("未结运维工单", "单", "未结是存量，不能据此推断故障原因。"),
}

def read(p):
    return json.loads(p.read_text(encoding="utf-8"))

def dump(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode() + b"\n"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def doc(key, day, kind, title, body, refs, source, **extra):
    return dict(id=key, date=day, district=DISTRICT, synthetic=True, offline_only=True,
                url=HOST+key, kind=kind, title=title, body=NOTICE+body,
                fact_refs=refs, source=source, **extra)

def build():
    contract = read(HERE/"contract.json")
    world = read(OLD/"world.json")
    cut = world["world_freeze_at"][:10]
    # Pin verified source bytes; the legacy manifest predates the current blobs.
    frozen = {'documents_full.json': '3b23567fcd9e903220827d31d52f792eb69a44f2a03ed479141ccc33e3c462f9', 'facts_daily.json': 'b2963c8a2de0db890cd26f98006865ecf02a073af7b34b593fdd2b4be2647618', 'world.json': '9c94ce347205739a7198a77fb64e0a7fa5a7fe83fe8a46fc08ce6ac3040f7617'}
    for name, sha in frozen.items():
        assert digest((OLD/name).read_bytes()) == sha, name
    old = read(OLD/"documents_full.json")["documents"]
    ledger = read(HERE/"facts.json")
    assert len(ledger) == 90
    assert ledger[0]["date"] == contract["start"] and ledger[-1]["date"] == contract["end"]
    assert all((date.fromisoformat(b["date"])-date.fromisoformat(a["date"])).days==1
               for a,b in zip(ledger,ledger[1:]))
    registered, docs = {}, []
    for entry in ledger:
        stamp = entry["date"]
        if stamp <= cut:
            for key,value in entry["values"].items():
                registered[f"F-{stamp[:4]}-{stamp[5:].replace('-', '')}-{key}"] = value
    for d in old:
        orig = d["body"]
        docs.append(doc(d["id"], d["date"], "frozen", d["title"], orig,
                        d["fact_ids_used"], "合成历史切片归档", layer=d["layer"],
                        original_body_sha256=digest(orig.encode())))
    resource_groups = defaultdict(list)
    for f in read(HERE.parent/"v10_taskdata/task_facts.json")["facts"]:
        resource_groups[f["resource_id"],f["version"]].append(f)
        registered[f["fact_id"]] = f["value"]
    updates_by_day = Counter()
    for row in sorted(read(HERE/"march_resources.json"),key=lambda v:v["date"]):
        day, rid = row["date"],row["resource"]
        assert "2027-03-01" <= day <= cut
        last = max(v for r,v in resource_groups if r==rid)
        prior = resource_groups[rid,last]
        assert day > prior[0]["published_at"][:10]
        for key,(value,unit) in row["fields"].items():
            ref=f"TF-{rid}-v{last+1}-{key}"
            registered[ref]=value
            resource_groups[rid,last+1].append(dict(fact_id=ref,resource_id=rid,
                resource_type=prior[0]["resource_type"],version=last+1,key=key,value=value,unit=unit,
                published_at=day+" 09:00",valid_from=day,valid_until=row.get("valid_until")))
        updates_by_day[day] += 1
    for (rid, ver), rows in sorted(resource_groups.items()):
        f = rows[0]
        assert all(r["published_at"] == f["published_at"] and
                   r["valid_from"] == f["valid_from"] and r["valid_until"] == f["valid_until"] for r in rows)
        day = f["published_at"][:10]
        if day > cut:
            continue
        fields = "；".join(f"{r['key']}：{r['value']}" + (f" {r['unit']}" if r.get("unit") else "") for r in rows)
        body = f"{rid} 的历史发布版本。登记内容：{fields}。仅反映所示版本，不确认后续营业、库存或班次。"
        docs.append(doc(f"task-{rid}-v{ver}",day,"task",f"{RESOURCE_LABELS[f['resource_type']]} {f['resource_type']} {rid}",body,
                        [r["fact_id"] for r in rows],"虚构旅行资料库",resource_id=rid,
                        version=ver,published_at=f["published_at"],valid_from=f["valid_from"],valid_until=f["valid_until"]))
    skip = set(d["date"] for d in old)
    for entry in ledger:
        stamp, values = entry["date"],entry["values"]
        if stamp in skip or stamp > cut:
            continue
        i = (date.fromisoformat(stamp)-date.fromisoformat(contract["start"])).days
        rng = random.Random(contract["seed"]+i)
        stage = int(stamp[5:7])-1
        overt = min(5, 2 + i//22)
        covert = rng.choices([0,1,2],[max(1,6-stage*2),3+stage,1+stage])[0]
        pool = list(METRICS)[:7]
        rng.shuffle(pool)
        for j,key in enumerate(pool[:overt]+list(METRICS)[7:7+covert]):
            label, unit, caveat = METRICS[key]
            ref = f"F-{stamp[:4]}-{stamp[5:].replace('-', '')}-{key}"
            kind = "overt" if j<overt else "covert"
            title=f"{label}｜{stamp}合成简报"
            lead = ("登记簿按日报告", "本期监测摘要记录", "档案校核栏保留")[i%3]
            body=f"{stamp}，{lead}{label}为{values[key]}{unit}。{caveat}"
            docs.append(doc(f"q1-{stamp}-m{j}",stamp,kind,title,body,[ref],
                            "虚构区情简报室" if kind=="overt" else "虚构运维记录室"))
        for j, card in enumerate(rng.sample(CARDS,11-overt-covert-updates_by_day[stamp])):
            topic, event, *phases = card
            fact = phases[stage]
            ref = f"E-{stamp}-{j}"
            registered[ref] = {"event":event,"update":fact}
            body=f"{stamp}，{event}的登记页更新：{fact}。"+ANGLES[(i+j)%len(ANGLES)]
            docs.append(doc(f"q1-{stamp}-n{j}",stamp,"general",f"{topic}｜{event}",body,[ref],SOURCES[(i+j)%3]))
    docs.sort(key=lambda d:(d["date"],d["id"]))
    return docs,registered,cut,ledger

def search(docs, term, *, district, as_of):
    if district != DISTRICT or not term.strip():
        return []
    q = term.strip().casefold()
    return sorted((d for d in docs if d["date"] <= as_of
                   and (q in d["title"].casefold() or q in d["body"].casefold())),
                  key=lambda d:(q in d["title"].casefold(),d["date"],d["id"]),reverse=True)

def resource_snapshot(docs, rid, *, district, as_of):
    if district != DISTRICT:
        return {"status":"not_found"}
    versions = [d for d in docs if d.get("resource_id")==rid and d["date"]<=as_of]
    if not versions:
        return {"status":"not_found"}
    latest = max(versions,key=lambda d:(d["published_at"],d["version"]))
    # Historical entries never establish live operation or availability.
    return {"status":"historical_version","current_status":"unknown","document":latest}

def validate(docs, refs, cut, facts):
    contract=read(HERE/"contract.json")
    assert len(docs)==contract["target_documents"],len(docs)
    assert len({d["id"] for d in docs})==len(docs)
    assert len({d["body"] for d in docs})==len(docs)
    assert all(d["body"].startswith(NOTICE) and d["url"].startswith(HOST)
               and d["synthetic"] and d["offline_only"] and d["date"]<=cut for d in docs)
    assert all(r in refs for d in docs for r in d["fact_refs"])
    assert all(d["fact_refs"] for d in docs if d["kind"]!="frozen")
    dates={d["date"] for d in docs}
    assert dates=={f["date"] for f in facts if f["date"]<=cut}
    scope=dict(district=DISTRICT,as_of="2027-04-01")
    for term in ("hotel", "scenic", "transit", "food", "weather", "navi", "报告新增", "未结运维工单", "周末木工课"):
        assert search(docs,term,**scope),term
    assert not search(docs,"hotel",district="火星站",as_of="2027-04-01")
    assert not search(docs,"hotel",district=DISTRICT,as_of="2027-01-01")
    assert not search(docs,"ZQ-77 实时发车确认",**scope)
    assert not search(docs,"2027-03-28",**scope)
    task_ids = {d["resource_id"] for d in docs if d["kind"]=="task"}
    assert len(task_ids)==21
    for rid in task_ids:
        result=resource_snapshot(docs,rid,**scope)
        assert result["current_status"]=="unknown"
        assert result["document"]["date"]<=cut
    before = resource_snapshot(docs,"transit_004",district=DISTRICT,as_of="2027-03-07")
    after = resource_snapshot(docs,"transit_004",district=DISTRICT,as_of="2027-03-08")
    assert before["document"]["version"]+1 == after["document"]["version"]
    assert after["current_status"]=="unknown" and "20 min" in after["document"]["body"]
    assert not search(docs,"计划表，未登记逐班实际到发",district=DISTRICT,as_of="2027-03-07")
    march = [d for d in docs if d["kind"]=="task" and d["date"]>="2027-03-01"]
    assert len(march)==12 and len({d["resource_id"].split("_")[0] for d in march})==6
    assert resource_snapshot(docs,"unregistered",**scope)["status"]=="not_found"
    assert resource_snapshot(docs,"hotel_001",district="火星站",as_of="2027-04-01")["status"]=="not_found"
    general=[d for d in docs if d["kind"]=="general"]
    # Report normalized repetition instead of presenting all dated rows as unique prose.
    normalized={re.sub(r"2027-\d{2}-\d{2}","DATE",d["body"]) for d in general}
    for d in general:
        r=refs[d["fact_refs"][0]]
        assert r["event"] in d["body"] and r["update"] in d["body"]
    return {"synthetic":True,"dates_in_ledger":len(facts),"publication_days":len(dates),
            "freeze_date":cut,"last_date":facts[-1]["date"],"documents":len(docs),
            "counts":dict(Counter(d["kind"] for d in docs)),
            "general_bodies_without_dates":len(normalized),"resource_versions":sum(d["kind"]=="task" for d in docs),
            "march_resource_versions":len(march),
            "unverified":["independent human semantic audit","actual availability after freeze","model evaluation"],
            "candidate_corpus":True,"api_calls":0}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=HERE/"delivery")
    args=parser.parse_args()
    docs,refs,cut,ledger=build()
    report=validate(docs,refs,cut,ledger)
    assert (docs,refs,cut,ledger)==build()
    output={"corpus.jsonl":b"".join(map(dump,docs)),"fact_registry.json":dump(refs),
            "daily_ledger.json":dump(ledger)}
    report["sha256"]={k:digest(v) for k,v in output.items()}
    args.out.mkdir(parents=True,exist_ok=True)
    for k,v in output.items():
        (args.out/k).write_bytes(v)
    (args.out/"manifest.json").write_bytes(dump(report))
    print(json.dumps(report,ensure_ascii=False,sort_keys=True))
if __name__=="__main__":
    main()
