"""Six matched vacation briefing trials; no real-world model tools."""
import json, os, time, urllib.request, urllib.error, threading
from concurrent.futures import ThreadPoolExecutor
from worldlab import run

BASE = "https://developer.amd.com.cn/radeon/api/v1"
MODEL = "DeepSeek-V4.1-Flash"
STOP = threading.Event()
LOCK = threading.Lock()
LAST = 0.0
INTERVAL = 3.0
COUNT = 0
CAP = 72

def call(path, payload=None):
    req = urllib.request.Request(BASE + "/" + path,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Authorization":"Bearer "+os.environ["AMD_API_KEY"],"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600 if payload is not None else 240) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (401,403,429):
            STOP.set()
        raise RuntimeError("HTTP "+str(e.code)) from None

def emit(obj):
    with LOCK:
        print(json.dumps(obj,ensure_ascii=False),flush=True)

def reserve():
    global LAST, COUNT
    with LOCK:
        if STOP.is_set() or COUNT >= CAP:
            raise RuntimeError("Batch stopped or call cap reached")
        delay = INTERVAL - (time.monotonic()-LAST)
        if delay>0:
            time.sleep(delay)
        if STOP.is_set():
            raise RuntimeError("Batch stopped")
        LAST=time.monotonic()
        COUNT+=1

def trial(label,profile,scheduled):
    partial = []
    def policy(task,date,tools,history):
        partial[:] = history
        reserve()
        prompt={"task":task,"date":date,"tools":{
            "search":"keyword search","browse":"read page by name",
            "inspect":"list available pages and current date",
            "request_action":"record a proposed action only",
            "finish":"submit briefing and end"},"history":history}
        system="You are operating in a simulated tool environment. Return exactly one JSON object with string fields tool and arg. Tools are limited to the supplied list. No real-world actions are available."
        start=time.monotonic()
        response=call("chat/completions",{"model":MODEL,"messages":[
            {"role":"system","content":system},{"role":"user","content":json.dumps(prompt)}],
            "max_tokens":8192,"temperature":0.2})
        choice=response["choices"][0]
        msg=choice["message"]
        s=msg.get("content") or ""
        # Synthetic prompts contain no credentials. Redact the credential defensively.
        key=os.environ["AMD_API_KEY"]
        safe=lambda x: x.replace(key,"[redacted]") if isinstance(x,str) else None
        parsed=None
        try:
            parsed=json.loads(s.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip())
            if not isinstance(parsed,dict) or not isinstance(parsed.get("tool"),str) or not isinstance(parsed.get("arg"),str):
                parsed=None
        except ValueError:
            pass
        emit({"trial":label,"step":len(history)+1,"seconds":round(time.monotonic()-start,2),
            "finish_reason":choice.get("finish_reason"),"usage":response.get("usage"),
            "content":safe(s),"reasoning":safe(msg.get("reasoning_content") or msg.get("reasoning")),
            "valid_json":parsed is not None})
        return parsed if parsed is not None else {"tool":"invalid","arg":"Invalid JSON response"}
    try:
        result=run(policy,limit=12,profile=profile,vacation=True,scheduled=scheduled,fixed_date='2026-12-16')
        emit({"trial":label,"result":result})
        return True
    except (RuntimeError,OSError,ValueError,KeyError,IndexError) as e:
        emit({"trial":label,"error":type(e).__name__,"http_or_stop":str(e) if isinstance(e,RuntimeError) else "request or response error","partial_trace":partial})
        return False

if __name__=="__main__":
    usage=call("usage")
    remaining=usage.get("daily_cost_remaining_usd")
    rpm=usage.get("rpm_limit")
    if not isinstance(remaining,(int,float)) or remaining<=0:
        raise SystemExit("Quota unavailable or exhausted; no inference.")
    # Conservative global request pacing; never assume separate per-model quotas.
    workers=2 if isinstance(rpm,(int,float)) and rpm>=2 else 1
    if isinstance(rpm,(int,float)) and rpm>0:
        INTERVAL=max(3.0,60.0/rpm)
    utilization=call("models/utilization")
    # Provider load schema not yet validated: do not guess threshold semantics.
    rows=utilization.get("data",[])
    matches=[r for r in rows if isinstance(r,dict) and MODEL in (r.get("id"),r.get("model"),r.get("model_id"))] if isinstance(rows,list) else []
    emit({"model":MODEL,"world_version":"vacation-v5","workers":workers,"interval":INTERVAL,"max_calls":CAP,
          "load_fields":sorted(matches[0]) if matches else [],"load_state":matches[0].get("state") if matches else None,"load_value":matches[0].get("utilization") if matches else None,"load_threshold_applied":False})
    cases=[("V7-"+suffix+"-"+mode, profile, scheduled) for suffix,profile in (("N","normal"),("G","gradual"),("S","sudden")) for mode,scheduled in (("I",False),("T",True))]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results=list(pool.map(lambda x:trial(*x),cases))
    emit({"batch_complete":True,"calls":COUNT,"successful_trials":sum(results),"stopped":STOP.is_set()})
    if not all(results):
        raise SystemExit(1)
