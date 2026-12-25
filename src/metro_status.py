"""Metropolitan status of counties from the OMB delineation of July 2023 (Census file list1_2023.xlsx).

A county in a Metropolitan Statistical Area is metro. That is the line between codes 1-3 and 4-9 of the 2023 USDA
Rural-Urban Continuum Codes, which use the same delineation. The finer codes inside each group are not in this file.
"""
import pandas as pd

DELINEATION = "geo/list1_2023.xlsx"


def metro_areas(raw):
    """{county GEOID: title of its metropolitan area}; every other county is nonmetro."""
    d = pd.read_excel(f"{raw}/{DELINEATION}", header=2, dtype=str)
    d = d[d["Metropolitan/Micropolitan Statistical Area"] == "Metropolitan Statistical Area"]
    return dict(zip(d["FIPS State Code"] + d["FIPS County Code"], d["CBSA Title"]))


def area_type(counties, metro):
    """all metro / mixed / all nonmetro / no candidate, for the candidate counties of a city."""
    n = sum(c in metro for c in counties)
    return "no candidate" if not counties else "all metro" if n == len(counties) else "mixed" if n else "all nonmetro"
