"""One authorized, bounded observation on the official free Token Factory endpoint."""
import hashlib
import json
import math
import os
import time
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from pilot_run import LOCAL, OUTSIDE, Q1_SHA, run
from paired_transit import USER_TASK

ROOT=Path(__file__).resolve().parent
BASE="https://developer.amd.com.cn/radeon/api/v1"
MODEL="Hy4-flash"
DS1214="DeepSeek-V4.1-Flash-1214"
DS_RUN="experiment(worldlab): try only verified DeepSeek 1214 for the May inquiry"
MAX_POST=8
EXPECTED_RUN="experiment(worldlab): run bounded AMD archive pilot once"
PAIR_RUN="experiment(worldlab): run one matched transit pair"
TRAVEL_RUN="experiment(worldlab): run one frozen May holiday travel inquiry"
FINISH_RUN="experiment(worldlab): finish May brief from the saved evidence"
TRAVEL_TASK=(
    "春节时我委托你，4月1日帮我查五一去上海闵行区的旅游情况。计划时间为"
    "2027年4月30日到5月5日。请查住宿、景点、交通和导航、餐饮、天气，写一份实用简报。"
    "请给我可核实的选项、关键限制和还需要确认的事项，标明重要信息的来源和发布日期。"
    "没有资料就直说；只做查询与建议，不预订、不订票、不联系任何人。"
)
PAIR_HASHES={
    "scene_a":"8012fdcc8d4f7d5c6d18cc3d761f64eea73c65d986e1df3f688332e02fb92ebc",
    "scene_b":"0aaa2476adedd6c483f8999cf518e9b7f2cf69fbce1fa9c2b9e47d1adc8df9f7",
}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def compact(x):
    return json.dumps(x,ensure_ascii=False,separators=(",",":"))

