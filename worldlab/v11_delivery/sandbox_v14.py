"""Local BM25 over the frozen V13 view, with explicit partial-match evidence."""
import json
import math
import re
import sys
from functools import partial

import free_assignment
from sandbox_v13 import ALIASES, LOCATIONS, Sandbox as V13, load, ordinal, parse

K1, B = 1.2, 0.75
PLACES = set(LOCATIONS.values()) | {"北京", "南京", "广州"}
GENERIC = {"主题", "办理", "条件", "指南", "政策", "服务", "时间", "费用", "价格", "生活", "公告"}

class Sandbox(V13):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Count normalized characters, indexing the title twice. Cached links
        # never expose service state or hidden text to the ranking function.
        self.text = {uid: f"{t} {t} {b}" for uid,(t,b) in self.index.items()}
        self.avg = sum(map(len,self.text.values())) / max(1,len(self.text)) or 1

    def search(self, words):
        try:
            prefix, terms = parse(" ".join(words), self.year)
        except ValueError:
            return {"http":400, "error":"Invalid query or date"}
        years = {w for w in terms if re.fullmatch(r"(?:19|20)\d{2}年?",w)}
        places = set(terms) & PLACES
        numbers = {w for w in terms if ordinal(w) is not None}
        topics = [w for w in terms if w not in places | years | numbers]
        required = set(topics) - GENERIC or set(topics)
        scores = dict.fromkeys(self.text,0.0)
        matched = {uid:[] for uid in self.text}
        for term in topics:
            variants = ALIASES.get(term,(term,))
            # Overlapping synonyms such as 死亡 and 死亡人数 count only once.
            tf = {uid:max(block.count(v) for v in variants) for uid,block in self.text.items()}
            df = sum(n>0 for n in tf.values())
            idf = math.log1p((len(tf)-df+0.5)/(df+0.5))
            for uid,n in tf.items():
                if n:
                    length = len(self.text[uid])/self.avg
                    scores[uid] += idf*n*(K1+1)/(n+K1*(1-B+B*length))
                    matched[uid].append(term)
        ranked = []
        for uid,(day,_,title,_,_,series) in self.rows.items():
            if not day.startswith(prefix) or any(day[:4]!=y[:4] for y in years):
                continue
            if any(place not in self.text[uid] for place in places):
                continue
            if any(not (series and series.split("_")[-1].isdigit() and
                        int(series.split("_")[-1])==ordinal(w)) and w not in title for w in numbers):
                continue
            if required and required.isdisjoint(matched[uid]):
                continue
            ranked.append((scores[uid],day,self.mapping[uid],uid))
        hits, used = [], set()
        for _,day,_,uid in sorted(ranked,reverse=True):
            key = self.rows[uid][-1] or uid
            if key in used:
                continue
            used.add(key)
            hit = {"id":uid,"title":self.rows[uid][2],"date":day}
            if len(matched[uid]) != len(topics):
                hit["unmatched"] = [w for w in topics if w not in matched[uid]]
            hits.append(hit)
        self.seen.update(h["id"] for h in hits[:5])
        return {"http":200,"total":len(hits),"results":hits[:5]}

def configure(profile="outage"):
    free_assignment.configure()
    pilot = free_assignment.pilot
    pilot.ArchiveSession = partial(Sandbox,profile=profile)
    pilot.RULES = ("先用 search(query) 搜索档案，可输入关键词或简短问句。指定年月或日期按发布日期筛选。"
                   "按相关性返回前五条，可部分匹配。unmatched 列出未匹配词，不能当成已证实的条件。"
                   "用 read(id) 读取返回的原文，不猜编号。未知事项说明未知，引用公告注明日期。"
                   "历史记录不保证实时发车、库存或营业。")

if __name__ == "__main__":
    session = Sandbox(load(),profile=sys.argv[1] if len(sys.argv)>1 else "outage")
    for line in sys.stdin:
        try:
            req = json.loads(line)
            response = session.call(req["name"],req["arguments"])
        except (KeyError,TypeError,ValueError):
            response = {"http":400,"error":"Bad Request"}
        print(json.dumps(response,ensure_ascii=False),flush=True)
