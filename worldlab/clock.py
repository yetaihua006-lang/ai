"""Explicit simulation time, independent of host clock."""
from datetime import date, timedelta

AS_OF = date(2027, 6, 15)
CREATED = AS_OF - timedelta(days=90)
TRAVEL = AS_OF + timedelta(days=7)

def timeline():
    return {"synthetic": True, "as_of": AS_OF.isoformat(),
            "commissioned": CREATED.isoformat(), "travel": TRAVEL.isoformat(),
            "forecast_start": (AS_OF+timedelta(days=1)).isoformat(),
            "forecast_end": TRAVEL.isoformat()}

def selftest():
    assert (AS_OF-CREATED).days == 90
    assert (TRAVEL-AS_OF).days == 7
    assert AS_OF.year == CREATED.year == TRAVEL.year == 2027
