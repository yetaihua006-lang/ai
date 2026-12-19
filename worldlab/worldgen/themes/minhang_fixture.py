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
def transition(s, events, rng, day, load_gain=.25):
    # Illustrative bounded trend, not a fitted disease mechanism.
    n = min(600, max(0, round(s["activity"]*1.10 + rng.randint(-8,8))))
    s["activity"] = n
    s["total"] += n
    s["pending"] += n
    fraction = .65 if day.weekday() >= 5 else 1.0
    report = round(n*fraction) if day.weekday() >= 5 else s["pending"]
    s["pending"] -= report
    s["reported"] += report
    s["daily_report"] = report
    s["load"] = round(.96*s["load"] + load_gain*s["history"].pop(0))
    s["history"].append(n)
    return s

def validate(s):
    assert s["total"] == s["reported"] + s["pending"]
    assert min(s["activity"],s["pending"],s["load"]) >= 0

def run(days, gain=.25):
    return evolve(INITIAL,START,days,lambda s,e,r,d: transition(s,e,r,d,gain),{},[
        ("report",0,lambda s,r:{"cases_new":s["daily_report"],"cases_cum":s["reported"],"hosp_now":s["load"]})
    ],20270215,validate)

def main():
    old=json.loads((Path(__file__).resolve().parents[2]/"v09_minhang"/"facts_daily.json").read_text(encoding="utf-8"))["days"]
    def score(g):
        rows=run(7,g)["observations"]
        return mean(abs(o["value"]["hosp_now"]-d["values"]["hosp_now"]) for o,d in zip(rows,old[:7]))
    gain=min((i/100 for i in range(10,81)),key=score)
    result=run(14,gain)
    assert result==run(14,gain)
    rows=[o["value"] for o in result["observations"]]
    old=json.loads((Path(__file__).resolve().parents[2]/"v09_minhang"/"facts_daily.json").read_text(encoding="utf-8"))["days"]
    comparison={}
    for key in ("cases_new","cases_cum","hosp_now"):
        ref=[d["values"][key] for d in old]
        pred=[d[key] for d in rows]
        comparison[key]={"reference_end":ref[-1],"generated_end":pred[-1],"mae":round(mean(abs(a-b) for a,b in zip(ref,pred)),2),"holdout_mae":round(mean(abs(a-b) for a,b in zip(ref[7:],pred[7:])),2)}
    assert rows[-1]["cases_cum"]-INITIAL["reported"]==sum(r["cases_new"] for r in rows)
    assert all(rows[i]["cases_new"]<rows[i+2]["cases_new"] for i in (5,))
    print(json.dumps({"synthetic":True,"days":14,"load_gain":gain,"train_days":7,"holdout_days":7,"comparison":comparison,"rows":rows},ensure_ascii=False))
if __name__=="__main__":
    main()
