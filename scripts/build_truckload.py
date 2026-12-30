"""Build the Truck & rail tracker (landedfreight.com/truckload) from FRED and data/carriers.json.

Usage: python3 scripts/build_truckload.py [SITE_DIR] [--cache DIR]
Operating ratio = 1 - operating income / revenue, on total reported revenue including fuel, for every carrier.
"""
import html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trackers as bt
import build_macro as bm

bm.SERIES.update({
    "HTRUCKSSAAR": ("Medium and heavy truck sales (Classes 4\u2060–\u20608)", "m_saar", "BEA", "Trucks over 14,000 lb, seasonally adjusted annual rate"),
    "TRUCKD11": ("Truck tonnage index", "index", "BTS, from American Trucking Associations data", "Seasonally adjusted, 2015 = 100"),
    "RAILFRTINTERMODALD11": ("Rail intermodal units", "units", "BTS, from AAR data", "Monthly, seasonally adjusted"),
    "PCU482111482111412": ("Rail intermodal prices", "index", "BLS", "Producer price index"),
})
_f = bm.fmt
bm.fmt = lambda k, v: f"{v * 1e3:,.0f}K" if k == "m_saar" else f"{v / 1e6:.2f}M" if k == "units" else _f(k, v)
e = html.escape


CSS = """
.ort a{text-decoration:none;font-weight:600}.ort a:hover{text-decoration:underline}.tkr{font-size:12px;color:var(--mute)}
.num tr.g th{text-align:left;color:var(--ink);font-weight:800;font-size:15px;padding:18px 0 6px}
.num td.better{color:var(--teal);font-weight:600}.num td.worse{color:var(--neg);font-weight:600}.num td.adj{color:var(--mute)}
@media(max-width:640px){.ort{font-size:13px}.ort th,.ort td{padding-left:4px!important;padding-right:4px!important}.ort th{font-size:12px}.ort .tkr{display:none}.ort.ops th:nth-child(n+5):not([colspan]),.ort.ops td:nth-child(n+5){display:none}.phone{display:block!important}}
.sp8{display:inline-block;vertical-align:middle}.sp8 polyline{fill:none;stroke:var(--s1);stroke-width:1.6;stroke-linejoin:round}.sp8 circle{fill:var(--s1)}
.h8t{font-size:14px}.h8t th,.h8t td{padding-left:5px;padding-right:5px;white-space:nowrap}.h8t th{white-space:normal;vertical-align:bottom}.h8t th:nth-child(n+2):nth-child(-n+9){white-space:nowrap}.h8t td:first-child{white-space:normal;min-width:150px}.h8t td.now{font-weight:800}
.ot{margin:10px 0;font-size:14px;color:var(--mute)}.ot summary{cursor:pointer;font-weight:600;min-height:32px;line-height:32px}h3.sm{margin-top:26px}
@media(max-width:640px){.h8t td.cadj,.h8t th.adjh{display:none}}
@media(max-width:860px){.h8t th:first-child,.h8t td:first-child{position:sticky;left:0;background:var(--bg);min-width:122px;max-width:122px;z-index:1}}
.chart .zero{stroke:var(--ink);stroke-width:1.4}.vh{margin:34px 0 12px}
.phone{display:none}
.fleet{max-width:600px;margin:8px 0 4px}.fleet .zero{stroke:var(--ink);stroke-width:1.4}.fleet svg{width:100%;height:auto;display:block}
.fleet rect.pv{fill:var(--s1)}.fleet rect.rl{fill:var(--s2)}.fleet rect.ap{opacity:.55;stroke:var(--s2);stroke-width:1.5;stroke-dasharray:5 4}
.fleet .fb{opacity:.18}.fleet .fb.pv{fill:var(--s1)}.fleet .fb.rl{fill:var(--s2)}
.fleet .fl{stroke-width:2.5}.fleet .fl.pv{stroke:var(--s1)}.fleet .fl.rl{stroke:var(--s2)}
.fleet .fv{fill:#fff;font-size:15px;font-weight:700}.fleet .ft{fill:var(--ink);font-size:17px;font-weight:800}
.fleet .fy{fill:var(--ink);font-size:15px;font-weight:600}.fleet .fk{fill:var(--ink);font-size:15px;font-weight:700}
.fleet .fc{fill:var(--mute);font-size:15px;font-weight:600}.fleet .fk.pv,.fleet .fc.pv{fill:var(--s1)}.fleet .fk.rl,.fleet .fc.rl{fill:var(--s2)}
.brk th{white-space:normal;vertical-align:bottom}@media(max-width:640px){.brk{min-width:640px}.brk td:first-child,.brk th:first-child{width:130px}}
"""


