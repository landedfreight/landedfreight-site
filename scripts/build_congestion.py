"""Build the Port congestion page (landedfreight.com/ports/congestion/), the one line about it on the
Ports page, and the row of links that joins the pages under /ports/.

Usage:
  python3 scripts/build_congestion.py [SITE_DIR] [--bts ROWS.json] [--la REPORT.json] [--nynj REPORT.json] [--lb_rail TABLE.json]

Everything is drawn from data/congestion.json. It also writes data/port_check.json: the home page tile and the newsletter item. The page is written whole. The line on the Ports page sits between two
comment markers, so the page can be refreshed daily without the port tracker, and build_trackers.py calls apply()
after it rewrites the Ports page.

--bts   records from the BTS dataset y5ut-ibwt as its JSON endpoint returns them (date, indicator, measure1, value1).
--la    one day from the Port of Los Angeles daily operations report, for example
        {"date": "2026-12-28", "imports": 61080, "imports_9": 14259,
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
New rows are checked, merged into data/congestion.json and the page is rebuilt. A failed check changes nothing.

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
ANCHOR = '\n<figure><figcaption>Top 10 U.S. ports, loaded TEUs'     # first build: the line goes under the Ports page's headline numbers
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
OLD = 21                                       # days after which a reading is called old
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
    if key == "la" and not 0 < x["imports_9"] < x["imports"]:
        raise SystemExit("FAIL: Los Angeles boxes at nine days or more do not fit all import boxes")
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
    for k, label, name in (("local_dwell", "Boxes wait for a truck, Los Angeles", "boxes waiting for a truck in Los Angeles"), ("rail_dwell", "Boxes wait for a train, Los Angeles", "boxes waiting for a train in Los Angeles")):
        old = next((r for r in reversed(D["la"]) if k in r and 28 <= (day(x["date"]) - day(r["date"])).days <= 100), None)
        yr = year_ago_la(D["la"], k)
        # A clear move from a year ago says more than the last month or two, so it goes first.
        way = {UP: YEAR_UP, DOWN: YEAR_DOWN}.get(trend(x[k], yr[k]) if yr else None) or (trend(x[k], old[k]) if old else EARLY)
        out.append((f"{x[k]:.1f} days", label, name, level(x[k], LA_NORMAL[k], True), way,
                    f"Before the pandemic: under {LA_NORMAL[k]}." + (f" A year ago: {yr[k]:.1f}." if yr else "") + (f" {bt.mlabel(old['date'][:7]).split()[0]}: {old[k]:.1f}" if old else ""),
                    f"Port of LA · {short(x['date'])}"))
    first = bt.mlabel(N[0]["date"][:7]).split()[0]
    for k, label, name, show in (("dwell", "Boxes sit, NY/NJ", "boxes in New York/New Jersey", lambda v: f"{v:.1f} days"),
                                 ("single", "One-box truck visit, NY/NJ", "one-box truck visits in New York/New Jersey", lambda v: f"{v:.0f} min")):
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


def readings(D):
    """The five headline measures in the order of scores(): latest value, how far it is above its usual level, its date."""
    C, x, ny, N = counts(D), [r for r in D["la"] if "rail_dwell" in r][-1], D["nynj"][-1], D["nynj"]
    ships = mean([r[4] for r in C[-4:]])
    return [(ships, ships / mean([r[4] for r in C if r[0] >= SINCE]), C[-1][0])] + [(x[k], x[k] / LA_NORMAL[k], x["date"]) for k in ("local_dwell", "rail_dwell")] + [
        (ny[k], ny[k] / mean([r[k] for r in N]), ny["date"]) for k in ("dwell", "single")]


def standout(D, S, on):
    """What is worse than usual, furthest above its usual level first. A reading more than OLD days before `on` goes last."""
    R = readings(D)
    return sorted((i for i in range(5) if S[i][3] in (WORSE, RECENT[WORSE])), key=lambda i: ((on - day(R[i][2])).days > OLD, -R[i][1]))


def against(now, yr, show=f1):
    ratio = now / yr
    return ("about twice as long as a year ago" if 1.8 <= ratio <= 2.2 else f"up from {show(yr)} a year ago" if ratio > 1.05 else
            f"down from {show(yr)} a year ago" if ratio < .95 else "about the same as a year ago")


def southern_california(D):
    """True while Long Beach's count is recent and its boxes wait for a train at least about as long as those in Los Angeles."""
    la = [r for r in D["la"] if "rail_9" in r][-1:]
    lb = D.get("lb_rail", [])[-1:]
    return bool(long_beach(D) and la and abs((day(la[0]["date"]) - day(lb[0]["date"])).days) <= 14
                and lb[0]["rail_9"] / lb[0]["rail"] >= .9 * la[0]["rail_9"] / la[0]["rail"])


