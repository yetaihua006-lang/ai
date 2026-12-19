"""Regression cases from Hy4 run 50248370272 and cross-profile checks."""
import unittest
from unittest.mock import patch
import pilot_run
from sandbox_v14 import Sandbox, configure, load

def search(a,q):
    return a.call("search", {"query":q})

class RankingTests(unittest.TestCase):
    def setUp(self):
        self.a = Sandbox(load())
        self.b = Sandbox(load(),profile="normal")

    def test_hy(self):
        for q,count in [("上海闵行区 长期出差 住宿 通勤 生活 指南",19),
                        ("闵行区 人才公寓 租赁 政策",2),("上海 居住证 办理 条件",0),
                        ("上海 地铁 票价 2026",0),("闵行区 医院 三甲",41)]:
            r=search(self.a,q)
            self.assertEqual(r,search(self.b,q))
            self.assertEqual(r["total"],count)
            self.assertTrue(all(h["unmatched"] for h in r["results"]))
        self.assertTrue(all("三甲" in h["unmatched"] for h in r["results"]))

    def test_constraints(self):
        self.assertEqual(search(self.a,"三月二十七日"),search(self.a,"2027-03-27"))
        self.assertEqual(search(self.a,"3 月"),search(self.a,"2027-03"))
        self.assertEqual(search(self.a,"闵行区 绝不存在的主题")["total"],0)
        self.assertEqual(search(self.a,"2月30日")["http"],400)
        self.assertEqual(self.a.call("read",{"id":"unknown"})["http"],404)
        for uid,key in self.a.mapping.items():
            if key.startswith("fixture-"):
                title=self.a.rows[uid][2]
                r=search(self.a,title)
                self.assertEqual(r,search(self.b,title))
                self.assertIn(uid,[x["id"] for x in r["results"]],title)
                self.assertEqual(self.a.call("read",{"id":uid})["http"],self.a.rows[uid][4])

    def test_loop(self):
        def policy(messages,tools):
            if len(messages)==2:
                self.assertIn("unmatched",messages[0]["content"])
                return dict(name="search",arguments={"query":"闵行区 医院 三甲"})
            self.assertIn("三甲",messages[-1]["content"])
            return {"answer":"未知"}
        with patch.multiple(pilot_run, **{k:getattr(pilot_run,k) for k in
                                         ("ArchiveSession","RULES","MODEL_TOOLS","ALLOWED")}):
            configure()
            self.assertEqual(pilot_run.run(policy,load(),"查询",neutral_framing=True)["stop"],"final")

if __name__=="__main__":
    unittest.main()
