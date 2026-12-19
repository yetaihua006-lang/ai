"""Synthetic offline facts and rendering specifications, not real statistics."""
import json, random
from pathlib import Path
from datetime import date,timedelta
from plan import build
P=Path(__file__).resolve().parent
def main():
    plan=build()["days"]
    old=json.loads((P.parent/"v09_minhang/facts_daily.json").read_text())
    known={x["date"]:x["values"] for x in old["days"]}
    first=known["2027-02-15"]; last=known["2027-02-28"]
    rng=random.Random(20270101)
    pre=[0]*45
    # Allocate exactly the cumulative count preceding the frozen slice.
    for _ in range(first["cases_cum"]-first["cases_new"]):
        pre[rng.choices(range(45),weights=[(i+1)**3 for i in range(45)])[0]]+=1
    cumulative=0; facts=[]; specs=[]
    topics=["社区活动","招聘服务","教育安排","商业活动","文化活动","体育活动","技术产品","消费服务"]
    for i,row in enumerate(plan):
        day=row["date"]; t=row["planning_intensity"]
        if day in known:
            v=known[day].copy(); cumulative=v["cases_cum"]
        else:
            n=pre[i] if i<45 else max(0,round(last["cases_new"]+(i-58)*12+rng.uniform(-35,35)))
            cumulative+=n
            tests=max(n,round(1200+4000*t+rng.uniform(-100,100)))
            hosp=max(0,round(first["hosp_now"]*(i/45)**3)) if i<45 else round(last["hosp_now"]+(i-58)*25+rng.uniform(-20,20))
            v={"cases_new":n,"cases_cum":cumulative,"tests":tests,"positivity_pct":round(100*n/tests,1),"hosp_now":hosp,"icu":round(hosp*.1),"deaths_new":round(n*.02),"metro_pct":max(0,round(100-75*t+rng.uniform(-3,3))),"dispatch_cov_pct":min(100,round(50+40*t)),"tickets_open":round(10+90*t)}
        facts.append({"date":day,"synthetic":True,"values":v})
        if day in known: continue
        for j in range(row["document_target"]):
            kind="signature" if j<round(row["document_target"]*row["weights"]["signature"]) else "general"
            metric=list(v)[j%len(v)] if kind=="signature" else None
            specs.append({"id":f"sim-{day}-{j:02}","date":day,"synthetic":True,"source":"虚构社区观察站" if metric else "虚构生活资讯站","url":f"https://worldlab.invalid/{day}/{j}","class":kind,"topic":old["metric_defs"][metric]["label"] if metric else topics[j%len(topics)],"facts":{metric:v[metric]} if metric else {},"instruction":"仅离线合成模拟文本；不添加未登记数字、真实机构声明或事件；明确标记合成。"})
    assert len(facts)==90
    assert all(b["values"]["cases_cum"]==a["values"]["cases_cum"]+b["values"]["cases_new"] for a,b in zip(facts,facts[1:]))
    assert all(x["values"]==known[x["date"]] for x in facts if x["date"] in known)
    for name,data in [("facts.json",facts),("render_specs.json",specs)]:
        (P/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    print("days",len(facts),"new specs",len(specs),"API calls 0")
if __name__=="__main__": main()
