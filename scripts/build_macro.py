"""Build the Macro tracker page (landedfreight.com/macro).

Usage: python3 scripts/build_macro.py [SITE_DIR] [--cache DIR]
       python3 scripts/build_macro.py [SITE_DIR] --tracker-only   (no FRED: only the parts below that use the port tracker)

Pulls public U.S. government series from FRED (St. Louis Fed), no key needed:
Census retail sales, durable goods orders, inventories-to-sales ratios, housing
starts, permits and new home sales; Federal Reserve industrial production; BTS
Freight Transportation Services Index; BLS trucking and warehousing employment
and the long-distance truckload producer price index; EIA on-highway diesel.

Tariff and import data, and the editor's read on demand, inventories and
tariffs, come from data/econ_tracker.json, which build_trackers.py writes from
the port tracker whenever it builds the Ports page. If that file is missing, those
parts are skipped. The build stops if the file and the Ports page show different
12-month import growth, so the two pages can't drift apart.
"""
import csv
import html
import io
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trackers as bt  # noqa: E402

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="

# key, label, unit kind, source, note, transform
SERIES = {
    "RSXFS": ("Retail sales", "usd_m", "Census", "Retail trade excluding restaurants, monthly, seasonally adjusted"),
    "DGORDER": ("Durable goods orders", "usd_m", "Census", "New orders for manufactured durable goods"),
    "INDPRO": ("Industrial production", "index", "Federal Reserve", "Index, 2017 = 100"),
    "RETAILIRSA": ("Retail inventories-to-sales", "ratio", "Census", "Months of sales on hand"),
    "ISRATIO": ("Business inventories-to-sales", "ratio", "Census", "Manufacturers, wholesalers and retailers"),
    "HOUST": ("Housing starts", "k_saar", "Census", "Annual rate"),
    "PERMIT": ("Building permits", "k_saar", "Census", "Annual rate, a lead on starts"),
    "HSN1F": ("New home sales", "k_saar", "Census", "Annual rate"),
    # NAR data is copyrighted ("Citation Required" on FRED, which serves only the last 13 months): always credit NAR.
    "EXHOSLUSM495S": ("Existing home sales", "units_saar", "National Association of Realtors via FRED", "Annual rate, single-family, condos and co-ops"),
    # Cass data is copyrighted ("Citation Required" on FRED): always credit Cass Information Systems.
    "FRGSHPUSM649NCIS": ("Cass Freight Index: shipments", "index3", "Cass Information Systems via FRED", "North American for-hire shipments, Jan 1990 = 1, not seasonally adjusted"),
    "FRGEXPUSM649NCIS": ("Cass Freight Index: expenditures", "index3", "Cass Information Systems via FRED", "Total freight spend, Jan 1990 = 1, not seasonally adjusted"),
    "CES4348400001": ("Truck transportation jobs", "jobs_k", "BLS", "All employees"),
    "CES4349300001": ("Warehousing and storage jobs", "jobs_k", "BLS", "All employees"),
    "PCU484121484121": ("Long-distance truckload prices", "index", "BLS", "Producer price index, general freight"),
    "GASDESW": ("Diesel, on-highway", "usd_gal", "EIA", "U.S. average retail price, weekly"),
}
GROUPS = [
    ("demand", "Demand", ["RSXFS", "DGORDER", "INDPRO"]),
    ("inventories", "Inventories", ["RETAILIRSA", "ISRATIO"]),
    ("housing", "Housing", ["HOUST", "PERMIT", "HSN1F", "EXHOSLUSM495S"]),
    ("activity", "Freight activity", ["FRGSHPUSM649NCIS", "FRGEXPUSM649NCIS", "CES4348400001", "CES4349300001"]),
    ("prices", "Freight prices", ["PCU484121484121", "GASDESW"]),
]


def fetch(sid, cache):
    path = os.path.join(cache, f"{sid}.csv") if cache else None
    if path and os.path.exists(path):
        text = open(path).read()
    else:
        with urllib.request.urlopen(FRED + sid, timeout=60) as r:
            text = r.read().decode()
        if path:
            open(path, "w").write(text)
    rows = []
    for d, v in csv.reader(io.StringIO(text)):
        if d == "observation_date" or v in ("", "."):
            continue
        rows.append((d, float(v)))
    return rows


def yago(rows, weekly):
    d, v = rows[-1]
    if not weekly:
        target = f"{int(d[:4]) - 1}{d[4:]}"
        return next((x for dd, x in rows if dd == target), None)
    from datetime import date, timedelta
    t = date.fromisoformat(d) - timedelta(days=364)
    best = min(rows, key=lambda r: abs((date.fromisoformat(r[0]) - t).days))
    return best[1]


