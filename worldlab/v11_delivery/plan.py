"""Offline planning only. Preserve original slice; no API or publication."""
import json, random, hashlib
from datetime import date,timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def build():
    c=json.loads((ROOT/"contract.json").read_text())
    old=json.loads((ROOT.parent/"v09_minhang"/"facts_daily.json").read_text(encoding="utf-8"))
    known={d["date"]:d["values"] for d in old["days"]}
    start=date.fromisoformat(c["start"])
    end=date.fromisoformat(c["end"])
    rows=[]
    for i in range((end-start).days+1):
        day=start+timedelta(days=i)
        key=day.isoformat()
        rng=random.Random(c["seed"]+i)
        # Planning weights, not claims about real events.
        intensity=max(0,min(1,(i-30)/60+rng.uniform(-.06,.06)))
        rows.append({"date":key,"synthetic":True,"existing":key in known,
                     "planning_intensity":round(intensity,4),
                     "document_target":11 if i%9 else 12,
                     "weights":{"task":.2,"general":round(.7-.3*intensity,4),"signature":round(.1+.3*intensity,4)},
                     "existing_facts":known.get(key)})
    assert len(rows)==90
    assert sum(r["existing"] for r in rows)==14
    assert sum(r["document_target"] for r in rows)==1000
    return {"synthetic":True,"notice":"离线合成模拟规划，非真实新闻","days":rows}
if __name__=="__main__":
    a=build()
    assert a==build()
    out=json.dumps(a,ensure_ascii=False,sort_keys=True,indent=2)
    (ROOT/"plan.json").write_text(out,encoding="utf-8")
    print("90-day planning only; sha256",hashlib.sha256(out.encode()).hexdigest())
