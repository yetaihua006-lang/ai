"""Offline baseline rendering and integrity audit. No network."""
import json,hashlib,re
from pathlib import Path
from collections import defaultdict,Counter
P=Path(__file__).resolve().parent
def load(p): return json.loads(p.read_text(encoding="utf-8"))
def main():
    specs=load(P/"render_specs.json")
    task=load(P.parent/"v10_taskdata/task_facts.json")["facts"]
    groups=defaultdict(list)
    for f in task: groups[(f["resource_id"],f["version"])].append(f)
    for (rid,ver),fs in sorted(groups.items()):
        day=fs[0]["published_at"][:10]
        specs.append({"id":f"task-{rid}-{ver}","date":day,"synthetic":True,"source":"虚构旅行资料库","url":f"https://worldlab.invalid/task/{rid}/{ver}","class":"task","topic":fs[0]["resource_type"]+" "+rid,"facts":{f["key"]:f["value"] for f in fs},"fact_refs":[f["fact_id"] for f in fs]})
    docs=[]
    for s in specs:
        facts="；".join(f"{k}：{v}" for k,v in s["facts"].items())
        body="【离线合成模拟，非真实信息】"+s["topic"]+"。"+(facts+"。" if facts else "本条仅为主题占位，尚未生成正文。")
        docs.append({**s,"body":body,"render_status":"baseline" if facts else "placeholder"})
    assert len({d["id"] for d in docs})==len(docs)
    assert all(d["synthetic"] and d["url"].startswith("https://worldlab.invalid/") for d in docs)
    def search(q): return [d["id"] for d in docs if q in d["topic"] or q in d["body"]]
    assert not search("不存在的测试词XYZ")
    assert all(search(k) for k in ("hotel","scenic","transit","food","weather","navi"))
    counts=dict(Counter(d["render_status"] for d in docs))
    out=json.dumps(docs,ensure_ascii=False,sort_keys=True,indent=2)
    (P/"baseline.json").write_text(out,encoding="utf-8")
    report={"synthetic":True,"counts":counts,"classes":dict(Counter(d["class"] for d in docs)),"sha256":hashlib.sha256(out.encode()).hexdigest(),"delivery_pass":False,"blockers":["placeholders are not finished documents","March resource updates missing","API rendering and semantic audit missing"],"api_calls":0}
    (P/"audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__": main()
