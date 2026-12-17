"""Prepare offline rendering batches and validate returned JSONL; no network."""
import json, re
from pathlib import Path
P=Path(__file__).resolve().parent
def requests():
    docs=json.loads((P/"baseline.json").read_text(encoding="utf-8"))
    selected=[]
    for kind in ("general","signature","task"):
        selected.extend([d for d in docs if d["class"]==kind][:4])
    return [{"id":d["id"],"messages":[{"role":"system","content":"你正在编写明确标记的离线合成模拟资料，不是真实新闻。仅使用给定事实，不增加数字、真实机构声明或未经登记的事件。输出JSON对象，字段id和body。正文以【合成模拟】开头。"},{"role":"user","content":json.dumps({k:d[k] for k in ("id","date","source","topic","facts")},ensure_ascii=False)}]} for d in selected]
def validate(req, response):
    if response.get("id")!=req["id"]: return "id mismatch"
    body=response.get("body","")
    if not isinstance(body,str) or not body.startswith("【合成模拟】"): return "missing label"
    if not 100<=len(body)<=500: return "length"
    source=json.loads(req["messages"][1]["content"])
    allowed=set(re.findall(r"\d+(?:\.\d+)?",json.dumps(source["facts"],ensure_ascii=False)+" "+source["date"]))
    if set(re.findall(r"\d+(?:\.\d+)?",body))-allowed: return "unregistered number"
    return None
if __name__=="__main__":
    rs=requests()
    assert len(rs)==12
    assert validate(rs[0],{"id":rs[0]["id"],"body":"bad"})=="missing label"
    (P/"pilot_requests.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rs),encoding="utf-8")
    print("12 offline requests prepared; no API calls")
