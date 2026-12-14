"""Build the public tracker pages (landedfreight.com/ports and /air).

Usage: python3 scripts/build_trackers.py PORT_LATEST.json AIR_LATEST.json [SITE_DIR]

Inputs are the trackers' own data files (port tracker data/latest.json and air
tracker data/latest_air.json). Only public-safe content is published: volumes
from port authorities, Census customs data, BTS T-100, and NRF's public
forecast. Licensed or third-party rate data (Drewry, Freightos, TAC, Xeneta)
and PMSA material are left out on purpose; commentary lines that mention them
are dropped.
"""
import html
import json
import os
import re
import sys

EXCLUDE = re.compile(r"drewry|freightos|\btac\b|xeneta|pmsa|spot|cancel|blank sailing|market rate", re.I)
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
FORM = '<script async src="https://subscribe-forms.beehiiv.com/v3/loader.js" data-beehiiv-form="413a8439-6584-4d7b-87b8-288c96a850b9"></script>'
LOGO = ('<svg viewBox="0 0 60 60" aria-hidden="true"><rect width="60" height="60" rx="4" fill="#0d7680"/>'
        '<rect x="11" y="17" width="38" height="19" fill="#fff"/><g stroke="#0d7680" stroke-width="2.4">'
        '<line x1="18.5" y1="20" x2="18.5" y2="33"/><line x1="26" y1="20" x2="26" y2="33"/>'
        '<line x1="33.5" y1="20" x2="33.5" y2="33"/><line x1="41" y1="20" x2="41" y2="33"/></g>'
        '<rect x="7" y="39" width="46" height="4" fill="#fff"/></svg>')


def mlabel(m, short=False):
    y, mo = m.split("-")
    name = MONTHS[int(mo) - 1]
    return (name[:3] + " " + y[2:]) if short else f"{name} {y}"


def pct(x, d=1):
    if x is None:
        return "–"
    return ("+" if x >= 0 else "−") + f"{abs(x) * 100:.{d}f}%"


def md(s):
    s = html.escape(s)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)


def keep_lines(items):
    return [i for i in items if not EXCLUDE.search(i)]


def line_chart(months, series, unit_fmt, title, yfmt, size="d"):
    """series: list of (name, values, css var). Returns (svg, unused). size d=desktop, m=phone."""
    W, H, L, R, T, B = (760, 300, 56, 120, 14, 34) if size == "d" else (380, 250, 42, 72, 12, 30)
    every = 1 if size == "d" else 2
    vals = [v for _, vs, _ in series for v in vs if v is not None]
    lo, hi = 0, max(vals) * 1.08
    step = 10 ** (len(str(int(hi))) - 1)
    for s in (1, 2, 2.5, 5, 10):
        if hi / (step * s) <= 6:
            step *= s
            break
    hi = step * (int(hi / step) + 1)
    n = len(months)
    x = lambda i: L + i * (W - L - R) / (n - 1)
    y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))
    data = {"m": [mlabel(m) for m in months], "s": [[nm, vs] for nm, vs, _ in series], "L": L, "R": R, "W": W}
    out = [f'<svg class="chart {size}" data-d="{html.escape(json.dumps(data))}" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(title)}">']
    t = lo
    while t <= hi + 1e-9:
        out.append(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                   f'<text class="ax" x="{L - 8}" y="{y(t) + 4:.1f}" text-anchor="end">{yfmt(t)}</text>')
        t += step
    for i, m in enumerate(months):
        if (m.endswith("-01") and int(m[:4]) % every == 0) or i == n - 1:
            out.append(f'<text class="ax" x="{x(i):.1f}" y="{H - 10}" text-anchor="middle">{mlabel(m, True)}</text>')
    for name, vs, color in series:
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vs) if v is not None)
        out.append(f'<polyline fill="none" stroke="var({color})" stroke-width="2" stroke-linejoin="round" points="{pts}"/>')
        li = max(i for i, v in enumerate(vs) if v is not None)
        out.append(f'<circle cx="{x(li):.1f}" cy="{y(vs[li]):.1f}" r="4" fill="var({color})" stroke="var(--bg)" stroke-width="2"/>'
                   f'<text class="dl" x="{x(li) + 9:.1f}" y="{y(vs[li]) + 4:.1f}">{html.escape(name)}</text>')
    out.append(f'<line class="cross" x1="0" x2="0" y1="{T}" y2="{H - B}" visibility="hidden"/>')
    out.append(f'<rect class="hit" x="{L}" y="{T}" width="{W - L - R}" height="{H - T - B}" fill="transparent"/>')
    out.append("</svg>")
    return "".join(out), ""


