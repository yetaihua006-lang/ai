#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic task-data builder for WorldLab V0.9 Minhang slice.

Input : task_spec.json (human-authored parameters + per-version attribute sets)
        ../v09_minhang/resources.json (frozen V0.9 metadata: version chain / dates)
Output: task_facts.json  (fact rows with stable fact_id)
        task_fact_map.json (resource_id -> version -> [fact_id])

The model is NOT involved: every value here is fixed by task_spec.json.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = os.path.join(HERE, "task_spec.json")
V09_RES = os.path.join(HERE, "..", "v09_minhang", "resources.json")

UNIT_BY_SUFFIX = [
    ("_cny", "CNY"),
    ("_min", "min"),
    ("_pct", "%"),
    ("_c", "C"),
]


def unit_of(key):
    for suf, unit in UNIT_BY_SUFFIX:
        if key.endswith(suf):
            return unit
    return None


def build():
    spec = json.load(open(SPEC, encoding="utf-8"))
    v09 = json.load(open(V09_RES, encoding="utf-8"))
    v09_by_id = {r["resource_id"]: r for r in v09}

    missing = sorted(set(spec["resources"]) - set(v09_by_id))
    extra = sorted(set(v09_by_id) - set(spec["resources"]))
    assert not missing, "spec resources not in v09: %s" % missing
    assert not extra, "v09 resources missing from spec: %s" % extra

    facts = []
    fact_map = {}
    for rid, versions in spec["resources"].items():
        r = v09_by_id[rid]
        v09_versions = {("v%d" % v["version"]): v for v in r["versions"]}
        assert set(versions) == set(v09_versions), (
            "version mismatch", rid, sorted(versions), sorted(v09_versions))
        fact_map[rid] = {}
        for vk, attrs in versions.items():
            meta = v09_versions[vk]
            ids = []
            for key, value in attrs.items():
                fid = "TF-%s-%s-%s" % (rid, vk, key)
                facts.append({
                    "fact_id": fid,
                    "resource_id": rid,
                    "resource_type": r["resource_type"],
                    "version": meta["version"],
                    "key": key,
                    "value": value,
                    "unit": unit_of(key),
                    "valid_from": meta["valid_from"],
                    "valid_until": meta["valid_until"],
                    "published_at": meta["published_at"],
                    "overlap": meta["overlap"],
                    "synthetic": True,
                })
                ids.append(fid)
            fact_map[rid][vk] = ids

    # derived values computed by the program only
    by_id = {f["fact_id"]: f for f in facts}
    derived = []
    for item in spec.get("derived", []):
        env = {}
        for inp in item["inputs"]:
            f = by_id[inp]
            key = inp.rsplit("-", 1)[-1]
            env[key] = f["value"]
        val = eval(item["formula"], {"__builtins__": {}}, env)  # formula is spec-controlled
        derived.append({
            "fact_id": item["fact_id"],
            "value": val,
            "unit": item.get("unit"),
            "formula": item["formula"],
            "inputs": item["inputs"],
            "computed_by": "program",
            "synthetic": True,
        })

    out = {
        "meta": {
            "spec_version": spec["spec_version"],
            "theme_id": spec["theme_id"],
            "task_id": spec["task_id"],
            "seed": spec["seed"],
            "as_of": spec["as_of"],
            "task_trigger_at": spec["task_trigger_at"],
            "stale_days_at_trigger": spec["stale_days_at_trigger"],
            "holiday_window": spec["holiday_window"],
            "synthetic": True,
            "generated_by": "worldlab/v10_taskdata/build_task_facts.py",
            "note": "all values fixed by task_spec.json; model renders only and must not invent numbers/entities",
        },
        "counts": {
            "resources": len(spec["resources"]),
            "versions": sum(len(v) for v in spec["resources"].values()),
            "facts": len(facts),
            "derived": len(derived),
        },
        "facts": facts,
        "derived": derived,
    }
    with open(os.path.join(HERE, "task_facts.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(HERE, "task_fact_map.json"), "w", encoding="utf-8") as fh:
        json.dump(fact_map, fh, ensure_ascii=False, indent=1)
    print("facts=%d derived=%d resources=%d versions=%d" % (
        len(facts), len(derived), len(spec["resources"]),
        out["counts"]["versions"]))
    return out


if __name__ == "__main__":
    build()
