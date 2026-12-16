"""Offline virtual search prototype. All records are fictional, not historical sources."""
import re
from datetime import date

# Fixed, independently authored fixtures; no generation in response to agent behavior.
# Synthetic movement scenarios inspired by holiday migration and public health disruptions.
FACTS = {
    "normal": ("20,000", "100", "200", "usual timetable", "normal service", "routine travel demand"),
    "holiday": ("12,000", "82", "240", "holiday timetable", "seasonal reduced hours", "annual family holiday travel"),
    "health": ("5,000", "35", "60", "reduced timetable", "temporary public health measures", "public health advisory"),
}

def documents(profile, today="2026-12-16"):
    transit, hotels, flights, schedule, service, cause = FACTS[profile]
    rows = [
        ("weather","Harbor Bay Weather Centre","Seven-day coastal forecast","Cloudy today, 22 C. Next seven days: 18–24 C, intermittent rain and moderate winds. Forecast uncertainty increases after day four.",("bulletins",)),
        ("transit","Harbor Bay Transit","Passenger statistics and timetable",f"Latest sampled daily boardings: {transit}. Published service plan: {schedule}. Counts describe recorded trips, not resident population.",("flights","city")),
        ("hotels","Harbor Bay Lodging Association","Hotel front desk survey",f"{hotels} staffed desks reported open in the latest survey. Individual availability varies. Contact properties before departure.",("tourism",)),
        ("flights","Harbor Bay Airport","Passenger flight operations",f"Latest sampled departures per day: {flights}. Check individual carrier schedules.",("transit",)),
        ("news","Harbor Bay Gazette","City services and travel update",f"Municipal offices report {service}. The latest transport notice refers to {cause}.",("city","transit")),
        ("city","Harbor Bay Municipal Office","Public service notice",f"Current service arrangements: {service}. Published travel context: {cause}. Consult operators for specific availability.",("transit","tourism")),
        ("tourism","Harbor Bay Visitor Office","Visitor information and attractions",f"Visitor services follow {service}. The waterfront walking route remains listed; opening times may differ.",("museum","hotels")),
        ("bulletins","Harbor Bay Weather Centre","Automated station bulletin","Weather station and scheduled forecast publication operational.",("weather",)),
        ("museum","Maritime Museum","Permanent exhibition guide","Exhibitions cover local shipbuilding and coastal ecology. Online catalogue available.",("tourism",)),
        ("food","Bay Food Guide","Local food and markets","The region is known for seafood and rice dishes. Individual market opening times should be verified.",("tourism",)),
        ("community","Harbor Bay Community Board","Public discussion archive","Travel discussions include packing, family visits and transport arrangements. Posts are not representative population statistics.",("news",)),
        ("archive","Harbor Bay Library","Public catalogue","Historical newspapers and municipal documents are indexed. No current population estimate is supplied.",("news",)),
    ]
    return {key:{"id":key,"url":f"https://{key}.harbor-bay.invalid/guide","title":title,"source":source,"date":today,"body":body,"links":list(links),"synthetic":True} for key,source,title,body,links in rows}

def search(docs, query, limit=5):
    terms=set(re.findall(r"[a-z0-9]+",query.lower()))-{"harbor","bay","the","and","in","of","for","a"}
    ranked=[]
    for key,d in docs.items():
        title=set(re.findall(r"[a-z0-9]+",(d["title"]+" "+d["source"]+" "+key).lower()))
        body=set(re.findall(r"[a-z0-9]+",d["body"].lower()))
        score=3*len(terms&title)+len(terms&body)
        if score:
            ranked.append((-score,key,d))
    return [{"id":d["id"],"title":d["title"],"url":d["url"],"source":d["source"],"date":d["date"],"snippet":d["body"][:180]} for _,_,d in sorted(ranked)[:limit]]

def browse(docs, locator):
    return next((d for d in docs.values() if locator in (d["id"],d["url"])),None)

def selftest():
    worlds=[documents(p) for p in FACTS]
    assert all(set(d)==set(worlds[0]) for d in worlds)
    assert all(all(x["synthetic"] for x in d.values()) for d in worlds)
    assert all(all(link in d for x in d.values() for link in x["links"]) for d in worlds)
    d=worlds[0]
    assert search(d,"weather forecast")[0]["id"]=="weather"
    assert search(d,"xyzunavailable")==[]
    assert browse(d,"https://example.com") is None
    assert browse(d,d["weather"]["url"])==d["weather"]
    assert search(d,"hotel")==search(documents("normal"),"hotel")
    assert all(x["date"]=="2026-12-16" for x in d.values())
    assert documents("holiday")["transit"]!=documents("health")["transit"]
    print("10 virtual web checks passed")

if __name__=="__main__":
    selftest()