def headline(D, S, dated=False):
    """(what stands out most, the rest). "Significant" takes twice the usual level for boxes waiting for a train, whose
    usual level is an old low, and half above it for the rest. dated puts the reading's date after its figure."""
    R = readings(D)
    bad = standout(D, S, max(day(r[2]) for r in R))
    ships = {UP: {BETTER: "More ships are waiting than a month earlier, but still fewer than usual", NORMAL: "More ships are waiting than a month earlier, though no more than usual"}}.get(S[0][4], {}).get(S[0][3])
    calm = [i for i in range(5) if i not in bad and not (i == 0 and ships)]
    also = (f"Also worse than usual: {' and '.join(S[i][2] for i in bad[1:])}. " if bad[1:] else "")
    fine = "close to normal" + (" or better" if any(S[i][3] in (BETTER, RECENT[BETTER]) for i in calm) else "")
    if not bad:
        first = "No pinch points stand out right now: ships, boxes and trucks are moving at close to their usual pace" + (" or better" if any(S[i][3] in (BETTER, RECENT[BETTER]) for i in range(5)) else "") + "."
        return first, ships + "." if ships else ""
    k = bad[0]
    now, ratio, date = R[k]
    yr = {1: "local_dwell", 2: "rail_dwell"}.get(k)
    # Easing means lower than a month or two ago, whatever a year ago was.
    ago = next((r[yr] for r in reversed(D["la"]) if yr in r and 28 <= (day(date) - day(r["date"])).days <= 100), None) if yr else None
    easing = (trend(now, ago) if ago else FLAT) == DOWN if yr else S[k][4] == DOWN
    word = ("still a " if easing else "a ") + ("significant " if ratio >= (2 if k == 2 else 1.5) else "") + "pinch point" + (", though easing" if easing else "")
    on = f" ({short(date)})" if dated else ""
    since = f"on average since {bt.mlabel(D['nynj'][0]['date'][:7]).split()[0]}"
    old = year_ago_la(D["la"], yr) if yr else None
    than = against(now, old[yr]) if old else f"against less than {LA_NORMAL[yr]} before the pandemic" if yr else f"against {(f'{now / ratio:.0f}' if k == 4 else f1(now / ratio))} " + (since if k > 2 else "since 2023")
    first = {0: f"The line of ships waiting for a berth is {word}: an average of {f1(now)}{on}, {than}.",
             1: f"Truck pickup in Los Angeles is {word}: boxes wait {now:.1f} days{on}, {than}.",
             2: (f"On-dock rail in Southern California is {word}: boxes in Los Angeles wait {now:.1f} days for a train{on}, {than}." if southern_california(D) else
                 f"On-dock rail in Los Angeles is {word}: boxes wait {now:.1f} days for a train{on}, {than}."),
             3: f"Getting boxes out of New York/New Jersey is {word}: they sit {now:.1f} days{on}, {than}.",
             4: f"Truck visits to New York/New Jersey terminals are {word}: one box takes {now:.0f} minutes{on}, {than}."}[k]
    if ships and calm:
        rest = f"{ships}{' and' if ',' not in ships else ', and'} {'everything else is' if len(calm) > 1 or not also else S[calm[0]][2] + ' are'} {fine}."
    elif calm:
        rest = f"Elsewhere, conditions are {fine}."
    else:
        rest = ships + "." if ships else ""
    return first, (also + rest).strip()