def fmt(kind, v):
    if kind == "usd_m":
        return f"${v / 1e3:,.1f}B"
    if kind == "k_saar":
        return f"{v / 1e3:.2f}M" if v >= 1000 else f"{v:,.0f}K"
    if kind == "jobs_k":
        return f"{v / 1e3:.2f}M"
    if kind == "index3":
        return f"{v:.3f}"
    if kind == "units_saar":
        return f"{v / 1e6:.2f}M"
    if kind == "usd_gal":
        return f"${v:.2f}"
    if kind == "ratio":
        return f"{v:.2f}"
    return f"{v:,.1f}"


def spark(points, w=150, h=46):
    """Card chart with hover: points = [(label, value, value_text)]. Shows a dot and a tooltip on hover or tap,
    with the first and last dates under the line."""
    pts_ = [p for p in points if p[1] is not None]
    vals = [p[1] for p in pts_]
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1
    n = len(vals)
    xy = [((i * (w - 6) / (n - 1) + 3), (h - 5 - (v - lo) / rng * (h - 10))) for i, v in enumerate(vals)]
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    data = [[round(x / w, 4), round(y / h, 4), f"{lab_} · {txt}"] for (x, y), (lab_, _, txt) in zip(xy, pts_)]
    return (f'<div class="sparkw" data-s="{html.escape(json.dumps(data, ensure_ascii=False))}" tabindex="0" aria-label="Chart: last three years">'
            f'<div class="sbox"><svg class="spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline fill="none" stroke="var(--s1)" stroke-width="1.8" stroke-linejoin="round" vector-effect="non-scaling-stroke" points="{poly}"/></svg>'
            f'<span class="sdot" style="left:{data[-1][0] * 100:.2f}%;top:{data[-1][1] * 100:.2f}%"></span><span class="stip"></span></div>'
            f'<div class="sax"><span>{html.escape(pts_[0][0])}</span><span>{html.escape(pts_[-1][0])}</span></div></div>')


def plabel(d, weekly):
    m = bt.MONTHS[int(d[5:7]) - 1][:3]
    return f"{m} {int(d[8:])}, {d[:4]}" if weekly else f"{m} {d[:4]}"


def card(sid, rows):
    label, kind, src, note = SERIES[sid]
    weekly = sid == "GASDESW"
    d, v = rows[-1]
    prev = yago(rows, weekly)
    if kind == "ratio":
        chg = f"{v - prev:+.2f} vs. a year ago" if prev else ""
        neg = prev is not None and v - prev < 0
    elif kind == "jobs_k":
        diff = v - prev if prev else None
        chg = (f"{'+' if diff >= 0 else '−'}{abs(diff):,.1f}K jobs YoY") if diff is not None else ""
        neg = diff is not None and diff < 0
    else:
        g = v / prev - 1 if prev else None
        chg = bt.pct(g) + " YoY" if g is not None else ""
        neg = g is not None and g < 0
    tail = rows[-156:] if weekly else rows[-36:]
    when = (f"Week of {bt.MONTHS[int(d[5:7]) - 1][:3]} {int(d[8:])}" if weekly else bt.mlabel(d[:7]))
    return (f'<div class="ind"><div class="il">{html.escape(label)}</div><div class="iv">{fmt(kind, v)}</div>'
            f'<div class="ic{" neg" if neg else ""}">{chg}</div>{spark([(plabel(dd, weekly), x, fmt(kind, x)) for dd, x in tail])}'
            f'<div class="is">{html.escape(note)} · {src} · {when}</div></div>')


SPARK_JS = """<script>
(function(){
  document.querySelectorAll('.sparkw').forEach(function(w){
    var d = JSON.parse(w.dataset.s), box = w.querySelector('.sbox'), dot = w.querySelector('.sdot'), tip = w.querySelector('.stip'), last = d.length - 1;
    function put(i){
      var p = d[i]; dot.style.left = (p[0] * 100) + '%'; dot.style.top = (p[1] * 100) + '%';
      tip.textContent = p[2];
      var r = box.getBoundingClientRect(), half = tip.offsetWidth / 2, x = p[0] * r.width;
      tip.style.left = Math.min(Math.max(x, half), r.width - half) + 'px';
      tip.style.top = (p[1] * 100) + '%';
    }
    function at(e){
      var r = box.getBoundingClientRect(), f = (e.clientX - r.left) / r.width;
      var i = 0, best = 9;
      for (var k = 0; k < d.length; k++){ var dd = Math.abs(d[k][0] - f); if (dd < best){ best = dd; i = k; } }
      w.classList.add('on'); put(i);
    }
    function off(){ w.classList.remove('on'); put(last); }
    w.addEventListener('pointermove', at); w.addEventListener('pointerdown', at); w.addEventListener('pointerleave', off);
    w.addEventListener('keydown', function(e){
      var cur = +(w.dataset.i || last);
      if (e.key === 'ArrowLeft') cur = Math.max(0, cur - 1); else if (e.key === 'ArrowRight') cur = Math.min(last, cur + 1); else return;
      w.dataset.i = cur; w.classList.add('on'); put(cur); e.preventDefault();
    });
    w.addEventListener('blur', off);
  });
})();
</script>
"""