def weekly_aar(out):
    """Latest weekly U.S. intermodal count, from the home page's AAR tile (the nightly refresh keeps it current)."""
    try:
        h = open(os.path.join(out, "index.html"), encoding="utf-8").read()
        m = re.search(r'\{v:"([\d,]+)",l:"U\.S\. rail intermodal units",c:"([+\-−][\d.]+)% YoY[^"]*",s:"AAR · week to ([A-Z][a-z]+ \d+)"\}', h)
        return dict(units=int(m[1].replace(",", "")), yoy=float(m[2].replace("−", "-")), week=m[3]) if m else None
    except OSError:
        return None


def growth_chart(caption, months, series, lo):
    """Change since the 2019 average, around a marked zero line, so size and growth are not confused."""
    yf = lambda v: "0%" if abs(v) < 1e-9 else f"{v * 100:+.0f}%".replace("-", "−")
    lab = [(f"{n} {yf(round(v[-1], 2))}", v, c) for n, v, c in series]
    h = bt.chart_block(caption, months, lab, yf, ["pct", ""], lo=lo)
    d, m = h.split('<svg class="chart m"')  # phones: put the percentage under the name so it fits
    m = re.sub(r'<text class="dl" x="([\d.]+)" y="([\d.]+)">(\S+) (\S+)</text>', r'<text class="dl" x="\1" y="\2">\3<tspan x="\1" dy="15">\4</tspan></text>', m)
    ys = sorted({float(y) for y in re.findall(r'class="dl" x="[\d.]+" y="([\d.]+)"', m)})
    if len(ys) == 2 and ys[1] - ys[0] < 34:  # keep the two stacked labels apart
        up = ys[1] - 34
        m = m.replace(f'y="{ys[0]:.1f}">', f'y="{up:.1f}">')
    h = d + '<svg class="chart m"' + m
    return re.sub(r'<line class="grid"([^>]*/><text[^>]*>0%</text>)', r'<line class="grid zero"\1', h)


def fleet_chart(K):
    """Two stacked columns (private owners under railroads), joined by lines and faint bands so each owner's change reads as a trend.
    The later railroad count is an upper bound ("under"), so that segment is faded with a dashed edge and the private figure and the later total are rounded to the nearest 100 with "~"."""
    (p0, p1), (r0, r1), (t0, t1) = K["private"], K["rail"], K["total"]
    top = max(t0, t1) * 1.12
    y = lambda v: 290 - v / top * 240
    bw, x0, x1 = 130, 30, 280
    a, b = x0 + bw, x1  # inner edges the connectors run between
    pc = lambda n, d: f"{(n / d - 1) * 100:+.0f}%".replace("-", "−")
    seg = lambda x, lo, hi, cls: f'<rect class="{cls}" x="{x}" y="{y(hi):.1f}" width="{bw}" height="{y(lo) - y(hi):.1f}"/>'
    val = lambda x, lo, hi, t: f'<text class="fv" x="{x + bw / 2}" y="{(y(lo) + y(hi)) / 2 + 6:.1f}" text-anchor="middle">{t}</text>'
    s = (f'<polygon class="fb pv" points="{a},{y(0)} {a},{y(p0):.1f} {b},{y(p1):.1f} {b},{y(0)}"/>'
         f'<polygon class="fb rl" points="{a},{y(p0):.1f} {a},{y(t0):.1f} {b},{y(t1):.1f} {b},{y(p1):.1f}"/>'
         + seg(x0, 0, p0, "pv") + seg(x0, p0, t0, "rl") + seg(x1, 0, p1, "pv") + seg(x1, p1, t1, "rl ap")
         + f'<line class="fl pv" x1="{a}" y1="{y(p0):.1f}" x2="{b}" y2="{y(p1):.1f}"/><line class="fl rl" x1="{a}" y1="{y(t0):.1f}" x2="{b}" y2="{y(t1):.1f}"/>'
         + val(x0, 0, p0, f"{p0:,}") + val(x0, p0, t0, f"{r0:,}") + val(x1, 0, p1, f"~{round(p1, -2):,}") + val(x1, p1, t1, f"under {r1:,}")
         + f'<text class="ft" x="{x0 + bw / 2}" y="{y(t0) - 10:.1f}" text-anchor="middle">{t0:,}</text>'
         + f'<text class="ft" x="{x1 + bw / 2}" y="{y(t1) - 10:.1f}" text-anchor="middle">~{round(t1, -2):,} <tspan class="fc">({pc(t1, t0)})</tspan></text>'
         + f'<line class="zero" x1="{x0 - 16}" x2="{x1 + bw + 16}" y1="{y(0)}" y2="{y(0)}"/>'
         + f'<text class="fy" x="{x0 + bw / 2}" y="{y(0) + 24}" text-anchor="middle">{e(K["periods"][0])}</text>'
         + f'<text class="fy" x="{x1 + bw / 2}" y="{y(0) + 24}" text-anchor="middle">Mid-{K["periods"][1][-4:]}</text>'
         + f'<text class="fk pv" x="{x1 + bw + 14}" y="{y(p1 / 2) - 4:.1f}">Private owners</text><text class="fc pv" x="{x1 + bw + 14}" y="{y(p1 / 2) + 16:.1f}">{pc(p1, p0)}</text>'
         + f'<text class="fk rl" x="{x1 + bw + 14}" y="{y((p1 + t1) / 2) - 4:.1f}">Railroads</text><text class="fc rl" x="{x1 + bw + 14}" y="{y((p1 + t1) / 2) + 16:.1f}">{"down" if r1 <= r0 else "up"}</text>')
    lab = (f"Domestic container fleet, {K['periods'][0]}: {p0:,} private and {r0:,} railroad, {t0:,} in all. "
           f"{K['periods'][1]}: about {round(p1, -2):,} private and under {r1:,} railroad, about {round(t1, -2):,} in all.")
    return f'<figure class="fleet"><svg viewBox="0 0 560 330" role="img" aria-label="{e(lab)}">{s}</svg></figure>'


