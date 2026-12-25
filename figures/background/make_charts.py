"""Draw the three background charts in this folder from public files.

    python -m pip install -r figures/background/requirements.txt
    python figures/background/make_charts.py --check            # redraw and compare with the stored PNGs
    python figures/background/make_charts.py --out some/folder  # redraw into another folder

Inputs are downloaded from fixed commits of the author's two earlier public repositories and from the U.S. Census
Bureau, and each file must match the SHA-256 listed in INPUTS. They are kept in a temporary folder unless --inputs
names one.

Seal: from the state x quarter file only the columns state, year and rc_count are read, and rows after 2023 are dropped
at once. The certification columns of that file are never loaded.

This file is a readable rewrite of the script that first drew the charts. That script had the numbers of charts 1 and
3 typed in; here they are computed from the input files. Only the count of petitions without a county (NO_COUNTY) and
the wording of titles and notes are typed. The images are the same, pixel by pixel. The comparison is made on pixels
because PNG compression can differ between systems.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
GITHUB = "https://raw.githubusercontent.com/yechansota"
V23 = f"{GITHUB}/NLRB_RC_Southern_Manufacturing/047db68ce2463ef1cd1a798212e521e9536d51ea/outputs/exploratory"
CENSUS = "https://www2.census.gov/geo/tiger/GENZ2018/shp"
INPUTS = {  # file name -> (address, SHA-256)
    "state_quarter_panel.csv": (
        f"{GITHUB}/NLRB_Case_Analysis-2013-2025/8b78bb992781791def6d2b4f685ff926ac0dda85/state_quarter_panel.csv",
        "44115d8d4e7d3bcdc8683615601ce8285da01705e232c7562459b4629d11a610"),
    "fig11b_all_rc_2015_2023_by_county.csv": (
        f"{V23}/fig11b_all_rc_2015_2023_by_county.csv",
        "669d3fd0065b8575e7cd09aa2e9d06d90bd87f045772d4afd45752595de7a978"),
    "t1_campaign_features.csv": (
        f"{V23}/t1_campaign_features.csv",
        "f841b8518fb62162475307b29b3d084f6bd220d4affc2a9b59a2e5fa498dc3b8"),
    "cb_2018_us_county_5m.zip": (
        f"{CENSUS}/cb_2018_us_county_5m.zip",
        "6d720bef52375aaefdcddb30c06985b6ed95c1a5fc0c2239ba3fbf7473dfad9a"),
    "cb_2018_us_state_5m.zip": (
        f"{CENSUS}/cb_2018_us_state_5m.zip",
        "bffbc1c53e4e08fbaddb5c63ee314cf209b3ecc191f7af824ab3158b9a5f5c98"),
}
CHARTS = ("1_petitions_by_year.png", "2_petitions_by_county.png", "3_manufacturing_size.png")
STATES = {"AL": "01", "GA": "13", "NC": "37", "SC": "45", "TN": "47"}
FIRST_YEAR, LAST_YEAR = 2015, 2023  # 2024 and 2025 are sealed (docs/PROTOCOL.md section 9)
NO_COUNTY = 75  # v2.3 outputs/exploratory/map_summary.md; the county file lists mapped petitions only

INK, GREY, BLUE = "#191919", "#666666", "#257de0"
RAMP = [(1, 1, "1", "#cfe2fa"), (2, 4, "2–4", "#93bff2"), (5, 9, "5–9", "#4b96e8"), (10, 19, "10–19", "#1a63b8"),
        (20, 10**6, "20+", "#0b3468")]
EMPTY = "#efefef"
SOURCE = "Source: NLRB case records. Author’s analysis; independent project, public data only."


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(folder: Path) -> None:
    """Download missing inputs and stop if any file differs from its recorded SHA-256."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in INPUTS.items():
        path = folder / name
        if not path.exists():
            with urllib.request.urlopen(url, timeout=120) as response:
                path.write_bytes(response.read())
        if sha256(path) != expected:
            raise SystemExit(f"{name}: SHA-256 differs from the recorded value")


def petitions_by_year(path: Path) -> dict[int, int]:
    """RC petitions per year in the five states, 2015-2023. No other column of the file is kept."""
    counts = dict.fromkeys(range(FIRST_YEAR, LAST_YEAR + 1), 0)
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        header = next(rows)
        state, year, rc = (header.index(c) for c in ("state", "year", "rc_count"))
        for row in rows:
            if row[state] in STATES and int(row[year]) in counts:
                counts[int(row[year])] += int(row[rc])
    return counts


def petitions_by_county(path: Path) -> dict[str, int]:
    with path.open(encoding="utf-8", newline="") as f:
        return {r["county_fips"]: int(r["rc_2015_2023"]) for r in csv.DictReader(f)}


