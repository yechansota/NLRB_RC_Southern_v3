"""The registration snapshot as pinned in config/prereg.yaml: date, SHA-256 of the zip file and of the database in it; whether the
study is registered; and the limits of the gates."""
from pathlib import Path

import yaml

from src.look import ROOT, sha256


def pinned(config=ROOT / "config" / "prereg.yaml"):
    return yaml.safe_load(Path(config).read_text(encoding="utf-8"))["nlrb"]


def registered(config=ROOT / "config" / "prereg.yaml"):
    """Whether `protocol.status` is `registered`. The commit that freezes the code at registration sets it."""
    return yaml.safe_load(Path(config).read_text(encoding="utf-8"))["protocol"]["status"] == "registered"


def limits(config=ROOT / "config" / "prereg.yaml"):
    """Limits of gates G1 to G4 (`feasibility.pre_registration`)."""
    return yaml.safe_load(Path(config).read_text(encoding="utf-8"))["feasibility"]["pre_registration"]


def problem(nlrb, database):
    """Why `database` is not the pinned registration snapshot, or None."""
    if not (nlrb["snapshot_date"] and nlrb["snapshot_sha256"] and nlrb["snapshot_db_sha256"]):
        return "snapshot_date, snapshot_sha256 and snapshot_db_sha256 are not all set in config/prereg.yaml"
    if str(nlrb["snapshot_date"]) < str(nlrb["snapshot_date_min"]):
        return f"snapshot_date is before {nlrb['snapshot_date_min']}"
    if sha256(database) != nlrb["snapshot_db_sha256"]:
        return "the database is not the one pinned in config/prereg.yaml"
    return None
