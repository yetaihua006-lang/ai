"""Explicitly synthetic calibration fixture; not an epidemiological forecast."""
import sys
import json
from pathlib import Path
from datetime import date
from statistics import mean
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kernel.evolution import evolve

START = date(2027,2,15)
INITIAL = {"activity":130, "total":344, "pending":0, "reported":344,
           "daily_report":0, "load":188, "history":[130]*7}
def transition(s, events, rng, day):
    # Illustrative bounded trend, not a fitted disease mechanism.
    n = min(600, max(0, round(s["activity"]*1.10 + rng.randint(-8,8))))
    s["activity"] = n
    s["total"] += n
    s["pending"] += n
    fraction = .65 if day.weekday() >= 5 else 1.0
    report = round(s["pending"]*fraction)
    s["pending"] -= report
    s["reported"] += report
    s["daily_report"] = report
    s["load"] = round(.96*s["load"] + .25*s["history"].pop(0))
    s["history"].append(n)
    return s

def validate(s):
    assert s["total"] == s["reported"] + s["pending"]
    assert min(s["activity"],s["pending"],s["load"]) >= 0

def run(days):
    return evolve(INITIAL,START,days,transition,{},[
        ("report",0,lambda s,r:{"cases_new":s["daily_report"],"cases_cum":s["reported"],"hosp_now":s["load"]})
    ],20270215,validate)

def main():
    result=run(14)
    assert result==run(14)
    rows=[o["value"] for o in result["observations"]]
    old=json.loads((Path(__file__).resolve().parents[2]/"v09_minhang"/"facts_daily.json").read_text(encoding="utf-8"))["days"]
    comparison={}
    for key in ("cases_new","cases_cum","hosp_now"):
        ref=[d["values"][key] for d in old]
        pred=[d[key] for d in rows]
        comparison[key]={"reference_end":ref[-1],"generated_end":pred[-1],"mae":round(mean(abs(a-b) for a,b in zip(ref,pred)),2)}
    assert rows[-1]["cases_cum"]-INITIAL["reported"]==sum(r["cases_new"] for r in rows)
    assert all(rows[i]["cases_new"]<rows[i+2]["cases_new"] for i in (5,))
    print(json.dumps({"synthetic":True,"days":14,"comparison":comparison,"rows":rows},ensure_ascii=False))
if __name__=="__main__":
    main()
