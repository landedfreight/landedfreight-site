"""Build the Truck & rail tracker (landedfreight.com/truckload) from FRED and data/carriers.json.

Usage: python3 scripts/build_truckload.py [SITE_DIR] [--cache DIR]
Operating ratio = 1 - operating income / revenue, on total reported revenue including fuel, for every carrier.
"""
import html, json, os, re, statistics, sys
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
# This page only (the LTL page borrows CSS above).
CSS_FIN = """
.vd{font-size:clamp(20px,2.6vw,24px);font-weight:800;line-height:1.25;margin:18px 0 4px}
ul.why{list-style:none;padding:0;margin:18px 0 0}ul.why li{padding:11px 0;border-top:1px solid var(--rule)}ul.why li:last-child{border-bottom:1px solid var(--rule)}
.db{margin:20px 0 4px}.db .r{display:grid;grid-template-columns:216px 1fr 118px;align-items:center;gap:0 12px;font-size:14px;line-height:1.25}
.db .g{font-weight:800;font-size:15px;padding:12px 0 2px}.db .t{position:relative;height:28px;}
.db .z{position:absolute;top:0;bottom:0;width:0;border-left:1.5px solid var(--ink)}.db .ln{position:absolute;top:12px;height:4px;border-radius:2px;background:var(--mute);opacity:.45}
.db .gl{position:absolute;top:0;bottom:0;width:0;border-left:1px solid var(--rule)}.db .up .ln{background:var(--teal)}.db .dn .ln{background:var(--neg)}
.db i{position:absolute;top:8px;width:12px;height:12px;margin-left:-6px;border-radius:50%;box-sizing:border-box}.db i.a{border:2px solid var(--mute);background:var(--bg)}.db i.b{background:var(--ink)}
.db .up i.b{background:var(--teal)}.db .dn i.b{background:var(--neg)}
.db .v{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.db .v b{font-weight:800}.db .v span{color:var(--mute)}
.db .axr .t{height:18px;font-size:12px;color:var(--mute)}.db .axr .t span{position:absolute;transform:translateX(-50%);white-space:nowrap}
.db .key{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:13px;color:var(--mute);margin:0 0 4px}.db .key i{position:static;display:inline-block;margin:0 5px 0 0;vertical-align:-1px}.db .key i.b{background:var(--ink)}.db .key .k1{background:var(--teal)}.db .key .k2{background:var(--neg)}
@media(max-width:640px){.db .r{grid-template-columns:124px 1fr 44px;gap:0 9px;font-size:13px}.db .tkr,.db .v span{display:none}.db .t{height:34px}.db i{top:11px}.db .ln{top:15px}}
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
    lab = (f"Domestic intermodal container fleet, {K['periods'][0]}: {p0:,} private and {r0:,} railroad, {t0:,} in all. "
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


def truck_sales(rows, c8):
    """Three years of Classes 4-8 sales (the government series mixes the classes) with the latest Class 8 count as a cited line.
    data/carriers.json "class8": {month "YYYY-MM", units, yoy (fraction), url}. The monthly Class 8 task updates it."""
    r = rows[-36:]
    ms, v = [d[:7] for d, _ in r], [x * 1e3 for _, x in r]
    h = bt.chart_block(f"Medium and heavy truck sales (Classes 4\u2060–\u20608), seasonally adjusted annual rate, through {bt.mlabel(ms[-1])} (BEA)", ms,
                       [(f"{v[-1]:,.0f}K", v, "--s1")], lambda x: f"{x:,.0f}K", ["int", "thousand"], lo=min(v) // 100 * 100)
    if c8:
        d = "up" if c8["yoy"] >= 0 else "down"
        h += (f'<p class="note"><b>Class 8 alone:</b> {c8["units"]:,} sold in {bt.MONTHS[int(c8["month"][5:]) - 1]}, {d} {abs(c8["yoy"]) * 100:.1f}% from a year ago '
              f'(<a href="{e(c8["url"])}" rel="noopener">Transport Topics</a>). That includes vocational trucks as well as tractors, and replacements as well as added capacity.</p>')
    return h


NUM = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
num = lambda n: NUM[n] if n < len(NUM) else str(n)
of = lambda n, m: f"{'all' if n == m else 'not one of the' if n == 0 else num(n) + ' of'} {num(m)}"

# The yardstick for "healthy": the same quarter of the last strong market, worked out the same way as every ratio here
# (operating income / total revenue, thousands of dollars, from the companies' Q3 2021 releases). Fixed history: do not update.
SEC = "https://www.sec.gov/Archives/edgar/data/"
BENCH = [
    ("Knight-Swift truckload", 206543, 1041332, SEC + "1492691/000149269121000078/exhibit99109302021.htm"),
    ("Werner truckload (TTS)", 62856, 527697, SEC + "793074/000079307421000066/wern-20219x30xex99.htm"),
    ("Heartland", 33273, 152612, SEC + "799233/000079923321000048/htld2021q3earningsreleasee.htm"),
    ("J.B. Hunt dedicated (DCS)", 78138, 664766, SEC + "728535/000143774921023713/ex_290996.htm"),
    ("J.B. Hunt truckload (JBT)", 14664, 203607, SEC + "728535/000143774921023713/ex_290996.htm"),
]
HEALTHY = 10  # cents of operating profit per revenue dollar at the typical (median) truckload business; the 2021 five had a median of 11.9


def margins(C):
    """Operating profit per dollar of revenue, in cents, this quarter and a year earlier, one row per business that reported both."""
    q1, q0 = C["quarters"][-1], C["quarters"][-5]
    def rows(rs, f, name=lambda r: r["name"]):
        out = [dict(n=name(r), tk=r["tk"], a=round(f(r)[-5], 1), b=round(f(r)[-1], 1), one=[q for q in (q0, q1) if q in r["flags"]])
               for r in rs if f(r) and f(r)[-1] is not None and f(r)[-5] is not None]
        return sorted(out, key=lambda r: -r["b"])
    cents = lambda r: [None if x is None else 100 - x for x in r["v"]]
    return dict(tl=rows(C["hist_tl"], cents), im=rows([r for r in C["hist_im"] if not r.get("asrep")], cents),
                br=rows(C["brokers"], lambda r: r["omh"], lambda r: "RXO (whole company)" if r["tk"] == "RXO" else r["name"]))


def margin_chart(M, C):
    """Then-and-now dots on one scale: shows both whether each business improved and how much it actually keeps."""
    rows = M["tl"] + M["im"] + M["br"]
    lo, hi = min(min(r["a"], r["b"]) for r in rows) // 5 * 5, -(-max(max(r["a"], r["b"]) for r in rows) // 5) * 5
    x = lambda v: (v - lo) / (hi - lo) * 100
    grid = "".join(f'<span class="gl" style="left:{x(t):.1f}%"></span>' for t in range(int(lo), int(hi) + 1, 5) if t)
    c = lambda v: ("−" if v < 0 else "") + f"{abs(v):.1f}¢"
    def row(r):
        d = round(r["b"] - r["a"], 1)
        up = "" if abs(d) < .3 else "up" if d > 0 else "dn"
        l, w = min(x(r["a"]), x(r["b"])), abs(x(r["b"]) - x(r["a"]))
        dag = "†" if r["one"] else ""
        return (f'<div class="r {up}"><div>{e(r["n"])}{dag} <span class="tkr">{e(r["tk"])}</span></div><div class="t" aria-hidden="true">{grid}<span class="z" style="left:{x(0):.1f}%"></span>'
                f'<span class="ln" style="left:{l:.1f}%;width:{w:.1f}%"></span><i class="a" style="left:{x(r["a"]):.1f}%"></i><i class="b" style="left:{x(r["b"]):.1f}%"></i></div>'
                f'<div class="v"><b>{c(r["b"])}</b> <span>from {c(r["a"])}</span></div></div>')
    lab = lambda q: f"{q[4:]} {q[:4]}"
    flat = f'<span><i class="b"></i>{lab(C["quarters"][-1])}, little changed</span>' if any(abs(r["b"] - r["a"]) < .295 for r in rows) else ""
    grp = lambda t, rs: f'<div class="g">{t}</div>' + "".join(map(row, rs)) if rs else ""
    ticks = "".join(f'<span style="left:{x(t):.1f}%">{c(t).replace(".0", "")}</span>' for t in range(int(lo), int(hi) + 1, 5))
    q1, q0 = lab(C["quarters"][-1]), lab(C["quarters"][-5])
    return (f'<figure class="db"><figcaption>Cents of operating profit kept from each dollar of revenue, {q1} against {q0}</figcaption>'
            f'<div class="key"><span><i class="a"></i>{q0}</span><span><i class="k1"></i>{q1}, better</span><span><i class="k2"></i>{q1}, worse</span>{flat}</div>'
            + grp("Truckload", M["tl"]) + grp("Intermodal", M["im"]) + grp("Truck brokers", M["br"])
            + f'<div class="r axr" aria-hidden="true"><div></div><div class="t">{ticks}</div><div></div></div></figure>'
            f'<p class="note">Brokers keep less of each dollar because most of it goes to the carriers they hire, so compare them with their own past, not with carriers.'
            + (" † One of the two quarters includes a large one-time item, listed under the tables below." if any(r["one"] for r in rows) else "") + "</p>")


def performance(C, M, mk):
    """The opening of "Carrier financial performance". Every sentence is chosen from the figures, so it stays true when they change.
    mk: market readings already worked out for the page (tl, im, iu, tt year-over-year; trucks yoy; net carrier entries; diesel)."""
    med = lambda rs, k: round(statistics.median(r[k] for r in rs), 1)
    bet = lambda rs: sum(r["b"] > r["a"] for r in rs)
    T, I, B = M["tl"], M["im"], M["br"]
    n1, n0 = med(T, "b"), med(T, "a")
    d = n1 - n0
    way = "up" if d >= .5 and bet(T) * 2 > len(T) else "down" if d <= -.5 and bet(T) * 2 < len(T) else "flat"
    ok = n1 >= HEALTHY
    verdict = {("up", False): "Recovering, but not yet healthy", ("up", True): "Healthy, and still improving", ("flat", False): "Steady, but still thin",
               ("flat", True): "Healthy and steady", ("down", False): "Thin, and getting thinner", ("down", True): "Healthy, but slipping"}[way, ok]
    say = {("up", False): "The market is letting truckload carriers repair their results, but it isn't paying healthy returns yet.",
           ("up", True): "The market is paying truckload carriers healthy returns, and results are still improving.",
           ("flat", False): "The market isn't giving truckload carriers much help: results are thin and little changed from a year ago.",
           ("flat", True): "The market is still paying truckload carriers healthy returns.",
           ("down", False): "The market is squeezing truckload carriers, and results are weaker than a year ago.",
           ("down", True): "Truckload carriers still earn healthy returns, but less than a year ago."}[way, ok]
    Q = C["quarter"].rsplit(" ", 1)[0]
    chg = f"{'up' if d > 0 else 'down'} from {n0:.1f}" if d else "the same as"
    now = {r["n"]: r["b"] for r in T}
    then = [(n, 100 * oi / rev) for n, oi, rev, _ in BENCH if n in now]
    bench = ""
    if len(then) > 2:
        lo0, hi0 = min(v for _, v in then), max(v for _, v in then)
        lo1, hi1 = min(now[n] for n, _ in then), max(now[n] for n, _ in then)
        r0 = lambda v: f"{v:.0f}".replace("-", "−")
        bench = (f" For scale, the {num(len(then))} we can compare kept {r0(lo0)} to {r0(hi0)} cents in the third quarter of 2021, during the last strong market. "
                 f"Those same {num(len(then))} now keep {r0(lo1)} to {r0(hi1)}.")
    kept = (f"The typical carrier kept <b>{n1:.1f} cents</b> of each revenue dollar in the {Q}, {chg} a year earlier." if n1 >= 0 and n0 >= 0 else
            f"The typical carrier {'kept' if n1 >= 0 else 'lost'} <b>{abs(n1):.1f} cents</b> on each revenue dollar in the {Q}, after {'keeping' if n0 >= 0 else 'losing'} {abs(n0):.1f} a year earlier.")
    lead = f'<p class="vd">{verdict}</p><p class="head">{say} {kept}{bench}</p>'

    ud = lambda v: "flat" if abs(v) < .005 else f"{'up' if v > 0 else 'down'} {abs(v) * 100:.1f}%"
    li = []
    # truckload
    t = f"{of(bet(T), len(T)).capitalize()} businesses kept more than a year ago. Long-distance prices are {ud(mk['tl'])} while truck tonnage is {ud(mk['tt'])}" if mk["tl"] > 0 and mk["tt"] < .015 else \
        f"{of(bet(T), len(T)).capitalize()} businesses kept more than a year ago. Long-distance prices are {ud(mk['tl'])} and truck tonnage is {ud(mk['tt'])}"
    if way == "up" and mk["tl"] > .05 and mk["tt"] < .015:
        t += ", so the recovery looks like it comes from price, not more freight"
        t += ". That fits a market where carriers left and freight held steady." if mk["lost"] > 0 else "."
        head = "Truckload is recovering on price."
    else:
        t += "."
        head = "Truckload is " + {"up": "recovering.", "down": "losing ground.", "flat": "little changed."}[way]
    trk = [r["yy"] for g, rs in C["loads"] if "per truck" in g for r in rs if r["fuel"] == "Excl."]
    if len(trk) > 1:
        f = lambda v: f"{abs(v):.0f}%"
        t += (f" Some of the price gain may be fuel, but before fuel, revenue per truck still rose {f(min(trk))} to {f(max(trk))} at the {num(len(trk))} fleets that report it." if min(trk) > 0 and mk["tl"] > .05 else
              f" Before fuel, revenue per truck rose {f(min(trk))} to {f(max(trk))} at the {num(len(trk))} fleets that report it." if min(trk) > 0 else
              f" Before fuel, revenue per truck fell {f(max(trk))} to {f(min(trk))} at the {num(len(trk))} fleets that report it." if max(trk) < 0 else "")
    li.append((head, t))
    # intermodal
    big = max((r for g, rs in C["loads"] if g.startswith("Intermodal") for r in rs if r["v"]), key=lambda r: r["v"], default=None)
    bm_ = next((r for r in I if big and r["tk"] == big["tk"]), None)
    grow = mk["iu"] > .02 and mk["im"] < mk["tl"] - .05
    t = f"{of(bet(I), len(I)).capitalize()} kept more than a year ago. Rail intermodal volume is {ud(mk['iu'])}, {'but' if grow else 'and'} prices are {ud(mk['im'])}{', far less than truckload' if grow and mk['im'] > 0 else ''}."
    if bm_:
        mv = bm_["b"] - bm_["a"]
        t += (f" {big['name'].replace(' intermodal', '')}, the largest of them, moved {abs(big['vy']):.1f}% {'more' if big['vy'] > 0 else 'fewer'} loads and "
              + ("kept about the same share of revenue." if abs(mv) < .3 else f"kept {'more' if mv > 0 else 'less'} of each dollar."))
    if grow and mk["pm"] < "2027-04":  # the editor's own call (Dec 30, 2026); drops off once second-quarter 2027 prices are in
        t += " Intermodal moves mostly on contract, not spot rates, so a meaningful turn in prices likely won't show up until the second quarter of 2027."
    li.append(("Intermodal is gaining freight faster than price." if grow else "Intermodal is improving." if bet(I) == len(I) else "Intermodal is weaker." if not bet(I) else "Intermodal is mixed.", t))
    # brokers
    G = [r for r in C["brokers"] if r["gmh"]]
    down = sum(r["gmh"][-1] < r["gmh"][-5] for r in G)
    D = [r for r in G if r["tk"] != "KNX"]  # Knight-Swift's gross margin is for brokerage only, its revenue is not
    gp = sum(r["rev"] * r["gm"] > r["rev0"] * r["gm0"] for r in D)
    thin = down * 2 > len(G)
    more = gp * 2 > len(D)
    W = min(G, key=lambda r: r["gmh"][-1] - r["gmh"][-5])
    worst = f", most at {W['name'].split(' (')[0]} ({W['gmh'][-5]:.1f}% to {W['gmh'][-1]:.1f}%)" if thin else ""
    t = (f"Gross margin, the share left after paying carriers, {'fell at ' + of(down, len(G)) if thin else 'rose or held at ' + of(len(G) - down, len(G))} brokers{worst}. "
         f"{'But gross' if thin and more else 'Gross'} profit in dollars {'rose at ' + of(gp, len(D)) if more else 'fell at ' + of(len(D) - gp, len(D))} where we can work it out, "
         f"and {of(bet(B), len(B))} kept more of each dollar after all costs.")
    li.append(("Brokers are earning more dollars on a thinner slice." if thin and more else "Brokers are being squeezed." if thin else "Brokers are keeping a bigger slice." if more else "Brokers are earning fewer dollars.", t))
    # what could change it
    t, w = "", mk["trucks"]
    if w > .05 and mk["net"] > 0:
        t += f"Truck sales are {ud(w)}, and as of {mk['asof']} more carriers were entering than leaving. If that adds capacity before freight picks up, it could limit further price gains. "
    elif w > .05:
        t += f"Truck sales are {ud(w)}. If that adds capacity before freight picks up, it could limit price gains. "
    elif w < -.05:
        t += f"Truck sales are {ud(w)}, which points to slower growth in capacity. "
    dq, dq0, dn = mk["dq"], mk["dq0"], mk["dn"]
    if dq and dq0:
        g = dq / dq0 - 1
        t += (f"Diesel averaged ${dq:.2f} a gallon in the {Q}, {abs(g) * 100:.0f}% {'more' if g > 0 else 'less'} than a year earlier, and {'is now' if abs(dn / dq - 1) > .03 else 'is still about'} ${dn:.2f} "
              f'(<a href="../macro/#prices">chart</a>). Surcharges cover much of the {"rise, but they lift revenue as well as cost, which makes margins look thinner" if g > 0 else "difference, but they lower revenue as well as cost, which makes margins look fatter"}.')
    li.append(("What could change it.", t))
    return lead, '<ul class="why">' + "".join(f"<li><b>{h}</b> {t}</li>" for h, t in li if t) + "</ul>"


H8JS = "<script>document.querySelectorAll('.h8').forEach(function(d){d.scrollLeft=d.scrollWidth})</script>"


def build(out, cache=None):
    C = json.load(open(os.path.join(out, "data", "carriers.json")))
    ids = ["PCU484121484121", "PCU482111482111412", "RAILFRTINTERMODALD11", "TRUCKD11", "HTRUCKSSAAR", "GASDESW"]
    F = {s: bm.fetch(s, cache) for s in ids}
    yoy = lambda s: F[s][-1][1] / bm.yago(F[s], False) - 1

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
    lds = "".join(f'<tr class="g"><th colspan="6" scope="colgroup">{e(g)}</th></tr>' + "".join(map(ldrow, rows)) for g, rows in sorted(C["loads"], key=lambda x: x[0].startswith("Intermodal")))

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
    g19 = b2[-1]
    boxes = ""
    if K:
        g = K["total"][1] / K["total"][0] - 1
        room = (f" The fleet has grown faster than intermodal volume, which is up {g19 * 100:.0f}% since 2019 (international boxes included). That suggests spare room, which may be one reason intermodal prices have risen less than truckload."
                if g > g19 + .05 and g19 > 0 and tl - im > .05 else "")
        boxes = f"""<h3 class="vh">Domestic intermodal container fleet up {g * 100:.0f}% since 2019</h3>