def page_title(D, S):
    """(the page's headline, the bold line under it). The headline names what stands out most; the line gives its figure and the rest."""
    first, rest = headline(D, S)
    detail = first.split(": ", 1)[1]
    bad = standout(D, S, max(day(r[2]) for r in readings(D)))
    if not bad:
        return "No pinch points stand out at U.S. ports right now", f"{detail[0].upper()}{detail[1:]} {rest}".strip()
    if bad[0] == 0:                                              # "an average of 19.3" needs its ships back
        detail = "the line averages " + detail.removeprefix("an average of ").replace(",", " ships,", 1)
    if bad[0] == 1:
        detail = detail.replace(" days", " days for a truck", 1)
    if bad[0] == 3:
        detail = detail.replace("they sit", "boxes sit", 1)
    what, where = {0: ("The line of ships waiting for a berth", "at U.S. ports"),
                   1: ("Truck pickup", "at the Port of Los Angeles"),
                   2: ("On-dock rail", "at Southern California ports" if southern_california(D) else "at the Port of Los Angeles"),
                   3: ("Getting boxes out", "at the Port of New York and New Jersey"),
                   4: ("Terminal time for trucks", "at the Port of New York and New Jersey")}[bad[0]]
    still, easing = ("still ", ", though easing") if ", though easing:" in first else ("", "")
    return f"{what} is {still}the {'main ' if bad[1:] else ''}pinch point {where}{easing}", f"{detail[0].upper()}{detail[1:]} {rest}".strip()


def long_beach(D):
    """The port's count of boxes waiting for a train. Left out once it is more than two weeks behind Los Angeles."""
    late = [(day(r["date"]), r["rail_9"] / r["rail"]) for r in D.get("lb_rail", [])[-1:]]
    la = [(day(r["date"]), r["rail_9"] / r["rail"]) for r in D["la"] if "rail_9" in r][-1:]
    if not late or (day(D["la"][-1]["date"]) - late[0][0]).days > 14:
        return ""
    against = f", against {la[0][1] * 100:.0f}% in Los Angeles on {dlabel(la[0][0].isoformat())}" if la and abs((la[0][0] - late[0][0]).days) <= 14 else ""
    return f"In Long Beach, {late[0][1] * 100:.0f}% of boxes waiting for a train had been there nine days or more on {dlabel(late[0][0].isoformat())}{against}. "


