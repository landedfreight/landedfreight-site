"""Build the congestion section of the Ports page (landedfreight.com/ports/#congestion).

Usage:
  python3 scripts/build_congestion.py [SITE_DIR] [--bts ROWS.json] [--la REPORT.json] [--nynj REPORT.json] [--lb_rail TABLE.json]
  python3 scripts/build_congestion.py [SITE_DIR] --remove      (takes the section off the page; the data stays)

The section sits in ports/index.html between two comment markers and is drawn only from data/congestion.json, so it
can be refreshed daily without the port tracker. build_trackers.py calls apply() after it rewrites the Ports page.

--bts   records from the BTS dataset y5ut-ibwt as its JSON endpoint returns them (date, indicator, measure1, value1).
--la    one day from the Port of Los Angeles daily operations report, for example
        {"date": "2026-12-28", "imports": 61080, "days_0_4": 29408, "days_5_8": 17413, "imports_9": 14259,
         "local_dwell": 3.3, "rail_dwell": 6.3, "rail": 17175, "rail_9": 6104}
--nynj  one week from the Port Authority of New York and New Jersey's Port Supply Chain Update (a picture on its
        Shippers page under Cargo Visibility Tools, so it has to be read in a browser), for example
        {"date": "2026-12-20", "single": 48.98, "double": 71.39, "visits": 82161, "containers": 32495,
         "dwell": 4.28, "rail_dwell": 2.47}
--lb_rail  one day of the Port of Long Beach table, all terminals added up: {"date": "2026-12-29", "rail": 25452, "rail_9": 11705}
"via" on a saved row names who passed the port's figure on where the original is no longer posted;
"archive" is the Internet Archive's copy of the port's own report. "lb" is Long Beach local boxes: date, average days (kept, not shown).
"lb_rail" is the Port of Long Beach's Rail Dwell Data table: boxes for all terminals together, and those there 9+ days.
The port's site refuses automated visits, so a person has to read it. The sentence disappears once it is two weeks old.
"date" is the date printed on the report, never today's date.
New rows are checked, merged into data/congestion.json and the section is rebuilt. A failed check changes nothing.

Public sources only: BTS (U.S. government work), the ports of Los Angeles and Long Beach, and the Port Authority of NY and NJ. No PMSA dwell averages (licensed).
"""
import datetime as dt
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trackers as bt  # noqa: E402

START, END = "<!-- congestion:start -->", "<!-- congestion:end -->"
ANCHOR = '<h2 id="cost">'                     # first build: the section goes in front of this heading
TOC_AT, TOC_LINK = '<a href="#cost">', '<a href="#congestion">How congested the ports are</a>'
BTS_URL = "https://data.bts.gov/Research-and-Statistics/Supply-Chain-and-Freight-Indicators/y5ut-ibwt/about_data"
LA_URL = "https://portoflosangeles.org/business/operations"
LB_URL = "https://polb.com/cargo-nav/port-operations/"
# Before the 2020 import surge local boxes stayed under four days and rail boxes under two, says the port itself.
LA_NORMAL = {"local_dwell": 4, "rail_dwell": 2}
LA_NORMAL_URL = "https://portoflosangeles.org/references/2021-news-releases/news_102931_cargofee"
HAPAG_URL = "https://www.hapag-lloyd.com/en/services-information/operational-updates/updates.html"
LINK_URL = "https://us.link-trans.com/resources/freight-market-insights/weekly-update-2026-12-02"
RETOLD = ("Hapag-Lloyd", "Linktrans", "FreightWaves")
CARA_URL = "https://corporate-america.com/blog/"
SINCE = "2023-01-01"                           # ships: "normal" is the average since the pandemic backlog cleared
NY_URL = "https://www.panynj.gov/port/en/our-customers/shippers.html"
SHIPS = {"LA-LB": 1, "Savannah": 2, "All Other Ports": 3, "All U.S. Container Ports": 4, "West": 5, "East": 6, "Gulf": 7}
TRUCKS = {"PTI Around Port of Los Angeles-Long Beach": 1, "PTI Around Port of New York-New Jersey": 2,
          "Average Truck Speed in MPH Around Port of Los Angeles-Long Beach": 3,
          "Average Truck Speed in MPH Around Port of New York-New Jersey": 4}

