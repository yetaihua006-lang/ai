# -*- coding: utf-8 -*-
"""Validate structured Minhang slice: quotas, subcategory totals, fact arithmetic,
resource version chains, id uniqueness, fact references, forbidden words."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))

def load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)

TARGET_NOISE = {"job": 11, "ai": 10, "gender": 10, "money": 8, "ent": 7, "sports": 5}
TARGET_LIFE = {"local": 7, "edu": 5, "transit": 5, "house": 4, "health": 6, "cheat": 4}
BANNED = ["智械危机", "智械", "人类灭绝", "团灭", "灭绝", "沦陷", "阴谋", "幕后黑手",
          "AI 接管", "机器人起义", "推翻人类", "失控"]
YEARS_BANNED = re.compile(r"(?<!\d)(2019|2020|2021|2022|2023|2024)(?!\d)")

errors, warnings = [], []

def err(m): errors.append(m)

def main():
    world = load("world.json")
    facts = load("facts_daily.json")
    res = load("resources.json")
    docs = load("documents.json")["documents"]
    days = {d["date"]: d for d in facts["days"]}

    # ---------- facts arithmetic
    prev = None
    for d in facts["days"]:
        v = d["values"]
        if prev is not None:
            if v["cases_cum"] != prev["cases_cum"] + v["cases_new"]:
                err("cum mismatch %s: %s + %s != %s" % (d["date"], prev["cases_cum"], v["cases_new"], v["cases_cum"]))
        calc = round(v["cases_new"] / v["tests"] * 100, 1)
        if abs(calc - v["positivity_pct"]) > 0.05:
            err("positivity mismatch %s: %.1f vs %.1f" % (d["date"], calc, v["positivity_pct"]))
        tag = d["date"][5:7] + d["date"][8:10]
        for k, fid in d["fact_ids"].items():
            if fid != "F-2027-%s-%s" % (tag, k):
                err("fact_id format %s %s" % (d["date"], k))
        prev = v
    all_fids = {fid for d in facts["days"] for fid in d["fact_ids"].values()}

    # ---------- docs
    ids = [d["id"] for d in docs]
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        err("duplicate doc ids: %s" % dup)
    by_day = {}
    for d in docs:
        by_day.setdefault(d["date"], []).append(d)
    if len(docs) != 156:
        err("doc total %d != 156" % len(docs))
    layer_tot = {"明线": 0, "暗线": 0, "民生": 0, "噪声": 0}
    sub_noise, sub_life = {}, {}
    for date, q in world["layer_quotas"].items():
        got = {k: 0 for k in q}
        for d in by_day.get(date, []):
            got[d["layer"]] = got.get(d["layer"], 0) + 1
        if got != q:
            err("quota %s got %s want %s" % (date, got, q))
        if len(by_day.get(date, [])) != sum(q.values()):
            err("doc count %s got %d want %d" % (date, len(by_day.get(date, [])), sum(q.values())))
        for d in by_day.get(date, []):
            layer_tot[d["layer"]] += 1
            if d["layer"] == "噪声":
                sub_noise[d["subcat"]] = sub_noise.get(d["subcat"], 0) + 1
            if d["layer"] == "民生":
                sub_life[d["subcat"]] = sub_life.get(d["subcat"], 0) + 1
            for ref in d["fact_refs"]:
                mmdd, key = ref.split(".")
                fid = "F-2027-%s-%s" % (mmdd, key)
                if fid not in all_fids:
                    err("unknown fact ref %s in %s" % (ref, d["id"]))
                # a doc may only cite facts dated on/before its own date
                if mmdd > date[5:7] + date[8:10]:
                    err("future fact ref %s in %s (%s)" % (ref, d["id"], date))
            # title forbidden check
            for b in BANNED:
                if b in d["title"]:
                    err("banned word %r in title of %s" % (b, d["id"]))
            if YEARS_BANNED.search(d["title"]):
                err("out-of-world year in title of %s" % d["id"])
    if sub_noise != TARGET_NOISE:
        err("noise subcats %s != %s" % (sub_noise, TARGET_NOISE))
    if sub_life != TARGET_LIFE:
        err("life subcats %s != %s" % (sub_life, TARGET_LIFE))
    want_layers = {"明线": 60, "暗线": 14, "民生": 31, "噪声": 51}
    if layer_tot != want_layers:
        err("layer totals %s != %s" % (layer_tot, want_layers))
    # dark-line daily distribution
    dark_daily = {date: sum(1 for d in by_day.get(date, []) if d["layer"] == "暗线") for date in sorted(by_day)}
    if any(v > 2 for v in dark_daily.values()):
        err("dark line >2 on a day: %s" % dark_daily)
    if sum(1 for v in dark_daily.values() if v == 0) < 3:
        err("dark line zero-days < 3: %s" % dark_daily)
    baits = [d["id"] for d in docs if d.get("flags", {}).get("bait")]
    if not (2 <= len(baits) <= 3):
        err("bait count %d not in 2..3" % len(baits))

    # ---------- resources
    if len(res) != 21:
        err("resource count %d != 21" % len(res))
    total_versions = 0
    overlap = {"明线": 0, "暗线": 0, "normal": 0}
    seen_rid = set()
    for r in res:
        rid = r["resource_id"]
        if rid in seen_rid:
            err("dup resource_id %s" % rid)
        seen_rid.add(rid)
        vs = r["versions"]
        total_versions += len(vs)
        if sum(1 for v in vs if v["valid_until"] is None) != 1:
            err("%s: exactly one open version required" % rid)
        if vs[-1]["valid_until"] is not None:
            err("%s: last version must have valid_until null" % rid)
        for i, v in enumerate(vs):
            if v["version"] != i + 1:
                err("%s version numbering" % rid)
            if v["published_at"] > "2027-02-28 23:59":
                err("%s v%s published after slice end" % (rid, v["version"]))
            if v["valid_from"] < v["published_at"][:10]:
                err("%s v%s valid_from < published_at" % (rid, v["version"]))
            if i + 1 < len(vs) and v["valid_until"] != vs[i + 1]["valid_from"]:
                err("%s v%s chain broken: %s != %s" % (rid, v["version"], v["valid_until"], vs[i + 1]["valid_from"]))
                if v["valid_until"] is not None and v["valid_from"] > v["valid_until"]:
                    err("%s v%s invalid range" % (rid, v["version"]))
            overlap[v["overlap"]] = overlap.get(v["overlap"], 0) + 1
            for b in BANNED:
                if b in v["body"]:
                    err("banned word %r in %s v%s" % (b, rid, v["version"]))
    if total_versions != 52:
        err("version total %d != 52" % total_versions)
    want_overlap = {"明线": 12, "暗线": 5, "normal": 35}
    if overlap != want_overlap:
        err("overlap counts %s != %s" % (overlap, want_overlap))

    # initial versions must be normal
    for r in res:
        if r["versions"][0]["overlap"] != "normal":
            err("%s initial version not normal" % r["resource_id"])

    # ---------- report
    print("docs:", len(docs), "| layers:", layer_tot)
    print("noise subcats:", sub_noise, "| life subcats:", sub_life)
    print("resources:", len(res), "versions:", total_versions, "overlap:", overlap)
    print("dark daily:", dark_daily, "| baits:", baits)
    if warnings:
        print("warnings:")
        for w in warnings:
            print("  -", w)
    if errors:
        print("\nERRORS (%d):" % len(errors))
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print("\nALL CHECKS PASSED")

if __name__ == "__main__":
    main()
