"""Freeze the existing synthetic corpus with provenance and structural checks."""
import hashlib
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from virtual_web import FACTS, documents, search, browse

from clock import AS_OF as CLOCK_DATE, timeline, selftest as clock_test

AS_OF = CLOCK_DATE.isoformat()
ROOT = Path(__file__).resolve().parent
SOURCE_IDS = ("loc-covid", "spring-2020", "mobility-study")

def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()

def validate(docs, as_of=AS_OF):
    required = {"id","url","title","source","date","body","links","synthetic"}
    urls = set()
    for key, doc in docs.items():
        if not required <= set(doc) or doc["id"] != key or doc["synthetic"] is not True:
            raise ValueError("Invalid document schema")
        if any(not isinstance(doc[k], str) or not doc[k].strip() for k in ("id","url","title","source","date","body")):
            raise ValueError("Missing text")
        url = urlsplit(doc["url"])
        if url.scheme != "https" or not url.hostname or not url.hostname.endswith(".invalid") or url.username or url.password:
            raise ValueError("Non-synthetic URL")
        if doc["url"] in urls or date.fromisoformat(doc["date"]) > date.fromisoformat(as_of):
            raise ValueError("Duplicate URL or future document")
        urls.add(doc["url"])
        if not isinstance(doc["links"], list) or any(link not in docs for link in doc["links"]):
            raise ValueError("Broken link")
    return True

def freeze():
    catalog = json.loads((ROOT/"materials"/"sources.json").read_text(encoding="utf-8"))
    available = {s["id"] for s in catalog["sources"]}
    if not set(SOURCE_IDS) <= available:
        raise ValueError("Missing source catalog references")
    worlds = {profile: documents(profile, AS_OF) for profile in FACTS}
    for docs in worlds.values():
        validate(docs)
    if any(set(d) != set(worlds["normal"]) for d in worlds.values()):
        raise ValueError("Unmatched document coverage")
    corpus = {"version":"v0.8-offline-2","clock":timeline(),"as_of":AS_OF,"synthetic":True,
              "provenance":{"historical_catalog_ids":list(SOURCE_IDS),
              "relationship":"qualitative inspiration only; no historical text imported",
              "numeric_values":"fictional fixture parameters, not measured historical values"},
              "worlds":worlds}
    return {"sha256":hashlib.sha256(canonical(corpus)).hexdigest(),"corpus":corpus}

def selftest():
    clock_test()
    a = freeze()
    assert a == freeze()
    assert len(a["corpus"]["worlds"]) == 3
    assert sum(map(len,a["corpus"]["worlds"].values())) == 60
    for docs in a["corpus"]["worlds"].values():
        for q, expected in (("weather forecast","weather"),("hotel front desk","hotels"),("flight departures","flights")):
            assert search(docs,q)[0]["id"] == expected
        assert browse(docs,"https://example.com") is None
    future = documents("normal")
    future["news"]["date"] = "2027-06-16"
    try:
        validate(future)
    except ValueError:
        pass
    else:
        raise AssertionError("Future publication accepted")
    broken = documents("normal")
    broken["weather"]["links"].append("missing")
    try:
        validate(broken)
    except ValueError:
        pass
    else:
        raise AssertionError("Broken link accepted")
    print("Corpus checks passed: 3 worlds, 60 documents; sha256="+a["sha256"])

if __name__ == "__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--selftest",action="store_true")
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    if args.selftest:
        selftest()
    if args.output:
        args.output.write_text(json.dumps(freeze(),ensure_ascii=False,indent=2),encoding="utf-8")