def petitions_by_size(path: Path) -> list[tuple[str, int, int]]:
    """(label, petitions, workers) for the three size groups; petitions without a stated size come last."""
    groups = {"<50": 0, "50-199": 0, "200-999": 1, "1000+": 2, "unknown": 3}
    labels = ["Fewer than 200 workers", "200 to 999 workers", "1,000 or more workers", "Size not stated"]
    totals = [[0, 0] for _ in labels]
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["dimension"].startswith("Unit size"):
                g = groups[r["category"]]
                totals[g][0] += int(r["petitions"])
                totals[g][1] += int(r["workers"])
    return [(label, p, w) for label, (p, w) in zip(labels, totals)]


def page(plt, heading: str, subtitle: str, footnote: str, number: int):
    fig = plt.figure(figsize=(10.8, 13.5), dpi=150, facecolor="white")
    fig.text(.06, .965, heading, fontsize=30, weight="bold", color=INK, va="top", linespacing=1.15)
    fig.text(.06, .845, subtitle, fontsize=15.5, color=GREY, va="top", linespacing=1.4)
    fig.text(.06, .085, f"{footnote}\n{SOURCE}", fontsize=11, color=GREY, va="top", linespacing=1.5)
    fig.text(.94, .022, f"{number} / 3", fontsize=11, color=GREY, ha="right")
    return fig


def chart_years(plt, counts: dict[int, int]):
    fig = page(plt, "Union petitions in the South\nfell for five years,\nthen doubled",
               "Petitions for a union vote filed each year in Georgia, Alabama,\n"
               "South Carolina, North Carolina and Tennessee, all industries",
               f"Petitions filed by workers or unions (RC cases): {sum(counts.values())} in total. "
               "A petition asks for a vote; it does not mean the union won.\n"
               "2024 and 2025 are left out here because the follow-up study will use them as a test.", 1)
    ax = fig.add_axes([.06, .16, .88, .57])
    for year, n in counts.items():
        key = year in (2020, 2022)
        ax.bar(year, n, .72, color=BLUE if key else "#a9cbf5")
        ax.text(year, n + 1.5, str(n), ha="center", fontsize=19 if key else 15, weight="bold" if key else "normal",
                color=INK)
    ax.set_ylim(0, 100)
    ax.set_yticks([])
    ax.set_xticks(list(counts))
    ax.tick_params(length=0, labelsize=14, labelcolor=GREY)
    for side in ("left", "top", "right"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#bbbbbb")
    ax.text(2020, 50, "First year of\nCOVID-19", ha="center", fontsize=12.5, color=GREY)
    return fig


def rings(shape) -> list[list]:
    ends = list(shape.parts) + [len(shape.points)]
    return [shape.points[a:b] for a, b in zip(ends, ends[1:])]


def chart_counties(plt, counts: dict[str, int], county_zip: Path, state_zip: Path):
    import numpy as np
    import shapefile
    from matplotlib.patches import Polygon, Rectangle

    fips = set(STATES.values())
    shapes = [s for s in shapefile.Reader(str(county_zip)).iterShapeRecords() if s.record["STATEFP"] in fips]
    unknown = set(counts) - {s.record["GEOID"] for s in shapes}
    if unknown:
        raise SystemExit(f"counties not in the outline file: {sorted(unknown)}")
    mapped = sum(counts.values())
    top_ten = sum(sorted(counts.values(), reverse=True)[:10]) / mapped
    fig = page(plt, "Most counties in these five\nSouthern states had no union\npetition in nine years",
               "Petitions for a union vote by county, 2015–2023, all industries.\n"
               f"{len(shapes) - len(counts)} of {len(shapes)} counties show none.",
               f"Ten counties hold {top_ten:.0%} of the {mapped} petitions with a known county; {NO_COUNTY} more have "
               "no county on record and are not shown.\n"
               "Counts, not rates: bigger job markets have more petitions. A petition asks for a vote; it does not "
               "mean the union won.", 2)
    ax = fig.add_axes([.03, .20, .94, .60])
    shrink = np.cos(np.radians(33.5))  # longitude scale at the middle of the map
    centre = {}
    for s in shapes:
        n = counts.get(s.record["GEOID"], 0)
        color = next((c for lo, hi, _, c in RAMP if lo <= n <= hi), EMPTY)
        for ring in rings(s.shape):
            xy = np.array(ring)
            xy[:, 0] *= shrink
            ax.add_patch(Polygon(xy, fc=color, ec="white", lw=.5))
        x0, y0, x1, y1 = s.shape.bbox
        centre[s.record["GEOID"]] = ((x0 + x1) / 2 * shrink, (y0 + y1) / 2)
    for s in shapefile.Reader(str(state_zip)).iterShapeRecords():
        if s.record["STATEFP"] in fips:
            for ring in rings(s.shape):
                xy = np.array(ring)
                ax.plot(xy[:, 0] * shrink, xy[:, 1], color="#8a8a8a", lw=1.1)
    atlanta = counts["13121"] + counts["13089"]
    for geoid, text, dx, dy in (("47157", f"Memphis\n{counts['47157']}", .1, 2.15),
                                ("37119", f"Charlotte\n{counts['37119']}", 0, 2.05),
                                ("13121", f"Atlanta (Fulton and\nDeKalb counties)\n{atlanta}", 1.0, -4.1),
                                ("01073", f"Birmingham\n{counts['01073']}", -1.0, -3.95)):
        x, y = centre[geoid]
        ax.annotate(text, (x, y), (x + dx, y + dy), fontsize=13, weight="bold", color=INK, ha="center", va="center",
                    arrowprops=dict(arrowstyle="-", color=INK, lw=1), bbox=dict(fc="white", ec="none", pad=2, alpha=.9))
    ax.set_aspect("equal")
    ax.autoscale_view()
    ax.axis("off")
    key = fig.add_axes([.06, .125, .88, .045])
    key.set_xlim(0, 100)
    key.set_ylim(0, 10)
    key.axis("off")
    key.text(0, 5, "Petitions:", fontsize=13, va="center", color=GREY)
    for i, (label, color) in enumerate([("0", EMPTY)] + [(label, c) for _, _, label, c in RAMP]):
        key.add_patch(Rectangle((14 + i * 14, 2), 4, 6, color=color))
        key.text(19 + i * 14, 5, label, fontsize=13, va="center", color=INK)
    return fig


def chart_sizes(plt, sizes: list[tuple[str, int, int]]):
    from matplotlib.patches import Rectangle

    petitions, workers = sum(p for _, p, _ in sizes), sum(w for _, _, w in sizes)
    fig = page(plt, "In Southern auto, aerospace\nand machinery plants, a few huge\ncampaigns involve most workers",
               f"{petitions} petitions in transportation equipment, machinery and electrical\n"
               "equipment manufacturing, five states, 2015–2025",
               "One more petition did not state its size. Workers are those named on each petition; a plant that filed "
               "more than once is\ncounted each time. The nine largest petitions came from five plants. Industries were "
               "classified by one person.", 3)
    ax = fig.add_axes([.06, .17, .88, .56])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 3)
    ax.axis("off")
    for i, (label, p, w) in enumerate(sizes[:3]):
        base = 2.05 - i
        ax.text(0, base + .78, label, fontsize=17, weight="bold", color=INK, va="center")
        for j, (value, total, what, color) in enumerate(((p, petitions, "of petitions", "#b5b5b5"),
                                                         (w, workers, "of workers", BLUE))):
            share, y = 100 * value / total, base + .42 - j * .3
            ax.add_patch(Rectangle((0, y), share * .72, .22, color=color, lw=0))
            ax.text(share * .72 + 1.2, y + .11, f"{share:.0f}% {what}", fontsize=15, va="center", color=INK,
                    weight="bold" if i == 2 else "normal")
    return fig


