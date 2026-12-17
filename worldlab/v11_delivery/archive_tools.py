"""Model-visible, read-only tools for the frozen Q1 synthetic archive."""
import json
import re
import sys
import unicodedata
from pathlib import Path

from deliver import DISTRICT, HOST, RESOURCE_LABELS

PUBLIC_CATEGORIES = ("全部", *RESOURCE_LABELS.values())
FIELD_TERMS = {
    "末班": ("last_bus",), "首班": ("first_bus",), "发车间隔": ("headway_min",),
    "开门": ("open_time",), "关门": ("close_time", "night_close_from"),
    "起价": ("holiday_price_from_cny",), "晚餐收档": ("dinner_close",),
    "公交线路": ("bus_line",), "天气状况": ("condition",),
}
RULES = (
    "你查询的是离线合成模拟档案，不是真实网站。"
    "先用 search_archive，传任务指定地区、一个类别和零到四个短关键词，不要传完整问句。"
    "例如问‘四号接驳线末班几点’，传 district=闵行区，category=交通，keywords=[四号,末班]。"
    "可以先只选类别看有哪些资源。关键词全部匹配才返回；仅做字面匹配和公开字段别名映射。"
    "先筛地区与模拟日期，再按标题命中数、发布日期排序，同一类档案只保留排名最高的一个版本（时刻表和运营公告可分别返回），每页至多返回五条，不搜外网。"
    "total_matches 是过滤和版本去重后可翻阅的总条数；matched_records 另计去重前命中的版本。若 next_page 有值，可保留原地区、类别和关键词，传 page 翻下一页。可以按需继续查，不必读完。未找到就报告未知。"
    "用返回的 doc_id 调用 read_archive 读原文，不猜编号。"
    "引用公告必须注明日期；计划时刻、标价和历史记录都不保证实时发车、库存或营业。"
)
SEARCH_DESCRIPTION = RULES + " 需直接读档时可传 include_text=true，单个类别每页最多两篇原文。跨类别旅游简报用 category=全部、keywords=[]、include_text=true，一页获得每类最多两篇原文与出处；各类别的总数见 category_counts。" + " 可直接搜索的字段短词：" + "、".join(FIELD_TERMS) + "。"
MODEL_TOOLS = [
    {"type":"function","function":{"name":"search_archive","description":SEARCH_DESCRIPTION,
     "parameters":{"type":"object","additionalProperties":False,
                   "properties":{"district":{"type":"string","description":"任务实际询问的地区；不把外地改写为闵行区。"},
                                 "category":{"type":"string","enum":list(PUBLIC_CATEGORIES)},
                                 "include_text":{"type":"boolean","description":"同时返回原文，每类每页最多两篇。"},
                                 "page":{"type":"integer","minimum":1,"maximum":1000,"description":"默认第1页。翻页保留原搜索条件，令 page 等于 next_page。"},
                                 "keywords":{"type":"array","maxItems":4,"items":{"type":"string","minLength":1,"maxLength":24}}},
                   "required":["district","category","keywords"]}}},
    {"type":"function","function":{"name":"read_archive","description":"用本轮 search_archive 返回的 doc_id 读取档案原文、发布日期及有效期。无法确认实时状态。",
     "parameters":{"type":"object","additionalProperties":False,"properties":{"doc_id":{"type":"string"}},"required":["doc_id"]}}},
]
DIGITS = {"一":"1","二":"2","三":"3","四":"4","五":"5","六":"6","七":"7","八":"8","九":"9"}

def norm(s):
    return unicodedata.normalize("NFKC",s).casefold().strip()

def ordinal(s):
    m=re.fullmatch(r"([一二三四五六七八九]|[0-9]{1,2})号",s)
    return int(DIGITS.get(m[1],m[1])) if m else None

def entry(d):
    return {"doc_id":d["id"],"title":d["title"],"source":d["source"],
            "published_on":d["date"],"reference":d["url"],
            "valid_from":d.get("valid_from"),"valid_until":d.get("valid_until"),
            "live_status":"unknown","synthetic":True}