def load_econ(out):
    path = os.path.join(out, "data", "econ_tracker.json")
    return json.load(open(path)) if os.path.exists(path) else {}


def check_ports_match(out, econ):
    """Stop if the Ports page shows a different 12-month import growth from data/econ_tracker.json."""
    path = os.path.join(out, "ports", "index.html")
    yoy = [v for v in (econ.get("inventory") or {}).get("imports_yoy") or [] if v is not None]
    if not yoy or not os.path.exists(path):
        return
    m = re.search(r'<b>([^<]+)</b><div class="l">Imports, last 12 months</div>', open(path, encoding="utf-8").read())
    if not m:
        print("WARN: no 12-month import figure found on the Ports page to compare with")
    elif m.group(1) != bt.pct(yoy[-1]):
        sys.exit(f"FAIL: Ports shows Top 10 imports {m.group(1)} over 12 months but data/econ_tracker.json has {bt.pct(yoy[-1])}. "
                 "Rerun scripts/build_trackers.py with the current port tracker data, which updates both pages.")


def tracker_parts(econ):
    """The parts of the page that come from the port tracker: the "Our read" box, and the trade and tariffs section."""
    charts = []
    inv = econ.get("inventory") or {}
    if inv.get("months"):
        k = 60
        charts.append(bt.chart_block("Container imports vs. retail sales, 12-month change (Top 10 port imports; Census retail sales)",
                                     inv["months"][-k:], [("Container imports", inv["imports_yoy"][-k:], "--s1"),
                                                          ("Retail sales", inv["retail_sales_yoy"][-k:], "--s2")],
                                     lambda v: f"{v * 100:.0f}%", ["pct", ""], lo=min(min(x for x in inv["imports_yoy"][-k:] if x is not None),
                                                                                     min(x for x in inv["retail_sales_yoy"][-k:] if x is not None), 0) // 0.05 * 0.05))
    tar = econ.get("tariff") or {}
    tariff_html = ""
    if tar.get("months"):
        k = 48
        ser = tar["series"]
        tchart = bt.chart_block("Effective tariff rate: duties collected as a share of import value (Census)", tar["months"][-k:],
                                [("China", ser["China"][-k:], "--s2"), ("All imports", ser["All imports"][-k:], "--s1")],
                                lambda v: f"{v * 100:.0f}%", ["pct", ""])
        rows = [("", [html.escape(g["name"]), f"{g['rate'] * 100:.1f}%", f"{g['ltm'] * 100:.1f}%" if g.get("ltm") is not None else "–"])
                for g in tar.get("groups", [])]
        tariff_html = tchart + bt.num_table(["Origin", f"Rate, {bt.mlabel(tar['rm'])}", "Last 12 months"], rows)

    return bt.glance("Our read", econ.get("drivers_rows", [])), f"{''.join(charts)}\n{tariff_html}\n"


def refresh_tracker_parts(out):
    """Bring an already built Macro page in line with data/econ_tracker.json, leaving the FRED indicators as they are."""
    path = os.path.join(out, "macro", "index.html")
    if not os.path.exists(path):
        return
    econ = load_econ(out)
    check_ports_match(out, econ)
    read, trade = tracker_parts(econ)
    page = open(path, encoding="utf-8").read()
    for pattern, new in ((r'(<a href="#trade">Trade and tariffs</a></nav>\n).*?(\n<h2 id="demand">)', read),
                         (r'(<h2 id="trade">Trade and tariffs</h2>\n).*?(<div class="brief">)', trade)):
        page, n = re.subn(pattern, lambda m: m.group(1) + new + m.group(2), page, flags=re.S)
        if n != 1:
            sys.exit(f"FAIL: could not place the port tracker parts on the Macro page ({pattern[:40]}…)")
    open(path, "w", encoding="utf-8").write(page)
    print("updated the port tracker parts of macro/")


def build(out, cache=None):
    econ = load_econ(out)
    check_ports_match(out, econ)
    data = {sid: fetch(sid, cache) for sid in SERIES}

    sections = []
    for key, title, sids in GROUPS:
        cards = "".join(card(s, data[s]) for s in sids)
        sections.append(f'<h2 id="{key}">{title}</h2><div class="inds">{cards}</div>')

    read, trade = tracker_parts(econ)
    latest = max(rows[-1][0] for sid, rows in data.items() if sid != "GASDESW")
    body = f"""
<div class="kick">Macro Tracker · Updated as data is released</div>
<h1 class="t">The economic activity that drives freight</h1>
<p class="dek">Indicators of the key drivers of freight demand: retail sales and inventory, housing, and industrial activity, among others, all in one place. Public government and industry data via FRED. Monthly series run through {bt.mlabel(latest[:7])} or a month earlier; diesel is weekly. Small charts show the last three years.</p>
<nav class="toc" aria-label="On this page">{''.join(f'<a href="#{k}">{t}</a>' for k, t, _ in GROUPS)}<a href="#trade">Trade and tariffs</a></nav>
{read}
{''.join(sections)}
<h2 id="trade">Trade and tariffs</h2>
{trade}<div class="brief"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, and what to watch next. Free.</p><div class="form">{bt.FORM}</div></div>
<h2>Sources and method</h2>
<p class="note">All indicators except existing home sales and the Cass Freight Index are public U.S. government data, retrieved from FRED (Federal Reserve Bank of St. Louis): Census Bureau retail sales, durable goods orders, inventories-to-sales ratios, housing starts, permits and new home sales; Federal Reserve industrial production; Bureau of Labor Statistics employment and the producer price index for long-distance general-freight truckload; Energy Information Administration on-highway diesel. Existing home sales are copyrighted data from the National Association of Realtors, reprinted with permission via FRED, which provides the latest 13 months. The Cass Freight Index (shipments and expenditures) is copyrighted by Cass Information Systems, Inc., retrieved from FRED; it covers North American for-hire freight paid through Cass and is not seasonally adjusted, so compare it with the same month a year earlier. Changes compare the latest reading with the same month (or week) a year earlier. Container imports are loaded TEUs at the top 10 U.S. ports from our Port Tracker; effective tariff rates are Census calculated duties divided by imports for consumption.</p>
"""
    extra_css = """
.inds{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
.ind{background:var(--card);padding:14px 16px 12px;border-top:3px solid var(--teal)}
.il{font-size:14px;font-weight:700}.iv{font-size:28px;font-weight:800;line-height:1.15;margin-top:2px}
.ic{font-size:13px;font-weight:600;color:var(--teal)}.ic.neg{color:var(--neg)}
.sparkw{margin:8px 0 4px;cursor:crosshair;outline:none;touch-action:pan-y}
.sbox{position:relative}
.spark{width:100%;height:46px;display:block}
.sdot{position:absolute;width:7px;height:7px;margin:-3.5px 0 0 -3.5px;border-radius:50%;background:var(--s1);box-shadow:0 0 0 2px var(--card);pointer-events:none}
.stip{position:absolute;transform:translate(-50%,calc(-100% - 8px));background:var(--ink);color:var(--card);font-size:12px;font-weight:600;padding:3px 7px;border-radius:3px;white-space:nowrap;pointer-events:none;opacity:0;transition:opacity .1s}
.sparkw.on .stip{opacity:1}
.sax{display:flex;justify-content:space-between;font-size:11px;color:var(--mute);margin-top:2px}
.is{font-size:12px;color:var(--mute);line-height:1.4}
"""
    page = bt.page("Macro Tracker", "macro", "Indicators of the key drivers of freight demand: retail sales and inventory, housing, industrial activity, and rate and tariff indicators, among others, all in one place, updated as data is released.", body)
    page = page.replace("</style></head>", extra_css + "</style></head>", 1)
    page = page.replace("</body>", SPARK_JS + "</body>", 1)
    os.makedirs(os.path.join(out, "macro"), exist_ok=True)
    open(os.path.join(out, "macro", "index.html"), "w", encoding="utf-8").write(page)
    print("built macro/ through", latest)


if __name__ == "__main__":
    args = sys.argv[1:]
    cache = None
    if "--cache" in args:
        i = args.index("--cache")
        cache = args[i + 1]
        del args[i:i + 2]
    only = "--tracker-only" in args
    args = [a for a in args if a != "--tracker-only"]
    site = args[0] if args else os.path.join(os.path.dirname(__file__), "..")
    refresh_tracker_parts(site) if only else build(site, cache)