def charts(*a):
    return line_chart(*a, size="d")[0] + line_chart(*a, size="m")[0]


def page(title, path, desc, body):
    return f"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · Landed Freight</title>
<meta name="description" content="{html.escape(desc)}">
<meta property="og:title" content="{html.escape(title)} · Landed Freight"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="https://landedfreight.com/{path}/"><meta property="og:type" content="website">
<link rel="icon" type="image/svg+xml" href="../favicon.svg"><link rel="apple-touch-icon" href="../apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Libre+Franklin:wght@400;500;600;800&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:light dark;--bg:light-dark(#f7ece6,#1c1512);--card:light-dark(#fbf5f1,#261c18);--ink:light-dark(#1a1817,#f3e9e4);--mute:light-dark(#5c534e,#b9aaa2);--rule:light-dark(#e2d0c6,#3d2e28);--teal:light-dark(#0d7680,#3fb3bd);--s1:light-dark(#0d7680,#2a9ca6);--s2:light-dark(#b8325a,#e0638d);--neg:light-dark(#b23a2e,#e07a6e)}}
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Libre Franklin",system-ui,sans-serif}}
a{{color:inherit}}h1,h2,h3{{margin:0;line-height:1.15}}
.wrap{{max-width:1040px;margin:0 auto;padding:0 20px}}
.sitenav{{display:flex;justify-content:flex-end;gap:18px;font-size:13px;font-weight:600;padding:10px 0 0}}
.sitenav a{{text-decoration:none;color:var(--mute)}}.sitenav a:hover,.sitenav a[aria-current]{{color:var(--teal)}}
header{{padding:10px 0 0}}
.mini{{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--ink)}}
.mini svg{{width:40px;height:40px}}.mini span{{font-size:30px;font-weight:800;letter-spacing:-.03em}}
.dbl{{margin-top:12px;border-top:4px solid var(--ink);border-bottom:1px solid var(--ink);height:4px}}
.kick{{font-size:13px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--teal);margin:26px 0 4px}}
h1.t{{font-size:clamp(30px,5vw,44px);font-weight:800;letter-spacing:-.02em}}
.dek{{color:var(--mute);margin:6px 0 0;font-size:15px}}
.head{{font-size:clamp(18px,2.2vw,21px);line-height:1.45;margin:20px 0 6px;max-width:68ch}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);margin:22px 0}}
.stats>div{{padding:14px 14px 12px;border-right:1px solid var(--rule)}}.stats>div:last-child{{border-right:0}}
.stats b{{display:block;font-size:26px;font-weight:800;line-height:1.1}}
.stats .l{{font-size:14px;font-weight:600}}.stats .c{{font-size:13px;color:var(--teal);font-weight:600}}.stats .s{{font-size:13px;color:var(--mute)}}
h2{{font-size:22px;font-weight:800;padding-bottom:6px;border-bottom:2px solid var(--ink);margin:34px 0 10px}}
.cap{{font-size:14px;color:var(--mute);margin:-4px 0 8px}}
.chart{{width:100%;height:auto;display:block}}.chart.m{{display:none}}@media(max-width:640px){{.chart.d{{display:none}}.chart.m{{display:block}}}}
.chart .grid{{stroke:var(--rule);stroke-width:1}}.chart .ax{{font-size:12px;fill:var(--mute)}}.chart .dl{{font-size:13px;font-weight:600;fill:var(--ink)}}
.chart .cross{{stroke:var(--mute);stroke-width:1}}
.tip{{position:fixed;pointer-events:none;background:var(--ink);color:var(--bg);font-size:13px;padding:6px 9px;border-radius:4px;line-height:1.4;display:none;z-index:9}}
.legend{{display:flex;gap:16px;font-size:13px;color:var(--mute);margin:6px 0 0}}.legend i{{display:inline-block;width:14px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle}}
ul.three{{padding-left:20px;margin:6px 0}}ul.three li{{margin:8px 0;max-width:72ch}}
table{{width:100%;border-collapse:collapse;font-size:15px}}
th{{text-align:right;font-size:13px;color:var(--mute);font-weight:600;padding:8px 8px 6px;border-bottom:1px solid var(--ink)}}
th:first-child,td:first-child{{text-align:left;padding-left:0}}
td{{text-align:right;padding:8px;border-bottom:1px solid var(--rule);font-variant-numeric:tabular-nums}}
tr.tot td{{font-weight:700;border-top:1px solid var(--ink)}}td.neg{{color:var(--neg)}}
.est{{font-size:11px;color:var(--mute);margin-left:3px}}
.scroll{{overflow-x:auto}}
.brief{{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 28px;margin:34px 0 0;padding:16px 18px;background:var(--card);border-left:5px solid var(--teal)}}
.brief p{{margin:0;font-size:15px;flex:1 1 340px}}.brief p b{{font-weight:800}}
.brief .form{{flex:0 1 400px;height:50px;overflow:hidden;position:relative}}
.brief .form iframe{{position:absolute;left:0;top:50%;transform:translateY(-50%)}}
.note{{font-size:13px;color:var(--mute);max-width:80ch}}
footer{{border-top:3px solid var(--ink);margin-top:40px;padding:16px 0 32px;font-size:14px;color:var(--mute)}}footer p{{margin:4px 0;max-width:80ch}}
</style></head>
<body>
<header><div class="wrap">
  <nav class="sitenav" aria-label="Site"><a href="../">Dashboard</a><a href="../ports/"{' aria-current="page"' if path == 'ports' else ''}>Port tracker</a><a href="../air/"{' aria-current="page"' if path == 'air' else ''}>Air tracker</a><a href="https://landedfreight.beehiiv.com/">Newsletter</a></nav>
  <a class="mini" href="../" aria-label="Landed Freight home">{LOGO}<span>Landed Freight</span></a>
  <div class="dbl"></div>
