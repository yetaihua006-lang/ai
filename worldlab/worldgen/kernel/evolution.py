"""Minimal offline synthetic world kernel. Theme rules are injected Python functions."""
from copy import deepcopy
from datetime import date, timedelta
import hashlib
import json
import random

def rng_for(seed, day, channel):
    key = json.dumps([seed, day.isoformat(), channel], ensure_ascii=False)
    return random.Random(int.from_bytes(hashlib.sha256(key.encode()).digest(), "big"))

def evolve(initial, start, days, transition, events, observers, seed, validate):
    """Initial is state immediately before start. Observations cannot access future state.
    Transition reads a snapshot, returns complete next state; no task metadata required.
    """
    if days < 1:
        raise ValueError("days must be positive")
    state = deepcopy(initial)
    validate(state)
    history = {start - timedelta(days=1): deepcopy(state)}
    observations = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        state = transition(deepcopy(state), deepcopy(events.get(day, [])),
                           rng_for(seed, day, "transition"), day)
        validate(state)
        history[day] = deepcopy(state)
        for name, delay, observe in observers:
            if delay < 0:
                raise ValueError("negative observation delay")
            source_day = day - timedelta(days=delay)
            if source_day not in history:
                continue
            value = observe(deepcopy(history[source_day]), rng_for(seed, day, "observer:"+name))
            if value is not None:
                observations.append({"synthetic": True, "notice": "离线合成模拟资料",
                                     "observer": name, "observed_at": source_day.isoformat(),
                                     "published_at": day.isoformat(), "value": value})
    return {"synthetic": True, "states": {d.isoformat(): s for d,s in history.items()},
            "observations": observations}

def selftest():
    start = date(2027,1,1)
    def valid(s):
        assert all(isinstance(v, int) and v >= 0 for v in s.values())
    def inventory(s, events, rng, day):
        s["stock"] += sum(events) - min(s["stock"], 2)
        return s
    def ecology(s, events, rng, day):
        s["population"] += s["population"] // 10 + rng.randrange(2)
        return s
    def network(s, events, rng, day):
        transfer = min(s["a"], 3)
        s["a"] -= transfer
        s["b"] += transfer
        return s
    for initial, rule in [({"stock":20}, inventory), ({"population":10}, ecology),
                          ({"a":100,"b":0}, network)]:
        args = (initial,start,90,rule,{},[("observer",2,lambda s,r:s)],42,valid)
        result = evolve(*args)
        assert result == evolve(*args)
        assert len(result["states"]) == 91
        assert len(result["observations"]) == 89
        assert all(o["observed_at"] < o["published_at"] for o in result["observations"])
        assert evolve(initial,start,90,rule,{},[],42,valid)["states"] == result["states"]
        if rule is network:
            assert all(sum(s.values()) == 100 for s in result["states"].values())
    try:
        evolve({"stock":20},start,1,inventory,{},[("bad",-1,lambda s,r:s)],42,valid)
    except ValueError:
        pass
    else:
        raise AssertionError("future observation accepted")
    print("3 synthetic themes x 90 days: deterministic replay, observer isolation, delay, conservation, future rejection passed")

if __name__ == "__main__":
    selftest()
