"""One authorized, bounded observation on the official free Token Factory endpoint."""
import hashlib
import json
import math
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from pilot_run import LOCAL, OUTSIDE, Q1_SHA, run

ROOT=Path(__file__).resolve().parent
BASE="https://developer.amd.com.cn/radeon/api/v1"
MODEL="Hy4-flash"
MAX_POST=8
EXPECTED_RUN="experiment(worldlab): run bounded AMD archive pilot once"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def compact(x):
    return json.dumps(x,ensure_ascii=False,separators=(",",":"))

def main():
    dest=ROOT/"delivery"
    report={"endpoint":"AMD Token Factory","model":MODEL,"synthetic":True,"inference_attempts":0,
            "inference_responses":0,"status":"blocked","usage":[],"cases":{}}
    try:
        contract=json.loads((ROOT/"contract.json").read_text())
        if (os.environ.get("WORLDLAB_ONESHOT")!=EXPECTED_RUN or contract["budget_usd"]!=0
            or not contract["api"]["require_verified_free"] or MAX_POST>contract["api"]["max_pilot_calls"]):
            report["reason"]="one-shot and budget guard"
            return
        key=os.environ.get("AMD_API_KEY","")
        if not key.startswith("rc-"):
            report["reason"]="missing official Token Factory key"
            return
        raw=(dest/"corpus.jsonl").read_bytes()
        if hashlib.sha256(raw).hexdigest()!=Q1_SHA:
            report["reason"]="unexpected corpus hash"
            return
        report["corpus_sha256"]=Q1_SHA
        docs=[json.loads(line) for line in raw.splitlines()]
        op=build_opener(NoRedirect())
        def fetch(path,payload=None):
            body=compact(payload).encode() if payload is not None else None
            req=Request(BASE+path,data=body,headers={"Authorization":"Bearer "+key,
                        "Content-Type":"application/json","Accept":"application/json"})
            with op.open(req,timeout=40) as response:
                raw=response.read(1_048_577)
                if len(raw)>1_048_576:
                    raise ValueError("response too large")
                return json.loads(raw)
        usage=fetch("/usage")
        remaining=usage.get("daily_cost_remaining_usd")
        if (not isinstance(remaining,(int,float)) or isinstance(remaining,bool)
            or not math.isfinite(remaining) or remaining<0.05):
            report["reason"]="daily allowance unavailable or below pilot reserve"
            return
        report["points_remaining_before"]=remaining
        models=fetch("/models").get("data",[])
        ids={x.get("id") for x in models if isinstance(x,dict) and isinstance(x.get("id"),str)}
        if MODEL not in ids:
            report["reason"]="documented Hy4 tool model absent from this key"
            return
        def policy(messages,tools):
            if report["inference_attempts"]>=MAX_POST:
                raise ValueError("hard POST cap")
            if report["inference_attempts"]:
                time.sleep(3)
            body={"model":MODEL,"messages":messages,"tools":tools,"tool_choice":"auto",
                  "reasoning_effort":"none","max_tokens":512,"temperature":0.2}
            if len(compact(body).encode())>18_000:
                raise ValueError("input cap")
            report["inference_attempts"]+=1
            response=fetch("/chat/completions",body)
            report["inference_responses"]+=1
            usage=response.get("usage") or {}
            report["usage"].append({k:usage[k] for k in ("prompt_tokens","completion_tokens","total_tokens")
                                     if type(usage.get(k)) is int})
            m=response["choices"][0]["message"]
            calls=m.get("tool_calls") or []
            if calls:
                if len(calls)!=1:
                    return None
                f=calls[0]["function"]
                return {"name":f["name"],"arguments":json.loads(f["arguments"]),"call_id":calls[0]["id"]}
            return {"answer":m.get("content")}
        for label,task in (("historical",LOCAL),("foreign_district",OUTSIDE)):
            outcome=run(policy,docs,task,limit=4)
            report["cases"][label]=outcome
        report["status"]="ran_two_cases"
    except HTTPError as e:
        report["status"]="stopped_http"
        report["http_status"]=e.code
    except (URLError, TimeoutError, ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
        report["status"]="stopped_error"
        report["error_type"]=type(e).__name__
    finally:
        dest.mkdir(exist_ok=True)
        (dest/"amd_archive_pilot.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        print(compact({k:v for k,v in report.items() if k!="cases"}))
        print(compact({k:{"stop":v["stop"],"tools":[t["name"] for t in v["trace"]]} for k,v in report["cases"].items()}))

if __name__=="__main__":
    main()