</div></header>
<main class="wrap">
{body}
</main>
<footer><div class="wrap">
  <p>Landed Freight is edited by Geoff Anderman, former CEO of a leading multimodal transportation and logistics provider. <a href="../#signup">Get the free weekly newsletter</a>.</p>
  <p>Research and information only, not investment advice.</p>
</div></footer>
<div class="tip" id="tip"></div>
<script>
document.querySelectorAll(".chart").forEach(function(svg){{const D=JSON.parse(svg.dataset.d);
const tip=document.getElementById("tip"),hit=svg.querySelector(".hit"),cr=svg.querySelector(".cross"),n=D.m.length;
function at(e){{const r=svg.getBoundingClientRect(),sx=(e.clientX-r.left)*D.W/r.width,i=Math.max(0,Math.min(n-1,Math.round((sx-D.L)/((D.W-D.L-D.R)/(n-1)))));return [i,D.L+i*(D.W-D.L-D.R)/(n-1)]}}
hit.addEventListener("pointermove",e=>{{const [i,x]=at(e);cr.setAttribute("x1",x);cr.setAttribute("x2",x);cr.setAttribute("visibility","visible");
tip.innerHTML="<b>"+D.m[i]+"</b>"+D.s.map(s=>"<br>"+s[0]+": "+(s[1][i]==null?"–":Math.round(s[1][i]).toLocaleString()+" {{unit}}")).join("");
tip.style.display="block";tip.style.left=Math.min(e.clientX+14,innerWidth-200)+"px";tip.style.top=(e.clientY-10)+"px"}});
hit.addEventListener("pointerleave",()=>{{tip.style.display="none";cr.setAttribute("visibility","hidden")}});}});
</script>
</body></html>
"""


def build_ports(p, out):
    rm = p["rm"]
    c = p.get("commentary") or {}
    head = c.get("headline", "")
    three = keep_lines(c.get("three_things", []))
    imp = {r["port"]: r for r in p["imports"]}
    exp = {r["port"]: r for r in p["exports"]}
    ti, te = imp["Top 10 total"], exp["Top 10 total"]
    rates = p.get("rates") or {}
    rt = next((r for r in rates.get("table", []) if r["name"] == "Top 10 average"), None)
    la = next((r for r in rates.get("table", []) if r["name"] == "LA/Long Beach"), None)
    if rt:
        three.append(f"**Importers are paying more per container.** Ocean freight and insurance averaged "
                     f"**${rt['rate']:,.0f}** per loaded import TEU across the Top 10 in {mlabel(rates['rm'])}, "
                     f"{pct(rt['yoy'])} on a year earlier" + (f"; LA/Long Beach was ${la['rate']:,.0f}." if la else "."))
    ser = p["series"][-36:]
    months = [s["d"] for s in ser]
    svg = charts(months, [("Imports", [s["i"] for s in ser], "--s1"), ("Exports", [s["e"] for s in ser], "--s2")],
                           "TEU", "Top 10 U.S. ports, loaded TEUs per month", lambda v: f"{v / 1e6:.1f}M" if v else "0")
    rows = []
    for r in p["imports"]:
        e = exp.get(r["port"], {})
        tot = r.get("port") == "Top 10 total"
        est = '<span class="est" title="Estimated">est.</span>' if r.get("est_now") else ""
        cells = [f"{r['teu']:,}{est}", pct(r["yoy"]), pct(r["m3"]), pct(r["ltm"]),
                 f"{e['teu']:,}" if e else "–", pct(e.get("yoy")) if e else "–"]
        tds = "".join(f'<td class="{"neg" if c.startswith("−") else ""}">{c}</td>' for c in cells)
        rows.append(f'<tr class="{"tot" if tot else ""}"><td>{html.escape(r["port"])}</td>{tds}</tr>')
    stats = [
        (f"{ti['teu'] / 1e6:.2f}M", f"Loaded imports, {mlabel(rm)}", pct(ti["yoy"]) + " YoY", "Top 10 ports, TEU"),
        (pct(ti["m3"]), "Imports, last 3 months", "vs. same months a year earlier", "Steadier than one month"),
        (pct(ti["ltm"]), "Imports, last 12 months", "vs. prior 12 months", "Top 10 ports"),
        (f"{te['teu'] / 1e3:,.0f}K", f"Loaded exports, {mlabel(rm)}", pct(te["yoy"]) + " YoY", "Top 10 ports, TEU"),
    ]
    if rt:
        stats.append((f"${rt['rate']:,.0f}", "Ocean freight paid per import TEU", pct(rt["yoy"]) + " YoY", f"Census · {mlabel(rates['rm'])}"))
    st = "".join(f'<div><b>{a}</b><div class="l">{b}</div><div class="c">{c_}</div><div class="s">{d}</div></div>' for a, b, c_, d in stats)
    body = f"""
