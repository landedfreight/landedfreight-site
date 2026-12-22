"""Build the LTL tracker from FRED and data/carriers.json (key "ltl"). Usage: python3 scripts/build_ltl.py [SITE_DIR] [--cache DIR]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trackers as bt
import build_macro as bm
import build_truckload as tr
e = tr.e


def build(out, cache=None):
    C = json.load(open(os.path.join(out, "data", "carriers.json")))
    L = C["ltl"]
    A, T = bm.fetch("PCU484122484122", cache), bm.fetch("PCU484121484121", cache)
    da, dt_ = dict(A), dict(T)
    ms = sorted(m for m in da if m in dt_ and m >= "2019-01-01")
    base = lambda X: sum(X[m] for m in ms if m[:4] == "2019") / 12
    price = tr.growth_chart("Change in prices since 2019 (average for the year): BLS producer price indexes", [m[:7] for m in ms],
                            [("LTL", [da[m] / base(da) - 1 for m in ms], "--s1"), ("Truckload", [dt_[m] / base(dt_) - 1 for m in ms], "--s2")], -.2)
    g = A[-1][1] / bm.yago(A, False) - 1
    mon = bt.mlabel(A[-1][0][:7])
    pc = lambda v: "–" if v is None else "0.0%" if v == 0 else ("+" if v > 0 else "−") + f"{abs(v):.1f}%"
    cls = lambda v: "neg" if v is not None and v < 0 else ""
    td = lambda v: f'<td class="{cls(v)}">{pc(v)}</td>'
    stats = "".join(f'<tr><td><a href="{e(r["url"])}" rel="noopener">{e(r["name"])}</a> <span class="tkr">{e(r["tk"])}</span>{"*" if r.get("note") else ""}</td><td>{r["sd"]:,}</td>{td(r["sdy"])}{td(r["tdy"])}{td(r["wty"])}'
                    f'<td>{("$" + format(r["cwt"], ".2f")) if r["cwt"] else "–"}</td>{td(r["cwty"])}{td(r["fy"])}</tr>' for r in L["stats"])
    li = lambda rows: "".join(f'<li><b>{e(r["name"])}:</b> {e(r["note"])}</li>' for r in rows if r.get("note"))
    xs = [r["cwty"] for r in L["stats"] if r["cwty"] is not None]
    # The fuel line is the editor's call for late 2026: keep it only while the rise is this large.
    title = f"LTL prices are up {g * 100:.0f}%, driven primarily by fuel" if g >= .10 else f"LTL prices are {'up' if g > 0 else 'down'} {abs(g) * 100:.0f}% from a year ago"
    body = f"""
<div class="kick">LTL Tracker · Carrier results: {C["quarter"]}</div>
<h1 class="t">{title}</h1>
<p class="head">The government's LTL price index rose <b>{g * 100:.1f}%</b> in the year to {mon}. Before fuel surcharges, revenue per hundredweight at six large carriers moved between <b>{pc(min(xs))}</b> and <b>{pc(max(xs))}</b> last quarter.</p>
<nav class="toc" aria-label="On this page"><a href="#price">Prices</a><a href="#or">Operating ratios</a><a href="#ship">Shipments and yield</a><a href="#method">Method</a></nav>
<h2 id="price">Prices</h2>
{price}
<h2 id="or">Operating ratios</h2>
<p class="dek">Cents of operating cost per dollar of revenue. Lower is better. All are worked out the same way: total revenue including fuel, with nothing adjusted out. "Company adjusted" is each company's own latest figure.</p>
{tr.hist_table(C["quarters"], [(None, C["hist_ltl"])], "v", True, adj=True)}
<p class="note">FedEx Freight became a separate company in June 2026. Its figures are for calendar quarters, as recast in its filings. TFI's own ratio uses revenue before fuel, so it will not match the one here.</p>
<h2 id="ship">Shipments and yield</h2>
<p class="dek">{C["quarter"].capitalize()}, with changes from a year earlier. Yield is revenue per hundredweight (100 lb). Heavier shipments usually carry a lower yield, so read it next to weight per shipment.</p>
<div class="scroll"><table class="num ort brk"><thead><tr><th>Carrier or segment</th><th>Shipments per day</th><th>YoY</th><th>Tons per day, YoY</th><th>Weight per shipment, YoY</th><th>Yield before fuel</th><th>YoY</th><th>Yield with fuel, YoY</th></tr></thead><tbody>{stats}</tbody></table></div>
<p class="note">* How to read these rows:</p><ul class="src">{li(L["stats"])}</ul>
<div class="brief"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, and what to watch next. Free.</p><div class="form">{bt.FORM}</div></div>
<h2 id="method">Sources and method</h2>
<p class="note">Prices are Bureau of Labor Statistics producer price indexes for long-distance general-freight LTL and truckload, retrieved from FRED. They show direction, not dollars. The LTL index includes fuel surcharges, so part of its rise can reflect diesel prices; we have not separated fuel out of either index. Operating ratio is 1 minus operating income divided by revenue, calculated from each company's earnings release. Shipments, weight and yield use each company's own definitions, so compare trends, not levels.</p>
"""
    page = bt.page("LTL Tracker", "ltl", "LTL prices, operating ratios, shipments, tonnage and yield for the major public carriers.", body)
    page = page.replace("</style></head>", tr.CSS + "</style></head>", 1).replace("</body>", tr.H8JS + "</body>", 1)
    os.makedirs(os.path.join(out, "ltl"), exist_ok=True)
    open(os.path.join(out, "ltl", "index.html"), "w", encoding="utf-8").write(page)


if __name__ == "__main__":
    a = sys.argv[1:]
    c = None
    if "--cache" in a:
        i = a.index("--cache"); c = a[i + 1]; del a[i:i + 2]
    build(a[0] if a else os.path.join(os.path.dirname(__file__), ".."), c)
