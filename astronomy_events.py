"""Astronomical events shown in UTC, independent of observer location."""
from datetime import timedelta
from functools import lru_cache

from astronomy import NextMoonQuarter, SearchMoonQuarter, Seasons, Time

FIRST_YEAR = 1700
LAST_YEAR = 2200
MOON_PHASES = (
    ("●", "Lua nova"), ("◐", "Quarto crescente"),
    ("○", "Lua cheia"), ("◑", "Quarto minguante"),
)
SEASON_NAMES = ("Equinócio de março", "Solstício de junho", "Equinócio de setembro", "Solstício de dezembro")


@lru_cache(maxsize=32)
def astronomical_events(year, moon, seasons):
    if not FIRST_YEAR <= year <= LAST_YEAR:
        return ()
    events = []
    if moon:
        quarter = SearchMoonQuarter(Time.Make(year - 1, 12, 31, 23, 59, 30))
        while True:
            moment = (quarter.time.Utc() + timedelta(seconds=30)).replace(second=0, microsecond=0)
            if moment.year > year:
                break
            if moment.year == year:
                symbol, title = MOON_PHASES[quarter.quarter]
                events.append((moment, symbol, title))
            quarter = NextMoonQuarter(quarter)
    if seasons:
        data = Seasons(year)
        for time, title in zip((data.mar_equinox, data.jun_solstice, data.sep_equinox, data.dec_solstice), SEASON_NAMES):
            moment = (time.Utc() + timedelta(seconds=30)).replace(second=0, microsecond=0)
            events.append((moment, "◆", title))
    return tuple(sorted(events))
