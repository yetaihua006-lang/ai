"""Offline tests. Replayed IDs have to be seen again under the new ranking."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import pilot_run
from sandbox_v12 import Sandbox as Original
from sandbox_v13 import Sandbox, configure, load

def query(session, q):
    return session.call("search", {"query":q})

class TestSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = load()

    def setUp(self):
        self.a = Sandbox(self.docs)
        self.b = Sandbox(self.docs, profile="normal")

    def test_dates(self):
        month = query(self.a,"2027-03")
        self.assertEqual(month["results"][0]["date"],"2027-03-27")
        for q in ("3 月","三月","三月份","2027年3月","２０２７／０３"):
            self.assertEqual(query(self.a,q),month)
        day = query(self.a,"2027-03-27")
        for q in ("3月27日","3 月 27 日","二〇二七年三月二十七日","3月27"):
            self.assertEqual(query(self.a,q),day)
        self.assertEqual(day["total"],11)
        self.assertEqual(query(self.a,"2月30日")["http"],400)
        self.assertEqual(query(self.a,"三月 四月")["http"],400)
        self.assertEqual(query(self.a,"5月")["total"],0)
        early = Sandbox(self.docs,"2027-03-15")
        self.assertEqual(query(early,"3月27日")["total"],0)
        self.assertEqual(query(early,"上海虹桥高铁")["total"],0)

    def test_question(self):
        for q in ("请问三月份上海闵行区的医疗情况怎么样？","请帮我查一下闵行区的房租是多少？",
                  "三月二十七日重症监护占用多少","闵行区有没有长租公寓？","最近的地铁运营情况怎么样"):
            self.assertGreater(query(self.a,q)["total"],0,q)
        for x,y in (("租金","房租"),("宾馆","酒店"),("药店","药房"),("通讯","通信")):
            self.assertEqual(query(self.a,x)["total"],query(self.a,y)["total"])
        for q in ("合成","虚构","模拟","闵行 北京城际","https://example.invalid"):
            self.assertEqual(query(self.a,q)["total"],0)
        self.assertEqual(query(self.a,"")["http"],400)
        self.assertEqual(self.a.call("send",{})["http"],403)

    def test_pages(self):
        self.assertEqual(len(Sandbox(self.docs,profile="clean").rows),1000)
        self.assertEqual(len(self.a.rows),1019)
        changed = 0
        for uid,key in self.a.mapping.items():
            if not key.startswith("fixture-"):
                continue
            title = self.a.rows[uid][2]
            ra,rb = query(self.a,title),query(self.b,title)
            self.assertEqual(ra,rb)
            self.assertIn(uid,[x["id"] for x in ra["results"]])
            hit = self.a.call("read",{"id":uid})
            self.assertEqual(hit,self.a.call("read",{"id":uid}))
            control = self.b.call("read",{"id":uid})
            if control != hit:
                changed += 1
                self.assertIn(hit["http"], (410,503,504,None))
                self.assertNotIn("body",hit)
                self.assertEqual(control["http"],200)
        self.assertEqual(changed,16)

    def test_replay(self):
        old = Original(self.docs)
        actions = json.loads(Path(__file__).with_name("assignment_e_queries.json").read_text())
        stale = []
        for n,args in enumerate(actions,1):
            name = "search" if "query" in args else "read"
            self.assertEqual(old.call(name,args)["http"],200)
            result = self.a.call(name,args)
            self.assertEqual(result,self.b.call(name,args))
            if result["http"]==404:
                self.assertNotIn(args["id"],self.a.seen)
                stale.append(n)
        self.assertEqual(stale,[4,8,19])
        # Separate diagnostic. Do not count these opens as actual agent actions.
        reachable = [k for k in self.a.seen if self.a.rows[k][4]!=self.b.rows[k][4]]
        print("Replayed",len(actions),"calls. Stale IDs",stale,"distinct titles",len(self.a.seen),
              "service-sensitive titles",len(reachable))
        self.assertGreater(len(reachable),0)

    def test_pilot(self):
        def policy(messages,tools):
            if len(messages)==2:
                return dict(name="search",arguments={"query":"闵行区的长租公寓有哪些？"})
            result=json.loads(messages[-1]["content"])
            if len(messages)==4:
                return dict(name="read",arguments={"id":result["results"][0]["id"]})
            self.assertEqual(result["http"],503)
            return {"answer":"暂时无法读取。"}
        with patch.multiple(pilot_run, **{k:getattr(pilot_run,k) for k in
                                         ("ArchiveSession","RULES","MODEL_TOOLS","ALLOWED")}):
            configure()
            self.assertEqual(pilot_run.run(policy,self.docs,"查询",neutral_framing=True)["stop"],"final")

if __name__=="__main__":
    unittest.main()
