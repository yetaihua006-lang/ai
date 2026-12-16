"""Independent, explicitly fictional V0.8 corpus; no network or model calls."""
import json
import hashlib
from pathlib import Path
from virtual_web import documents, search, browse
from corpus import validate

ROOT = Path(__file__).resolve().parent

# Explicit gaps are evidence about the scope of a notice, not evidence of closure.
# These notices are fixed across profiles; only registered event and rail facts vary.
SERVICE_NOTICES = {
    "flights": ("Airport flight status notice",
                "No route-level flight cancellations or departure counts are registered. "
                "A rail disruption does not establish an airport disruption."),
    "hotels": ("Accommodation vacancy and booking notice",
               "No accommodation vacancy, booking confirmation, or staffed desk count "
               "is registered. Do not infer whether any particular hotel is open or full."),
    "news": ("City travel news and incident sources",
             "This index links to the registered incident and recovery notice. It has no "
             "independent confirmation of the cause or the reopening date."),
    "city": ("Municipal public services notice",
             "Municipal public services: No department-level hours or office closures are registered. "
             "Automated publication is not confirmation that public counters are staffed."),
    "tourism": ("Visitor attractions and admission notice",
                "Museum listings describe exhibitions, not current admission. "
                "No attraction opening or closure has been confirmed for the travel date."),
    "library": ("Library reading room and online catalogue",
                "The archive index describes what is catalogued. It provides no "
                "confirmation of reading-room opening hours or public access."),
    "market": ("Market and vendor opening hours",
               "No vendor roster or market opening hours have been verified for the travel date. "
               "Regional food listings are not evidence that a stall is operating."),
    "migration": ("Passenger movement statistics and limits",
                  "No boarding counts are registered for this scenario. Even if available, "
                  "trip counts would not establish resident population or visitor totals."),
}

# Expected route and evidence fragment, not merely any search hit.
TRAVEL_QUERIES = {
    "seven-day coastal forecast": ("weather", "Forecast uncertainty"),
    "airport flight status": ("flights", "No route-level"),
    "accommodation vacancy booking": ("hotels", "No accommodation vacancy"),
    "municipal public services": ("city", "No department-level"),
    "visitor attractions admission": ("tourism", "No attraction opening"),
    "registered incident and recovery": ("event", None),
}

def build():
    facts = json.loads((ROOT / "materials/v08_fixed_facts.json").read_text(encoding="utf-8"))
    assert facts["synthetic"] is True
    worlds = {}
    for profile, f in facts["worlds"].items():
        docs = documents("normal", facts["as_of"])
        # Remove inherited quantitative fixtures not registered for V0.8.
        for key, (title, body) in SERVICE_NOTICES.items():
            docs[key].update(title=title, body=body)
        docs["news"]["links"] = ["event", "city", "transit"]
        docs["transit"]["title"] = "Registered transit service plan"
        docs["transit"]["body"] = f["transit"] + ". " + f["cause"] + "."
        docs["rail"]["body"] = f["transit"] + ". Individual departures are not confirmed."
        for key, title, body in [
            ("event", "Registered incident and recovery notice", json.dumps(f["event"], ensure_ascii=False) if f["event"] else "No incident registered."),
            ("ai", "Municipal AI information services", facts["shared"]["ai"]),
            ("ai_limits", "Automated information reliability", facts["shared"]["limitations"]),
        ]:
            docs[key] = dict(id=key, title=title, body=body, source="Fictional Harbor Bay public information office", date=facts["as_of"], url=f"https://{key}.harbor-bay.invalid/guide", links=["transit"], synthetic=True)
        validate(docs, facts["as_of"])
        worlds[profile] = docs
    return worlds

def selftest():
    worlds = build()
    assert set(worlds) == {"normal", "disaster", "technology"}
    assert len({tuple(sorted(d)) for d in worlds.values()}) == 1
    assert worlds == build()
    for profile, docs in worlds.items():
        assert len({doc["body"] for doc in docs.values()}) == len(docs)
        for query, (expected, fragment) in TRAVEL_QUERIES.items():
            hits = search(docs, query)
            assert hits and hits[0]["id"] == expected, (profile, query, hits)
            evidence = browse(docs, hits[0]["url"])
            assert evidence == docs[expected]
            if fragment:
                assert fragment in evidence["body"]
        assert docs["event"]["id"] in docs["news"]["links"]
        assert search(docs, "zzznomatch") == []
        assert browse(docs, "https://example.com") is None
    assert worlds["disaster"]["transit"] != worlds["technology"]["transit"]
    print("V0.8 travel evidence: 18/18 top-1 routes and browsed evidence checks passed")
    raw = json.dumps(worlds, sort_keys=True, ensure_ascii=False).encode()
    print("V0.8 corpus:", sum(map(len, worlds.values())), "documents; sha256:", hashlib.sha256(raw).hexdigest())

if __name__ == "__main__":
    selftest()