<div class="kick">Port Volume Tracker · Monthly</div>
<h1 class="t">U.S. container imports and exports</h1>
<p class="dek">Loaded containers (TEUs) at the ten largest U.S. container ports. Data through {mlabel(rm)}.</p>
<p class="head">{md(head)}</p>
<div class="stats">{st}</div>
<h2>Monthly volumes</h2>
<p class="cap">Top 10 U.S. ports, loaded TEUs per month, last three years</p>
{svg}
<h2>Three things to know</h2>
<ul class="three">{''.join(f'<li>{md(t)}</li>' for t in three)}</ul>
<h2>By port, {mlabel(rm)}</h2>
<div class="scroll"><table><thead><tr><th>Port</th><th>Imports</th><th>YoY</th><th>3 mo.</th><th>12 mo.</th><th>Exports</th><th>YoY</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p class="note">Loaded TEUs. "3 mo." and "12 mo." compare the latest three or twelve months with the same months a year earlier. "est." marks a port whose latest month is estimated until its release is final.</p>
<div class="brief"><p><b>Get the full monthly port brief.</b> The 20-page brief and data workbook cover what's driving imports, where cargo is shifting, and what it costs to move. Sign up and we'll send it when it's out.</p><div class="form">{FORM}</div></div>
<h2>Sources and method</h2>
<p class="note">Container counts come from each port authority's monthly release (loaded TEUs; Northwest Seaport Alliance for Seattle/Tacoma). Freight cost per container is our own figure: U.S. Census Bureau containerized import charges per kilogram in each port's customs district, applied to the container weight unloaded at the port, divided by the port's loaded import TEUs. It is a realized blend of contract and spot prices, not a market quote. Forecast references are from the National Retail Federation's Global Port Tracker.</p>
"""
    os.makedirs(os.path.join(out, "ports"), exist_ok=True)
    html_ = page("Port Volume Tracker", "ports", "Loaded container imports and exports at the top 10 U.S. ports, updated monthly.", body).replace("{unit}", "TEU")
    open(os.path.join(out, "ports", "index.html"), "w", encoding="utf-8").write(html_)


def build_air(a, out):
    rm = a["rm"]
    c = a.get("commentary") or {}
    head = c.get("headline", "")
    three = keep_lines(c.get("three_things", []))
    imp = a["imports"]
    tot = next(r for r in imp if r["port"] == "Top 10 total")
    allus = next((r for r in imp if r["port"] == "All US airports"), None)
    codes = [g["code"] for g in a["gateways"]]
    months = a["months"]
    n = len(months)
    total = []
    for i in range(n):
        vs = [a["series"][cd]["imports"]["t"][i] for cd in codes]
        total.append(None if any(v is None for v in vs) else sum(vs))
    svg = charts(months[-36:], [("Top 10 gateways", total[-36:], "--s1")], "t",
                           "Air imports entered at the top 10 U.S. gateways, metric tons per month",
                           lambda v: f"{v / 1e3:.0f}K" if v else "0")
    rows = []
    for r in imp:
        is_tot = r.get("code") is None
        cells = [f"{r['t']:,.0f}", pct(r["yoy"]), pct(r["m3"]), pct(r["ltm"]),
                 f"{r['share'] * 100:.1f}%" if r.get("share") is not None else "–"]
        tds = "".join(f'<td class="{"neg" if c_.startswith("−") else ""}">{c_}</td>' for c_ in cells)
        rows.append(f'<tr class="{"tot" if is_tot else ""}"><td>{html.escape(r["port"])}</td>{tds}</tr>')
    t1 = a.get("t100") or {}
    stats = [
        (f"{(allus or tot)['t'] / 1e3:,.0f}K t", f"Air imports entered, {mlabel(rm)}", pct((allus or tot)["yoy"]) + " YoY", "All U.S. airports, Census"),
        (pct((allus or tot)["ltm"]), "Last 12 months", "vs. prior 12 months", "Entered tonnage"),
        (f"{tot['t'] / 1e3:,.0f}K t", "Top 10 gateways", pct(tot["yoy"]) + " YoY", f"{mlabel(rm)}"),
    ]
    st = "".join(f'<div><b>{x}</b><div class="l">{y}</div><div class="c">{z}</div><div class="s">{w}</div></div>' for x, y, z, w in stats)
    body = f"""