def draw(inputs: Path, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.family"] = "DejaVu Sans"  # ships with matplotlib
    out.mkdir(parents=True, exist_ok=True)
    figures = (chart_years(plt, petitions_by_year(inputs / "state_quarter_panel.csv")),
               chart_counties(plt, petitions_by_county(inputs / "fig11b_all_rc_2015_2023_by_county.csv"),
                              inputs / "cb_2018_us_county_5m.zip", inputs / "cb_2018_us_state_5m.zip"),
               chart_sizes(plt, petitions_by_size(inputs / "t1_campaign_features.csv")))
    for name, fig in zip(CHARTS, figures):
        fig.savefig(out / name)
        plt.close(fig)


def pixel_sha256(path: Path) -> str:
    from PIL import Image

    with Image.open(path) as image:
        return hashlib.sha256(image.convert("RGB").tobytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--inputs", type=Path, help="folder that holds or receives the input files")
    ap.add_argument("--out", type=Path, help="folder for the redrawn charts")
    ap.add_argument("--check", action="store_true", help="compare the redrawn charts with the stored ones")
    args = ap.parse_args()
    if not (args.out or args.check):
        ap.error("give --check, --out or both")
    with tempfile.TemporaryDirectory() as tmp:
        inputs, out = args.inputs or Path(tmp) / "inputs", args.out or Path(tmp) / "charts"
        fetch(inputs)
        draw(inputs, out)
        same = True
        for name in CHARTS if args.check else ():
            new, stored = pixel_sha256(out / name), pixel_sha256(HERE / name)
            same &= new == stored
            print(f"{name}: {'identical pixels' if new == stored else 'DIFFERENT'} ({new})")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
