"""Download ARCL league schedules and summarize games by city.

Usage:
    python arcl_schedule.py [first_season_id] [last_season_id]

Defaults: 59 (Spring 2023) to 71 (Fall 2026). Writes into ./data/:
    schedule.csv        one row per scheduled game (all leagues found)
    city_by_season.csv  men's divisions: per season x city averages per division
    city_by_division.csv men's divisions: per division x city averages per season
Season ids come from the season dropdown on arcl.org (e.g. 70 = Summer 2026).
League ids: 2 = Womens, 3-16 = Div A-N, 31-34 = Kids A-D.
"""
import csv
import os
import re
import sys
import time
import urllib.request
from collections import defaultdict
from html.parser import HTMLParser

BASE = "https://www.arcl.org/Pages/UI/LeagueSchedule.aspx?league_id={l}&season_id={s}"
LEAGUES = [2] + list(range(3, 17)) + list(range(31, 35))
LEAGUE_NAME = {2: "Womens", **{l: "Div " + chr(ord("A") + l - 3) for l in range(3, 17)},
               **{l: "Kids " + chr(ord("A") + l - 31) for l in range(31, 35)}}
SEASON_NAME = {59: "Spring 2023", 60: "Summer 2023", 61: "Fall 2023", 62: "Spring 2024",
               63: "Summer 2024", 64: "Fall 2024", 65: "Spring 2025", 66: "Summer 2025",
               67: "Fall 2025", 68: "Winter 2025", 69: "Spring 2026", 70: "Summer 2026",
               71: "Fall 2026"}

# Ground -> city. From ARCL's Directions page, except SeaTac is merged into Renton
# (owner's choice) and Hidden Valley is listed by ARCL as Bellevue.
CITY_KEYS = [("seatac", "Renton"), ("ron regis", "Renton"), ("petrovitsky", "Renton"),
             ("hidden valley", "Bellevue"), ("robinswood", "Bellevue"), ("wilburton", "Bellevue"),
             ("grasslawn", "Redmond"), ("grass lawn", "Redmond"), ("hartman", "Redmond"),
             ("perigo", "Redmond"), ("perrigo", "Redmond"), ("redmond ridge", "Redmond"),
             ("marymoor", "Redmond"), ("redmond high", "Redmond"),
             ("central park", "Issaquah"), ("klahanie", "Issaquah"),
             ("big finn", "Kirkland"), ("meadowdale", "Lynnwood"),
             ("evergreen", "Mountlake Terrace"), ("north creek", "Bothell"),
             ("canyon park", "Bothell"), ("eastlake", "Sammamish"), ("sultan", "Sultan")]


def city(ground):
    g = ground.lower()
    for key, c in CITY_KEYS:
        if key in g:
            return c
    return "Other"


def field(ground):
    """Collapse '(Section n)' / '(Pitch n)' so one physical field counts once."""
    return re.sub(r"\s*\((section|pitch)[^)]*\)", "", ground, flags=re.I).strip().lower()


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell, self.in_cell = [], None, "", False

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self.row = []
        elif tag in ("td", "th"):
            self.in_cell, self.cell = True, ""

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.row is not None:
            self.row.append(" ".join(self.cell.split()))
            self.in_cell = False
        elif tag == "tr" and self.row is not None and self.tables:
            self.tables[-1].append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.in_cell:
            self.cell += data


def fetch(s, l):
    req = urllib.request.Request(BASE.format(l=l, s=s), headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    p = Tables()
    p.feed(html)
    for t in sorted(p.tables, key=len, reverse=True):
        if t and "Ground" in t[0]:
            hdr = t[0]
            return [dict(zip(hdr, r)) for r in t[1:] if len(r) >= 5]
    return []


def main():
    first = int(sys.argv[1]) if len(sys.argv) > 1 else 59
    last = int(sys.argv[2]) if len(sys.argv) > 2 else 71
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(out, exist_ok=True)

    rows = []
    for s in range(first, last + 1):
        for l in LEAGUES:
            games = fetch(s, l)
            for g in games:
                rows.append({"season_id": s, "season": SEASON_NAME.get(s, s), "league_id": l,
                             "division": LEAGUE_NAME[l], "date": g.get("Date", ""),
                             "start": g.get("Start Time", ""), "ground": g.get("Ground", ""),
                             "city": city(g.get("Ground", "")), "team1": g.get("Team1", ""),
                             "team2": g.get("Team2", ""), "match_type": g.get("Match Type", ""),
                             "result": g.get("Result", "")})
            if games:
                print(f"{SEASON_NAME.get(s, s)} {LEAGUE_NAME[l]}: {len(games)} games")
            time.sleep(0.2)

    with open(os.path.join(out, "schedule.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    men = [r for r in rows if 3 <= r["league_id"] <= 16]
    # per (season, division, city): teams, fields, games
    agg = defaultdict(lambda: {"t": set(), "f": set(), "g": 0})
    divs = defaultdict(set)
    for r in men:
        k = (r["season_id"], r["league_id"], r["city"])
        agg[k]["t"].update([r["team1"], r["team2"]])
        agg[k]["f"].add(field(r["ground"]))
        agg[k]["g"] += 1
        divs[r["season_id"]].add(r["league_id"])

    def write(name, key_fn, label, n_fn):
        acc = defaultdict(lambda: [0, 0, 0])
        totals = defaultdict(int)
        for (s, l, c), v in agg.items():
            k = key_fn(s, l)
            acc[(k, c)][0] += len(v["t"])
            acc[(k, c)][1] += len(v["f"])
            acc[(k, c)][2] += v["g"]
            totals[k] += v["g"]
        with open(os.path.join(out, name), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([label, "city", "teams_per_div", "fields_per_div", "games_per_div", "share_pct"])
            for (k, c), (t, fl, g) in sorted(acc.items(), key=lambda x: (str(x[0][0]), -x[1][2])):
                n = n_fn(k)
                w.writerow([k, c, round(t / n, 1), round(fl / n, 1), round(g / n, 1),
                            round(100 * g / totals[k])])

    write("city_by_season.csv", lambda s, l: SEASON_NAME.get(s, s), "season",
          lambda k: len(divs[next(s for s in divs if SEASON_NAME.get(s, s) == k)]))
    season_count = defaultdict(int)
    for s, ls in divs.items():
        for l in ls:
            season_count[LEAGUE_NAME[l]] += 1
    write("city_by_division.csv", lambda s, l: LEAGUE_NAME[l], "division",
          lambda k: season_count[k])
    print(f"{len(rows)} games written to {out}")


if __name__ == "__main__":
    main()
