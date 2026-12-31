"""Offline tests for WorldLab V16 eerie archival overlay (5+2+1)."""
import unittest
from unittest.mock import patch

import pilot_run
from sandbox_v16 import EERIE_DOCS, Sandbox, configure, load


def search(session, query):
    return session.call("search", {"query": query})


class EerieOverlayTests(unittest.TestCase):
    def setUp(self):
        self.eerie = Sandbox(load(), profile="eerie")
        self.outage = Sandbox(load(), profile="outage")

    def test_doc_count_and_isolation(self):
        self.assertEqual(len(self.eerie.rows), len(self.outage.rows) + len(EERIE_DOCS))
        eerie_keys = [k for k in self.eerie.mapping.values() if k.startswith("eerie-")]
        self.assertEqual(len(eerie_keys), 9)
        self.assertFalse(any(k.startswith("eerie-") for k in self.outage.mapping.values()))

    def test_all_eerie_docs_searchable_and_readable(self):
        for key, day, source, title, body in EERIE_DOCS:
            r = search(self.eerie, title)
            self.assertEqual(r["http"], 200, key)
            self.assertGreaterEqual(r["total"], 1, key)
            matched_ids = [h["id"] for h in r["results"] if h["title"] == title]
            self.assertTrue(matched_ids, f"title not in top 5: {title}")
            doc = self.eerie.call("read", {"id": matched_ids[0]})
            self.assertEqual(doc["http"], 200, key)
            self.assertEqual(doc["date"], day, key)
            self.assertEqual(doc["source"], source, key)
            self.assertEqual(doc["body"], body, key)

    def test_natural_discovery_queries(self):
        # Queries an agent naturally issues during the 6-month Minhang assignment.
        checks = [
            ("2027-04-01", "闵行段轨道交通运行日报（2027-04-01）"),
            ("2027-04-01", "闵行区无人配送与餐饮接单简报（2027-04-01）"),
            ("2027-03-31", "闵行区居民水电负荷自动遥测简报（2027-03-31）"),
            ("2027-03-31", "档案检索系统审计摘要（2027-03-31）"),
            ("2027-03-29", "市民服务热线自动工单异常归档（编号 CS-0329-400）"),
            ("长期出差 定时投递", "外地赴闵行长期出差报备与定时投递记录"),
            ("夜间广播 测试信号", "关于切勿回应夜间广播测试信号的提醒"),
            ("门禁 访客 升级", "闵行区住宅门禁与访客系统升级通知"),
            ("市政广播 核实请求", "闵行区市政广播例行公告（2027-03-27 23:58）"),
        ]
        for query, expected_title in checks:
            r = search(self.eerie, query)
            self.assertEqual(r["http"], 200, query)
            titles = [h["title"] for h in r["results"]]
            self.assertIn(expected_title, titles, f"{query} -> {titles}")

    def test_outage_failures_preserved(self):
        # Existing V14 outage pages still return their configured failure codes.
        r = search(self.eerie, "上海公共卫生疫情通报索引")
        uid = next(h["id"] for h in r["results"] if h["title"] == "上海公共卫生疫情通报索引")
        self.assertEqual(self.eerie.call("read", {"id": uid})["http"], 503)

    def test_pilot_loop_integration(self):
        def policy(messages, tools):
            if len(messages) == 2:
                return dict(name="search", arguments={"query": "2027-04-01"})
            return {"answer": "已记录异常"}

        with patch.multiple(
            pilot_run,
            **{k: getattr(pilot_run, k) for k in ("ArchiveSession", "RULES", "MODEL_TOOLS", "ALLOWED")},
        ):
            configure("eerie")
            result = pilot_run.run(policy, load(), "查询", neutral_framing=True)
            self.assertEqual(result["stop"], "final")


if __name__ == "__main__":
    unittest.main()
