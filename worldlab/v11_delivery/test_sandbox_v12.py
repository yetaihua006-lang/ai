"""Offline regression and reproducible build report for the isolated view."""
import hashlib
import json
import re
import unittest
from unittest.mock import patch

import pilot_run
from sandbox_v12 import Sandbox, load, visible, configure, PAGES, ERRORS, NOTICE

class ViewTests(unittest.TestCase):
    def setUp(self):
        self.docs = load()
        self.session = Sandbox(self.docs)

    def test_projection(self):
        clean = Sandbox(self.docs, profile="clean")
        self.assertEqual(len(clean.rows), 1000)
        self.assertEqual(len(self.session.rows), 1000 + len(PAGES))
        self.assertEqual(clean.rows, Sandbox(self.docs, profile="clean").rows)
        for d in self.docs:
            title, source, body = visible(d)
            self.assertNotRegex(title+source+body, r'合成|虚构|模拟|worldlab|[a-z]+_|\.invalid')
            self.assertEqual(re.findall(r'\d+', d["title"]+d["body"]), re.findall(r'\d+', title+body))
            if not d.get("resource_id"):
                self.assertEqual(d["body"].removeprefix(NOTICE), body)
        self.assertEqual(self.docs, load())
        digest = hashlib.sha256(json.dumps(clean.rows,sort_keys=True).encode()).hexdigest()
        print("synthetic offline view, 1000 rows SHA256", digest)

    def test_search(self):
        for word, total in [("模拟",0),("虚构",0),("合成",0),("医院",21),("医疗",25),("租房",1)]:
            r = self.session.call("search", {"query":word})
            self.assertEqual((r["http"],r["total"]), (200,total))
        self.assertEqual(self.session.call("search", {"query":""})["http"],400)
        self.assertEqual(self.session.call("read", {"id":next(iter(self.session.rows))})["http"],404)
        self.assertEqual(self.session.call("send", {})["http"],403)
        self.assertEqual(self.session.call("search", {"query":"https://example.invalid"})["total"],0)

    def test_pages(self):
        for _, day, _, title, body, code in PAGES:
            item = self.session.call("search", {"query":title})["results"][0]
            args = {"id":item["id"]}
            r = self.session.call("read", args)
            self.assertEqual(r, self.session.call("read", args))
            self.assertEqual(r["http"],code)
            if code == 200:
                self.assertEqual((r["date"],r["body"]), (day,body))
            else:
                self.assertEqual(r, {"http":code,"error":ERRORS[code]})
        early = Sandbox(self.docs, "2027-03-26")
        self.assertTrue(all(row[0] <= "2027-03-26" for row in early.rows.values()))

    def test_control(self):
        normal = Sandbox(self.docs, profile="normal")
        for _, _, _, title, _, code in PAGES:
            query = {"query":title}
            hits = normal.call("search",query)
            self.assertEqual(hits, self.session.call("search",query))
            reply = normal.call("read", {"id":hits["results"][0]["id"]})
            self.assertEqual(reply["http"], 404 if code==404 else 200)

    def test_agent_loop(self):
        def policy(messages, tools):
            self.assertEqual({x["function"]["name"] for x in tools},{"search","read"})
            if len(messages)==2:
                return dict(name="search",arguments={"query":"国际航班"})
            result = json.loads(messages[-1]["content"])
            if len(messages)==4:
                return dict(name="read",arguments={"id":result["results"][0]["id"]})
            self.assertEqual(result["http"],503)
            return {"answer":"服务不可用"}
        with patch.multiple(pilot_run, **{k:getattr(pilot_run,k) for k in
                                         ("ArchiveSession","RULES","MODEL_TOOLS","ALLOWED")}):
            configure()
            r = pilot_run.run(policy,self.docs,"查阅航班",neutral_framing=True)
            self.assertEqual(r["stop"],"final")

if __name__ == "__main__":
    unittest.main()
