"""The A11 county rule on invented cases. No NLRB record is used."""
from pathlib import Path

import pandas as pd

from src import petition_county as pc
from src.g1_county_coding import zip_lookup

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

HUD = pd.DataFrame([
    # zip, county, USPS city, state, business ratio, total ratio
    ("30001", "13001", "ALPHA", "GA", 1.0, 1.0), ("30002", "13001", "ALPHA", "GA", 0.4, 0.8),
    ("30002", "13003", "ALPHA", "GA", 0.6, 0.2), ("30003", "13001", "BETA", "GA", 0.5, 0.5),
    ("30003", "13003", "BETA", "GA", 0.5, 0.5), ("30004", "13003", "GAMMA", "GA", 0.0, 0.3),
    ("30004", "13005", "GAMMA", "GA", 0.0, 0.7),
], columns=["zip", "geoid", "city", "state", "bus_ratio", "tot_ratio"])
PLACES = {("GA", "alpha"): {"13001", "13003"}, ("GA", "beta"): {"13001", "13003"}, ("GA", "delta"): {"13007"}}


def run(**kw):
    case = dict(year=2016, unit_city="Alpha", unit_state="GA", facility_city="Alpha", facility_state="GA",
                facility_zip=None, geo_county=None, geo_match_type=None)
    case.update(kw)
    out = pc.assign(pd.DataFrame([case]), PLACES, {case["year"]: pc.zip_county(HUD)},
                    {y: pc.city_county(HUD) for y in range(2021, 2026)}).iloc[0]
    return out.county_fips, out.county_method, out.county_confidence


def test_zip_rule_follows_a7():
    z = pc.zip_county(HUD)
    assert z["30002"] == "13003"   # largest business ratio, not largest total ratio
    assert z["30003"] == "13001"   # tie goes to the lowest GEOID
    assert z["30004"] == "13005"   # total ratio when the business ratios sum to zero


def test_steps_are_tried_in_order():
    assert run(geo_county="13003", geo_match_type="Exact", facility_zip="30001") == ("13003", "geocoder", "High")
    assert run(geo_county="13003", geo_match_type="Non_Exact") == ("13003", "geocoder", "Medium")
    assert run(facility_zip="30002") == ("13003", "hud_zip", "Medium")
    assert run(unit_city="Delta") == ("13007", "single_county_city", "Medium")
    assert run() == ("13001", "hud_city", "Medium")   # business share 1.4 / 2


def test_headquarters_address_is_not_used():
    away = dict(facility_city="Omega", facility_state="IL", facility_zip="60000", geo_county="17031",
                geo_match_type="Exact")
    assert run(**away) == ("13001", "hud_city", "Medium")
    assert run(unit_city="Delta", **away) == ("13007", "single_county_city", "Medium")


def test_county_outside_the_case_state_is_never_assigned():
    assert run(geo_county="17031", geo_match_type="Exact", facility_zip="30001") == ("13001", "hud_zip", "Medium")


def test_low_share_and_unknown_city_stay_without_a_county():
    assert run(unit_city="Beta", facility_city="Omega")[1] == "none"
    assert run(unit_city="Nowhere", facility_city="Omega")[1] == "none"
    assert run(unit_city=None, facility_city=None)[1] == "none"


def test_city_step_uses_business_weights_and_the_file_of_the_year():
    assert pc.city_county(HUD)[("GA", "alpha")] == ("13001", 0.7)
    assert pc.city_county(HUD)[("GA", "gamma")] == ("13005", 0.7)   # total ratio when the business ratios sum to zero
    assert [pc.hud_year(y) for y in (2015, 2020, 2021, 2023, 2025)] == [2021, 2021, 2021, 2023, 2025]


def test_zip_step_uses_the_file_of_the_year_and_2021_before_that():
    """A24, with the stored HUD files: the rule of the city step, for all ZIP codes of the five states."""
    found = zip_lookup(str(RAW), [2015, 2020, 2021, 2022, 2025])
    assert found[2015] == found[2020] == found[2021] != found[2022] != found[2025]
    rows = pc.hud_rows(sorted((RAW / "hud").glob("hud_zip_county_*_2021q4.json")))
    assert found[2015] == pc.zip_county(rows) and len(found[2015]) == rows.zip.nunique()


def test_sealed_years_give_one_number():
    d = pd.DataFrame({"year": [2023, 2023, 2024, 2025], "unit_state": ["GA"] * 4,
                      "county_fips": ["13001", None, None, "13001"]})
    table, late = pc.unassigned(d)
    assert table.index.get_level_values("year").max() == 2023
    assert table.loc[(2023, "GA")].tolist() == [2, 1]
    assert late == 0.5


def test_threshold_matches_the_protocol_file():
    text = (Path(__file__).resolve().parents[1] / "config" / "prereg.yaml").read_text(encoding="utf-8")
    assert f"share_min: {pc.CITY_SHARE_MIN:.2f}, tier" in text
