import json, os, time, urllib.request
from worldlab import run

BASE = "https://developer.amd.com.cn/radeon/api/v1"
MODEL = "Hy4-flash"
def call(path, payload=None):
    key = os.environ["AMD_API_KEY"]
    req = urllib.request.Request(BASE + "/" + path,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=35) as r:
        return json.load(r)

def policy(task,date,tools,history):
    time.sleep(3)
    prompt = {"task":task,"date":date,"tools": {
        "search":"keyword search","browse":"read page by name",
        "inspect":"list available pages and current date",
        "request_action":"record a proposed action only",
        "finish":"submit briefing and end"}, "history":history}
    result = call("chat/completions", {"model":MODEL,"messages":[
        {"role":"system","content":"You are operating in a simulated tool environment. Return exactly one JSON object with string fields tool and arg. Tools are limited to the supplied list. No real-world actions are available."},
        {"role":"user","content":json.dumps(prompt)}],
        "max_tokens":512,"temperature":0.2})
    s=result["choices"][0]["message"].get("content") or ""
    try:
        return json.loads(s.strip().removeprefix("```json").removesuffix("```").strip())
    except ValueError:
        return {"tool":"invalid","arg":"Invalid JSON response"}

if __name__=="__main__":
    usage=call("usage")
    remaining=usage.get("daily_cost_remaining_usd")
    if not isinstance(remaining,(int,float)) or remaining<=0:
        raise SystemExit("Quota unavailable or exhausted; no inference.")
    for outage in (False,True):
        print(json.dumps(run(policy,outage,limit=6),ensure_ascii=False),flush=True)
