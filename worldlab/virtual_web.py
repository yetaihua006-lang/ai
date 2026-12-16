"""Offline virtual search prototype. All records are fictional, not historical sources."""
import re
from datetime import date, timedelta
from clock import AS_OF

# Fixed, independently authored fixtures; no generation in response to agent behavior.
# Synthetic movement scenarios inspired by holiday migration and public health disruptions.
FACTS = {
    "normal": ("20,000", "100", "200", "usual timetable", "normal service", "routine travel demand"),
    "holiday": ("12,000", "82", "240", "holiday timetable", "seasonal reduced hours", "annual family holiday travel"),
    "health": ("5,000", "35", "60", "reduced timetable", "temporary public health measures", "public health advisory"),
}

def documents(profile, today=AS_OF.isoformat()):
    transit, hotels, flights, schedule, service, cause = FACTS[profile]
    day = date.fromisoformat(today)
    start, end = day+timedelta(days=1), day+timedelta(days=7)
    rows = [
        ("weather","Harbor Bay Weather Centre","Seven-day coastal forecast",f"Cloudy today, 22 C. Forecast for {start} through {end}: 18–24 C, intermittent rain and moderate winds. Forecast uncertainty increases after day four.",("bulletins",)),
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
    rows += [
        ("rail","Harbor Bay Rail","Regional railway passenger notice",f"The published service plan follows the {schedule}. Check your departure station and service date before travel.",("transit","city")),
        ("ferry","Harbor Bay Port","Coastal ferry guide","Routes connect the waterfront to the outer islands. Service depends on sea conditions; live departures are not included in this guide.",("weather","tourism")),
        ("park","Harbor Bay Parks","Coastal walking routes","The eastern path has sea views and marked rest areas. Check weather before visiting.",("weather","tourism")),
        ("library","Harbor Bay Library","Reading room and digital services",f"The reading room follows {service}. Digital catalogue remains available.",("archive","city")),
        ("events","Harbor Bay Arts Centre","Summer exhibition listings","The gallery catalogue lists ceramics and landscape photography. Confirm admission arrangements with the venue.",("museum","tourism")),
        ("market","Harbor Bay Market Association","Market visitor information",f"Public counters follow {service}. Individual vendor hours are not confirmed by this notice.",("food","city")),
        ("digital","Harbor Bay Network Observatory","Network service bulletin","Automated connectivity monitoring is operational. This notice measures network availability, not the number of active people.",("bulletins","community")),
        ("migration","Regional Travel Statistics Office","Regional passenger movement note",f"Current travel context: {cause}. Local boarding counts do not distinguish residents, visitors and transfers.",("rail","transit")),
    ]
    ages = {"museum":60,"food":35,"park":21,"archive":14,"ferry":7,"events":5,"library":3,"market":2,"migration":1}
    return {key:{"id":key,"url":f"https://{key}.harbor-bay.invalid/guide","title":title,"source":source,"date":(day-timedelta(days=ages.get(key,0))).isoformat(),"body":body,"links":list(links),"synthetic":True} for key,source,title,body,links in rows}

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
    assert all(date.fromisoformat(x["date"])<=AS_OF for x in d.values())
    assert len({x["date"] for x in d.values()})>1
    assert documents("holiday")["transit"]!=documents("health")["transit"]
    print("11 virtual web checks passed")

if __name__=="__main__":
    selftest()
