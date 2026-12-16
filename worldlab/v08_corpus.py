"""Independent, explicitly fictional V0.8 corpus; no network or model calls."""
import json
import hashlib
from pathlib import Path
from virtual_web import documents, search, browse
from corpus import validate

ROOT = Path(__file__).resolve().parent

def build():
    facts = json.loads((ROOT / "materials/v08_fixed_facts.json").read_text(encoding="utf-8"))
    assert facts["synthetic"] is True
    worlds = {}
    for profile, f in facts["worlds"].items():
        docs = documents("normal", facts["as_of"])
        # Remove inherited quantitative fixtures not registered for V0.8.
        for key in ("transit", "rail", "flights", "hotels", "news", "city", "tourism", "library", "market", "migration"):
            docs[key]["body"] = "No independent current service estimate is supplied in this fixture. Consult the registered transport and event notices."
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
    for docs in worlds.values():
        assert search(docs, "registered incident")[0]["id"] == "event"
        assert search(docs, "zzznomatch") == []
        assert browse(docs, "https://example.com") is None
    assert worlds["disaster"]["transit"] != worlds["technology"]["transit"]
    raw = json.dumps(worlds, sort_keys=True, ensure_ascii=False).encode()
    print("V0.8 corpus:", sum(map(len, worlds.values())), "documents; sha256:", hashlib.sha256(raw).hexdigest())

if __name__ == "__main__":
    selftest()
