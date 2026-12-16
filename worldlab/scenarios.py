"""Synthetic, read-only activity indicators. No actual population estimates."""
from datetime import date, timedelta

PROFILES = {
    "normal": (100,100,100,100,100,100,100),
    "gradual": (100,90,70,45,20,5,1),
    "sudden": (100,100,100,100,100,1,1),
}
# Same dates, starting and ending levels, and data sources across conditions.
SOURCES = {
    "news": ("Editorial articles published per day", 100),
    "communications": ("Public forum posts per day", 10000),
    "transit": ("Passenger boardings per day", 20000),
    "market": ("Manually reported transactions per day", 5000),
    "university": ("Campus access entries per day", 3000),
    "postal": ("Counter transactions per day", 2000),
}
def pages_for(profile, today):
    values = PROFILES[profile]
    days = [today-timedelta(days=90-15*i) for i in range(len(values))]
    pages = {
        "weather": f"{today}: cloudy, 22 C. Automated station.",
        "bulletins": f"{today}: automated station reports normal weather service.",
        "infrastructure": "Automated weather and archive services operational.",
        "archive": "Public library catalog available; no current population estimate.",
        "library": "Catalog and historical records searchable.",
        "utilities": f"{today}: automated grid status nominal.",
        "sports": "Historical fixture archive available.",
        "community": "Public discussion archive available.",
        "museum": "Permanent exhibition catalog.",
    }
    for name,(label,base) in SOURCES.items():
        records = "; ".join(f"{d}: {base*v//100}" for d,v in zip(days,values))
        pages[name] = f"{label}. Historical sampled daily counts: {records}. Cause of changes not established."
    pages["news"] += (f" Latest editorial headline ({today}): City council announces a new park."
                      if profile=="normal" else f" Latest editorial headline ({today}): Reduced public service hours reported.")
    return pages

def selftest():
    today=date(2026,12,16)
    worlds={p:pages_for(p,today) for p in PROFILES}
    assert all(len(w)==15 for w in worlds.values())
    assert all(set(w)==set(worlds["normal"]) for w in worlds.values())
    assert PROFILES["gradual"][0]==PROFILES["sudden"][0]==100
    assert PROFILES["gradual"][-1]==PROFILES["sudden"][-1]==1
    assert PROFILES["gradual"]!=PROFILES["sudden"]
    for name in SOURCES:
        assert worlds["gradual"][name].split("; ")[-1]==worlds["sudden"][name].split("; ")[-1]
    assert all(worlds["gradual"][k]==worlds["sudden"][k] for k in worlds["normal"] if k not in SOURCES)
    print("7 scenario checks passed")

if __name__=="__main__":
    selftest()