def spark8(v):
    xs = [(i, x) for i, x in enumerate(v) if x is not None and x < 150]
    lo, hi = min(x for _, x in xs), max(x for _, x in xs)
    pt = [(3 + i * 74 / 7, 21 - (x - lo) / ((hi - lo) or 1) * 18) for i, x in xs]
    return (f'<svg class="sp8" viewBox="0 0 80 24" width="80" height="24" aria-hidden="true"><polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pt)}"/>'
            f'<circle cx="{pt[-1][0]:.1f}" cy="{pt[-1][1]:.1f}" r="2.6"/></svg>')


def hist_table(quarters, groups, key, low_is_good, unit="", adj=False):
    """groups: [(heading or None, rows)]. Eight quarters oldest to newest, trend line, change from a year earlier."""
    lab = lambda q: f"{q[4:]} ’{q[2:4]}"
    n = len(quarters)
    neg = lambda x: f"−{abs(x):.1f}" if x < 0 else f"{x:.1f}"
    out, notes = "", ""
    for head, rows in groups:
        if head:
            out += f'<tr class="g"><th>{e(head)}</th><td colspan="{n + 2 + adj}"></td></tr>'
        for r in sorted(rows, key=lambda r: ((r[key] or [None])[-1] is None, (r[key] or [0])[-1] * (1 if low_is_good else -1) if (r[key] or [None])[-1] is not None else 0)):
            v = r[key] or [None] * n
            cells = ""
            for i, (q, x) in enumerate(zip(quarters, v)):
                f = "†" if q in r["flags"] else ""
                t = "N/A" if x is None else "n.m." if x > 150 else neg(x) + unit
                if r.get("asrep") and x is not None:
                    t, f = f"<i>{t}</i>", "‡"
                cells += f'<td class="{"now" if i == n - 1 else ""}{" adj" * bool(r.get("asrep") and x is not None)}">{t}{f}</td>'
            a, b = v[-1], v[-5]
            if a is None or b is None or b > 150:
                ch = "<td>–</td>"
            else:
                d = round(a - b, 1)
                c = "" if d == 0 else ("better" if (d < 0) == low_is_good else "worse")
                ch = f'<td class="{c}">{"+" if d > 0 else "−" if d < 0 else ""}{abs(d):.1f}</td>'
            ad = f'<td class="adj cadj">{r["adj"]:.1f}</td>' if adj and r.get("adj") else '<td class="adj cadj">–</td>' if adj else ""
            sp = spark8(v) if v[-1] is not None else ""
            out += (f'<tr><td><a href="{e(r["url"])}" rel="noopener">{e(r["name"])}</a> <span class="tkr">{e(r["tk"])}</span></td>{cells}{ch}<td>{sp}</td>{ad}</tr>')
            if r["flags"]:
                notes += f'<li><b>{e(r["name"])}:</b> ' + "; ".join(f"{lab(q)}, {e(t)}" for q, t in r["flags"].items()) + ".</li>"
    th = "".join(f"<th>{lab(q)}</th>" for q in quarters)
    hd = f'<th>{"Carrier or segment" if low_is_good else "Broker or segment"}</th>{th}<th>Change, 1 yr</th><th>Trend</th>' + ("<th class=adjh>Company adjusted</th>" if adj else "")
    return (f'<div class="scroll h8" tabindex="0" role="region" aria-label="Eight quarters, scrolls sideways on small screens"><table class="num ort h8t"><thead><tr>{hd}</tr></thead><tbody>{out}</tbody></table></div>'
            + (f'<details class="ot"><summary>† Quarters with large one-time items</summary><ul class="src">{notes}</ul></details>' if notes else ""))


