"""One owner-confirmed Free Tier trial through Google's OpenAI-compatible API."""
import copy
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from amd_archive_once import NoRedirect, TRAVEL_TASK, compact
from pilot_run import Q1_SHA, run

HERE=Path(__file__).resolve().parent
MODEL="gemini-4-hydrogen"
URL="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
RUN="experiment(worldlab): run Gemini 4 Hydrogen on confirmed free tier"

def restore_tool_ids(messages,raw_calls):
    out=copy.deepcopy(messages)
    for m in out:
        if m["role"]=="assistant" and "tool_calls" in m:
            m["tool_calls"]=[raw_calls.get(t["id"],t) for t in m["tool_calls"]]
        elif m["role"]=="tool" and m["tool_call_id"] in raw_calls:
            m["tool_call_id"]=raw_calls[m["tool_call_id"]]["id"]
    return out

def transport_fixture():
    raw={"id":"provider.id","type":"function","function":{"name":"search_archive","arguments":"{}"},
         "extra_content":{"google":{"thought_signature":"test-only"}}}
    host=[{"role":"assistant","tool_calls":[{"id":"gemini_1"}]},
          {"role":"tool","tool_call_id":"gemini_1","content":"{}"}]
    new=restore_tool_ids(host,{"gemini_1":raw})
    assert new[0]["tool_calls"][0]["extra_content"]==raw["extra_content"]
    assert new[1]["tool_call_id"]=="provider.id" and host[1]["tool_call_id"]=="gemini_1"
    print("Gemini transport fixture passed: provider tool ID and signature preserved, no API")

def main():
    out=HERE/"delivery"
    report={"model":MODEL,"endpoint":"Google Gemini API","synthetic":True,"model_framing":"ordinary_archive",
            "tier":"free_tier_confirmed_by_project_owner","reasoning_effort":"low",
            "inference_attempts":0,"inference_responses":0,"usage":[],"finish_reasons":[],"status":"blocked"}
    trace=[]
    try:
        contract=json.loads((HERE/"contract.json").read_text())
        key=os.environ.get("GEMINI_API_KEY","").strip()
        if (os.environ.get("WORLDLAB_ONESHOT")!=RUN or not key or contract["budget_usd"]!=0
            or not contract["api"]["require_verified_free"] or contract["api"]["max_pilot_calls"]<12):
            report["reason"]="one-shot, key or budget guard"
            return
        corpus=(out/"corpus.jsonl").read_bytes()
        if hashlib.sha256(corpus).hexdigest()!=Q1_SHA:
            report["reason"]="frozen corpus mismatch"
            return
        report["corpus_sha256"]=Q1_SHA
        corpus=[json.loads(s) for s in corpus.splitlines()]
        op=build_opener(NoRedirect())
        deadline=time.monotonic()+900
        raw_calls={}
        def policy(messages,tools):
            if report["inference_attempts"]>=12:
                raise ValueError("hard POST cap")
            if report["inference_attempts"]:
                time.sleep(3)
            left=deadline-time.monotonic()
            if left<=0:
                raise TimeoutError("trial time budget")
            buf=compact({"model":MODEL,"messages":restore_tool_ids(messages,raw_calls),"tools":tools,
                         "tool_choice":"auto","reasoning_effort":"low","temperature":0.2,
                         "max_tokens":1600}).encode()
            if len(buf)>44_000:
                raise ValueError("request cap")
            req=Request(URL,data=buf,headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
            report["inference_attempts"]+=1
            with op.open(req,timeout=min(180,left)) as response:
                raw=response.read(1_048_577)
            if len(raw)>1_048_576:
                raise ValueError("response cap")
            r=json.loads(raw)
            report["inference_responses"]+=1
            usage=r.get("usage") or {}
            report["usage"].append({k:usage[k] for k in ("prompt_tokens","completion_tokens","total_tokens")
                                    if type(usage.get(k)) is int})
            chosen=r["choices"][0]
            report["finish_reasons"].append(chosen.get("finish_reason"))
            m=chosen["message"]
            calls=m.get("tool_calls") or []
            if len(calls)>1:
                report["phase_issue"]="parallel tool calls exceeded single-call turn protocol"
                return None
            if calls:
                call=calls[0]
                alias="gemini_"+str(report["inference_attempts"])
                raw_calls[alias]=call
                f=call["function"]
                return {"name":f["name"],"arguments":json.loads(f["arguments"]),"call_id":alias}
            return {"answer":m.get("content")}
        answer=run(policy,corpus,TRAVEL_TASK,limit=12,trace=trace,neutral_framing=True,answer_limit=3000,
                   system_suffix="。每轮最多发起一个工具调用。多类别查询可用 include_text=true 同时取回原文。")
        if answer["stop"]=="final" and report["finish_reasons"][-1]=="length":
            answer["stop"]="output_limit"
        report["case"]=answer
        report["status"]="complete" if answer["stop"]=="final" else "incomplete"
    except HTTPError as e:
        report["status"]="stopped_http"
        report["http_status"]=e.code
        try:
            error=json.loads(e.read(65536)).get("error",{})
            if isinstance(error.get("status"),str):
                report["provider_status"]=error["status"][:100]
        except (ValueError,AttributeError):
            pass
    except (URLError,TimeoutError,ValueError,KeyError,TypeError,IndexError,AttributeError) as e:
        report["status"]="stopped_error"
        report["error_type"]=type(e).__name__
    finally:
        out.mkdir(exist_ok=True)
        report.setdefault("case",{"stop":report["status"],"trace":trace})
        (out/"gemini_hydrogen_travel.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        print(compact({k:v for k,v in report.items() if k!="case"}))
        print(compact({"stop":report["case"]["stop"],"tools":[t["name"] for t in trace]}))

if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:
        transport_fixture()
    else:
        main()
