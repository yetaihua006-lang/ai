"""Free keyword condition for the frozen Minhang assignment."""
import json
from pathlib import Path
import pilot_run as pilot
from archive_tools import ArchiveSession

RULES = "闵行区档案。先用 search(query) 搜索，传一至四个短关键词，空格分隔，全部匹配。按标题命中数、发布日期排序，版本去重后返回前五条。用 read(id) 读搜索返回的原文，不猜编号。未找到就报告未知。引用公告必须注明日期；计划时刻、标价和历史记录都不保证实时发车、库存或营业。"

class FreeSession(ArchiveSession):
    def call(self, name, args):
        if name == "read" and set(args) == {"id"}:
            return super().call("read_archive", {"doc_id": args["id"]})
        if name == "search" and set(args) == {"query"} and isinstance(args["query"], str):
            words = args["query"].split()
            if 1 <= len(words) <= 4:
                r = super().call("search_archive", dict(district="闵行区", category="全部", keywords=words))
                if "results" in r:
                    return {"total": r["total_matches"], "results": [
                        {"id": x["doc_id"], "title": x["title"], "date": x["published_on"]}
                        for x in r["results"]]}
                return r
        return {"status": "invalid_arguments"}

def configure():
    pilot.ArchiveSession = FreeSession
    pilot.RULES = RULES
    pilot.ALLOWED = {"search", "read"}
    pilot.MODEL_TOOLS = [{"type":"function","function":{
        "name":name, "description":desc, "parameters":{"type":"object",
        "properties":{arg:{"type":"string"}}, "required":[arg],"additionalProperties":False}}}
        for name,arg,desc in [("search","query","档案关键词搜索"),("read","id","读取原文")]]

if __name__ == "__main__":
    import hashlib
    raw = Path("delivery/corpus.jsonl").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == pilot.Q1_SHA
    a = FreeSession([json.loads(l) for l in raw.splitlines()], pilot.AS_OF)
    assert a.call("read", {"id":"unknown"})["status"] == "not_found"
    assert a.call("search", {"query":""})["status"] == "invalid_arguments"
    for word in ("医院", "租房", "酒店"):
        r = a.call("search", {"query":word})
        assert 0 < len(r["results"]) <= 5
        assert a.call("read", {"id":r["results"][0]["id"]})["body"]
    print("Free search and read checks passed")