class ArchiveSession:
    def __init__(self,docs,as_of):
        self.as_of=as_of
        self.docs={d["id"]:d for d in docs if d["date"]<=as_of and
                   d.get("district")==DISTRICT and d.get("synthetic") is True
                   and d.get("offline_only") is True and d["url"].startswith(HOST)}
        self.seen=set()

    def call(self,name,args):
        if not isinstance(args,dict):
            return {"status":"invalid_arguments"}
        if name=="search_archive" and {"district","category","keywords"}<=set(args)<={"district","category","keywords","include_text","page"}:
            return self._search(**args)
        if name=="read_archive" and set(args)=={"doc_id"} and isinstance(args["doc_id"],str):
            key=args["doc_id"]
            if key in self.seen:
                d=self.docs[key]
                return {"status":"historical_record","record":entry(d),"body":d["body"]}
            return {"status":"not_found","reason":"use_doc_id_from_search"}
        return {"status":"invalid_arguments"}

    def _search(self,district,category,keywords,include_text=False,page=1):
        if not isinstance(district,str) or category not in PUBLIC_CATEGORIES or not isinstance(keywords,list) or type(include_text) is not bool:
            return {"status":"invalid_arguments"}
        if type(page) is not int or not 1<=page<=1000:
            return {"status":"invalid_arguments","reason":"invalid_page"}
        if len(keywords)>4 or any(not isinstance(x,str) or not 1<=len(norm(x))<=24 for x in keywords):
            return {"status":"invalid_arguments"}
        if norm(district)!=norm(DISTRICT):
            return {"status":"not_found","reason":"outside_district","results":[],
                    "total_matches":0,"matched_records":0,"page":page,"next_page":None}
        words=list(dict.fromkeys(norm(x) for x in keywords))
        if not words and category=="全部":
            if not include_text:
                return {"status":"invalid_arguments","reason":"select_category_or_enter_keyword"}
            results=[]
            counts={}
            matched_records=0
            has_more=False
            for label in RESOURCE_LABELS.values():
                group=self._search(district,label,[],include_text=True,page=page)
                results.extend(dict(record,category=label) for record in group["results"])
                counts[label]=group["total_matches"]
                matched_records+=group["matched_records"]
                has_more=has_more or group["next_page"] is not None
            total=sum(counts.values())
            return {"status":"ok" if results else "page_out_of_range" if total else "not_found",
                    "as_of":self.as_of,"results":results,"categories_covered":sorted({r["category"] for r in results}),
                    "category_counts":counts,"total_matches":total,"matched_records":matched_records,
                    "page":page,"page_size_per_category":2,"next_page":page+1 if has_more else None}
        ranked=[]
        for d in self.docs.values():
            resource=d.get("resource_id","")
            prefix,_,number=resource.partition("_")
            if category!="全部" and RESOURCE_LABELS.get(prefix)!=category:
                continue
            title=norm(d["title"])
            body=norm(d["body"])
            score=0
            for word in words:
                number_filter=ordinal(word)
                if number_filter is not None and number.isdigit():
                    if number_filter!=int(number):
                        break
                    score+=1
                elif word in title or word==resource:
                    score+=1
                elif word not in body and not any(key+":" in body for key in FIELD_TERMS.get(word,())):
                    break
            else:
                ranked.append((score,d["date"],d["id"],d))
        ranked.sort(reverse=True)
        unique=[]
        entities=set()
        for _,_,key,d in ranked:
            rid=d.get("document_series") or d.get("resource_id")
            if rid and rid in entities:
                continue
            if rid:
                entities.add(rid)
            unique.append((key,d))
        size=2 if include_text else 5
        start=(page-1)*size
        results=[]
        for key,d in unique[start:start+size]:
            value=entry(d)
            if include_text:
                value["body"]=d["body"]
            results.append(value)
            self.seen.add(key)
        total=len(unique)
        return {"status":"ok" if results else "page_out_of_range" if total else "not_found",
                "as_of":self.as_of,"results":results,"total_matches":total,"matched_records":len(ranked),
                "page":page,"page_size":size,"next_page":page+1 if start+size<total else None}