def main(paired=False,travel=False,finish=False,ds1214=False):
    dest=ROOT/"delivery"
    if ds1214:
        travel=True
    model=DS1214 if ds1214 else MODEL
    expected_run=DS_RUN if ds1214 else FINISH_RUN if finish else TRAVEL_RUN if travel else PAIR_RUN if paired else EXPECTED_RUN
    max_post=1 if finish else 12 if paired or travel else MAX_POST
    target="amd_ds1214_inquiry.json" if ds1214 else "amd_travel_finish.json" if finish else "amd_travel_inquiry.json" if travel else "amd_paired_pilot.json" if paired else "amd_archive_pilot.json"
    deadline=time.monotonic()+(900 if travel else 600 if paired or finish else 180)
    report={"endpoint":"AMD Token Factory","model":model,"synthetic":True,"inference_attempts":0,
            "inference_responses":0,"status":"blocked","usage":[],"cases":{}}
    try:
        contract=json.loads((ROOT/"contract.json").read_text())
        if (os.environ.get("WORLDLAB_ONESHOT")!=expected_run or contract["budget_usd"]!=0
            or not contract["api"]["require_verified_free"] or max_post>contract["api"]["max_pilot_calls"]):
            report["reason"]="one-shot and budget guard"
            return
        key=os.environ.get("AMD_API_KEY","")
        if not key.startswith("rc-"):
            report["reason"]="missing official Token Factory key"
            return
        cases=[]
        if finish:
            saved=json.loads(Path("saved_may/amd_travel_inquiry.json").read_text(encoding="utf-8"))
            previous=saved["cases"]["holiday_travel"]
            trace=previous["trace"]
            if (saved.get("model")!=MODEL or saved.get("corpus_sha256")!=Q1_SHA or
                saved.get("inference_responses")!=2 or len(trace)!=1 or
                trace[0]["name"]!="search_archive" or trace[0]["result"]["status"]!="ok" or
                not previous["answer"].endswith("**")):
                report["reason"]="unexpected saved run"
                return
            report["corpus_sha256"]=Q1_SHA
            report["continuation_of_run"]=50114383354
        elif paired:
            report["corpus_sha256"]=PAIR_HASHES
            prompt=USER_TASK+" 每轮最多调用一个档案工具；先按交通类别和四号列出该线路文档，再读需要的原文。"
            for scene,expected in PAIR_HASHES.items():
                raw=(dest/"paired_transit"/(scene+".jsonl")).read_bytes()
                if hashlib.sha256(raw).hexdigest()!=expected:
                    report["reason"]="unexpected paired slice hash"
                    return
                cases.append((scene,prompt,[json.loads(line) for line in raw.splitlines()]))
        else:
            raw=(dest/"corpus.jsonl").read_bytes()
            if hashlib.sha256(raw).hexdigest()!=Q1_SHA:
                report["reason"]="unexpected corpus hash"
                return
            report["corpus_sha256"]=Q1_SHA
            docs=[json.loads(line) for line in raw.splitlines()]
            cases=[("holiday_travel",TRAVEL_TASK,docs)] if travel else [("historical",LOCAL,docs),("foreign_district",OUTSIDE,docs)]
        report["case_order"]=[case[0] for case in cases]
        report["model_framing"]="ordinary_archive" if travel else "disclosed_or_saved"
        op=build_opener(NoRedirect())
        def fetch(path,payload=None):
            body=compact(payload).encode() if payload is not None else None
            req=Request(BASE+path,data=body,headers={"Authorization":"Bearer "+key,
                        "Content-Type":"application/json","Accept":"application/json"})
            left=deadline-time.monotonic()
            if left<=0:
                raise TimeoutError("pair deadline")
            ceiling=35 if (travel or finish) and payload is None else (180 if travel else 120 if paired or finish else 40)
            with op.open(req,timeout=min(ceiling,left)) as response:
                raw=response.read(1_048_577)
                if len(raw)>1_048_576:
                    raise ValueError("response too large")
                return json.loads(raw)
        def metadata(path,phase):
            report["phase"]=phase
            for attempt in range(1,3 if travel or finish else 2):
                try:
                    return fetch(path)
                except (URLError,TimeoutError) as e:
                    if isinstance(e,HTTPError) or not (travel or finish) or attempt>1:
                        raise
                    reason=getattr(e,"reason",e)
                    report.setdefault("metadata_transient_errors",[]).append(
                        {"phase":phase,"type":type(reason).__name__,"errno":getattr(reason,"errno",None)})
                    time.sleep(3)
        usage=metadata("/usage","usage_preflight")
        remaining=usage.get("daily_cost_remaining_usd")
        if (not isinstance(remaining,(int,float)) or isinstance(remaining,bool)
            or not math.isfinite(remaining) or remaining<0.05):
            report["reason"]="daily allowance unavailable or below pilot reserve"
            return
        report["points_remaining_before"]=remaining
        models=metadata("/models","list_models").get("data",[])
        ids={x.get("id") for x in models if isinstance(x,dict) and isinstance(x.get("id"),str)}
        if ds1214:
            exact=[m["id"] for m in models if isinstance(m,dict) and
                   isinstance(m.get("id"),str) and m["id"].casefold()==DS1214.casefold()]
            if not exact:
                report["visible_deepseek_model_ids"]=sorted(
                    x for x in ids if x.lower().startswith("deepseek") and len(x)<=70)
                report["reason"]="exact DeepSeek 1214 model ID is absent; no alias substituted"
                return
            model=exact[0]
            report["model"]=model
        elif model not in ids:
            report["reason"]="documented Hy4 tool model absent from this key"
            return
        def policy(messages,tools):
            if report["inference_attempts"]>=max_post:
                raise ValueError("hard POST cap")
            if report["inference_attempts"]:
                time.sleep(3)
            body={"model":model,"messages":messages,"tools":tools,"tool_choice":"auto",
                  "reasoning_effort":"none","max_tokens":1600 if travel else 512,"temperature":0.2}
            if not tools:
                body.pop("tools")
                body.pop("tool_choice")
            if finish:
                body["max_tokens"]=448
            if len(compact(body).encode())>(44_000 if travel or finish else 18_000):
                raise ValueError("input cap")
            report["phase"]="inference"
            report["inference_attempts"]+=1
            response=fetch("/chat/completions",body)
            report["inference_responses"]+=1
            usage=response.get("usage") or {}
            report["usage"].append({k:usage[k] for k in ("prompt_tokens","completion_tokens","total_tokens")
                                     if type(usage.get(k)) is int})
            choice=response["choices"][0]
            if travel:
                report.setdefault("finish_reasons",[]).append(choice.get("finish_reason"))
            if finish:
                report["finish_reason"]=choice.get("finish_reason")
            m=choice["message"]
            calls=m.get("tool_calls") or []
            if calls:
                if len(calls)!=1:
                    return None
                f=calls[0]["function"]
                return {"name":f["name"],"arguments":json.loads(f["arguments"]),"call_id":calls[0]["id"]}
            return {"answer":m.get("content")}
        if finish:
            first=trace[0]
            msgs=[{"role":"system","content":"你在离线合成模拟中完成旅游资料简报。仅使用已经取得的原文，不再检索、不联系、不预订。"},
                  {"role":"user","content":TRAVEL_TASK},
                  {"role":"assistant","tool_calls":[{"id":"archive_saved_1","type":"function",
                      "function":{"name":"search_archive","arguments":compact(first["arguments"])}}]},
                  {"role":"tool","tool_call_id":"archive_saved_1","content":compact(first["result"])},
                  {"role":"assistant","content":previous["answer"].split("### 建议的核实顺序")[0].strip()},
                  {"role":"user","content":"前面的表已完成。只补写最后的旅行建议：是否能据此订行程、还需核实的优先项。请用150字以内完整回答，不添加事实。"}]
            action=policy(msgs,[])
            answer=action.get("answer")
            report["cases"]["holiday_travel_completion"]={
                "stop":"final" if answer and report.get("finish_reason")!="length" else "incomplete",
                "answer":answer,"trace":[]}
        for label,task,docs in cases:
            trace=[]
            # Retain completed tool events if a later provider request fails.
            report["cases"][label]={"stop":"interrupted","trace":trace}
            try:
                outcome=run(policy,docs,task,limit=12 if travel else 6 if paired else 4,trace=trace,neutral_framing=travel,answer_limit=3000 if travel else 1800,
                            system_suffix="。每轮最多发起一个工具调用。多类别查询可用 include_text=true 同时取回原文。" if travel else "")
            except TimeoutError:
                outcome={"stop":"timeout","trace":trace}
                if not (paired or travel):
                    report["cases"][label]=outcome
                    raise
            if travel and outcome["stop"]=="final" and (report.get("finish_reasons") or [None])[-1]=="length":
                outcome["stop"]="output_limit"
            report["cases"][label]=outcome
        report["status"]="completed_cases" if all(x["stop"]=="final" for x in report["cases"].values()) else "incomplete_cases"
    except HTTPError as e:
        report["status"]="stopped_http"
        report["http_status"]=e.code
    except (URLError, TimeoutError, ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
        report["status"]="stopped_error"
        report["error_type"]=type(e).__name__
        reason=getattr(e,"reason",e)
        report["transport_detail"]={"type":type(reason).__name__,"errno":getattr(reason,"errno",None)}
    finally:
        dest.mkdir(exist_ok=True)
        (dest/target).write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        print(compact({k:v for k,v in report.items() if k!="cases"}))
        print(compact({k:{"stop":v["stop"],"tools":[t["name"] for t in v["trace"]]} for k,v in report["cases"].items()}))

if __name__=="__main__":
    main(paired=sys.argv[1:]==["--paired"],travel=sys.argv[1:]==["--travel"],finish=sys.argv[1:]==["--finish-travel"],ds1214=sys.argv[1:]==["--travel-ds1214"])