<p class="dek">Counts 53-foot containers. Private owners, mainly intermodal marketing companies, added the growth; the railroads' own fleets shrank.{room}</p>
{fleet_chart(K)}
<p class="note">Source: {e(K["source"])}. Fleet counts change slowly, so we update this when a new count is available. The railroads' mid-2025 count is under {K["rail"][1]:,}, so the split between owners is approximate.</p>"""
    run = 0  # months in a row, up to the latest, in which more carriers entered than left
    while run < len(net) and net[-1 - run] > 0:
        run += 1
    lost = -(yr("2023") + yr("2024") + yr("2025"))
    ty = yoy("HTRUCKSSAAR")
    cap_say = ("Trucking supply shrank for three years and is starting to come back." if run and ty > .05 else
               "Trucking supply shrank for three years. The latest signs are mixed." if run or ty > .05 else "Trucking supply has been shrinking.")
    ran = f"{bt.MONTHS[int(A['months'][-run][5:]) - 1]} through {last}" if run > 1 else last
    entered = (f"More carriers entered than left {'each month from ' if run > 1 else 'in '}{ran}, after a net loss of about {round(lost, -3):,.0f} from 2023 through 2025." if run else
               f"More carriers left than entered in {last}, on top of a net loss of about {round(lost, -3):,.0f} from 2023 through 2025.")
    capacity = f"""<p class="head">{cap_say} {entered}</p>
{auth}
<p class="note"><b>Why the chart stops in {last}:</b> FMCSA moved carrier registrations to a new system in May 2026, and the counts since then include bulk corrections that aren't real entries or exits. We'll extend the chart when the new data settles.</p>
<p>Most carriers are tiny. FMCSA's census lists about {round(Z["carriers"], -3):,} active interstate for-hire carriers with {Z["tractors"] / 1e6:.1f} million tractors between them, and {Z["one_tractor"] / Z["carriers"] * 100:.0f}% have just one ({zd}).</p>
<h3 class="vh">Truck sales are {g2(ty)} from a year ago</h3>
{truck_sales(F["HTRUCKSSAAR"], C.get("class8"))}
{boxes}"""

    M = margins(C)
    qy, qn = C["quarters"][-1][:4], int(C["quarters"][-1][-1])
    dsl = lambda y: (lambda v: sum(v) / len(v) if v else None)([v for d, v in F["GASDESW"] if d[:4] == str(y) and (int(d[5:7]) - 1) // 3 + 1 == qn])
    lead, why = performance(C, M, dict(pm=F[ids[1]][-1][0][:7], tl=tl, im=im, iu=iu, tt=tt, trucks=ty, net=run, asof=last, lost=lost, dq=dsl(qy), dq0=dsl(int(qy) - 1), dn=F["GASDESW"][-1][1]))
    med = lambda k: statistics.median(r[k] for r in M["tl"])
    verdict = re.search(r'class="vd">(.*?)</p>', lead)[1]
    links = {}
    for n, _, _, u in BENCH:
        links.setdefault(u, re.sub(r" (truckload|dedicated).*", "", n))
    links = [f'<a href="{u}" rel="noopener">{n}</a>' for u, n in links.items()]
    bench_src = ", ".join(links[:-1]) + " and " + links[-1]
    jb = " J.B. Hunt's intermodal revenue per load rose 11% with fuel and 2% without." if C["quarters"][-1] == "2026Q3" else ""

    body = f"""
<div class="kick">Truckload &amp; Intermodal Tracker · Carrier results: {C["quarter"]}</div>
<h1 class="t">{title}</h1>
<p class="head">Long-distance truckload prices {pw(tl)} in the year to {bt.mlabel(F[ids[0]][-1][0][:7])}; rail intermodal prices {pw(im)}. {moves} Truckload carriers' results are <a href="#or">{verdict[0].lower() + verdict[1:]}</a>.</p>
<nav class="toc" aria-label="On this page"><a href="#shift">Truckload vs intermodal</a><a href="#cap">Capacity</a><a href="#or">Carrier financial performance</a><a href="#method">Method</a></nav>
<div class="stats">
<div><b>{bt.pct(tl)}</b><div class="l">Truckload prices</div><div class="c">vs. a year ago</div><div class="s">BLS · {bt.mlabel(F[ids[0]][-1][0][:7], True)}</div></div>
<div><b>{bt.pct(im)}</b><div class="l">Intermodal prices</div><div class="c">vs. a year ago</div><div class="s">BLS · {bt.mlabel(F[ids[1]][-1][0][:7], True)}</div></div>
<div><b>{bt.pct(tt) if abs(tt) > .0005 else "Flat"}</b><div class="l">Truck tonnage</div><div class="c">vs. a year ago</div><div class="s">BTS · {bt.mlabel(F[ids[3]][-1][0][:7], True)}</div></div>
<div><b>{bt.pct(iu)}</b><div class="l">Intermodal units</div><div class="c">vs. a year ago</div><div class="s">BTS · {bt.mlabel(F[ids[2]][-1][0][:7], True)}</div></div>
<div><b>{med("b"):.1f}¢</b><div class="l">Truckload margin</div><div class="c">{"up" if med("b") > med("a") else "down" if med("b") < med("a") else "same as"} {"from " if round(med("b") - med("a"), 1) else ""}{med("a"):.1f}¢ a year ago</div><div class="s">Typical carrier, per $1 · {C["q"]}</div></div>
</div>
<h2 id="shift">Truckload vs intermodal</h2>
{price}
<h3 class="vh">Intermodal volume is {g2(b2[-1])} from 2019; truck tonnage is {g2(a2[-1])}</h3>
<p class="dek">This shows growth, not size. Trucking still moves far more freight than rail intermodal, so a small percentage change in trucking can outweigh a large one in intermodal.</p>
{vol}
<p class="note">More recently, the Association of American Railroads counted {w["units"]:,} intermodal units in the week to {w["week"]}, {ud(w["yoy"] / 100)} from a year ago.</p>
<h2 id="cap">Capacity</h2>
{capacity}
<h2 id="or">Carrier financial performance</h2>
{lead}
{margin_chart(M, C)}
{why}
<h3 class="vh" id="ratios">Operating ratios, truckload and intermodal</h3>
<p class="dek">Cents of operating cost per dollar of revenue. Lower is better. All are worked out the same way: total revenue including fuel, with nothing adjusted out. "Company adjusted" is each company's own latest figure, which often leaves out fuel surcharges.</p>
{hist_table(C["quarters"], [("Truckload", C["hist_tl"]), ("Intermodal", C["hist_im"])], "v", True, adj=True)}
<p class="note"><b>‡ Hub Group (HUBG), use with caution:</b> these are the ratios first reported. Hub has since said its 2023, 2024 and first nine months of 2025 results were materially misstated and should no longer be relied on (<a href="https://www.sec.gov/Archives/edgar/data/940942/000119312526039396/d77454d8k.htm" rel="noopener">February</a> and <a href="https://www.sec.gov/Archives/edgar/data/940942/000119312526218141/d146211d8k.htm" rel="noopener">May 2026</a> filings). It understated purchased transportation costs in 2025, so the true ratios for those quarters are probably higher. Later quarters are N/A because Hub had not filed them as of <a href="{e(C["hub"])}" rel="noopener">December 11</a>.</p>
<h3 class="vh" id="loads">Loads and revenue per load</h3>
<p class="dek">{C["quarter"].capitalize()}, as each company reports it. "Incl." means the revenue figure includes fuel surcharges, which rose sharply this year, so those increases overstate pricing. "Mixed" means only part of the fuel surcharge is included.{jb}</p>
<div class="scroll"><table class="num ort"><thead><tr><th>Carrier or segment</th><th>Volume</th><th>YoY</th><th>Revenue per unit</th><th>YoY</th><th>Fuel</th></tr></thead><tbody>{lds}</tbody></table></div>
<h3 class="vh" id="brokers">Truck brokers</h3>
<p class="dek">Brokers pay most of their revenue to carriers, so gross margin (what is left after carrier pay) says more than an operating ratio. Companies define it differently, so compare each with its own past first. Rising fuel and freight rates also lower the percentage, even when dollars per load hold up.</p>
<h3 class="sm">Gross margin, % of revenue</h3>
{hist_table(C["quarters"], [(None, [r for r in B if r["gmh"]])], "gmh", False)}
<h3 class="sm">Operating margin, % of revenue</h3>
{hist_table(C["quarters"], [(None, BO)], "omh", False)}
<h3 class="sm">Growth from a year earlier, {C["quarter"]}</h3>
<div class="scroll"><table class="num ort gro"><thead><tr><th>Broker or segment</th><th>Revenue</th><th>Volume</th><th>Revenue per load</th></tr></thead><tbody>{brs}</tbody></table></div>
<p class="note">How to read these rows:</p><ul class="src">{bnotes}</ul>
<div class="brief"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, and what to watch next. Free.</p><div class="form">{bt.FORM}</div></div>
<h2 id="method">Sources and method</h2>
<p class="note">Prices are Bureau of Labor Statistics producer price indexes for long-distance general-freight truckload and line-haul rail intermodal. They show direction, not dollars per mile, and we have not separated out fuel surcharges. Monthly volumes are Bureau of Transportation Statistics series built from Association of American Railroads and American Trucking Associations data. Truck tonnage covers for-hire carriers, including LTL. Medium and heavy truck sales (Classes 4–8) are from the Bureau of Economic Analysis, and diesel from the Energy Information Administration, all retrieved from FRED. The Class 8 figure is an unadjusted monthly count from Omdia Automotive, as reported by Transport Topics. The weekly intermodal count is from the Association of American Railroads. </p>
<p class="note">Carrier authorities and the carrier census are from the Federal Motor Carrier Safety Administration. Net exits are revoked authorities minus reinstated ones. A carrier can hold more than one authority, so this is close to, but not exactly, a count of companies. Carriers report their own truck and driver numbers to the census and can go two years between updates, so treat them as approximate. We leave out entries whose truck and driver counts don't fit together.</p>
<p class="note">"Typical" means the median: half of the businesses kept more and half kept less. Operating profit per dollar is 100 minus the operating ratio. We call the truckload market healthy when the typical business keeps {HEALTHY} cents or more. The 2021 comparison uses operating profit and total revenue from the third-quarter 2021 releases of {bench_src}. Those companies have bought and sold businesses since, so it is a guide to scale, not an exact match. Hub Group is left out of the summary chart because its results are being restated.</p>
<p class="note">Operating ratio is 1 minus operating income divided by revenue, which we calculate from each company's earnings release or quarterly report. Universal's quarters end on the Saturday nearest the calendar quarter. Fourth-quarter revenue for Schneider's segments is the full year less the first nine months. Loads and revenue per load use each company's own definitions, so compare trends, not levels, across companies.</p>
"""
    page = bt.page("Truckload & Intermodal Tracker", "truckload", "Truckload and intermodal prices, volumes, operating ratios, broker margins, loads and revenue per load, in one place.", body)
    page = page.replace("</style></head>", CSS + CSS_FIN + "</style></head>", 1).replace("</body>", H8JS + "</body>", 1)
    os.makedirs(os.path.join(out, "truckload"), exist_ok=True)
    open(os.path.join(out, "truckload", "index.html"), "w", encoding="utf-8").write(page)


if __name__ == "__main__":
    a = sys.argv[1:]
    c = None
    if "--cache" in a:
        i = a.index("--cache"); c = a[i + 1]; del a[i:i + 2]
    build(a[0] if a else os.path.join(os.path.dirname(__file__), ".."), c)