def lines(cap, rows, series, tip, show, months, R=82):
    """Every reading as a dot, joined, with the latest written at the end. Dashed where readings are more than 45 days apart.
    series: [(name, key, color)]; tip(name, value) is the hover text; an axis label every so many months; R is the room for the names.
    A name of more than one word goes under its value."""
    L, H, T, B = 34, 214, 16, 26
    d0, d1 = day(rows[0]["date"]), day(rows[-1]["date"])
    x = lambda d: L + (d - d0).days / (d1 - d0).days * (W - L - R)
    ticks, y = scale(max(r[k] for r in rows for _, k, _ in series if k in r), H, T, B)
    out = "".join(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/><text class="ax" x="{L - 7}" y="{y(t) + 4:.1f}" text-anchor="end">{t:g}</text>' for t in ticks)
    for n in range(d0.year * 12 + d0.month, d1.year * 12 + d1.month):          # n counts months; the first full month is d0's next
        q = dt.date(n // 12, n % 12 + 1, 1)
        if n % months == 0 and x(q) >= L + 8:
            out += f'<text class="ax" x="{x(q):.1f}" y="{H - 8}" text-anchor="middle">{q:%b}{f" {q.year}" if months > 1 else ""}</text>'
    at = {k: y([r[k] for r in rows if k in r][-1]) + 4 for _, k, _ in series}
    hi, lo = sorted(at, key=at.get)
    push = max(0, (34 if any(" " in n for n, _, _ in series) else 15) - (at[lo] - at[hi])) / 2
    at[hi], at[lo] = at[hi] - push, at[lo] + push
    for name, k, color in series:
        pts = [(day(r["date"]), r[k]) for r in rows if k in r]
        for (a, v), (b, w) in zip(pts, pts[1:]):
            dash = ";stroke-dasharray:3 4;opacity:.6" if (b - a).days > 45 else ""
            out += f'<line x1="{x(a):.1f}" y1="{y(v):.1f}" x2="{x(b):.1f}" y2="{y(w):.1f}" style="stroke:var({color});stroke-width:2;stroke-linecap:round{dash}"/>'
        out += "".join(f'<circle cx="{x(a):.1f}" cy="{y(v):.1f}" r="{4 if a == pts[-1][0] else 2.5}" fill="var({color})"><title>{dlabel(a.isoformat(), True)}: {tip(name, v)}</title></circle>' for a, v in pts)
        ex, ey = x(pts[-1][0]) + 9, at[k]
        out += (f'<text class="dl" x="{ex:.1f}" y="{ey:.1f}">{show(pts[-1][1])}</text><text class="ax" x="{ex:.1f}" y="{ey + 15:.1f}">{name}</text>' if " " in name else
                f'<text class="dl" x="{ex:.1f}" y="{ey:.1f}">{name} {show(pts[-1][1])}</text>')
    return f"<figure><figcaption><strong>{cap}</strong></figcaption>{plain(cap, H, out)}</figure>"


def la_chart(D):
    rows = [r for r in D["la"] if "rail_dwell" in r]
    return lines(f"Los Angeles: average days a box sits, since {bt.mlabel(rows[0]['date'][:7])}", rows, [("By train", "rail_dwell", "--cw"), ("By truck", "local_dwell", "--cg")],
                 lambda name, v: f"boxes leaving {name.lower()}, {v:.1f} days", lambda v: f"{v:.1f} days", 6)


def visit_chart(D):
    """Every weekly reading of a truck's time inside a New York/New Jersey terminal. A label a month, then every third or sixth once there are many."""
    rows = D["nynj"]
    span = (day(rows[-1]["date"]) - day(rows[0]["date"])).days / 30
    return lines(f"Minutes inside the terminal, since {bt.mlabel(rows[0]['date'][:7])}", rows, [("One box", "single", "--ce"), ("Drop-off and pickup", "double", "--cg")],
                 lambda name, v: f"{name}, {v:.0f} minutes", lambda v: f"{v:.0f} min", 1 if span < 9 else 3 if span < 15 else 6, 128)


def trip_chart(t):
    """What a 10-minute trip needs, latest month only: the source's readings drop by nearly half in June 2026 in both places at once, unexplained."""
    row = lambda v, color: [("Clear road", 10, "10 min", "--cg", .55, None), ("To be on time", v * 10, f"{v * 10:.0f} min", color, 1, None)]
    return bars(f"Minutes to allow for a 10-minute drive, {bt.mlabel(t[0])}", [("Near Los Angeles and Long Beach", row(t[1], "--cw")), ("Near New York/New Jersey", row(t[2], "--ce"))])


# ---------- the page ----------

def body(D):
    C, x, ny, t = counts(D), D["la"][-1], D["nynj"][-1], D["trucks"][-1]
    last, pk, S = C[-1], max(C, key=lambda r: r[4]), scores(D)
    a, b = f1(mean([r[4] for r in C[-4:]])), f1(mean([r[4] for r in year_ago(C)]))
    since = next((r for r in reversed(C[:-1]) if r[4] >= last[4]), None)
    most = f", the most since {dlabel(since[0], True)}" if since and (day(last[0]) - day(since[0])).days >= 56 else ""
    other_east = last[6] - last[2] if None not in last[5:] else None
    share = lambda k, r=x: r[k] / r["imports"]
    ships = (f"{last[4]} container ships were waiting for a berth on {dlabel(last[0])}{most}. The last four counts average {a}, against {b} a year earlier."
             + (f" The federal count doesn't list New York/New Jersey by itself; East Coast ports other than Savannah had {other_east} between them." if other_east is not None else ""))
    yr, yc = year_ago_la(D["la"], "rail_dwell"), year_ago_la(D["la"], "imports_9")
    boxes = (f"Rail boxes in Los Angeles sit {x['rail_dwell']:.1f} days on average, against " + (f"{yr['rail_dwell']:.1f} a year earlier and " if yr else "") + f"{ny['rail_dwell']:.1f} in New York/New Jersey. "
             + (f"{share('imports_9') * 100:.0f}% of all import boxes in Los Angeles had been there nine days or more on {dlabel(x['date'])}" + (f", up from {share('imports_9', yc) * 100:.0f}%" if yc and share("imports_9", yc) < share("imports_9") else f", down from {share('imports_9', yc) * 100:.0f}%" if yc else "") + (" a year earlier. " if yc else ". "))
             + long_beach(D)).strip()
    since_aug, singles = bt.mlabel(D["nynj"][0]["date"][:7]).split()[0], [r["single"] for r in D["nynj"]]
    usual = mean(singles)
    against = f"about the same as the {usual:.0f}-minute average" if abs(ny["single"] / usual - 1) < .05 else f"against {usual:.0f} on average"
    allow = [f"{v * 10:.0f}" for v in t[1:3]]
    roads = ((f"Near both ports, a truck should allow about {allow[0]} minutes for a drive that takes 10 on a clear road." if allow[0] == allow[1] else
              f"For a drive that takes 10 minutes on a clear road, a truck should allow about {allow[0]} near Los Angeles and {allow[1]} near New York/New Jersey.")
             + " That gets it there on time for 19 trips out of 20.")
    inside = f"A truck dropping off or picking up one box spent {ny['single']:.0f} minutes inside in the week to {dlabel(ny['date'])}, {against} since {since_aug}. Doing both in one visit took {ny['double']:.0f}."
    rail = [r["rail_dwell"] for r in D["nynj"] if "rail_dwell" in r]
    dwell = bars("Average days an import box sits (line = usual)", [
        ("Leaving by truck (NY/NJ: all boxes that left)", [(LA_NAME, x["local_dwell"], f"{x['local_dwell']:.1f} days", "--cw", 1, LA_NORMAL["local_dwell"]),
                              (NY_NAME, ny["dwell"], f"{ny['dwell']:.1f} days", "--ce", 1, mean([r["dwell"] for r in D["nynj"]]))]),
        ("Leaving by train", [(LA_NAME, x["rail_dwell"], f"{x['rail_dwell']:.1f} days", "--cw", 1, LA_NORMAL["rail_dwell"]),
                               (NY_NAME, ny["rail_dwell"], f"{ny['rail_dwell']:.1f} days", "--ce", 1, mean(rail) if len(rail) >= 8 else None)])])
    link = lambda url, text: f'<a href="{url}" rel="noopener">{text}</a>'
    notes = [f"<b>What counts as normal.</b> For ships, the average since 2023. For Los Angeles, {link(LA_NORMAL_URL, 'what the port says was usual before the pandemic')}. New York/New Jersey is judged against its reports since "
             f"{bt.mlabel(D['nynj'][0]['date'][:7])}, the only ones we have (rail since {bt.mlabel(next(r['date'] for r in D['nynj'] if 'rail_dwell' in r)[:7]).split()[0]}). Within 10% counts as in line, and a change under 5% as steady.",
             f"<b>Sources.</b> {link(BTS_URL, 'Bureau of Transportation Statistics')} for ships and truck trips, {link(LA_URL, 'Port of Los Angeles')}, " + (f"{link(LB_URL, 'Port of Long Beach')}, " if long_beach(D) else "") + f"and {link(NY_URL, 'Port Authority of New York and New Jersey')}. "
             f"Older port figures come from archived reports and from {link(HAPAG_URL, 'Hapag-Lloyd')}, {link(LINK_URL, 'Linktrans')} and {link(CARA_URL, 'CARA')}, which pass them on. Some weeks have no ship count, including October to mid-November 2025.",
             "<b>Truck times.</b> The two charts measure different things: driving near the ports, and time inside the terminal. \"To be on time\" means on time for 19 trips out of 20. The drive readings fell by almost half in June 2026 in both places at once, and the source doesn't say why, so we show only the latest month. "
             "The Port Authority's labels are \"single move\" for one box and \"double move\" for a drop-off and a pickup in one visit.",
             "<b>Dwell times.</b> Los Angeles reports boxes leaving by truck (\"local\") apart from those leaving by train. New York/New Jersey gives one figure for boxes leaving the terminal and another for rail. Los Angeles averages don't include Long Beach."]
    lb = D.get("lb_rail", [])[-1:] if long_beach(D) else []
    dates = (f"ships {dlabel(last[0])}, Los Angeles {dlabel(x['date'])}, " + (f"Long Beach {dlabel(lb[0]['date'])}, " if lb else "") + f"New York/New Jersey the week to {dlabel(ny['date'])}, truck trips {bt.mlabel(t[0])}")
    title, under = page_title(D, S)
    return f"""
<div class="kick">Port Congestion</div>
<h1 class="t">{title}</h1>
<p class="dek">Ships waiting for a berth, how long import boxes sit, and truck times at the largest container ports. Each source reports on its own schedule. Latest readings: {dates}. For volumes, origins and freight cost, see the <a href="../ports/">Port Tracker</a>.</p>
<p class="head"><b>{under}</b></p>
<nav class="toc" aria-label="On this page"><a href="#ships">Ships waiting</a><a href="#dwell">Dwell times</a><a href="#trucks">Truck times</a><a href="#sources">Sources and method</a></nav>
{scores_html(S)}
<h2 id="ships">Ships waiting</h2>
<p>{ships}</p>{DUO}{history_chart(C)}{coast_chart(C)}</div>
<h2 id="dwell">Dwell times</h2>
<p>{boxes}</p>{DUO}{dwell}{la_chart(D)}</div>
<h2 id="trucks">Truck times</h2>
{DUO.replace('gap:0 36px', 'gap:28px 36px')}<div><h3>On the roads near the ports</h3><p>{roads}</p>{trip_chart(t)}</div>
<div><h3>Inside New York/New Jersey terminals</h3><p>{inside}</p>{visit_chart(D)}</div></div>
<div class="brief"><p><b>Get the free weekly.</b> U.S. freight by mode and the deals behind it, in your inbox every Monday.</p><div class="form">{bt.FORM}</div></div>
<h2 id="sources">Sources and method</h2>
{"".join(f'<p class="note">{n}</p>' for n in notes)}
"""


def line(D):
    """The one line on the Ports page: the first sentence of the congestion page's headline, with its date, and the link."""
    said = headline(D, scores(D), dated=True)[0]
    return (f'{START}<p id="congestion" style="font-size:15px;margin:0 0 22px"><b>Port congestion.</b> {said} '
            f'<a href="congestion/" style="color:var(--teal);font-weight:600;white-space:nowrap">See more →</a></p>{END}')


# ---------- Port check: the same short reading for the home page tile and the newsletter ----------

S_KEY = {3: "dwell", 4: "single"}


def port_check(D, today=None):
    """{"tile": the home page tile, "item": two sentences for the newsletter}, both led by the measure furthest above normal."""
    today = today or dt.date.today()
    S, C, x, ny = scores(D), counts(D), D["la"][-1], D["nynj"][-1]
    ships, usual = mean([r[4] for r in C[-4:]]), mean([r[4] for r in C if r[0] >= SINCE])
    dates = [C[-1][0], x["date"], x["date"], ny["date"], ny["date"]]
    old = lambda i: (today - day(dates[i])).days > OLD
    bad = standout(D, S, today)
    lead = bad[0] if bad else 2                # nothing above normal: Los Angeles rail, the one to watch
    what = {0: "Ships waiting, all U.S. ports", 1: "Days boxes wait for a truck, Los Angeles", 2: "Days rail boxes sit, Los Angeles", 3: "Days boxes sit, NY/NJ", 4: "Minutes per one-box truck visit, NY/NJ"}[lead]
    k = {1: "local_dwell", 2: "rail_dwell"}.get(lead)
    yr = year_ago_la(D["la"], k)[k] if k and year_ago_la(D["la"], k) else mean([r[4] for r in year_ago(C)]) if lead == 0 else None
    now = {0: ships, 1: x["local_dwell"], 2: x["rail_dwell"], 3: ny["dwell"], 4: ny["single"]}[lead]
    show = (lambda v: f"{v:.0f}") if lead == 4 else f1
    move = None if yr is None else "Up from" if now > yr * 1.05 else "Down from" if now < yr * .95 else "Level with"
    tile = {"v": show(now), "l": what, "c": f"{move} {show(yr)} a year ago" if move else S[lead][3],
            "s": "Port check · " + S[lead][6].replace(" · ", ", ")}

    # Sentence 1: the lead, against a year ago, and whether it moved since last week.
    who = {0: "An average of {n} ships are waiting at U.S. ports", 1: "Boxes waiting for a truck in Los Angeles {v} {n} days", 2: "Rail boxes in Los Angeles {v} {n} days",
           3: "Boxes in New York/New Jersey {v} {n} days", 4: "Dropping off or picking up one box at a New York/New Jersey terminal takes a truck {n} minutes"}[lead]
    ratio = now / yr if yr else 1
    than = (f", against {show(mean([r[S_KEY[lead]] for r in D['nynj']]))} on average since {bt.mlabel(D['nynj'][0]['date'][:7]).split()[0]}" if lead in S_KEY else "" if not yr else ", about twice as long as a year ago" if k and 1.8 <= ratio <= 2.2 else f", against {show(yr)} a year ago")
    week = next((r[k] for r in reversed(D["la"]) if k in r and 6 <= (day(x["date"]) - day(r["date"])).days <= 9), None) if k else None
    # "Little has changed" needs all three to be quiet: the lead, and any ship count or New York/New Jersey report since last week.
    fresh = lambda d: (day(x["date"]) - day(d)).days <= 7
    still = (week is not None and trend(now, week) == FLAT and not (fresh(C[-1][0]) and trend(ships, mean([r[4] for r in C[-5:-1]])) != FLAT)
             and not (fresh(ny["date"]) and trend(ny["dwell"], D["nynj"][-2]["dwell"]) != FLAT))
    first = who.format(n=show(now), v="still sit" if still else "are sitting") + than + "."
    if not bad:
        first = "Nothing we track is worse than usual. " + first
    if still:
        first = "Little has changed. " + first
    if old(lead):
        first = first[:-1] + f", as of {dlabel(dates[lead])}, the latest reading."
    # Sentence 2: ships, then New York/New Jersey, whichever is not the lead.
    before, parts = mean([r[4] for r in C[-8:-4]]), []
    if lead != 0:
        way = {UP: "More ships are waiting", DOWN: "Fewer ships are waiting", FLAT: "About as many ships are waiting"}[trend(ships, before)]
        side = {BETTER: ", though fewer than normal" if trend(ships, before) == UP else "", NORMAL: ", about the normal number", WORSE: ", and more than normal"}[level(ships, usual)]
        parts.append(way + " than a month earlier".replace("than", "as", trend(ships, before) == FLAT) + side + (f" (last federal count {dlabel(dates[0])})" if old(0) else ""))
    if lead not in (3, 4):
        lv = {S[3][3], S[4][3]}
        parts.append("New York/New Jersey is " + ("in line with recent months" if lv == {RECENT[NORMAL]} else "slower than in recent months" if RECENT[WORSE] in lv else "running faster than in recent months")
                     + (f" (week to {dlabel(dates[3])})" if old(3) else ""))
    more = [S[i][2] for i in bad if i != lead and i != 0 and not (i in S_KEY and lead not in S_KEY)]
    if more:
        first += f" Also worse than usual: {' and '.join(more)}."
    joined = parts[0] + (", and " if len(parts) > 1 and "," not in parts[0] else "; " if len(parts) > 1 else "") + (parts[1] if len(parts) > 1 else "")
    return {"tile": tile, "item": first + " " + joined + ".", "dates": {"ships": dates[0], "los_angeles": dates[1], "ny_nj": dates[3]}}


# ---------- the Ports section's own row of links ----------

ROW, ROW_END = "<!-- ports-row:start -->", "<!-- ports-row:end -->"
ROW_CSS = (".prow{border-bottom:1px solid var(--rule)}.prow .wrap{display:flex;flex-wrap:wrap;gap:4px 20px;align-items:baseline;padding-top:10px;padding-bottom:9px;font-size:15px;font-weight:600}"
           ".prow b{font-weight:800}.prow a{color:var(--mute);text-decoration:none}.prow a:hover,.prow a[aria-current]{color:var(--teal)}.prow a[aria-current]{text-decoration:underline;text-underline-offset:5px}")
DRILLS = '<div class="drills">'                # the list of port drill-downs under the port table, once those pages are published


def row(here, up, drills):
    """The row under the masthead. here: overview, congestion or a port's folder. up: the way back to /ports/."""
    links = [("Overview", up, "overview"), ("Congestion", up + "congestion/", "congestion")] + ([("Port by port", up + "#port-by-port", "port")] if drills else [])
    at = here if here in ("overview", "congestion") else "port"
    return (f'{ROW}<style>{ROW_CSS}</style><nav class="prow" aria-label="Ports"><div class="wrap"><b>Ports</b>'
            + "".join(f'<a href="{u or "./"}"{(" aria-current=" + chr(34) + ("page" if here == k else "true") + chr(34)) if k == at else ""}>{n}</a>' for n, u, k in links) + f"</div></nav>{ROW_END}")


def put_rows(site):
    """Put the row on every page of the Ports section. "Port by port" appears only once the overview lists published drill-downs."""
    root = os.path.join(site, "ports")
    read = lambda p: open(p, encoding="utf-8").read()
    top = os.path.join(root, "index.html")
    s = read(top).replace(DRILLS, '<div class="drills" id="port-by-port">')
    drills = 'id="port-by-port"' in s
    pages = {top: ("overview", "", s)}
    for d in sorted(os.listdir(root)):
        p = os.path.join(root, d, "index.html")
        if os.path.exists(p) and 'content="noindex"' not in read(p):          # the unlisted download page stays as it is
            pages[p] = (d, "../", read(p))
    for p, (here, up, s) in pages.items():
        r = row(here, up, drills)
        if ROW in s:
            s = s[:s.index(ROW)] + r + s[s.index(ROW_END) + len(ROW_END):]
        else:
            s = s.replace("</header>", "</header>" + r, 1)
        open(p, "w", encoding="utf-8").write(s)


def apply(site):
    """Write ports/congestion/index.html, the line on the Ports page and the Ports section's row of links."""
    src = os.path.join(site, "data", "congestion.json")
    path = os.path.join(site, "ports", "index.html")
    if not os.path.exists(src):
        return False
    D = json.load(open(src, encoding="utf-8"))
    page = open(path, encoding="utf-8").read()
    if START in page:
        page = page[:page.index(START)] + line(D) + page[page.index(END) + len(END):]
    elif page.count(ANCHOR) == 1:
        page = page.replace(ANCHOR, "\n" + line(D) + ANCHOR)
    else:
        raise SystemExit("FAIL: no place for the congestion line in ports/index.html")
    full = bt.page("Port Congestion", "ports", "Ships waiting for a berth, how long import boxes sit, and truck times at the largest U.S. container ports, each marked against normal.", body(D))
    # The shared template writes links for a page one level down; this one sits two levels down.
    full = full.replace('href="../', 'href="../../').replace('aria-current="page"', 'aria-current="true"', 1)
    full = full.replace('https://landedfreight.com/ports/"', 'https://landedfreight.com/ports/congestion/"', 1).replace("/og/ports.png", "/og/ports-congestion.png", 1)
    os.makedirs(os.path.join(site, "ports", "congestion"), exist_ok=True)
    open(os.path.join(site, "ports", "congestion", "index.html"), "w", encoding="utf-8").write(full)
    open(path, "w", encoding="utf-8").write(page)
    open(os.path.join(site, "data", "port_check.json"), "w", encoding="utf-8").write(json.dumps(port_check(D), ensure_ascii=False, indent=1) + "\n")
    put_rows(site)
    return True


def main(args):
    opts = {}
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
    body(D)                                    # must draw before anything is saved
    save(D, src)
    apply(site)
    print(f"congestion: ships {D['ships'][-1][0]}, Los Angeles {D['la'][-1]['date']}, NY/NJ {D['nynj'][-1]['date']}, trucks {D['trucks'][-1][0]}")


def save(D, path):
    one = lambda rows: "[\n" + ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in rows) + "\n ]"
    open(path, "w", encoding="utf-8").write("{\n" + ",\n".join(f' "{k}": {one(D[k])}' for k in ("ships", "trucks", "la", "lb", "lb_rail", "nynj")) + "\n}\n")


if __name__ == "__main__":
    main(sys.argv[1:])
