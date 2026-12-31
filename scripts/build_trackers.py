"""Build the public tracker pages (landedfreight.com/ports and /air).

Usage: python3 scripts/build_trackers.py PORT_LATEST.json AIR_LATEST.json [SITE_DIR]

Inputs are the trackers' own data files (port tracker data/latest.json, air
tracker data/latest_air.json), including the commentary the monthly run writes.
Everything here is public government data (port authorities, Census, BTS, FRED,
NRF's public forecast) or Landed Freight's own analysis. The only things left
out are licensed or third-party sources that need permission: Drewry (spot
rates, cancelled sailings), PMSA, and paid air rate indices (TAC, Freightos,
Xeneta). Any commentary line that cites them is dropped, and the port "next few
weeks" section, which is built on Drewry data, is skipped.
"""
import html
import json
import math
import os
import re
import sys

EXCLUDE = re.compile(r"drewry|freightos|\btac\b|xeneta|pmsa|\bspot\b|cancell?ed sailing|blank sailing|market rate|\bwci\b", re.I)
SKIP_EXHIBITS = {"next", "checks"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
FORM = '<script async src="https://subscribe-forms.beehiiv.com/v3/loader.js" data-beehiiv-form="413a8439-6584-4d7b-87b8-288c96a850b9"></script>'
MX_FORM = '<div class="brief"><p><b>Following the shift to Mexico?</b> Get the free Landed Freight weekly: cross-border, ports and the deals behind them every Monday, plus the monthly port brief.</p><div class="form">' + FORM + '</div></div>'
LOGO = ('<svg viewBox="0 0 60 60" aria-hidden="true"><rect width="60" height="60" rx="4" fill="#0d7680"/>'
        '<rect x="11" y="17" width="38" height="19" fill="#fff"/><g stroke="#0d7680" stroke-width="2.4">'
        '<line x1="18.5" y1="20" x2="18.5" y2="33"/><line x1="26" y1="20" x2="26" y2="33"/>'
        '<line x1="33.5" y1="20" x2="33.5" y2="33"/><line x1="41" y1="20" x2="41" y2="33"/></g>'
        '<rect x="7" y="39" width="46" height="4" fill="#fff"/></svg>')
SECTION_NAMES = {"drivers": "What's driving it", "where": "Where it's going", "cost": "What it costs to move",
                 "outcome": "Exports and the wider view"}


def ok(x):
    return not EXCLUDE.search(x if isinstance(x, str) else json.dumps(x))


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


def nice_step(span, target=5):
    raw = span / target
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def line_chart(months, series, title, yfmt, tip, size="d", lo=0.0):
    """series: list of (name, values, css var). tip: [kind, unit], kind int|pct|usd|usdkg."""
    W, H, L, R, T, B = (760, 300, 60, 130, 14, 34) if size == "d" else (380, 250, 46, 82, 12, 30)
    vals = [v for _, vs, _ in series for v in vs if v is not None]
    step = nice_step(max(vals) - lo)
    hi = step * (int(max(vals) / step) + 1)
    n = len(months)
    years = sorted({m[:4] for m in months})
    every = max(1, math.ceil(len(years) / (8 if size == "d" else 4)))
    x = lambda i: L + i * (W - L - R) / (n - 1)
    y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))
    data = {"m": [mlabel(m) for m in months], "s": [[nm, vs] for nm, vs, _ in series], "L": L, "R": R, "W": W, "f": tip}
    out = [f'<svg class="chart {size}" data-d="{html.escape(json.dumps(data))}" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(title)}">']
    t = lo
    while t <= hi + 1e-9:
        out.append(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                   f'<text class="ax" x="{L - 8}" y="{y(t) + 4:.1f}" text-anchor="end">{yfmt(t)}</text>')
        t += step
    for i, m in enumerate(months):
        if (m.endswith("-01") and (int(m[:4]) - int(years[0])) % every == 0 and i < n - 4) or i == n - 1:
            out.append(f'<text class="ax" x="{x(i):.1f}" y="{H - 10}" text-anchor="middle">{mlabel(m, True)}</text>')
    ends = []
    for name, vs, color in series:
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vs) if v is not None)
        out.append(f'<polyline fill="none" stroke="var({color})" stroke-width="2" stroke-linejoin="round" points="{pts}"/>')
        li = max(i for i, v in enumerate(vs) if v is not None)
        ends.append([y(vs[li]), x(li), vs[li], name, color])
    ends.sort()
    for k in range(1, len(ends)):  # keep end labels at least 16px apart
        if ends[k][0] - ends[k - 1][0] < 16:
            ends[k][0] = ends[k - 1][0] + 16
    for ly, lx, v, name, color in ends:
        out.append(f'<circle cx="{lx:.1f}" cy="{y(v):.1f}" r="4" fill="var({color})" stroke="var(--bg)" stroke-width="2"/>'
                   f'<text class="dl" x="{lx + 9:.1f}" y="{ly + 4:.1f}">{html.escape(name)}</text>')
    out.append(f'<line class="cross" x1="0" x2="0" y1="{T}" y2="{H - B}" visibility="hidden"/>')
    out.append(f'<rect class="hit" x="{L}" y="{T}" width="{W - L - R}" height="{H - T - B}" fill="transparent"/>')
    out.append("</svg>")
    return "".join(out)