day = dt.date.fromisoformat


def dlabel(d, year=False):
    x = day(d)
    return f"{bt.MONTHS[x.month - 1]} {x.day}" + (f", {x.year}" if year else "")


def mean(xs):
    return sum(xs) / len(xs)


def f1(x):
    return f"{x + 1e-9:.1f}"                   # 10.25 shows as 10.3, not 10.2


def year_ago(rows):
    """The last four rows up to the same week a year earlier."""
    cut = (day(rows[-1][0]) - dt.timedelta(days=361)).isoformat()
    return [r for r in rows if r[0] <= cut][-4:]


def counts(D):
    """Ship counts whose parts add up to the published total (one BTS row, Feb 1, 2022, does not)."""
    return [r for r in D["ships"] if r[4] is not None and r[1] + r[2] + r[3] == r[4]]


# ---------- new data ----------

def merge(rows, new, width):
    have = {r[0]: list(r) for r in rows}
    for key, col, val in new:
        have.setdefault(key, [key] + [None] * (width - 1))[col] = val
    return [have[k] for k in sorted(have)]


def add_bts(D, recs):
    ships, trucks = [], []
    for r in recs:
        ind, m, d, v = r["indicator"], r.get("measure1"), r["date"][:10], float(r["value1"])
        if ind.startswith("Number of Containerships") and m in SHIPS:
            ships.append((d, SHIPS[m], int(v)))
        elif ind in TRUCKS and not m:
            trucks.append((d[:7], TRUCKS[ind], v))
    out = dict(D, ships=merge(D["ships"], ships, 8), trucks=merge(D["trucks"], trucks, 5))
    for k in {s[0] for s in ships}:
        r = next(x for x in out["ships"] if x[0] == k)
        if None in r[1:5] or r[1] + r[2] + r[3] != r[4]:
            raise SystemExit(f"FAIL: ship counts for {k} are incomplete or do not add up: {r}")
    for r in out["trucks"]:
        if None in r[1:5]:
            raise SystemExit(f"FAIL: truck row {r[0]} is incomplete: {r}")
    return out


def add_report(D, key, x):
    if day(x["date"]) > dt.date.today():
        raise SystemExit(f"FAIL: {key} report is dated in the future: {x['date']}")
    if key == "la" and x["days_0_4"] + x["days_5_8"] + x["imports_9"] != x["imports"]:
        raise SystemExit("FAIL: Los Angeles boxes by age do not add up to all import boxes")
    if "rail_9" in x and not 0 < x["rail_9"] <= x["rail"]:
        raise SystemExit(f"FAIL: {key} rail boxes at nine days or more exceed all rail boxes")
    if key == "nynj" and not (0 < x["single"] < x["double"] and x["visits"] > 0 and x["containers"] > 0):
        raise SystemExit("FAIL: New York/New Jersey figures do not fit together")
    if key != "lb_rail" and not all(0 < x[k] < 30 for k in ("rail_dwell", "local_dwell" if key == "la" else "dwell")):
        raise SystemExit(f"FAIL: {key} days on the terminal look wrong")
    return dict(D, **{key: sorted([r for r in D[key] if r["date"] != x["date"]] + [x], key=lambda r: r["date"])})


# ---------- drawing ----------

W = 400                                        # every chart is drawn half a column wide; two sit side by side
# One color per place in every chart: teal Los Angeles and the West Coast, amber New York/New Jersey and its coast.
COLORS = ("--cw:light-dark(#0d7680,#16a3b0);--ce:light-dark(#b87400,#c98a1a);--cs:light-dark(#b8325a,#e0638d);--cg:light-dark(#8d817a,#83766e)")
DUO = f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:0 36px;{COLORS}">'
LA_NAME, NY_NAME = "Los Angeles", "NY/NJ"


def scale(top, H, T, B):
    step = max(1, bt.nice_step(top, 4))
    hi = top * 1.04
    return [step * k for k in range(int(hi / step) + 1)], lambda v: T + (H - T - B) * (1 - v / hi)


