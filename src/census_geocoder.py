"""Census batch geocoder. Only a row number, street, city, state and ZIP code are sent, never a name or case number."""
import csv, io
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

URL = "https://geocoding.geo.census.gov/geocoder/geographies/addressbatch"
CURRENT = ("Public_AR_Current", "Current_Current")
CENSUS2020 = ("Public_AR_Census2020", "Census2020_Census2020")
BATCH = 500


def _batch(rows, version):
    import requests

    buf = io.StringIO()
    csv.writer(buf).writerows(rows)
    for attempt in range(3):
        try:
            answer = requests.post(URL, data={"benchmark": version[0], "vintage": version[1]},
                                   files={"addressFile": ("a.csv", buf.getvalue(), "text/csv")}, timeout=240)
            answer.raise_for_status()
            found = [r + [""] * (12 - len(r)) for r in csv.reader(io.StringIO(answer.text)) if r and r[0].isdigit()]
            if len(found) != len(rows):
                raise ValueError(f"{len(found)} answers for {len(rows)} addresses")
            return found
        except (requests.RequestException, ValueError):
            if attempt == 2:
                raise


def geocode(addresses, version=CURRENT, workers=4):
    """`addresses`: DataFrame street, city, state, zip. Returns geo_county and geo_match_type on the same index."""
    a = addresses[["street", "city", "state", "zip"]].fillna("").astype(str).reset_index(drop=True)
    unique = a.drop_duplicates().reset_index(drop=True)
    rows = [[i, *r] for i, r in enumerate(unique.itertuples(index=False))]
    with ThreadPoolExecutor(workers) as pool:
        parts = list(pool.map(lambda k: _batch(rows[k:k + BATCH], version), range(0, len(rows), BATCH)))
    found = {int(r[0]): (r[8].zfill(2) + r[9].zfill(3), r[3]) for p in parts for r in p if r[2] == "Match" and r[8]}
    unique["geo_county"] = [found.get(i, (None, None))[0] for i in range(len(unique))]
    unique["geo_match_type"] = [found.get(i, (None, None))[1] for i in range(len(unique))]
    out = a.merge(unique, on=["street", "city", "state", "zip"], how="left")[["geo_county", "geo_match_type"]]
    return out.set_index(addresses.index)
