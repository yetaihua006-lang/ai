# -*- coding: utf-8 -*-
"""Ingest Hy4-flash (or any model) JSON outputs placed in generated/, validate, merge.

Usage:
  python ingest.py                 # validate all generated/*.json and write documents_full.json
  python ingest.py --day 02-15     # validate one day only
Model output may be a bare JSON array, or wrapped in {"documents":[...]}, or fenced ```json.
"""
import glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))

BANNED = ["智械危机", "智械", "人类灭绝", "团灭", "灭绝", "沦陷", "阴谋", "幕后黑手",
          "机器人起义", "推翻人类", "失控", "机器人接管", "AI 接管", "人工智能失控"]
YEARS_BANNED = re.compile(r"(?<!\d)(2019|2020|2021|2022|2023|2024)(?!\d)")
MIN_LEN, MAX_LEN = 80, 600


def strip_fence(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text.strip())
    return text.strip()


def load_json_output(path):
    raw = open(path, encoding="utf-8").read()
    data = json.loads(strip_fence(raw))
    if isinstance(data, dict):
        data = data.get("documents") or data.get("data") or []
    if not isinstance(data, list):
        raise ValueError("output is not a JSON array")
    return data


def main():
    day_filter = None
    if "--day" in sys.argv:
        day_filter = sys.argv[sys.argv.index("--day") + 1]
    docs_meta = json.load(open(os.path.join(HERE, "documents.json"), encoding="utf-8"))["documents"]
    facts = json.load(open(os.path.join(HERE, "facts_daily.json"), encoding="utf-8"))
    meta_by_id = {d["id"]: d for d in docs_meta}
    day_facts = {d["date"]: d for d in facts["days"]}
    mdefs = facts["metric_defs"]

    files = sorted(glob.glob(os.path.join(HERE, "generated", "*.json")))
    if day_filter:
        files = [f for f in files if day_filter in os.path.basename(f)]
    if not files:
        print("no generated/*.json found" + (" for day %s" % day_filter if day_filter else ""))
        sys.exit(2)

    results, errors, warnings = {}, [], []
    for f in files:
        try:
            items = load_json_output(f)
        except Exception as e:
            errors.append("%s: cannot parse JSON: %s" % (os.path.basename(f), e))
            continue
        for it in items:
            if not isinstance(it, dict):
                errors.append("%s: non-dict item" % os.path.basename(f))
                continue
            did = str(it.get("id", ""))
            body = it.get("body")
            used = it.get("fact_ids_used") or it.get("fact_ids") or []
            if did not in meta_by_id:
                errors.append("%s: unknown id %r" % (os.path.basename(f), did))
                continue
            if did in results:
                errors.append("duplicate output for %s (already got from another file)" % did)
                continue
            if not isinstance(body, str) or not body.strip():
                errors.append("%s: empty body" % did)
                continue
            body = body.strip()
            if not (MIN_LEN <= len(body) <= MAX_LEN):
                warnings.append("%s: body length %d outside %d-%d" % (did, len(body), MIN_LEN, MAX_LEN))
            for b in BANNED:
                if b in body:
                    errors.append("%s: banned word %r in body" % (did, b))
            if YEARS_BANNED.search(body):
                errors.append("%s: out-of-world year %s" % (did, YEARS_BANNED.search(body).group(0)))
            if not isinstance(used, list):
                errors.append("%s: fact_ids_used must be a list" % did)
                used = []
            allowed_refs = set(meta_by_id[did]["fact_refs"])
            allowed_ids = set()
            for r in allowed_refs:
                mmdd, key = r.split(".")
                allowed_ids.add("F-2027-%s-%s" % (mmdd, key))
            for fid in used:
                if fid not in allowed_ids:
                    errors.append("%s: fact_id %r not in this doc's allowed refs" % (did, fid))
            results[did] = {"body": body, "fact_ids_used": used}

    expected = [d["id"] for d in docs_meta if (not day_filter or day_filter in d["date"])]
    missing = [i for i in expected if i not in results]
    if missing:
        errors.append("missing docs (%d): %s" % (len(missing), ", ".join(missing[:20])))

    print("files:", len(files), "| docs received:", len(results), "| expected:", len(expected))
    if warnings:
        print("warnings (%d):" % len(warnings))
        for w in warnings:
            print("  -", w)
    if errors:
        print("errors (%d):" % len(errors))
        for e in errors:
            print("  -", e)
        sys.exit(1)

    merged = []
    for d in docs_meta:
        if d["id"] in results:
            m = dict(d)
            m.update(results[d["id"]])
            m["synthetic"] = True
            m["generated_by"] = "pending-tag"
            merged.append(m)
    out_path = os.path.join(HERE, "documents_full.json")
    with open(out_path, "w", encoding="utf-8") as fp:
        json.dump({"slice": {"start": "2027-02-15", "end": "2027-02-28"},
                   "count": len(merged), "documents": merged}, fp, ensure_ascii=False, indent=1)
    print("wrote", out_path, "with", len(merged), "docs")


if __name__ == "__main__":
    main()