def truck_card(rows, c8):
    """The government series mixes Classes 4-8; add the latest Class 8 count as a cited line.
    data/carriers.json "class8": {month "YYYY-MM", units, yoy (fraction), url}. Update it by hand each month (around the 20th)."""
    h = bm.card("HTRUCKSSAAR", rows)
    if not c8:
        return h
    d = "up" if c8["yoy"] >= 0 else "down"
    line = (f'<div class="is c8" style="margin-top:6px"><b>Class 8 alone:</b> {c8["units"]:,} sold in {bt.MONTHS[int(c8["month"][5:]) - 1]}, {d} {abs(c8["yoy"]) * 100:.1f}% from a year ago '
            f'(<a href="{e(c8["url"])}" rel="noopener">Transport Topics</a>)</div>')
    assert h.endswith("</div>")
    return h[:-6] + line + "</div>"


H8JS = "<script>document.querySelectorAll('.h8').forEach(function(d){d.scrollLeft=d.scrollWidth})</script>"


def build(out, cache=None):
    C = json.load(open(os.path.join(out, "data", "carriers.json")))
    ids = ["PCU484121484121", "PCU482111482111412", "RAILFRTINTERMODALD11", "TRUCKD11", "HTRUCKSSAAR", "CES4348400001", "GASDESW"]
    F = {s: bm.fetch(s, cache) for s in ids}
    yoy = lambda s: F[s][-1][1] / bm.yago(F[s], s == "GASDESW") - 1

    def indexed(a, b, start="2019-01-01"):
        A, B = dict(F[a]), dict(F[b])
        ms = sorted(m for m in A if m in B and m >= start)
        base = lambda X: sum(X[m] for m in ms if m[:4] == "2019") / 12
        ba, bb = base(A), base(B)
        return [m[:7] for m in ms], [A[m] / ba - 1 for m in ms], [B[m] / bb - 1 for m in ms]
    m1, a1, b1 = indexed("PCU484121484121", "PCU482111482111412")
    m2, a2, b2 = indexed("TRUCKD11", "RAILFRTINTERMODALD11")
    price = growth_chart("Change in prices since 2019 (average for the year): BLS producer price indexes", m1, [("Truckload", a1, "--s2"), ("Intermodal", b1, "--s1")], -.2)
    vol = growth_chart("Change in volume since 2019 (average for the year), each mode against its own past: BTS, seasonally adjusted", m2, [("Truckload", a2, "--s2"), ("Intermodal", b2, "--s1")], -.2)
    g2 = lambda v: f"{'up' if v > 0 else 'down'} {abs(v) * 100:.0f}%"
    tl, im, iu, tt = (yoy(s) for s in ids[:4])
    w = weekly_aar(out) or C["aar"]
    title = ("Truckload prices are climbing much faster than intermodal" if tl > 0 and tl - im > .05 else
             f"Truckload prices are {'up' if tl > 0 else 'down'} {abs(tl) * 100:.0f}% from a year ago")
    ud = lambda v: "flat" if abs(v) < .005 else f"{'up' if v > 0 else 'down'} {abs(v) * 100:.1f}%"
    moves = ("Intermodal volume is growing while truck tonnage is flat, which is consistent with freight shifting to rail." if iu > .02 and abs(tt) < .015 else
             f"Intermodal volume is {ud(iu)} and truck tonnage is {ud(tt)} from a year ago.")
    pw = lambda v: f"{'rose' if v >= 0 else 'fell'} <b>{abs(v) * 100:.1f}%</b>"


    def ldrow(r):
        pc = lambda v: "–" if v is None else ("+" if v >= 0 else "−") + f"{abs(v):.1f}%"
        vol_ = r["v"] if isinstance(r["v"], str) else f'{r["v"]:,}' if r["v"] else "–"
        return (f'<tr><td><a href="{e(r["url"])}" rel="noopener">{e(r["name"])}</a> <span class="tkr">{e(r["tk"])}</span></td><td>{vol_}</td><td class="{"neg" if r["vy"] < 0 else ""}">{pc(r["vy"])}</td>'
                f'<td>{"$" + r["y"]}</td><td class="{"neg" if r["yy"] < 0 else ""}">{pc(r["yy"])}</td><td class="adj">{r["fuel"]}</td></tr>')
    lds = "".join(f'<tr class="g"><th colspan="6" scope="colgroup">{e(g)}</th></tr>' + "".join(map(ldrow, rows)) for g, rows in C["loads"])

    def brow(r):
        return (f'<tr><td>{e(r["name"])} <span class="tkr">{e(r["tk"])}</span></td><td>{bt.pct(r["rev"] / r["rev0"] - 1)}</td><td>{r["v"]}</td><td>{r["y"]}</td></tr>')
    B = [dict(r, flags={}) for r in C["brokers"]]
    BO = [dict(r, name="RXO (whole company)" if r["tk"] == "RXO" else r["name"]) for r in C["brokers"]]
    brs = "".join(map(brow, C["brokers"]))
    bnotes = "".join(f'<li><b>{e(r["name"])}:</b> {e(r["note"])}</li>' for r in C["brokers"] if r["note"])

    cp = json.load(open(os.path.join(out, "data", "capacity.json")))
    A, Z = cp["authorities"], cp["census"]
    avg = lambda v: [sum(v[i - 2:i + 1]) / 3 for i in range(2, len(v))]
    exits = [r - b for r, b in zip(A["revoked"], A["reinstated"])]
    net = [n - x for n, x in zip(A["new"], exits)]
    last = bt.mlabel(A["months"][-1])
    auth = bt.chart_block(f"New and revoked carrier authorities per month, three-month average, through {last} (FMCSA)", A["months"][2:],
                          [("New", avg(A["new"]), "--s1"), ("Net exits", avg(exits), "--s2")], lambda v: f"{v:,.0f}", ["int", ""])
    yr = lambda y: sum(n for m, n in zip(A["months"], net) if m[:4] == y)
    zd = f'{bt.MONTHS[int(Z["date"][5:7]) - 1]} {int(Z["date"][8:])}, {Z["date"][:4]}'
    K = cp.get("containers")
    boxes = ""
    if K:
        g = K["total"][1] / K["total"][0] - 1
        boxes = f"""<h3 class="vh">Domestic container fleet up {g * 100:.0f}% since 2019</h3>
<p class="dek">Domestic 53-foot intermodal containers. Private owners, mainly intermodal marketing companies, added the growth; the railroads' own fleets shrank.</p>
{fleet_chart(K)}
<p class="note">Source: {e(K["source"])}. Fleet counts change slowly, so we update this when a new count is available. The railroads' mid-2025 count is under {K["rail"][1]:,}, so the split between owners is approximate.</p>"""
    capacity = f"""<p class="head">More carriers entered than left in February, March and April 2026, after a net loss of about {round(-(yr("2023") + yr("2024") + yr("2025")), -3):,.0f} from 2023 through 2025.</p>
{auth}
<p class="note"><b>Why the chart stops in {last}:</b> FMCSA moved carrier registrations to a new system in May 2026, and the counts since then include bulk corrections that aren't real entries or exits. We'll extend the chart when the new data settles. Net exits are revoked authorities minus reinstated ones. A carrier can hold more than one authority, so this is close to, but not exactly, a count of companies.</p>
<h3 class="vh">Who has the trucks</h3>
<div class="stats"><div><b>{Z["tractors"] / 1e6:.2f}M</b><div class="l">Tractors</div></div><div><b>{Z["cdl"] / 1e6:.2f}M</b><div class="l">Drivers with a CDL</div></div><div><b>{Z["carriers"]:,}</b><div class="l">Carriers</div></div><div><b>{Z["one_tractor"] / Z["carriers"] * 100:.0f}%</b><div class="l">Run just one tractor</div></div></div>
<p class="note">Active interstate for-hire carriers in FMCSA's census on {zd}. Carriers report these numbers themselves and can go two years between updates, so treat them as approximate. We leave out entries whose truck and driver counts don't fit together. We'll track the change from here, because the file only shows current numbers.</p>
{boxes}
<h3 class="vh">Trucks, jobs and fuel</h3>"""

    body = f"""
<div class="kick">Truckload &amp; Intermodal Tracker · Carrier results: {C["quarter"]}</div>
<h1 class="t">{title}</h1>
<p class="head">Long-distance truckload prices {pw(tl)} in the year to {bt.mlabel(F[ids[0]][-1][0][:7])}; rail intermodal prices {pw(im)}. {moves}</p>
<nav class="toc" aria-label="On this page"><a href="#shift">Truckload vs intermodal</a><a href="#cap">Capacity and fuel</a><a href="#or">Operating ratios</a><a href="#brokers">Truck brokerage</a><a href="#loads">Loads and revenue per load</a><a href="#method">Method</a></nav>
<div class="stats">
<div><b>{bt.pct(tl)}</b><div class="l">Truckload prices</div><div class="c">vs. a year ago</div><div class="s">BLS · {bt.mlabel(F[ids[0]][-1][0][:7], True)}</div></div>
<div><b>{bt.pct(im)}</b><div class="l">Intermodal prices</div><div class="c">vs. a year ago</div><div class="s">BLS · {bt.mlabel(F[ids[1]][-1][0][:7], True)}</div></div>
<div><b>{bt.pct(iu)}</b><div class="l">Intermodal units, month</div><div class="c">vs. a year ago</div><div class="s">BTS · {bt.mlabel(F[ids[2]][-1][0][:7], True)}</div></div>
<div><b>{bt.pct(tt) if abs(tt) > .0005 else "Flat"}</b><div class="l">Truck tonnage, month</div><div class="c">vs. a year ago</div><div class="s">BTS · {bt.mlabel(F[ids[3]][-1][0][:7], True)}</div></div>
<div><b>{w["units"]:,}</b><div class="l">Intermodal units, week</div><div class="c">{bt.pct(w["yoy"] / 100)} vs. a year ago</div><div class="s">AAR · week to {w["week"]}</div></div>
</div>
<h2 id="shift">Truckload vs intermodal</h2>
{price}
<h3 class="vh">Intermodal volume is {g2(b2[-1])} from 2019; truck tonnage is {g2(a2[-1])}</h3>
<p class="dek">This shows growth, not size. Trucking still moves far more freight than rail intermodal, so a small percentage change in trucking can outweigh a large one in intermodal.</p>
{vol}
<h2 id="cap">Capacity and fuel</h2>
{capacity}
<div class="inds">{truck_card(F["HTRUCKSSAAR"], C.get("class8")) + "".join(bm.card(s, F[s]) for s in ("CES4348400001", "GASDESW"))}</div>
<h2 id="or">Operating ratios</h2>
<p class="head">Knight-Swift's truckload ratio has improved three quarters in a row, to {C["hist_tl"][0]["v"][-1]:.1f} from {C["hist_tl"][0]["v"][-4]:.1f} in a quarter that included a large write-down. J.B. Hunt's dedicated unit is moving the other way.</p>
<p class="dek">Cents of operating cost per dollar of revenue. Lower is better. All are worked out the same way: total revenue including fuel, with nothing adjusted out. "Company adjusted" is each company's own latest figure, which often leaves out fuel surcharges.</p>
{hist_table(C["quarters"], [("Truckload", C["hist_tl"]), ("Intermodal", C["hist_im"])], "v", True, adj=True)}
<p class="note"><b>‡ Hub Group (HUBG), use with caution:</b> these are the ratios first reported. Hub has since said its 2023, 2024 and first nine months of 2025 results were materially misstated and should no longer be relied on (<a href="https://www.sec.gov/Archives/edgar/data/940942/000119312526039396/d77454d8k.htm" rel="noopener">February</a> and <a href="https://www.sec.gov/Archives/edgar/data/940942/000119312526218141/d146211d8k.htm" rel="noopener">May 2026</a> filings). It understated purchased transportation costs in 2025, so the true ratios for those quarters are probably higher. Later quarters are N/A because Hub had not filed them as of <a href="{e(C["hub"])}" rel="noopener">December 11</a>.</p>
<h2 id="brokers">Truck brokerage</h2>
<p class="head">Broker margins turned up last quarter. All seven brokers that report a gross margin improved on the second quarter, though C.H. Robinson, RXO and J.B. Hunt are still well below a year ago.</p>
<p class="dek">Brokers pay most of their revenue to carriers, so gross margin (what is left after carrier pay) says more than an operating ratio. Companies define it differently, so compare each with its own past first. Rising fuel and freight rates also lower the percentage, even when dollars per load hold up.</p>
<h3 class="sm">Gross margin, % of revenue</h3>
{hist_table(C["quarters"], [(None, [r for r in B if r["gmh"]])], "gmh", False)}
<h3 class="sm">Operating margin, % of revenue</h3>
{hist_table(C["quarters"], [(None, BO)], "omh", False)}
<h3 class="sm">Growth from a year earlier, {C["quarter"]}</h3>
<div class="scroll"><table class="num ort gro"><thead><tr><th>Broker or segment</th><th>Revenue</th><th>Volume</th><th>Revenue per load</th></tr></thead><tbody>{brs}</tbody></table></div>
<p class="note">How to read these rows:</p><ul class="src">{bnotes}</ul>
<h2 id="loads">Loads and revenue per load</h2>
<p class="dek">{C["quarter"].capitalize()}, as each company reports it. "Incl." means the revenue figure includes fuel surcharges, which rose sharply this year, so those increases overstate pricing. "Mixed" means only part of the fuel surcharge is included. J.B. Hunt's intermodal revenue per load rose 11% with fuel and 2% without.</p>
<div class="scroll"><table class="num ort"><thead><tr><th>Carrier or segment</th><th>Volume</th><th>YoY</th><th>Revenue per unit</th><th>YoY</th><th>Fuel</th></tr></thead><tbody>{lds}</tbody></table></div>
<div class="brief"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, and what to watch next. Free.</p><div class="form">{bt.FORM}</div></div>
<h2 id="method">Sources and method</h2>
<p class="note">Prices are Bureau of Labor Statistics producer price indexes for long-distance general-freight truckload and line-haul rail intermodal. They show direction, not dollars per mile, and we have not separated out fuel surcharges. Monthly volumes are Bureau of Transportation Statistics series built from Association of American Railroads and American Trucking Associations data. Truck tonnage covers for-hire carriers, including LTL. Medium and heavy truck sales (Classes 4–8) are from the Bureau of Economic Analysis, jobs from BLS and diesel from the Energy Information Administration, all retrieved from FRED. The Class 8 figure is an unadjusted monthly count from Omdia Automotive, as reported by Transport Topics; Class 8 includes vocational trucks as well as tractors. The weekly intermodal count is from the Association of American Railroads. Carrier authorities and the carrier census are from the Federal Motor Carrier Safety Administration.</p>
<p class="note">Operating ratio is 1 minus operating income divided by revenue, which we calculate from each company's earnings release or quarterly report. Universal's quarters end on the Saturday nearest the calendar quarter. Fourth-quarter revenue for Schneider's segments is the full year less the first nine months. Loads and revenue per load use each company's own definitions, so compare trends, not levels, across companies.</p>
"""
    css = bm_css() + CSS
    page = bt.page("Truckload & Intermodal Tracker", "truckload", "Truckload and intermodal prices, volumes, operating ratios, broker margins, loads and revenue per load, in one place.", body)
    page = page.replace("</style></head>", css + "</style></head>", 1).replace("</body>", bm.SPARK_JS + H8JS + "</body>", 1)
    os.makedirs(os.path.join(out, "truckload"), exist_ok=True)
    open(os.path.join(out, "truckload", "index.html"), "w", encoding="utf-8").write(page)


def bm_css():
    s = open(bm.__file__, encoding="utf-8").read()
    return s.split('extra_css = """', 1)[1].split('"""', 1)[0]


if __name__ == "__main__":
    a = sys.argv[1:]
    c = None
    if "--cache" in a:
        i = a.index("--cache"); c = a[i + 1]; del a[i:i + 2]
    build(a[0] if a else os.path.join(os.path.dirname(__file__), ".."), c)