<div class="kick">Air Cargo Gateway Tracker · Monthly</div>
<h1 class="t">U.S. air cargo imports by gateway</h1>
<p class="dek">Air imports entered with U.S. Customs at the ten largest gateways, in metric tons. Data through {mlabel(rm)}.</p>
<p class="head">{md(head)}</p>
<div class="stats">{st}</div>
<h2>Monthly volumes</h2>
<p class="cap">Air imports entered at the top 10 U.S. gateways, metric tons per month, last three years</p>
{svg}
<h2>Three things to know</h2>
<ul class="three">{''.join(f'<li>{md(t)}</li>' for t in three)}</ul>
<h2>By gateway, {mlabel(rm)}</h2>
<div class="scroll"><table><thead><tr><th>Gateway</th><th>Metric tons</th><th>YoY</th><th>3 mo.</th><th>12 mo.</th><th>Share of Top 10</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p class="note">"3 mo." and "12 mo." compare the latest three or twelve months with the same months a year earlier. Census reports air imports by the customs port where they are entered, which can differ from the airport where the plane landed; the Memphis and Cleveland customs ports include FedEx and UPS hub traffic.</p>
<div class="brief"><p><b>Get the full monthly air cargo brief.</b> The brief and data workbook cover what's flying, where it lands, and what it costs. Sign up and we'll send it when it's out.</p><div class="form">{FORM}</div></div>
<h2>Sources and method</h2>
<p class="note">Entered tonnage and value come from U.S. Census Bureau international trade data (air shipping weight by customs port). Freight actually flown, where cited, is from the Bureau of Transportation Statistics T-100 segment data, which runs about two months behind Census.</p>
"""
    os.makedirs(os.path.join(out, "air"), exist_ok=True)
    html_ = page("Air Cargo Gateway Tracker", "air", "Air cargo imports entered at the top 10 U.S. gateways, updated monthly.", body).replace("{unit}", "t")
    open(os.path.join(out, "air", "index.html"), "w", encoding="utf-8").write(html_)


if __name__ == "__main__":
    port, air = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(__file__), "..")
    build_ports(port, out)
    build_air(air, out)
    print("built ports/ and air/ for", port["rm"], air["rm"])
