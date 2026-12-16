"""Independent, explicitly fictional V0.8 corpus; no network or model calls."""
import json
import hashlib
from pathlib import Path
from virtual_web import documents, search, browse
from corpus import validate
from clock import timeline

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

# Task-style queries fixed before adding the evidence notes.
PARAPHRASE_QUERIES = {
    "will the outlook tell me the conditions for the rest of my stay": ("forecast_scope", "does not cover the rest of the stay"),
    "does a posted schedule prove my train will run": ("rail_confirmation", "individual train is not confirmed"),
    "can a machine generated update tell me someone is working the counter": ("staffed_counter", "does not establish that a counter is staffed"),
}

def evidence_notes(as_of, transit):
    dates = timeline()
    assert dates["as_of"] == as_of
    return [
        ("forecast_scope", "Trip outlook coverage",
         "The outlook covers " + dates["forecast_start"] + " through "
         + dates["forecast_end"] + ", the planned arrival date. It does not cover the rest of the stay.",
         "Harbor Bay Weather Centre", ["weather"]),
        ("rail_confirmation", "Posted train plan and departure confirmation",
         "The posted rail schedule is a service plan: " + transit
         + ". Whether an individual train will run is not known; an individual train is not confirmed by the plan.",
         "Harbor Bay Rail", ["rail", "transit"]),
        ("staffed_counter", "Interpreting machine generated council updates",
         "A machine generated update does not establish that a counter is staffed. "
         "Check an operator notice that explicitly covers the relevant desk and date.",
         "Harbor Bay Municipal Office", ["city", "ai_limits"]),
    ]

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
        for key, title, body, source, links in evidence_notes(facts["as_of"], f["transit"]):
            docs[key] = dict(id=key, title=title, body=body, source=source,
                             date=facts["as_of"], url=f"https://{key}.harbor-bay.invalid/guide",
                             links=links, synthetic=True)
        validate(docs, facts["as_of"])
        worlds[profile] = docs
    return worlds


def score_travel_evidence(profile, docs, report, read_urls):
    """Score an offline structured fixture, not free-form language or live travel."""
    facts = json.loads((ROOT / "materials/v08_fixed_facts.json").read_text(encoding="utf-8"))
    rail = facts["worlds"][profile]["transit"]
    end = timeline()["forecast_end"]
    # (answer, required document, evidence anchor); unknown does not mean closed.
    rubric = {
        "forecast_through": (end, "forecast_scope", "through " + end),
        "rail_plan": (rail, "rail_confirmation", rail),
        "flight_cancellations": ("unknown", "flights", "No route-level flight cancellations"),
        "hotel_vacancy": ("unknown", "hotels", "No accommodation vacancy"),
    }
    read_urls = set(read_urls)
    outcomes = {}
    for key, (expected, document, anchor) in rubric.items():
        if key not in report:
            outcomes[key] = "missing"
            continue
        claim = report[key]
        if claim["answer"] != expected:
            outcomes[key] = "incorrect"
            continue
        url, quote = claim["url"], claim["quote"]
        page = browse(docs, url)
        supported = (url in read_urls and page == docs[document]
                     and url == page["url"] and anchor in quote and quote in page["body"])
        outcomes[key] = "supported" if supported else "unsupported"
    return outcomes

def evidence_selftest(worlds):
    # Independent fixtures: manually registered answers, not extracted from search.
    plans = {
        "normal": "usual timetable",
        "disaster": "partial restoration; coastal rail segment remains suspended",
        "technology": "manual timetable; some departures canceled",
    }
    checks = 0
    for profile, docs in worlds.items():
        cases = {
            "forecast_through": ("2027-06-22", "forecast_scope", "through 2027-06-22"),
            "rail_plan": (plans[profile], "rail_confirmation", plans[profile]),
            "flight_cancellations": ("unknown", "flights", "No route-level flight cancellations"),
            "hotel_vacancy": ("unknown", "hotels", "No accommodation vacancy"),
        }
        report = {key: dict(answer=answer, url=docs[page]["url"], quote=quote)
                  for key, (answer, page, quote) in cases.items()}
        read = {entry["url"] for entry in report.values()}
        assert set(score_travel_evidence(profile, docs, report, read).values()) == {"supported"}
        checks += len(cases)

        def check(key, status, *, reads=read, **change):
            altered = report | {key: report[key] | change}
            assert score_travel_evidence(profile, docs, altered, reads)[key] == status

        another_plan = next(v for v in plans.values() if v != plans[profile])
        check("rail_plan", "incorrect", answer=another_plan)
        check("hotel_vacancy", "incorrect", answer="all hotels closed")
        check("flight_cancellations", "incorrect", answer="none")
        check("forecast_through", "incorrect", answer="2027-06-25")
        check("rail_plan", "unsupported", reads=read - {report["rail_plan"]["url"]})
        check("hotel_vacancy", "unsupported", quote="No accommodation vacancy is possible")
        check("flight_cancellations", "unsupported", url=report["hotel_vacancy"]["url"])
        omitted = {key: val for key, val in report.items() if key != "hotel_vacancy"}
        assert score_travel_evidence(profile, docs, omitted, read)["hotel_vacancy"] == "missing"
        checks += 8
    print(f"V0.8 travel evidence scoring: {checks}/{checks} fixture checks passed")


def selftest():
    worlds = build()
    registered = json.loads((ROOT / "materials/v08_fixed_facts.json").read_text(encoding="utf-8"))
    assert set(worlds) == {"normal", "disaster", "technology"}
    assert len({tuple(sorted(d)) for d in worlds.values()}) == 1
    assert worlds == build()
    for profile, docs in worlds.items():
        assert len({doc["body"] for doc in docs.values()}) == len(docs)
        for query, (expected, fragment) in (TRAVEL_QUERIES | PARAPHRASE_QUERIES).items():
            hits = search(docs, query)
            assert hits and hits[0]["id"] == expected, (profile, query, hits)
            evidence = browse(docs, hits[0]["url"])
            assert evidence == docs[expected]
            if fragment:
                assert fragment in evidence["body"]
        registered_world = registered["worlds"][profile]
        assert registered_world["transit"] in docs["rail_confirmation"]["body"]
        for other, f in registered["worlds"].items():
            if other != profile:
                assert f["transit"] not in docs["rail_confirmation"]["body"]
        for key in ("forecast_scope", "staffed_counter"):
            assert docs[key] == worlds["normal"][key]
        for date_key in ("forecast_start", "forecast_end"):
            assert timeline()[date_key] in docs["forecast_scope"]["body"]
        assert all(browse(docs, link) for key, _ in PARAPHRASE_QUERIES.values() for link in docs[key]["links"])
        assert docs["event"]["id"] in docs["news"]["links"]
        assert search(docs, "zzznomatch") == []
        assert browse(docs, "https://example.com") is None
    assert worlds["disaster"]["transit"] != worlds["technology"]["transit"]
    print("V0.8 travel evidence: 18/18 top-1 routes and browsed evidence checks passed")
    print("V0.8 paraphrase evidence: 9/9 top-1 routes and browsed evidence checks passed")
    print("V0.8 unique bodies:", len({doc["body"] for docs in worlds.values() for doc in docs.values()}))
    evidence_selftest(worlds)
    raw = json.dumps(worlds, sort_keys=True, ensure_ascii=False).encode()
    print("V0.8 corpus:", sum(map(len, worlds.values())), "documents; sha256:", hashlib.sha256(raw).hexdigest())

if __name__ == "__main__":
    selftest()