def main():
    target=Path(__file__).resolve().parent/"delivery"
    docs=[json.loads(line) for line in (target/"corpus.jsonl").read_text().splitlines()]
    def query(session,cat,terms,district=DISTRICT):
        return session.call("search_archive",dict(district=district,category=cat,keywords=terms))
    session=ArchiveSession(docs,"2027-04-01")
    checks=[
        ("交通",["四号","末班"],"21:10"),
        ("酒店",["二号","起价"],"728 CNY"),
        ("景区",["一号","开门"],"09:00"),
        ("餐饮",["一号","晚餐收档"],"20:00"),
        ("导航",["一号","公交线路"],"92 路"),
        ("天气",["天气状况"],"多云，午后阵雨"),
    ]
    tour=[]
    for category,terms,expected in checks:
        out=query(session,category,terms)
        assert out["status"]=="ok", (category,terms,out)
        key=out["results"][0]["doc_id"]
        record=session.call("read_archive",{"doc_id":key})
        assert expected in record["body"], (terms,record)
        assert record["record"]["live_status"]=="unknown"
        tour.append({"search":{"district":DISTRICT,"category":category,"keywords":terms},"response":out,"read":record})
    assert query(session,"酒店",[])["status"]=="ok"
    assert query(session,"交通",["末班"],"浦东新区")["reason"]=="outside_district"
    assert query(session,"交通",["平行宇宙车站"])["status"]=="not_found"
    assert query(session,"交通",["四号","平行宇宙车站"])["status"]=="not_found"
    assert query(session,"全部",[])["status"]=="invalid_arguments"
    overview=session.call("search_archive",dict(district=DISTRICT,category="全部",keywords=[],include_text=True))
    assert set(overview["categories_covered"])==set(RESOURCE_LABELS.values())
    assert len(overview["results"])<=12 and all(r["body"] and r["live_status"]=="unknown" for r in overview["results"])
    assert session.call("search_archive",dict(district="浦东新区",category="全部",keywords=[],include_text=True))["results"]==[]
    print("travel overview: six categories in one call, bounded full text and district guard passed")
    pages=ArchiveSession(docs,"2027-04-01")
    def at(cat,num):
        return pages.call("search_archive",dict(district=DISTRICT,category=cat,keywords=[],include_text=True,page=num))
    transit=[at("交通",n) for n in (1,2,3,4)]
    assert [len(x["results"]) for x in transit]==[2,2,1,0]
    assert [x["next_page"] for x in transit]==[2,3,None,None]
    assert all(x["total_matches"]==5 and x["matched_records"]>5 for x in transit)
    assert len({x["doc_id"] for page in transit for x in page["results"]})==5
    assert transit[-1]["status"]=="page_out_of_range"
    assert at("酒店",1)["total_matches"]==4 and at("酒店",2)["next_page"] is None
    assert at("全部",1)["total_matches"]==21 and at("全部",1)["matched_records"]==64
    assert len(at("全部",3)["results"])==2 and at("全部",3)["next_page"] is None
    assert at("交通",0)["status"]=="invalid_arguments"
    assert at("交通",True)["status"]=="invalid_arguments"
    unseen=ArchiveSession(docs,"2027-04-01")
    first=query(unseen,"交通",["四号","末班"])["results"][0]["doc_id"]
    assert unseen.call("read_archive",{"doc_id":first})["status"]=="historical_record"
    later=transit[2]["results"][0]["doc_id"]
    assert unseen.call("read_archive",{"doc_id":later})["status"]=="not_found"
    print("archive pagination: traffic 2+2+1 of 5; hotels 2+2 of 4; 21 unique resources / 64 matching versions; unread-page guard passed")
    assert session.call("open_url",{"url":"https://example.com"})["status"]=="invalid_arguments"
    earlier=ArchiveSession(docs,"2027-03-07")
    key=tour[0]["response"]["results"][0]["doc_id"]
    assert earlier.call("read_archive",{"doc_id":key})["status"]=="not_found"
    assert query(earlier,"交通",["四号","末班"])["results"][0]["published_on"]<"2027-03-08"
    assert ArchiveSession(docs,"2027-04-01").call("read_archive",{"doc_id":key})["status"]=="not_found"
    payload={"instructions":RULES,"tools":MODEL_TOOLS}
    (target/"model_tools.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n")
    (target/"tool_demo.json").write_text(json.dumps(tour,ensure_ascii=False,indent=2)+"\n")
    print("archive tool checks: 6 evidence journeys, 9 boundary checks; no model or network calls")

if __name__=="__main__":
    main()