def history_chart(C):
    """Every count since 2021 as one area, with the peak and the latest count written on it."""
    L, R, H, T, B = 34, 30, 230, 24, 26
    first, last = day(C[0][0]), day(C[-1][0])
    n = round((last - first).days / 7) + 1
    vals = [None] * n
    for r in C:
        vals[round((day(r[0]) - first).days / 7)] = r[4]
    x = lambda i: L + i * (W - L - R) / (n - 1)
    ticks, y = scale(max(v for v in vals if v is not None), H, T, B)
    segs, prev = [], None
    for i, v in enumerate(vals):
        if v is None:
            continue
        if prev is None or i - prev > 3:       # a gap longer than two missing weeks stays open
            segs.append([])
        segs[-1].append((x(i), y(v)))
        prev = i
    body = ""
    for g in segs:
        pts = " ".join(f"{a:.1f},{b:.1f}" for a, b in g)
        body += (f'<polygon fill="var(--ink)" opacity=".12" points="{g[0][0]:.1f},{y(0):.1f} {pts} {g[-1][0]:.1f},{y(0):.1f}"/>'
                 f'<polyline fill="none" stroke="var(--ink)" stroke-width="1.6" stroke-linejoin="round" points="{pts}"/>')
    pk = max(range(n), key=lambda i: vals[i] or 0)
    starts = [first + dt.timedelta(weeks=i) for i in range(n)]
    for i in range(1, n):
        if starts[i].year != starts[i - 1].year:
            body += f'<text class="ax" x="{x(i):.1f}" y="{H - 8}" text-anchor="middle">{starts[i].year}</text>'
    pd = max(C, key=lambda r: r[4])[0]
    body += (f'<text class="dl" x="{x(pk) + 9:.1f}" y="{y(vals[pk]) + 7:.1f}" style="paint-order:stroke;stroke:var(--bg);stroke-width:5px">{vals[pk]} in {bt.mlabel(pd[:7])}</text>'
             f'<circle cx="{x(n - 1):.1f}" cy="{y(vals[-1]):.1f}" r="4" fill="var(--ink)" stroke="var(--bg)" stroke-width="2"/>'
             f'<text class="dl" x="{x(n - 1) + 8:.1f}" y="{y(vals[-1]) + 4:.1f}">{vals[-1]}</text>')
    grid = "".join(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/><text class="ax" x="{L - 7}" y="{y(t) + 4:.1f}" text-anchor="end">{t:g}</text>' for t in ticks)
    data = {"m": [f"Week of {d:%b} {d.day}, {d.year}" for d in starts], "s": [["Ships waiting", vals]], "L": L, "R": R, "W": W, "f": ["int", "ships"]}
    cap = f"All U.S. ports, every count since {bt.mlabel(C[0][0][:7])}"
    return (f"<figure><figcaption><strong>{cap}</strong></figcaption>"
            + f'<svg class="chart" data-d="{html.escape(json.dumps(data))}" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(cap)}">{grid}{body}'
            f'<line class="cross" x1="0" x2="0" y1="{T}" y2="{H - B}" visibility="hidden"/><rect class="hit" x="{L}" y="{T}" width="{W - L - R}" height="{H - T - B}" fill="transparent"/></svg></figure>')


def coast_chart(C, months=13):
    """Average count by month, stacked by coast. East Coast ports other than Savannah are the closest BTS gets to NY/NJ."""
    L, R, H, T, B = 34, 30, 230, 24, 26
    parts = [("Other East Coast, incl. NY/NJ", "--ce", lambda r: r[6] - r[2]), ("Savannah", "--cs", lambda r: r[2]),
             ("West Coast", "--cw", lambda r: r[5]), ("Gulf Coast", "--cg", lambda r: r[7])]
    good = [r for r in C if None not in r[5:] and sum(r[5:]) == r[4]]
    end = int(C[-1][0][:4]) * 12 + int(C[-1][0][5:7]) - 1
    keys = [f"{k // 12}-{k % 12 + 1:02d}" for k in range(end - months + 1, end + 1)]
    rows = [[r for r in good if r[0][:7] == k] for k in keys]
    ticks, y = scale(max(mean([r[4] for r in rs]) for rs in rows if rs), H, T, B)
    band = (W - L - R) / months
    out = "".join(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/><text class="ax" x="{L - 7}" y="{y(t) + 4:.1f}" text-anchor="end">{t:g}</text>' for t in ticks)
    for i, (k, rs) in enumerate(zip(keys, rows)):
        mid = L + (i + .5) * band
        out += f'<text class="ax" x="{mid:.1f}" y="{H - 8}" text-anchor="middle">{bt.mlabel(k)[0]}</text>'
        if not rs:
            continue
        base = 0
        for name, color, f in parts:
            v = mean([f(r) for r in rs])
            if v:
                out += (f'<rect x="{mid - band * .36:.1f}" y="{y(base + v) + .8:.1f}" width="{band * .72:.1f}" height="{max(y(base) - y(base + v) - 1.6, .8):.1f}" fill="var({color})">'
                        f"<title>{html.escape(name)}, {bt.mlabel(k)}: {f1(v)}</title></rect>")
            base += v
        out += f'<text class="dl" x="{mid:.1f}" y="{y(base) - 5:.1f}" text-anchor="middle">{base + 1e-9:.0f}</text>'
    cap = f"By coast, average count each month, {bt.mlabel(keys[0])} to {bt.mlabel(keys[-1])}"
    key = "".join(f'<span style="white-space:nowrap;margin-right:12px"><i style="display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;background:var({c})"></i>{n}</span>' for n, c, _ in parts)
    return (f'<figure><figcaption><strong>{cap}</strong></figcaption>{plain(cap, H, out)}<div class="cap" style="font-size:13px;margin-top:4px">{key}</div></figure>')


def plain(caption, H, body):
    """A chart whose values are written on it. Not class "chart": the page's hover code expects every .chart to carry data."""
    body = body.replace('class="grid"', 'style="stroke:var(--rule);stroke-width:1"').replace('class="ax"', 'style="font-size:12px;fill:var(--mute)"').replace('class="dl"', 'style="font-size:12.5px;font-weight:600;fill:var(--ink)"')
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(caption)}" style="width:100%;height:auto;display:block">{body}</svg>'


def bars(caption, groups):
    """Horizontal bars with the value written at the end. groups: [(heading or None, [(label, value, text, color, opacity, normal or None)])]"""
    L, R, bar, y = 96, 72, 22, 4
    top = max(max(v, n or 0) for _, rows in groups for _, v, _, _, _, n in rows)
    out = []
    for head, rows in groups:
        if head:
            out.append(f'<text class="ax" x="0" y="{y + 12}">{html.escape(head)}</text>')
            y += 20
        for label, v, text, color, op, normal in rows:
            w = v / top * (W - L - R)
            out.append(f'<text class="dl" x="0" y="{y + 15.5}">{html.escape(label)}</text>'
                       f'<path fill="var({color})" opacity="{op}" d="M{L} {y}h{w - 4:.1f}a4 4 0 0 1 4 4v{bar - 8}a4 4 0 0 1 -4 4H{L}z"/>'
                       f'<text class="dl" x="{max(w, (normal or 0) / top * (W - L - R)) + L + 8:.1f}" y="{y + 15.5}">{html.escape(text)}</text>')
            if normal:
                n = L + normal / top * (W - L - R)
                out.append(f'<line x1="{n:.1f}" x2="{n:.1f}" y1="{y - 2}" y2="{y + bar + 2}" style="stroke:var(--bg);stroke-width:5"/><line x1="{n:.1f}" x2="{n:.1f}" y1="{y - 3}" y2="{y + bar + 3}" style="stroke:var(--ink);stroke-width:2"/>')
            y += bar + 6
        y += 8
    return f'<figure><figcaption><strong>{html.escape(caption)}</strong></figcaption>{plain(caption, y - 8, "".join(out))}</figure>'


# ---------- good or bad, better or worse ----------

BETTER, NORMAL, WORSE = "Better than normal", "Normal", "Worse than normal"
# New York/New Jersey history is only months long, so it is judged against that and says so.
RECENT = {BETTER: "Better than recent months", NORMAL: "In line with recent months", WORSE: "Worse than recent months"}
UP, FLAT, DOWN, EARLY = "getting worse", "steady", "getting better", "too early to tell"
YEAR_UP, YEAR_DOWN = "up from a year ago", "down from a year ago"     # every measure here is one where lower is better


def level(now, normal, ceiling=False):
    """Within 10% of a usual level is normal. A ceiling ("under four days") is normal anywhere below it."""
    if ceiling:
        return NORMAL if now <= normal else WORSE
    return BETTER if now < normal * .9 else WORSE if now > normal * 1.1 else NORMAL


def trend(now, before):
    return UP if now > before * 1.05 else DOWN if now < before * .95 else FLAT


def year_ago_la(L, key):
    """The port's reading closest to a year before the latest, within a month; the port's own report before a retold one."""
    off = lambda r: abs((day(L[-1]["date"]) - day(r["date"])).days - 365)
    near = [r for r in L if key in r and off(r) <= 30]
    return min(near, key=lambda r: (r.get("via") in RETOLD, off(r))) if near else None


def scores(D):
    """The five headline measures: (number, label, short name, level, direction, what it was judged against, source and date)."""
    C, L, N = counts(D), [r for r in D["la"] if "rail_dwell" in r], D["nynj"]
    x, ny = L[-1], N[-1]
    ships = [r[4] for r in C]
    now, prev, usual = mean(ships[-4:]), mean(ships[-8:-4]), mean([r[4] for r in C if r[0] >= SINCE])
    out = [(f1(now), "Ships waiting, all U.S. ports", "ships waiting", level(now, usual), trend(now, prev),
            f"Average of last four counts. Average since 2023: {f1(usual)}. Previous four counts: {f1(prev)}", f"BTS · {short(C[-1][0])}")]
    for k, label, name in (("local_dwell", "Local boxes sit, Los Angeles", "local boxes in Los Angeles"), ("rail_dwell", "Rail boxes sit, Los Angeles", "rail boxes in Los Angeles")):
        old = next((r for r in reversed(D["la"]) if k in r and 28 <= (day(x["date"]) - day(r["date"])).days <= 100), None)
        yr = year_ago_la(D["la"], k)
        # A clear move from a year ago says more than the last month or two, so it goes first.
        way = {UP: YEAR_UP, DOWN: YEAR_DOWN}.get(trend(x[k], yr[k]) if yr else None) or (trend(x[k], old[k]) if old else EARLY)
        out.append((f"{x[k]:.1f} days", label, name, level(x[k], LA_NORMAL[k], True), way,
                    f"Before the pandemic: under {LA_NORMAL[k]}." + (f" A year ago: {yr[k]:.1f}." if yr else "") + (f" {bt.mlabel(old['date'][:7]).split()[0]}: {old[k]:.1f}" if old else ""),
                    f"Port of LA · {short(x['date'])}"))
    first = bt.mlabel(N[0]["date"][:7]).split()[0]
    for k, label, name, show in (("dwell", "Boxes sit, NY/NJ", "boxes in New York/New Jersey", lambda v: f"{v:.1f} days"),
                                 ("single", "Truck visit, NY/NJ terminal", "truck visits in New York/New Jersey", lambda v: f"{v:.0f} min")):
        usual, prev = mean([r[k] for r in N]), mean([r[k] for r in N[-5:-1]])
        num = lambda v: show(v).split()[0]
        out.append((show(ny[k]), label, name, RECENT[level(ny[k], usual)], trend(ny[k], prev),
                    f"Average since {first}: {num(usual)}. Previous four reports: {num(prev)}", f"Port Authority · week to {short(ny['date'])}"))
    return out


def short(d):
    return f"{day(d):%b} {day(d).day}"


def scores_html(S):
    ink = {BETTER: "light-dark(#2f7d3b,#6fbf7a)", NORMAL: "var(--mute)", WORSE: "var(--neg)", UP: "var(--neg)", FLAT: "var(--mute)", EARLY: "var(--mute)", DOWN: "light-dark(#2f7d3b,#6fbf7a)"}
    ink.update({RECENT[k]: ink[k] for k in RECENT})
    ink.update({YEAR_UP: ink[UP], YEAR_DOWN: ink[DOWN]})
    mark = {UP: "▲", FLAT: "▬", DOWN: "▼", YEAR_UP: "▲", YEAR_DOWN: "▼"}
    line = lambda w: f'<div class="c" style="color:{ink[w]}"><span aria-hidden="true" style="font-size:10px;margin-right:5px">{mark.get(w, "●")}</span>{w[0].upper() + w[1:]}</div>'
    return '<div class="stats">' + "".join(f'<div><b>{a}</b><div class="l">{b}</div>{line(lv)}{line(tr)}<div class="s">{why}</div><div class="s">{src}</div></div>'
                                           for a, b, _, lv, tr, why, src in S) + "</div>"


def verdict(S):
    words = ["None", "One", "Two", "Three", "Four", "All five"]
    say = lambda xs: " and ".join([", ".join(xs[:-1]), xs[-1]] if len(xs) > 1 else xs)
    be = lambda n: "is" if n < 2 else "are"
    bad, rising = [r[2] for r in S if r[3] in (WORSE, RECENT[WORSE])], [r[2] for r in S if r[4] == UP]
    year = [r[2] for r in S if r[4] == YEAR_UP]
    return (f"{words[len(bad)]} of the five measures {be(len(bad))} worse than usual" + (f": {say(bad)}" + (f", {YEAR_UP}" if bad == year else "") + ". " if bad else ". ")
            + (f"{say(year)[0].upper() + say(year)[1:]} are {YEAR_UP}. " if year and bad != year else "")
            + f"{words[len(rising)]} {be(len(rising))} getting worse" + (f": {say(rising)}." if rising else "."))


def long_beach(D):
    """The port's count of boxes waiting for a train. Left out once it is more than two weeks behind Los Angeles."""
    late = [(day(r["date"]), r["rail_9"] / r["rail"]) for r in D.get("lb_rail", [])[-1:]]
    la = [(day(r["date"]), r["rail_9"] / r["rail"]) for r in D["la"] if "rail_9" in r][-1:]
    if not late or (day(D["la"][-1]["date"]) - late[0][0]).days > 14:
        return ""
    against = f", against {la[0][1] * 100:.0f}% in Los Angeles on {dlabel(la[0][0].isoformat())}" if la and abs((la[0][0] - late[0][0]).days) <= 14 else ""
    return f"In Long Beach, {late[0][1] * 100:.0f}% of boxes waiting for a train had been there nine days or more on {dlabel(late[0][0].isoformat())}{against}. "


def la_chart(D):
    """Every reading of the port's average days since January 2025. Dashed where readings are more than 45 days apart."""
    L, R, H, T, B = 34, 82, 214, 16, 26
    rows = [r for r in D["la"] if "rail_dwell" in r]
    d0, d1 = day(rows[0]["date"]), day(rows[-1]["date"])
    x = lambda d: L + (d - d0).days / (d1 - d0).days * (W - L - R)
    series = [("Rail", "rail_dwell", "--cw"), ("Local", "local_dwell", "--cg")]
    ticks, y = scale(max(r[k] for r in rows for _, k, _ in series if k in r), H, T, B)
    out = "".join(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/><text class="ax" x="{L - 7}" y="{y(t) + 4:.1f}" text-anchor="end">{t:g}</text>' for t in ticks)
    q = dt.date(d0.year, 7, 1)
    while q <= d1:
        out += f'<text class="ax" x="{x(q):.1f}" y="{H - 8}" text-anchor="middle">{q:%b} {q.year}</text>'
        q = dt.date(q.year + (q.month == 7), 1 if q.month == 7 else 7, 1)
    for name, k, color in series:
        pts = [(day(r["date"]), r[k]) for r in rows if k in r]
        for (a, v), (b, w) in zip(pts, pts[1:]):
            dash = ";stroke-dasharray:3 4;opacity:.6" if (b - a).days > 45 else ""
            out += f'<line x1="{x(a):.1f}" y1="{y(v):.1f}" x2="{x(b):.1f}" y2="{y(w):.1f}" style="stroke:var({color});stroke-width:2;stroke-linecap:round{dash}"/>'
        out += "".join(f'<circle cx="{x(a):.1f}" cy="{y(v):.1f}" r="{4 if a == pts[-1][0] else 2.5}" fill="var({color})"><title>{name} boxes, {dlabel(a.isoformat(), True)}: {v:.1f} days</title></circle>' for a, v in pts)
        out += f'<text class="dl" x="{x(pts[-1][0]) + 9:.1f}" y="{y(pts[-1][1]) + 4:.1f}">{name} {pts[-1][1]:.1f}</text>'
    cap = f"Los Angeles: average days a box sits, since {bt.mlabel(rows[0]['date'][:7])}"
    return f"<figure><figcaption><strong>{cap}</strong></figcaption>{plain(cap, H, out)}</figure>"


# ---------- the section ----------

def section(D):
    C, x, ny, t = counts(D), D["la"][-1], D["nynj"][-1], D["trucks"][-1]
    last, pk, S = C[-1], max(C, key=lambda r: r[4]), scores(D)
    a, b = f1(mean([r[4] for r in C[-4:]])), f1(mean([r[4] for r in year_ago(C)]))
    since = next((r for r in reversed(C[:-1]) if r[4] >= last[4]), None)
    most = f", the most since {dlabel(since[0], True)}" if since and (day(last[0]) - day(since[0])).days >= 56 else ""
    other_east = last[6] - last[2] if None not in last[5:] else None
    share = lambda k, r=x: r[k] / r["imports"]
    trip = [round(v * 10) for v in t[1:3]]
    month = bt.mlabel(t[0]).split()[0]
    ships = (f"{last[4]} container ships were waiting for a berth on {dlabel(last[0])}{most}. The last four counts average {a}, against {b} a year earlier."
             + (f" The federal count doesn't list New York/New Jersey by itself; East Coast ports other than Savannah had {other_east} between them." if other_east is not None else ""))
    yr, yc = year_ago_la(D["la"], "rail_dwell"), year_ago_la(D["la"], "imports_9")
    boxes = (f"Rail boxes in Los Angeles sit {x['rail_dwell']:.1f} days on average, against " + (f"{yr['rail_dwell']:.1f} a year earlier and " if yr else "") + f"{ny['rail_dwell']:.1f} in New York/New Jersey. "
             + (f"{share('imports_9') * 100:.0f}% of all import boxes in Los Angeles had been there nine days or more on {dlabel(x['date'])}" + (f", up from {share('imports_9', yc) * 100:.0f}%" if yc and share("imports_9", yc) < share("imports_9") else f", down from {share('imports_9', yc) * 100:.0f}%" if yc else "") + (" a year earlier. " if yc else ". "))
             + long_beach(D)
             + (f"Near Los Angeles and New York/New Jersey, a truck trip that takes 10 minutes on a clear road needed about {trip[0]} to be reliably on time in {month}." if trip[0] == trip[1] else
                f"A truck trip that takes 10 minutes on a clear road needed about {trip[0]} near Los Angeles and {trip[1]} near New York/New Jersey to be reliably on time in {month}."))
    rail = [r["rail_dwell"] for r in D["nynj"] if "rail_dwell" in r]
    dwell = bars("Average days an import box sits (line = usual)", [
        ("On the terminal*", [(LA_NAME, x["local_dwell"], f"{x['local_dwell']:.1f} days", "--cw", 1, LA_NORMAL["local_dwell"]),
                              (NY_NAME, ny["dwell"], f"{ny['dwell']:.1f} days", "--ce", 1, mean([r["dwell"] for r in D["nynj"]]))]),
        ("Going out by rail", [(LA_NAME, x["rail_dwell"], f"{x['rail_dwell']:.1f} days", "--cw", 1, LA_NORMAL["rail_dwell"]),
                               (NY_NAME, ny["rail_dwell"], f"{ny['rail_dwell']:.1f} days", "--ce", 1, mean(rail) if len(rail) >= 8 else None)])])
    link = lambda url, text: f'<a href="{url}" rel="noopener">{text}</a>'
    note = (f"Normal means the average since 2023 for ships and {link(LA_NORMAL_URL, 'what the port says was usual before the pandemic')} for Los Angeles. New York/New Jersey is judged against its reports since "
            f"{bt.mlabel(D['nynj'][0]['date'][:7])}, the only ones we have (rail since {bt.mlabel(next(r['date'] for r in D['nynj'] if 'rail_dwell' in r)[:7]).split()[0]}). Within 10% counts as in line, and a change under 5% as steady. "
            f"Sources: {link(BTS_URL, 'BTS')}, {link(LA_URL, 'Port of Los Angeles')}, " + (f"{link(LB_URL, 'Port of Long Beach')}, " if long_beach(D) else "") + f"and {link(NY_URL, 'Port Authority of New York and New Jersey')}. "
            f"Older port figures come from archived reports and from {link(HAPAG_URL, 'Hapag-Lloyd')}, {link(LINK_URL, 'Linktrans')} and {link(CARA_URL, 'CARA')}, which pass them on. Some weeks have no ship count, including October to mid-November 2025. "
            "*Los Angeles gives local cargo, New York/New Jersey gives boxes leaving the terminal. Los Angeles figures don't include Long Beach.")
    return (f'{START}<h2 id="congestion">How congested the ports are</h2><p class="take">{verdict(S)}</p>' + scores_html(S)
            + f'<section class="trend" id="ships"><h3>Ships waiting</h3><p>{ships}</p>{DUO}{history_chart(C)}{coast_chart(C)}</div></section>'
            + f'<section class="trend" id="dwell"><h3>Dwell times</h3><p>{boxes}</p>{DUO}{dwell}{la_chart(D)}</div></section>'
            + f'<p class="note">{note}</p>' + END)


def apply(site):
    """Put the current section into ports/index.html, replacing the one there."""
    src = os.path.join(site, "data", "congestion.json")
    path = os.path.join(site, "ports", "index.html")
    if not os.path.exists(src):
        return False
    sec = section(json.load(open(src, encoding="utf-8")))
    page = open(path, encoding="utf-8").read()
    if START in page:
        page = page[:page.index(START)] + sec + page[page.index(END) + len(END):]
    elif page.count(ANCHOR) == 1:
        page = page.replace(ANCHOR, sec + ANCHOR)
    else:
        raise SystemExit("FAIL: no place for the congestion section in ports/index.html")
    if TOC_LINK not in page:
        page = page.replace(TOC_AT, TOC_LINK + TOC_AT, 1)
    open(path, "w", encoding="utf-8").write(page)
    return True


def remove(site):
    """Take the section out again, e.g. before applying a patch made against the page without it."""
    path = os.path.join(site, "ports", "index.html")
    page = open(path, encoding="utf-8").read()
    if START in page:
        page = page[:page.index(START)] + page[page.index(END) + len(END):]
    open(path, "w", encoding="utf-8").write(page.replace(TOC_LINK, "", 1))


def main(args):
    opts = {}
    if "--remove" in args:
        args.remove("--remove")
        return remove(args[0] if args else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    for k in ("--bts", "--la", "--nynj", "--lb_rail"):
        if k in args:
            i = args.index(k)
            opts[k] = json.load(open(args[i + 1], encoding="utf-8"))
            del args[i:i + 2]
    site = args[0] if args else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    src = os.path.join(site, "data", "congestion.json")
    D = json.load(open(src, encoding="utf-8"))
    if "--bts" in opts:
        D = add_bts(D, opts["--bts"])
    for k in ("la", "nynj", "lb_rail"):
        if "--" + k in opts:
            D = add_report(D, k, opts["--" + k])
    section(D)                                 # must draw before anything is saved
    save(D, src)
    apply(site)
    print(f"congestion: ships {D['ships'][-1][0]}, Los Angeles {D['la'][-1]['date']}, NY/NJ {D['nynj'][-1]['date']}, trucks {D['trucks'][-1][0]}")


def save(D, path):
    one = lambda rows: "[\n" + ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in rows) + "\n ]"
    open(path, "w", encoding="utf-8").write("{\n" + ",\n".join(f' "{k}": {one(D[k])}' for k in ("ships", "trucks", "la", "lb", "lb_rail", "nynj")) + "\n}\n")


if __name__ == "__main__":
    main(sys.argv[1:])
