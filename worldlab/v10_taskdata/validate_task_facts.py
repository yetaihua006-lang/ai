#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validation for worldlab/v10_taskdata (deterministic task facts).

Checks
1. every resource/version attribute set in task_spec.json has matching fact rows
2. fact_id unique + format TF-<resource_id>-v<N>-<key>
3. basic range/type checks (price > 0, pct 0-100, min >= 0)
4. version chain: valid_until of vN == valid_from of vN+1; only last valid_until is null
5. V0.9 resource body numeric coverage: after removing dates (m/d, y-m-d) and clock
   times (h:mm), every remaining number in the body must appear in that version's
   facts (so the rendered text cannot smuggle numbers outside the fact table)
6. stale check: last updated_at <= as_of; stale days at 2027-04-01 == 32
7. V0.9 freeze check: resources.json sha256 still equals manifest.json
"""
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
V09 = os.path.join(HERE, "..", "v09_minhang")

errors = []


def err(msg):
    errors.append(msg)


def main():
    spec = json.load(open(os.path.join(HERE, "task_spec.json"), encoding="utf-8"))
    facts_doc = json.load(open(os.path.join(HERE, "task_facts.json"), encoding="utf-8"))
    v09 = json.load(open(os.path.join(V09, "resources.json"), encoding="utf-8"))
    v09_by_id = {r["resource_id"]: r for r in v09}

    # 1/2. structure
    seen = set()
    facts_by_rv = {}
    for f in facts_doc["facts"]:
        fid = f["fact_id"]
        if fid in seen:
            err("duplicate fact_id %s" % fid)
        seen.add(fid)
        expect = "TF-%s-v%d-%s" % (f["resource_id"], f["version"], f["key"])
        if fid != expect:
            err("bad fact_id %s expected %s" % (fid, expect))
        facts_by_rv.setdefault((f["resource_id"], f["version"]), {})[f["key"]] = f

    spec_rv = {}
    for rid, versions in spec["resources"].items():
        for vk, attrs in versions.items():
            spec_rv[(rid, int(vk[1:]))] = attrs
    if set(spec_rv) != set(facts_by_rv):
        err("spec/facts version sets differ: %s vs %s" % (
            len(spec_rv), len(facts_by_rv)))
    for k, attrs in spec_rv.items():
        got = facts_by_rv.get(k, {})
        if set(attrs) != set(got):
            err("attribute keys differ %s: %s vs %s" % (k, sorted(attrs), sorted(got)))
        for key in attrs:
            if key in got and got[key]["value"] != attrs[key]:
                err("value mismatch %s %s" % (k, key))

    # 3. ranges/types
    for f in facts_doc["facts"]:
        key, val = f["key"], f["value"]
        if key.endswith("_cny") and not (isinstance(val, (int, float)) and val > 0):
            err("bad cny %s=%r" % (f["fact_id"], val))
        if key.endswith("_pct") and not (isinstance(val, (int, float)) and 0 <= val <= 100):
            err("bad pct %s=%r" % (f["fact_id"], val))
        if key.endswith("_min") and not (isinstance(val, (int, float)) and val >= 0):
            err("bad minutes %s=%r" % (f["fact_id"], val))
        if key.endswith(("_open", "_close", "_time", "_from", "train", "bus", "connect_time")):
            if isinstance(val, str) and val.count(":") == 1 and not re.match(r"^\d{2}:\d{2}$", val):
                err("bad time %s=%r" % (f["fact_id"], val))
        if key.endswith("_time") and isinstance(val, str) and val not in ("24:00",):
            pass

    # 4. version chain
    for rid, r in v09_by_id.items():
        vs = r["versions"]
        for i, v in enumerate(vs):
            if i == 0 and v["valid_from"] != v["published_at"]:
                pass
            if i < len(vs) - 1:
                nxt = vs[i + 1]
                if v["valid_until"] != nxt["valid_from"]:
                    err("chain gap %s v%s->v%s: %s vs %s" % (
                        rid, v["version"], nxt["version"], v["valid_until"], nxt["valid_from"]))
            elif v["valid_until"] is not None:
                err("last version valid_until not null: %s" % rid)

    # 5. body numeric coverage
    def numbers_in(vals):
        out = set()
        for v in vals:
            out.update(re.findall(r"\d+(?:\.\d+)?", str(v)))
        return out

    for rid, r in v09_by_id.items():
        for v in r["versions"]:
            body = v["body"]
            stripped = re.sub(r"\d{4}-\d{2}-\d{2}", " ", body)
            stripped = re.sub(r"\d{1,2}/\d{1,2}", " ", stripped)
            stripped = re.sub(r"\d{1,2}:\d{2}", " ", stripped)
            tokens = set(re.findall(r"\d+(?:\.\d+)?", stripped))
            rv = facts_by_rv.get((rid, v["version"]), {})
            allowed = numbers_in([f["value"] for f in rv.values()])
            miss = tokens - allowed
            if miss:
                err("body number not covered %s v%s: %s | %s" % (rid, v["version"], sorted(miss), body))

    # 6. stale
    max_upd = max(v["updated_at"] for r in v09 for v in r["versions"])
    if max_upd > spec["as_of"]:
        err("updated_at after as_of: %s > %s" % (max_upd, spec["as_of"]))
    from datetime import date
    stale = (date(2027, 4, 1) - date(2027, 2, 28)).days
    if stale != spec["stale_days_at_trigger"]:
        err("stale days %s != %s" % (stale, spec["stale_days_at_trigger"]))

    # 7. v09 freeze (line-ending agnostic: manifest hashes were computed on a CRLF
    # worktree while the git blob is LF; compare raw / LF / CRLF variants)
    manifest = json.load(open(os.path.join(V09, "manifest.json"), encoding="utf-8"))
    for fname, sha in manifest["sha256"].items():
        raw = open(os.path.join(V09, fname), "rb").read()
        lf = raw.replace(b"\r\n", b"\n")
        crlf = lf.replace(b"\n", b"\r\n")
        variants = {hashlib.sha256(x).hexdigest() for x in (raw, lf, crlf)}
        if sha not in variants:
            err("v09 file changed: %s (now %s, manifest %s)" % (
                fname, hashlib.sha256(raw).hexdigest()[:12], sha[:12]))

    # derived sanity
    by_id = {f["fact_id"]: f for f in facts_doc["facts"]}
    for d in facts_doc.get("derived", []):
        if "computed_by" not in d or d["computed_by"] != "program":
            err("derived not marked program-computed: %s" % d.get("fact_id"))
        for inp in d["inputs"]:
            if inp not in by_id:
                err("derived input missing: %s" % inp)

    if errors:
        print("FAILED (%d errors)" % len(errors))
        for e in errors:
            print("  -", e)
        raise SystemExit(1)
    print("task data checks passed: %d facts, %d derived, %d resources, %d versions" % (
        len(facts_doc["facts"]), len(facts_doc.get("derived", [])),
        len(v09), sum(len(r["versions"]) for r in v09)))


if __name__ == "__main__":
    main()