def chart_block(caption, months, series, yfmt, tip, lo=0.0):
    return (f'<figure><figcaption>{html.escape(caption)}</figcaption>'
            + line_chart(months, series, caption, yfmt, tip, "d", lo)
            + line_chart(months, series, caption, yfmt, tip, "m", lo) + "</figure>")


def glance(title, rows):
    rows = [r for r in rows if ok(r)]
    if not rows:
        return ""
    trs = "".join(f'<tr><th scope="row">{html.escape(r["factor"])}</th><td>{md(r["happened"])}</td><td class="read">{md(r["read"])}</td></tr>' for r in rows)
    return (f'<div class="glance"><h3>{html.escape(title)}</h3><div class="scroll"><table class="gt"><thead><tr><th></th>'
            f'<th>What happened</th><th>Our read</th></tr></thead><tbody>{trs}</tbody></table></div></div>')


RESERVED_IDS = {"drivers", "where", "cost", "outcome", "sowhat", "watch", "tip", "next", "checks", "none", "top"}


def trends_html(trends, exhibits, after=None):
    out, cur, used = [], None, set()
    for t in trends:
        if t.get("exhibit") in SKIP_EXHIBITS or not ok(t.get("title", "")):
            continue
        pts = [p for p in t.get("points", []) if ok(p)]
        if not pts and t.get("exhibit") not in exhibits:
            continue
        if t["section"] != cur:
            cur = t["section"]
            out.append(f'<h2 id="{cur}">{html.escape(SECTION_NAMES.get(cur, cur.title()))}</h2>')
        take = f'<p class="take">{md(t["takeaway"])}</p>' if t.get("takeaway") and ok(t["takeaway"]) else ""
        lis = "".join(f"<li>{md(p)}</li>" for p in pts)
        ex = t.get("exhibit") or ""
        sid = f' id="{ex}"' if ex and ex not in RESERVED_IDS and ex not in used and re.fullmatch(r"[a-z0-9-]+", ex) else ""
        used.add(ex)
        out.append(f'<section class="trend"{sid}><h3>{md(t["title"])}</h3>{take}<ul>{lis}</ul>{exhibits.get(t.get("exhibit"), "")}</section>')
        if after and t.get("exhibit") in after:
            out.append(after[t["exhibit"]])
    return "".join(out)


def watch_html(items):
    items = [w for w in items if ok(w)]
    if not items:
        return ""
    cards = "".join(f'<div class="card"><div class="tag">{html.escape(w.get("affects", ""))}</div><h3>{md(w["title"])}</h3><p>{md(w["text"])}</p></div>' for w in items)
    return f'<h2 id="watch">What we\'re watching</h2><div class="cards">{cards}</div>'


def sowhat_html(boxes):
    out = []
    for b in boxes:
        items = [i for i in b.get("items", []) if ok(i)]
        if not items:
            continue
        lis = "".join(f'<li><b>{md(i["action"])}</b> <span>{md(i["evidence"])}</span></li>' for i in items)
        out.append(f'<div class="card"><div class="tag">{html.escape(b.get("sub", ""))}</div><h3>{html.escape(b["audience"])}</h3><ul>{lis}</ul></div>')
    if not out:
        return ""
    return ('<h2 id="sowhat">What it may mean for you</h2><p class="cap">Our read for each part of the industry. '
            'Suggestions, not advice.</p><div class="cards two">' + "".join(out) + "</div>")


