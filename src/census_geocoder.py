"""Census batch geocoder. Only a row number, street, city, state and ZIP code are sent, never a name or case number.

The benchmark Public_AR_Current is replaced by the Census Bureau from time to time under the same name, so the same
address can get another answer later. `geocode_stored` keeps the answers in a file, and a run can be repeated from it.
"""
import csv, hashlib, io
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src import sealed

URL = "https://geocoding.geo.census.gov/geocoder/geographies/addressbatch"
CURRENT = ("Public_AR_Current", "Current_Current")
CENSUS2020 = ("Public_AR_Census2020", "Census2020_Census2020")
BATCH = 500
KEY = ["street", "city", "state", "zip"]
COLUMNS = [*KEY, "benchmark", "vintage", "asked_utc", "match", "match_type", "matched_address", "coordinates",
           "tiger_line", "side", "state_fips", "county_fips", "tract", "block"]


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


def ask(addresses, version=CURRENT, workers=4):
    """Answers of the geocoder, one row per different address, in the columns of COLUMNS."""
    unique = addresses[KEY].fillna("").astype(str).drop_duplicates().reset_index(drop=True)
    rows = [[i, *r] for i, r in enumerate(unique.itertuples(index=False))]
    asked = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with ThreadPoolExecutor(workers) as pool:
        parts = list(pool.map(lambda k: _batch(rows[k:k + BATCH], version), range(0, len(rows), BATCH)))
    found = {int(r[0]): r[2:12] for p in parts for r in p}
    return pd.DataFrame([[*rows[i][1:], *version, asked, *found[i]] for i in range(len(rows))], columns=COLUMNS)


def counties(addresses, answers):
    """geo_county and geo_match_type on the index of `addresses`; stops if an address has no stored answer."""
    known = {tuple(r[:4]): ((r[4].zfill(2) + r[5].zfill(3), r[6]) if r[7] == "Match" and r[4] else (None, None))
             for r in answers[[*KEY, "state_fips", "county_fips", "match_type", "match"]].itertuples(index=False)}
    keys = list(addresses[KEY].fillna("").astype(str).itertuples(index=False, name=None))
    missing = len({k for k in keys if k not in known})
    if missing:
        raise SystemExit(f"{missing} addresses have no stored geocoder answer; use a new answer file")
    return pd.DataFrame([known[k] for k in keys], columns=["geo_county", "geo_match_type"], index=addresses.index,
                        dtype=object)


def geocode(addresses, version=CURRENT, workers=4):
    """`addresses`: DataFrame street, city, state, zip. Returns geo_county and geo_match_type on the same index."""
    return counties(addresses, ask(addresses, version, workers))


def stored_answers(addresses, path, version):
    """(answers in the CSV file `path`, a line that identifies the file). If the file does not exist, the geocoder is asked once
    and the file is written. A file of another benchmark stops the run."""
    path = Path(path)
    hidden = path.suffix == sealed.SUFFIX
    new = not path.exists()
    if new:
        text = ask(addresses, version).to_csv(index=False, lineterminator="\n")
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        part.write_bytes(sealed.encode(text) if hidden else text.encode("utf-8"))
        part.replace(path)
    data = path.read_bytes()
    answers = pd.read_csv(io.StringIO(sealed.read(path)) if hidden else io.BytesIO(data), dtype=str, keep_default_na=False)
    if set(zip(answers.benchmark, answers.vintage)) - {version}:
        raise SystemExit(f"{path} holds answers of another benchmark than {version[0]}, {version[1]}")
    when = ", ".join(sorted(set(answers.asked_utc))) or "never"
    return answers, (f"geocoder answers {path.as_posix()} ({'asked in this run' if new else 'stored before this run'}): "
                     f"SHA-256 {hashlib.sha256(data).hexdigest()}; benchmark {version[0]}, vintage {version[1]}, "
                     f"asked {when}, {len(answers)} addresses")


def geocode_stored(addresses, path, version=CURRENT, added=None):
    """Like `geocode`, but every answer comes from the CSV file `path`, and a line that identifies the file is returned.

    If the file does not exist, the geocoder is asked once and the file is written. If it exists, the geocoder is not
    asked. A file of another benchmark or without one of the addresses stops the run, so that answers of different dates
    are never mixed. A path that ends in .b64 is stored as in src/sealed.py.

    The one exception is `added`, a second file for addresses that the first one lacks. It serves petitions that get another
    place after registration (A21). The first file stays as it is, and the second one is named as well.
    """
    answers, line = stored_answers(addresses, path, version)
    if added is not None:
        known = set(answers[KEY].itertuples(index=False, name=None))
        wanted = addresses[KEY].fillna("").astype(str)
        rest = wanted[[k not in known for k in wanted.itertuples(index=False, name=None)]]
        if len(rest):
            more, name = stored_answers(rest, added, version)
            answers, line = pd.concat([answers, more]), f"{line}\n{name}"
    return counties(addresses, answers), line