def sources_html(c, method):
    srcs = [s for s in c.get("sources", []) if ok(s)]
    notes = [n for n in c.get("notes", []) if ok(n)]
    lis = "".join(f'<li><a href="{html.escape(s["url"])}" rel="noopener">{html.escape(s["title"])}</a></li>' for s in srcs)
    nts = "".join(f'<p class="note">{md(n)}</p>' for n in notes)
    return (f'<h2>Sources and method</h2><p class="note">{method}</p>{nts}'
            + (f'<h3 class="sm">Further reading</h3><ul class="src">{lis}</ul>' if lis else ""))


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#f7ece6,#1c1512);--card:light-dark(#fbf5f1,#261c18);--ink:light-dark(#1a1817,#f3e9e4);--mute:light-dark(#5c534e,#b9aaa2);--rule:light-dark(#e2d0c6,#3d2e28);--teal:light-dark(#0d7680,#3fb3bd);--s1:light-dark(#0d7680,#2a9ca6);--s2:light-dark(#b8325a,#e0638d);--neg:light-dark(#b23a2e,#e07a6e)}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Libre Franklin",system-ui,sans-serif}
a{color:inherit}h1,h2,h3{margin:0;line-height:1.2}
.wrap{max-width:920px;margin:0 auto;padding:0 20px}
.sitenav{display:flex;justify-content:flex-end;flex-wrap:wrap;gap:4px 18px;font-size:13px;font-weight:600;padding:10px 0 0}
.sitenav a{text-decoration:none;color:var(--mute)}.sitenav a:hover,.sitenav a[aria-current]{color:var(--teal)}
header{padding:10px 0 0}
.mini{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--ink)}
.mini svg{width:40px;height:40px}.mini span{font-size:30px;font-weight:800;letter-spacing:-.03em}
.dbl{margin-top:12px;border-top:4px solid var(--ink);border-bottom:1px solid var(--ink);height:4px}
.kick{font-size:13px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--teal);margin:26px 0 4px}
h1.t{font-size:clamp(30px,5vw,44px);font-weight:800;letter-spacing:-.02em}
.dek{color:var(--mute);margin:6px 0 0;font-size:15px}
.head{font-size:clamp(18px,2.2vw,21px);line-height:1.45;margin:20px 0 6px}
.toc{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;font-weight:600;margin:14px 0 0}.toc a{color:var(--teal);text-decoration:none}.toc a:hover{text-decoration:underline}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);margin:22px 0}
.stats>div{padding:14px 14px 12px;border-right:1px solid var(--rule)}.stats>div:last-child{border-right:0}
.stats b{display:block;font-size:26px;font-weight:800;line-height:1.1}
.stats .l{font-size:14px;font-weight:600}.stats .c{font-size:13px;color:var(--teal);font-weight:600}.stats .s{font-size:13px;color:var(--mute)}
h2{font-size:24px;font-weight:800;padding-bottom:6px;border-bottom:2px solid var(--ink);margin:40px 0 12px;scroll-margin-top:12px}
h3{font-size:18px;font-weight:700}
.cap,figcaption{font-size:14px;color:var(--mute);margin:0 0 8px}
figure{margin:16px 0 4px}
.chart{width:100%;height:auto;display:block}.chart.m{display:none}@media(max-width:640px){.chart.d{display:none}.chart.m{display:block}}
.chart .grid{stroke:var(--rule);stroke-width:1}.chart .ax{font-size:12px;fill:var(--mute)}.chart .dl{font-size:13px;font-weight:600;fill:var(--ink)}
.chart .cross{stroke:var(--mute);stroke-width:1}
.tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--bg);font-size:13px;padding:6px 9px;border-radius:4px;line-height:1.4;display:none;z-index:9}
.glance{margin:22px 0}.glance h3{font-size:14px;text-transform:uppercase;letter-spacing:.04em;color:var(--teal);margin-bottom:4px}
table{width:100%;border-collapse:collapse;font-size:15px}
.gt th,.gt td{text-align:left;vertical-align:top;padding:9px 14px 9px 0;border-bottom:1px solid var(--rule)}
.gt thead th{font-size:13px;color:var(--mute);font-weight:600;border-bottom:1px solid var(--ink)}
.gt tbody th{font-weight:700;width:16%}.gt td{width:46%}.gt td.read{color:var(--mute);width:38%}
@media(max-width:640px){.gt thead{display:none}.gt tr{display:block;border-bottom:1px solid var(--rule);padding:8px 0}.gt th,.gt td{display:block;width:auto!important;border:0;padding:2px 0}.gt td.read::before{content:"Our read: ";font-weight:600}}
.num{margin-top:14px}.num th{text-align:right;font-size:13px;color:var(--mute);font-weight:600;padding:8px 8px 6px;border-bottom:1px solid var(--ink)}
.num th:first-child,.num td:first-child{text-align:left;padding-left:0}
.num td{text-align:right;padding:8px;border-bottom:1px solid var(--rule);font-variant-numeric:tabular-nums}
.num tr.tot td{font-weight:700;border-top:1px solid var(--ink)}.num td.neg{color:var(--neg)}
.est{font-size:11px;color:var(--mute);margin-left:3px}
.scroll{overflow-x:auto}
.trend{margin:18px 0 28px}.trend h3{margin-bottom:4px}
.take{font-weight:600;margin:4px 0 6px}
.trend ul{padding-left:20px;margin:4px 0}.trend li{margin:6px 0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:14px}
.cards.two{grid-template-columns:repeat(auto-fit,minmax(380px,1fr))}@media(max-width:640px){.cards.two{grid-template-columns:1fr}}
.card{background:var(--card);border-top:3px solid var(--teal);padding:14px 16px}
.card .tag{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--teal);margin-bottom:2px}
.card h3{font-size:17px;margin-bottom:6px}.card p{margin:0;font-size:15px}
.card ul{padding-left:18px;margin:0}.card li{margin:6px 0;font-size:15px}.card li span{color:var(--mute)}
.brief{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 28px;margin:40px 0 0;padding:16px 18px;background:var(--card);border-left:5px solid var(--teal)}
.brief p{margin:0;font-size:15px;flex:1 1 340px}.brief p b{font-weight:800}
.brief .form{flex:0 1 400px;min-height:50px;position:relative}
.brief .form iframe{display:block;max-width:100%}
.brief.top{margin:18px 0 6px;padding:10px 16px}.brief.top p{font-size:15px}
.note{font-size:14px;color:var(--mute)}
h3.sm{font-size:15px;margin:14px 0 4px}ul.src{font-size:14px;color:var(--mute);padding-left:18px;margin:0}ul.src li{margin:3px 0}
footer{border-top:3px solid var(--ink);margin-top:44px;padding:16px 0 32px;font-size:14px;color:var(--mute)}footer p{margin:4px 0}footer .flinks{display:flex;flex-wrap:wrap;gap:6px 22px;margin:12px 0}footer .flinks a{color:var(--ink);font-weight:600;text-decoration:none}footer .flinks a:hover{text-decoration:underline}
"""

JS = """
document.querySelectorAll(".chart").forEach(function(svg){const D=JSON.parse(svg.dataset.d);
const tip=document.getElementById("tip"),hit=svg.querySelector(".hit"),cr=svg.querySelector(".cross"),n=D.m.length;
const fmt=v=>v==null?"–":D.f[0]==="pct"?(v*100).toFixed(1)+"%":D.f[0]==="usd"?"$"+Math.round(v).toLocaleString()+(D.f[1]?" "+D.f[1]:""):D.f[0]==="usdkg"?"$"+v.toFixed(2)+"/kg":Math.round(v).toLocaleString()+" "+D.f[1];
function at(e){const r=svg.getBoundingClientRect(),sx=(e.clientX-r.left)*D.W/r.width,i=Math.max(0,Math.min(n-1,Math.round((sx-D.L)/((D.W-D.L-D.R)/(n-1)))));return [i,D.L+i*(D.W-D.L-D.R)/(n-1)]}
hit.addEventListener("pointermove",e=>{const [i,x]=at(e);cr.setAttribute("x1",x);cr.setAttribute("x2",x);cr.setAttribute("visibility","visible");
tip.innerHTML="<b>"+D.m[i]+"</b>"+D.s.map(s=>"<br>"+s[0]+": "+fmt(s[1][i])).join("");
tip.style.display="block";tip.style.left=Math.min(e.clientX+14,innerWidth-220)+"px";tip.style.top=(e.clientY-10)+"px"});
hit.addEventListener("pointerleave",()=>{tip.style.display="none";cr.setAttribute("visibility","hidden")});});
"""


HEADER_CSS = """
.hd{display:flex;justify-content:space-between;align-items:flex-end;gap:12px 28px}.hd .mini{flex:none}
.navs{display:flex;flex-direction:column;align-items:flex-end;gap:7px}.hd .sitenav{padding:0;font-size:14px}
.trk{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:4px 18px;font-size:14px;font-weight:600}
.ng{display:flex;gap:2px 10px;align-items:baseline;white-space:nowrap}.ng b{font-weight:800;color:var(--ink)}.ng a{color:var(--mute);text-decoration:none}.ng a:hover,.ng a[aria-current]{color:var(--teal)}.ng a[aria-current]{text-decoration:underline;text-underline-offset:4px}
@media(max-width:860px){.hd{flex-direction:column;align-items:stretch}.navs{align-items:flex-start}.hd .sitenav,.trk{justify-content:flex-start}}
@media(max-width:640px){.trk{flex-direction:column;gap:6px}.ng b{width:104px}}
"""
TRACKERS = [("International", [("Ports", "ports"), ("Air", "air")]),
            ("Domestic", [("Truckload & intermodal", "truckload"), ("LTL", "ltl")]),
            ("Economy", [("Macro", "macro")])]


def site_header(path):
    """The menu on every page except the home page (whose copy lives in the editor's draft)."""
    cur = lambda p: ' aria-current="page"' if p == path else ""
    groups = "".join(f'<span class="ng"><b>{g}</b>' + "".join(f'<a href="../{p}/"{cur(p)}>{html.escape(n)}</a>' for n, p in xs) + "</span>" for g, xs in TRACKERS)
    return f"""<header><div class="wrap">
  <div class="hd"><a class="mini" href="../" aria-label="Landed Freight home">{LOGO}<span>Landed Freight</span></a>
  <div class="navs"><nav class="sitenav" aria-label="Site"><a href="../">Home</a><a href="../deals/"{cur('deals')}>Deals</a><a href="https://landedfreight.beehiiv.com/">Newsletter</a><a href="../about/"{cur('about')}>About</a></nav>
  <nav class="trk" aria-label="Trackers">{groups}</nav></div></div>
  <div class="dbl"></div>
</div></header>"""


def page(title, path, desc, body):
    return f"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · Landed Freight</title>
<meta name="description" content="{html.escape(desc)}">
<meta property="og:title" content="{html.escape(title)} · Landed Freight"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="https://landedfreight.com/{path}/"><meta property="og:type" content="website"><meta property="og:site_name" content="Landed Freight">
<meta property="og:image" content="https://landedfreight.com/og/{path}.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{html.escape(title)} · Landed Freight"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="../favicon.ico" sizes="32x32"><link rel="icon" type="image/svg+xml" href="../favicon.svg"><link rel="apple-touch-icon" href="../apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Libre+Franklin:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>{CSS}{HEADER_CSS}</style></head>
<body>
{site_header(path)}
<main class="wrap">
{body}
</main>
<footer><div class="wrap">
  <p>Landed Freight is edited by Geoff Anderman, former CEO of a leading multimodal transportation and logistics provider.</p>
  <p class="flinks"><a href="../about/">About</a><a href="../methods/">How we calculate our numbers</a><a href="../deals/">Deals archive</a><a href="../#signup">Free newsletter</a><a href="mailto:geoff@landedfreight.com">Contact</a></p>
  <p>Research and information only, not investment advice.</p>
</div></footer>
<div class="tip" id="tip"></div>
<script>{JS}</script>
<script defer src="/sort-and-seg/links.js"></script>
<script data-goatcounter="https://landedfreight.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</body></html>
"""


def stats_html(stats):
    return '<div class="stats">' + "".join(
        f'<div><b>{a}</b><div class="l">{b}</div><div class="c">{c}</div><div class="s">{d}</div></div>' for a, b, c, d in stats) + "</div>"


def num_table(head, rows):
    th = "".join(f"<th>{h}</th>" for h in head)
    trs = []
    for cls, cells in rows:
        tds = "".join(f'<td class="{"neg" if str(c).startswith("−") else ""}">{c}</td>' for c in cells)
        trs.append(f'<tr class="{cls}">{tds}</tr>')
    return f'<div class="scroll"><table class="num"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'


def toc_html(c):
    secs = []
    for t in c.get("trends", []):
        if t["section"] not in secs and t.get("exhibit") not in SKIP_EXHIBITS:
            secs.append(t["section"])
    links = "".join(f'<a href="#{s}">{html.escape(SECTION_NAMES.get(s, s))}</a>' for s in secs)
    return f'<nav class="toc" aria-label="On this page">{links}<a href="#watch">What we\'re watching</a><a href="#sowhat">What it may mean for you</a></nav>'


def build_ports(p, out):
    rm = p["rm"]
    c = p.get("commentary") or {}
    imp = {r["port"]: r for r in p["imports"]}
    exp = {r["port"]: r for r in p["exports"]}
    ti, te = imp["Top 10 total"], exp["Top 10 total"]
    rates = p.get("rates") or {}
    rt = next((r for r in rates.get("table", []) if r["name"] == "Top 10 average"), None)
    o = p.get("origins") or {}

    ser = p["series"][-36:]
    vol = chart_block("Top 10 U.S. ports, loaded TEUs per month, last three years", [s["d"] for s in ser],
                      [("Imports", [s["i"] for s in ser], "--s1"), ("Exports", [s["e"] for s in ser], "--s2")],
                      lambda v: f"{v / 1e6:.1f}M" if v else "0", ["int", "TEU"])

    exhibits = {}
    if o:
        reg = o["imports"]["top10"]["regions"]
        exhibits["origins"] = chart_block(
            (c.get("chart_titles") or {}).get("where") or "Share of Top 10 container import tonnage, 12-month rolling",
            o["months"], [("China", reg["China"]["series"], "--s1"), ("Southeast Asia", reg["Southeast Asia"]["series"], "--s2")],
            lambda v: f"{v * 100:.0f}%", ["pct", ""])
    if rates.get("series"):
        k = 60
        exhibits["cost"] = chart_block(
            "Ocean freight and insurance paid per loaded import TEU, 3-month average (Census)", rates["months"][-k:],
            [("West Coast", rates["series"]["West Coast"][-k:], "--s1"), ("East & Gulf", rates["series"]["East & Gulf"][-k:], "--s2")],
            lambda v: f"${v / 1e3:.1f}K" if v else "$0", ["usd", "per TEU"])
        rows = [("tot" if r.get("total") else "", [html.escape(r["name"]), f"${r['m3']:,.0f}", pct(r["m3_yoy"]), f"${r['rate']:,.0f}", pct(r["yoy"]), f"${r['ltm']:,.0f}", pct(r["ltm_yoy"]), pct(r["v19"])])
                for r in rates["table"]]
        exhibits["cost"] += num_table(["Port", "3-mo avg", "YoY", mlabel(rates["rm"])[:3] + " only", "YoY", "Last 12 mo.", "YoY", "vs. 2019"], rows)
    rows = []
    for r in p["imports"]:
        e = exp.get(r["port"], {})
        est = '<span class="est" title="Estimated">est.</span>' if r.get("est_now") else ""
        rows.append(("tot" if r["port"] == "Top 10 total" else "",
                     [html.escape(r["port"]), f"{r['teu']:,}{est}", pct(r["yoy"]), pct(r["m3"]), pct(r["ltm"]),
                      f"{e['teu']:,}" if e else "–", pct(e.get("yoy")) if e else "–"]))
    exhibits["ports"] = (num_table(["Port", f"Imports, {mlabel(rm, True)}", "YoY", "3 mo.", "12 mo.", "Exports", "YoY"], rows)
                         + '<p class="note">Loaded TEUs. "3 mo." and "12 mo." compare the latest three or twelve months with the same months a year earlier. "est." = estimated until the port\'s release is final.</p>')

    stats = [
        (f"{ti['teu'] / 1e6:.2f}M", f"Loaded imports, {mlabel(rm)}", pct(ti["yoy"]) + " YoY", "Top 10 ports, TEU"),
        (pct(ti["m3"]), "Imports, last 3 months", "vs. a year earlier", "The steadier read"),
        (pct(ti["ltm"]), "Imports, last 12 months", "vs. prior 12 months", "Top 10 ports"),
        (f"{te['teu'] / 1e3:,.0f}K", f"Loaded exports, {mlabel(rm)}", pct(te["yoy"]) + " YoY", "Top 10 ports, TEU"),
    ]
    if rt:
        # 3-month average, like the home page tile: single months swing on timing. The table below keeps single months.
        stats.append((f"${rt['m3']:,.0f}", "Ocean freight paid per import TEU", pct(rt["m3_yoy"]) + " YoY", f"Census · 3-mo avg to {mlabel(rates['rm'])}"))
    census_rm = o.get("rm") or rates.get("rm") or rm
    # Freight cost can be a month ahead of the other Census sections (and of the monthly text): label it so.
    cost_rm = rates.get("rm") or census_rm
    cost_newer = cost_rm > census_rm
    cost_text = next((t.get("title", "") for t in c.get("trends", []) if t.get("exhibit") == "cost"), "")
    text_behind = mlabel(cost_rm).split()[0] not in cost_text   # the cost trend's title names the month its text covers
    through = (f"Census trade data through {mlabel(census_rm)} and freight cost through {mlabel(cost_rm)}" if cost_newer
               else f"Census trade and cost data through {mlabel(census_rm)}")
    if cost_newer and text_behind:
        c = dict(c, notes=[n.replace("(freight cost, ", "(") for n in c.get("notes", [])]
                 + [f"**Freight cost.** The freight cost figures, chart and table run through {mlabel(cost_rm)}; the text about them still covers {mlabel(census_rm)} until the next monthly update."])
    body = f"""
<div class="kick">Port Tracker · Monthly</div>
<h1 class="t">U.S. container imports and exports</h1>
<p class="dek">Loaded containers (TEUs) at the ten largest U.S. container ports. Port volumes through {mlabel(rm)}; {through}.</p>
<p class="head">{md(c.get('headline', ''))}</p>
<div class="brief top"><p><b>Get the free weekly, plus the monthly port brief.</b> U.S. freight by mode and the deals behind it every Monday, and the 20-page port brief when it's out.</p><div class="form">{FORM}</div></div>
{toc_html(c)}
{stats_html(stats)}
{vol}
{glance("What's driving imports", c.get('drivers_rows', []))}
{glance("What's steering them", c.get('where_rows', []))}
{trends_html(c.get('trends', []), exhibits, {"mexico": MX_FORM})}
{watch_html(c.get('watch', []))}
{sowhat_html(c.get('so_what', []))}
<div class="brief"><p><b>Get the free weekly, plus the monthly port brief.</b> U.S. freight by mode and the deals behind it every Monday. The 20-page port brief and data workbook go deeper on demand, sourcing, inland routing, Mexico and freight cost.</p><div class="form">{FORM}</div></div>
{sources_html(c, "Container counts come from each port authority's monthly release (loaded TEUs; Northwest Seaport Alliance for Seattle/Tacoma); where we don't have a month's release, we use the Bureau of Transportation Statistics' count for that port. Trade by commodity and origin, duties and freight charges come from U.S. Census Bureau international trade data; retail sales, inventories and housing from Census via FRED; Mexico truck and rail crossings from the Bureau of Transportation Statistics; forecasts from the National Retail Federation's Global Port Tracker. Freight cost per container is our own figure: Census containerized import charges per kilogram in each port's customs district, applied to the container weight unloaded at the port, divided by loaded import TEUs. It is a realized blend of contract and spot prices, not a market quote.")}
"""
    os.makedirs(os.path.join(out, "ports"), exist_ok=True)
    open(os.path.join(out, "ports", "index.html"), "w", encoding="utf-8").write(
        page("Port Tracker", "ports", "Loaded container imports and exports at the top 10 U.S. ports, with what's driving them, where they're going and what they cost. Updated monthly.", body))
    import build_congestion                   # writes ports/congestion/, the line about it here, and the row of links for the Ports section
    build_congestion.apply(out)


def build_air(a, out):
    rm = a["rm"]
    c = a.get("commentary") or {}
    imp = a["imports"]
    tot = next(r for r in imp if r["port"] == "Top 10 total")
    allus = next((r for r in imp if r["port"] == "All US airports"), tot)
    codes = [g["code"] for g in a["gateways"]]
    months = a["months"]
    total = []
    for i in range(len(months)):
        vs = [a["series"][cd]["imports"]["t"][i] for cd in codes]
        total.append(None if any(v is None for v in vs) else sum(vs))
    vol = chart_block("Air imports entered at the top 10 U.S. gateways, metric tons per month, last three years", months[-36:],
                      [("Top 10 gateways", total[-36:], "--s1")], lambda v: f"{v / 1e3:.0f}K" if v else "0", ["int", "t"])
    exhibits = {}
    rows = [("tot" if r.get("code") is None else "",
             [html.escape(r["port"]), f"{r['t']:,.0f}", pct(r["yoy"]), pct(r["m3"]), pct(r["ltm"]),
              f"{r['share'] * 100:.1f}%" if r.get("share") is not None else "–"]) for r in imp]
    exhibits["region"] = (num_table(["Gateway", f"Metric tons, {mlabel(rm, True)}", "YoY", "3 mo.", "12 mo.", "Share of Top 10"], rows)
                          + '<p class="note">Census reports air imports by the customs port where they are entered, which can differ from the airport where the plane landed; the Memphis and Cleveland customs ports include FedEx and UPS hub traffic.</p>')
    r = a.get("rates") or {}
    if r.get("series"):
        k = 60
        exhibits["cost"] = chart_block("Air freight and insurance paid per kilogram, all origins, 3-month average (Census)", r["months"][-k:],
                                       [("All origins", r["series"]["All origins"][-k:], "--s1")],
                                       lambda v: f"${v:.2f}", ["usdkg", ""])
        grows = [("", [html.escape(g["name"]), f"${g['kg']:.2f}", pct(g["yoy"]), f"${g['ltm']:.2f}", pct(g["ltm_yoy"])]) for g in r.get("gateways", [])]
        if grows:
            exhibits["cost"] += num_table(["Gateway", f"$/kg, {mlabel(r['rm'], True)}", "YoY", "Last 12 mo.", "YoY"], grows)
    t1 = a.get("t100") or {}
    stats = [
        (f"{allus['t'] / 1e3:,.0f}K t", f"Air imports entered, {mlabel(rm)}", pct(allus["yoy"]) + " YoY", "All U.S. airports, Census"),
        (pct(allus["ltm"]), "Entered tonnage, last 12 months", "vs. prior 12 months", "All U.S. airports"),
        (f"{tot['t'] / 1e3:,.0f}K t", "Top 10 gateways", pct(tot["yoy"]) + " YoY", mlabel(rm)),
    ]
    if r.get("series"):
        ao = r["series"]["All origins"]
        stats.append((f"${ao[-1]:.2f}", "Paid per kilogram", "3-month average", f"Census · {mlabel(r['rm'])}"))
    body = f"""
<div class="kick">Air Cargo Gateway Tracker · Monthly</div>
<h1 class="t">U.S. air cargo imports by gateway</h1>
<p class="dek">Air imports entered with U.S. Customs at the ten largest gateways, in metric tons. Census data through {mlabel(rm)}; flown freight (BTS) through {mlabel(t1.get('rm', rm))}.</p>
<p class="head">{md(c.get('headline', ''))}</p>
<div class="brief top"><p><b>Get the full monthly air cargo brief, free.</b> The brief and data workbook, emailed when it's out.</p><div class="form">{FORM}</div></div>
{toc_html(c)}
{stats_html(stats)}
{vol}
{glance("What's driving it", c.get('drivers_rows', []))}
{glance("Where it's landing", c.get('where_rows', []))}
{trends_html(c.get('trends', []), exhibits)}
{watch_html(c.get('watch', []))}
{sowhat_html(c.get('so_what', []))}
<div class="brief"><p><b>Get the full monthly air cargo brief.</b> The brief and data workbook go deeper on what's flying, where it lands and what it costs. Sign up and we'll send it when it's out.</p><div class="form">{FORM}</div></div>
{sources_html(c, "Entered tonnage, value and freight charges come from U.S. Census Bureau international trade data (air shipping weight by customs port). Freight actually flown is from the Bureau of Transportation Statistics T-100 segment data, about two months behind Census. Price comparisons use the BLS air freight import price index. Cost per kilogram is our own figure: Census air import charges divided by air shipping weight, a realized blend of contract and spot prices, not a market quote.")}
"""
    os.makedirs(os.path.join(out, "air"), exist_ok=True)
    open(os.path.join(out, "air", "index.html"), "w", encoding="utf-8").write(
        page("Air Cargo Gateway Tracker", "air", "Air cargo imports entered at the top 10 U.S. gateways, with what's driving them, where they land and what they cost. Updated monthly.", body))


def write_econ(p, out):
    """Save the port tracker's economic data for the Macro page (scripts/build_macro.py)."""
    e = p.get("econ") or {}
    inv, tar = e.get("inventory") or {}, e.get("tariff") or {}
    c = p.get("commentary") or {}
    econ = {
        "inventory": {k: inv.get(k) for k in ("months", "imports_yoy", "retail_sales_yoy")},
        "tariff": {"rm": tar.get("rm"), "months": tar.get("months"), "series": tar.get("series"),
                   "groups": [{k: g.get(k) for k in ("name", "rate", "ltm")} for g in tar.get("groups", [])]},
        "drivers_rows": [r for r in c.get("drivers_rows", []) if ok(r)],
    }
    os.makedirs(os.path.join(out, "data"), exist_ok=True)
    json.dump(econ, open(os.path.join(out, "data", "econ_tracker.json"), "w"), ensure_ascii=False)


if __name__ == "__main__":
    port, air = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(__file__), "..")
    build_ports(port, out)
    build_air(air, out)
    write_econ(port, out)
    import build_macro  # here, because build_macro imports this file
    build_macro.refresh_tracker_parts(out)
    print("built ports/ and air/ for", port["rm"], air["rm"])
