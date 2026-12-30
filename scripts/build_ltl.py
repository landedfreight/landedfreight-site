"""Build the LTL tracker (landedfreight.com/ltl) from FRED and data/carriers.json.

Usage: python3 scripts/build_ltl.py [SITE_DIR] [--cache DIR]
Every sentence that depends on a figure is chosen from the figures, so the page stays true when they change.
From data/carriers.json:
  hist_ltl  operating ratios as reported, with "flags" (large one-time items, in words) and "usd": for this quarter, the same quarter a
            year earlier and every flagged quarter, [operating income, revenue, one-time items in it] in $ millions. Costs are negative and
            gains positive; 0 when the quarter has no flag. The margin chart and the story leave the one-time items out; the table does not.
  ltl.stats shipments, tonnage, weight and yield   ltl.terminals  terminal counts, end of 2022 and latest   ltl.room  stated spare room
"""
import json, os, re, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trackers as bt
import build_macro as bm
import build_truckload as tr
e, num, of = tr.e, tr.num, tr.of
med = lambda xs: statistics.median(xs)

HEALTHY = 15  # cents of operating profit per revenue dollar; higher than truckload's 10 because LTL carriers also carry terminals
SEC = "https://www.sec.gov/Archives/edgar/data/"
# Third quarter 2021, the last strong market: operating income before one-time gains, revenue ($ millions, from the releases). Fixed history: do not update.
BENCH = [
    ("ODFL", "Old Dominion", 383.410, 1400.046, SEC + "878927/000156459021052170/odfl-ex991_6.htm"),
    ("FDXF", "FedEx", 390, 2251, SEC + "1048911/000156459021048478/fdx-ex991_6.htm"),  # June to August
    ("SAIA", "Saia", 101.850, 616.216, SEC + "1177702/000156459021052441/saia-ex991_6.htm"),
    ("XPO", "XPO", 149, 1071, SEC + "1166003/000110465921133017/tm2131687d1_ex99-1.htm"),
    ("ARCB", "ArcBest", 83.618, 681.164, SEC + "894405/000155837021013975/arcb-20211102xex99d1.htm"),
    ("TFII", "TFI", 85.144, 989.295, SEC + "1588823/000156459021052661/tfii-ex992_37.htm"),
]
CSS = tr.CSS_FIN + """
.db.fu{--fu:light-dark(#b07a00,#dba53c)}.db .tw .ln{background:var(--fu);opacity:.55}.db .tw i.b,.db .key .kf{background:var(--fu)}.db .tw i.a,.db .key .ka{border-color:var(--ink)}.db.fu .r{grid-template-columns:216px 1fr 142px}
@media(max-width:640px){.db.fu .r{grid-template-columns:124px 1fr 86px}.db.fu .v span{display:block;font-size:12px}}
"""
short = lambda n: re.sub(r" (North American LTL|asset-based|LTL|\(.*\))$", "", n)
sg = lambda v, d=1: "0%" if round(v, d) == 0 else ("+" if v > 0 else "−") + f"{abs(v):.{d}f}%"
moved = lambda v: "was about flat" if abs(v) < .5 else f"{'rose' if v > 0 else 'fell'} {abs(v):.1f}%"
without = lambda w, x: re.sub(r"^(rose|fell) ", "", moved(x)) if w * x > 0 and abs(w) >= .5 and abs(x) >= .5 else moved(x)  # don't repeat the verb
cents = lambda v: ("−" if v < 0 else "") + f"{abs(v):.1f}¢"
lab = lambda q: f"{q[4:]} {q[:4]}"


def margins(C):
    """One row per carrier with both quarters: operating profit per revenue dollar in cents, before the listed one-time items (a, b)
    and as reported (ra, rb); d1 and d0 are the dollars before one-time items. raw marks a flagged quarter with no "usd" entry."""
    q1, q0 = C["quarters"][-1], C["quarters"][-5]
    out = []
    for r in C["hist_ltl"]:
        v1, v0 = r["v"][-1], r["v"][-5]
        if v1 is None or v0 is None:
            continue
        usd = r.get("usd", {})
        def core(q, v):
            if q in usd:
                oi, rev, one = usd[q]
                return round(100 * (oi - one) / rev, 1), oi - one, False
            return round(100 - v, 1), None, q in r["flags"]
        (b, d1, m1), (a, d0, m0) = core(q1, v1), core(q0, v0)
        if m1 or m0:
            print(f'NOTE: {r["name"]} has a one-time item flagged in {q1 if m1 else q0} but no "usd" entry in hist_ltl, so its margin still includes the item. Add it (see the top of build_ltl.py).')
        out.append(dict(n=r["name"], tk=r["tk"], a=a, b=b, ra=round(100 - v0, 1), rb=round(100 - v1, 1), d1=d1, d0=d0, raw=m1 or m0, one=any(q in r["flags"] for q in (q0, q1))))
    return sorted(out, key=lambda r: -r["b"])


def dots(rows, caption, key, ticks, val, cls=""):
    """Two dots per carrier on one scale. rows: dict(n, tk, a, b, k = row class); val(r) gives the text at the right."""
    lo = min(min(r["a"], r["b"]) for r in rows) // 5 * 5
    hi = -(-max(max(r["a"], r["b"]) for r in rows) // 5) * 5
    x = lambda v: (v - lo) / (hi - lo) * 100
    step = 5 if hi - lo <= 30 else 10
    T = range(int(lo), int(hi) + 1, step)
    grid = "".join(f'<span class="gl" style="left:{x(t):.1f}%"></span>' for t in T if t) + (f'<span class="z" style="left:{x(0):.1f}%"></span>' if lo <= 0 <= hi else "")
    s = "".join(
        f'<div class="r {r["k"]}"><div>{e(r["n"])}{"†" if r.get("raw") else ""} <span class="tkr">{e(r["tk"])}</span></div><div class="t" aria-hidden="true">{grid}'
        f'<span class="ln" style="left:{min(x(r["a"]), x(r["b"])):.1f}%;width:{abs(x(r["b"]) - x(r["a"])):.1f}%"></span><i class="a" style="left:{x(r["a"]):.1f}%"></i><i class="b" style="left:{x(r["b"]):.1f}%"></i></div>'
        f'<div class="v">{val(r)}</div></div>' for r in rows)
    ax = "".join(f'<span style="left:{x(t):.1f}%">{ticks(t)}</span>' for t in T)
    return (f'<figure class="db {cls}"><figcaption>{caption}</figcaption><div class="key">{key}</div>{s}'
            f'<div class="r axr" aria-hidden="true"><div></div><div class="t">{ax}</div><div></div></div></figure>')


def margin_chart(M, C):
    q1, q0 = lab(C["quarters"][-1]), lab(C["quarters"][-5])
    rows = [dict(r, k="" if abs(r["b"] - r["a"]) < .295 else "up" if r["b"] > r["a"] else "dn") for r in M]
    ks = {r["k"] for r in rows}
    key = (f'<span><i class="a"></i>{q0}</span>' + (f'<span><i class="k1"></i>{q1}, better</span>' if "up" in ks else "")
           + (f'<span><i class="k2"></i>{q1}, worse</span>' if "dn" in ks else "") + (f'<span><i class="b"></i>{q1}, little changed</span>' if "" in ks else ""))
    return dots(rows, f"Cents of operating profit kept from each dollar of revenue, before large one-time items, {q1} against {q0}", key,
                lambda t: cents(t).replace(".0", ""), lambda r: f'<b>{cents(r["b"])}</b> <span>from {cents(r["a"])}</span>')


def performance(C, M, mk):
    """The opening of "Carrier financial performance" and the short reads under the chart."""
    Q = C["quarter"].rsplit(" ", 1)[0]
    n1, n0 = round(med([r["b"] for r in M]), 1), round(med([r["a"] for r in M]), 1)
    d, up = round(n1 - n0, 1), sum(r["b"] > r["a"] for r in M)
    way = "up" if d >= .5 and up * 2 > len(M) else "down" if d <= -.5 and up * 2 < len(M) else "flat"
    ok = n1 >= HEALTHY
    verdict = {("up", False): "Improving, but not yet healthy", ("up", True): "Healthy, and still improving", ("flat", False): "Holding steady, but short of healthy",
               ("flat", True): "Healthy and steady", ("down", False): "Short of healthy, and slipping", ("down", True): "Healthy, but slipping"}[way, ok]
    # Leaders: the two carriers that kept the most a year ago, against the typical carrier among the rest.
    by = sorted(M, key=lambda r: -r["a"])
    L, R = by[:2], by[2:]
    g = [round(r["b"] - r["a"], 1) for r in L]
    r1, r0 = (round(med([r[k] for r in R]), 1) for k in "ba")
    apart, closing = min(g) >= 1 and min(g) - (r1 - r0) >= 1, max(g) <= -.5 and r1 - r0 >= .5
    say = {("up", False): "The market is letting LTL carriers improve their results, but it isn't paying healthy returns yet.",
           ("up", True): "The market is paying LTL carriers healthy returns, and results are still improving.",
           ("flat", True): "The market is still paying LTL carriers healthy returns.",
           ("down", False): "The market is squeezing LTL carriers, and results are weaker than a year ago.",
           ("down", True): "LTL carriers still earn healthy returns, but less than a year ago.",
           ("flat", False): "The market is paying the strongest LTL carriers more, but the typical carrier keeps no more of each dollar than a year ago." if apart and d <= 0 else
                            "The market isn't giving LTL carriers much help: the typical margin has barely moved in a year."}[way, ok]
    kept = (f"Before large one-time items, {'it' if apart and d <= 0 and (way, ok) == ('flat', False) else 'the typical carrier'} "
            + (f"kept <b>{n1:.1f} cents</b>" if n1 >= 0 else f"lost <b>{abs(n1):.1f} cents</b>") + f" of each revenue dollar in the {Q}, "
            + ("the same as" if d == 0 else f"{'up' if d > 0 else 'down'} from {cents(n0).replace('¢', '')}") + " a year earlier.")
    now = {r["tk"]: r["b"] for r in M}
    B = [(tk, 100 * oi / rev) for tk, _, oi, rev, _ in BENCH if tk in now]
    bench = ""
    if len(B) > 3:
        t0, t1 = med([v for _, v in B]), med([now[t] for t, _ in B])
        bench = (f" For scale, the typical margin at the {num(len(B))} carriers we can compare was {t0:.0f} cents in the third quarter of 2021, during the last strong market. "
                 + (f"At the same {num(len(B))} it is {'still ' if round(t0) == round(t1) else 'now '}{t1:.0f}."))
    lead = f'<p class="vd">{verdict}</p><p class="head">{say} {kept}{bench}</p>'

    li = []
    names = " and ".join(short(r["n"]) for r in L)
    rest = f"The typical margin at the other {num(len(R))} " + (f"was {r1:.1f} cents, the same as a year ago." if r1 == r0 else f"went from {r0:.1f} cents to {r1:.1f}.")
    W = min(M, key=lambda r: r["b"] - r["a"])
    G = max(M, key=lambda r: r["b"] - r["a"])
    lost = f" {short(W['n'])} lost the most ground, from {W['a']:.1f} cents to {W['b']:.1f}." if W["a"] - W["b"] >= .5 and W not in L and W["b"] >= 0 else ""
    gain = f"another {g[0]:.1f} and {g[1]:.1f} cents" if g[0] != g[1] else f"another {g[0]:.1f} cents each"
    if apart:
        li.append(("The strongest carriers are pulling away.", f"{names} already kept the most of each dollar, and they added {gain}. {rest}{lost}"))
    elif closing:
        li.append(("The rest of the field is catching up.", f"{names} kept the most of each dollar a year ago, and both have slipped. {rest}"))
    elif up in (0, len(M)):
        li.append((f"Margins {'rose' if up else 'fell'} across the board.", f"{'All' if up else 'Not one of the'} {num(len(M))} {'kept' if up else 'carriers kept'} more of each dollar than a year ago.{lost}"))
    else:
        li.append(("Results vary by carrier.", f"{tr.of(up, len(M)).capitalize()} kept more of each dollar than a year ago. {short(G["n"])} gained the most, from {cents(G["a"])} to {cents(G["b"])}.{lost}"))
    # dollars against margin: surcharges add revenue and cost together
    D = [r for r in M if r["d1"] is not None and r["d0"] is not None]
    dq, dq0, dn = mk["dq"], mk["dq0"], mk["dn"]
    fuel = dq / dq0 - 1 if dq and dq0 else 0
    if len(D) > 4:
        more = sum(r["d1"] > r["d0"] for r in D)
        t = f"{tr.of(more, len(D)).capitalize()} carriers earned more operating profit in dollars than a year ago, before one-time items"
        if fuel > .1 and more > up:
            li.append(("Profit in dollars looks better than the margin.", t + f", though only {num(up)} kept more of each dollar. Fuel surcharges add revenue and cost together, which makes margins look thinner."))
        elif fuel < -.1 and more < up:
            li.append(("Margins look better than profit in dollars.", t + f", while {num(up)} kept more of each dollar. Lower fuel surcharges cut revenue and cost together, which makes margins look fatter."))
        else:
            li.append(("Profit in dollars tells a similar story.", t + "."))
    t = ""
    tight = mk["tl"] > .05
    if tight:
        t += f"Truckload prices are {mk['ud'](mk['tl'])} (<a href=\"../truckload/\">Truckload</a>). If shippers move more large shipments to LTL, that could help fill open space. "
    if abs(mk["ip"]) >= .005:
        t += f"LTL also depends on factories, and industrial production is {mk['ud'](mk['ip'])} from a year ago (<a href=\"../macro/#demand\">chart</a>). "
    else:
        t += 'LTL also depends on factories, and industrial production is about flat from a year ago (<a href="../macro/#demand">chart</a>). '
    if dq and dq0:
        t += f"Diesel averaged ${dq:.2f} a gallon in the {Q} and {'is now' if abs(dn / dq - 1) > .03 else 'is still about'} ${dn:.2f}" + (", so surcharges should add less to revenue from here." if dn < dq * .95 else ", so surcharges could add more to revenue from here." if dn > dq * 1.05 else ".")
    li.append(("What could change it.", t))
    return verdict, lead, '<ul class="why">' + "".join(f"<li><b>{h}</b> {t}</li>" for h, t in li) + "</ul>"


def capacity(L, tl):
    """Terminal counts and stated spare room. Slow-moving: update a row when a carrier files a new count."""
    T, room = L.get("terminals"), L.get("room")
    if not T:
        return ""
    gone, live = [r for r in T if not r["now"]], [r for r in T if r["now"]]
    s0, s1 = sum(r["then"] for r in live), sum(r["now"] for r in live)
    y = gone[0]["then"] if gone else 0
    links = [f'{e(r["name"])} says {e(r["says"])} (<a href="{e(r["url"])}" rel="noopener">{e(r["asof"])}</a>)' for r in room or []]
    say = "LTL lost a large network when Yellow closed in 2023, but the big carriers still have room to grow." if room else "LTL lost a large network when Yellow closed in 2023."
    spare = (f"<p>{num(len(links)).capitalize()} of the largest carriers have said how much of their terminal space is open: {', '.join(links[:-1])} and {links[-1]}. "
             + ("That may be one reason LTL prices before fuel have risen less than truckload's." if L.get("_less") and tl > .05 else "") + "</p>") if len(links) > 1 else ""
    ab = lambda r, k: ("about " if r["about"][k == "now"] else "") + f"{r[k]:,}"  # "about": [then, now]
    ch = lambda r: "Closed" if not r["now"] else "0" if r["now"] == r["then"] else f'{"+" if r["now"] > r["then"] else "−"}{abs(r["now"] - r["then"])}'
    rows = "".join(f'<tr><td>{e(r["name"])}{"*" if r["note"] else ""}</td><td><a href="{e(r["url0"])}" rel="noopener">{ab(r, "then")}</a></td><td>' + (f'<a href="{e(r["url"])}" rel="noopener">{ab(r, "now")}</a>' if r["now"] else "0")
                   + f'</td><td class="{"neg" if r["now"] < r["then"] else ""}">{ch(r)}</td></tr>' for r in T)
    tot = f'<tr class="tot"><td>Total</td><td>about {s0 + y:,}</td><td>about {s1:,}</td><td class="neg">{sg((s1 / (s0 + y) - 1) * 100, 0)}</td></tr>' if s1 < s0 + y else f'<tr class="tot"><td>Total</td><td>about {s0 + y:,}</td><td>about {s1:,}</td><td>{sg((s1 / (s0 + y) - 1) * 100, 0)}</td></tr>'
    notes = "".join(f'<li><b>{e(r["name"])}:</b> {e(r["note"])}</li>' for r in T if r["note"])
    return f"""<h2 id="cap">Capacity</h2>
<p class="head">{say} Yellow ran {y} terminals. The {num(len(live))} other carriers in this table {'have added' if s1 > s0 else 'have cut'} about {round(abs(s1 - s0), -1)} between them since.</p>
{spare}
<div class="scroll"><table class="num ort"><thead><tr><th>Terminals</th><th>End of 2022</th><th>Latest</th><th>Change</th></tr></thead><tbody>{rows}{tot}</tbody></table></div>
<p class="note">This is not the whole industry. XPO took over <a href="https://investors.xpo.com/static-files/bbd8e1d2-c612-49af-9509-569b2ff4aaca" rel="noopener">28 of Yellow's terminals</a> and private carriers such as Estes <a href="https://www.freightwaves.com/news/estes-to-surpass-14000-doors-in-2026" rel="noopener">bought more</a>, but we don't have counts for them that match these. Terminals also differ widely in size.</p>
<ul class="src">{notes}</ul>"""


def build(out, cache=None):
    C = json.load(open(os.path.join(out, "data", "carriers.json")))
    L = C["ltl"]
    A, T, IP, DS = (bm.fetch(s, cache) for s in ("PCU484122484122", "PCU484121484121", "INDPRO", "GASDESW"))
    da, dt_ = dict(A), dict(T)
    ms = sorted(m for m in da if m in dt_ and m >= "2019-01-01")
    base = lambda X: sum(X[m] for m in ms if m[:4] == "2019") / 12
    price = tr.growth_chart("Change in prices since 2019 (average for the year), fuel surcharges included: BLS producer price indexes", [m[:7] for m in ms],
                            [("LTL", [da[m] / base(da) - 1 for m in ms], "--s1"), ("Truckload", [dt_[m] / base(dt_) - 1 for m in ms], "--s2")], -.2)
    yoy = lambda X: X[-1][1] / bm.yago(X, False) - 1
    g, tl = yoy(A), yoy(T)
    mon, Q = bt.mlabel(A[-1][0][:7]), C["quarter"].rsplit(" ", 1)[0]
    qy, qn = int(C["quarters"][-1][:4]), int(C["quarters"][-1][-1])
    qavg = lambda X, y: (lambda v: sum(v) / len(v) if v else None)([v for d, v in X if d[:4] == str(y) and (int(d[5:7]) - 1) // 3 + 1 == qn])
    ud = lambda v: "about flat" if abs(v) < .005 else f"{'up' if v > 0 else 'down'} {abs(v) * 100:.1f}%"
    S = L["stats"]

    # Prices: how much of the change in yield is fuel
    F = [r for r in S if r["cwty"] is not None and r["fy"] is not None]
    wf, xf = med([r["fy"] for r in F]), med([r["cwty"] for r in F])
    most = sum(r["fy"] > 0 and r["fy"] - r["cwty"] > r["fy"] / 2 for r in F)
    fuel_led = wf > 0 and most * 2 > len(F)
    title = (f"LTL prices are up {g * 100:.0f}%, much of it likely fuel" if g >= .10 and fuel_led else
             f"LTL prices are {'up' if g > 0 else 'down'} {abs(g) * 100:.0f}% from a year ago")
    iq, iq0 = qavg(A, qy), qavg(A, qy - 1)
    idx = f" The government index, which includes surcharges, was {ud(iq / iq0 - 1)} from a year earlier in the same quarter." if iq and iq0 else ""
    fuel_h = "Fuel is most of the rise in revenue per pound" if fuel_led and most == len(F) else "Fuel is a large part of the rise in revenue per pound" if fuel_led else "Revenue per pound, with and without fuel"
    fuel_say = (f"Fuel surcharges made up more than half of the rise at {of(most, len(F)) if most < len(F) else 'all ' + num(len(F))} carriers that report both figures." if fuel_led else
                f"At the typical carrier, revenue per hundredweight {moved(wf)} with fuel surcharges and {without(wf, xf)} without them.")
    fuel_chart = dots([dict(n=r["name"], tk=r["tk"], a=r["cwty"], b=r["fy"], k="tw") for r in sorted(F, key=lambda r: -r["cwty"])],
                      f"Change in revenue per hundredweight (100 lb) from a year earlier, {C['q']}",
                      '<span><i class="a ka"></i>Before fuel</span><span><i class="kf"></i>With fuel surcharges</span>',
                      lambda t: "0%" if not t else f"{'−' if t < 0 else ''}{abs(t)}%", lambda r: f'<b>{sg(r["b"])}</b> <span>{sg(r["a"])} before</span>', "fu")

    # Shipments and yield
    n = len(S)
    sf, tu, wu = sum(r["sdy"] < 0 for r in S), sum(r["tdy"] > 0 for r in S), sum(r["wty"] > 0 for r in S)
    ps = lambda r: None if r["cwty"] is None else ((1 + r["wty"] / 100) * (1 + r["cwty"] / 100) - 1) * 100
    P = [ps(r) for r in S if r["cwty"] is not None]
    pu, yd = sum(p > 0 for p in P), sum(r["cwty"] < 0 for r in F)
    heavy = wu * 2 > n and med([r["wty"] for r in S]) >= .5
    if heavy and sf * 2 >= n and tu * 2 > n:
        s1 = f"Carriers are moving heavier shipments, not more of them. Shipments per day fell at {of(sf, n)} carriers, while tons per day rose at {num(tu) if tu < n else 'all of them'}."
    elif sf * 2 < n and tu * 2 > n:
        s1 = f"Freight is growing. Shipments per day rose or held at {of(n - sf, n)} carriers, and tons per day rose at {num(tu) if tu < n else 'all of them'}."
    elif sf * 2 > n and tu * 2 < n:
        s1 = f"Freight is shrinking. Shipments per day fell at {of(sf, n)} carriers, and tons per day rose at only {num(tu)}." if tu else f"Freight is shrinking. Shipments per day fell at {of(sf, n)} carriers, and tons per day rose at none."
    else:
        s1 = f"Freight is mixed. Shipments per day fell at {of(sf, n)} carriers, and tons per day rose at {num(tu)}."
    s2 = ""
    if heavy and pu > len(F) - yd:
        s2 = (f"Heavier shipments bring in less per pound, which pulls yield down. So yield before fuel fell at {of(yd, len(F))} carriers, but revenue per shipment before fuel rose at {num(pu)} of them, by our calculation.")
    quote = (' Old Dominion\'s chief executive <a href="https://www.ccjdigital.com/business/article/16125261/old-dominion-q3-2026-shippers-seek-multiyear-ltl-contracts" rel="noopener">tied part of its heavier shipments</a> to tight truckload capacity.'
             if C["quarters"][-1] == "2026Q3" else "")
    s3 = (f"The heavier shipments would fit freight moving to LTL from truckload, where prices are {ud(tl)}, though carriers don't report how much is moving.{quote}" if s2 and tl > .05 else "")
    pc = lambda v: "–" if v is None else "0.0%" if round(v, 1) == 0 else ("+" if v > 0 else "−") + f"{abs(v):.1f}%"
    td = lambda v: f'<td class="{"neg" if v is not None and round(v, 1) < 0 else ""}">{pc(v)}</td>'
    stats = "".join(f'<tr><td><a href="{e(r["url"])}" rel="noopener">{e(r["name"])}</a> <span class="tkr">{e(r["tk"])}</span>{"*" if r.get("note") else ""}</td><td>{r["sd"]:,}</td>{td(r["sdy"])}{td(r["tdy"])}{td(r["wty"])}'
                    f'<td>{("$" + format(r["cwt"], ".2f")) if r["cwt"] else "–"}</td>{td(r["cwty"])}{td(ps(r))}</tr>' for r in S)
    wfuel = lambda r: f" With fuel, revenue per hundredweight {moved(r['fy'])}." if r["cwty"] is None and r["fy"] is not None else ""
    notes = "".join(f'<li><b>{e(r["name"])}:</b> {e(r["note"])}{wfuel(r)}</li>' for r in S if r.get("note"))

    # Truckload before fuel, for the capacity read
    trk = [r["yy"] for k, rs in C["loads"] if "per truck" in k for r in rs if r["fuel"] == "Excl."]
    L["_less"] = bool(trk) and med(trk) - xf > 3
    cap = capacity(L, tl)

    M = margins(C)
    verdict, lead, why = performance(C, M, dict(tl=tl, ip=yoy(IP), dq=qavg(DS, qy), dq0=qavg(DS, qy - 1), dn=DS[-1][1], ud=ud))
    m1, m0 = round(med([r["b"] for r in M]), 1), round(med([r["a"] for r in M]), 1)
    k1, k0 = round(med([r["rb"] for r in M]), 1), round(med([r["ra"] for r in M]), 1)
    one = [r for r in M if r["one"]]
    rep = (f" As reported, with those items in, the typical carrier kept {k1:.1f} cents, against {k0:.1f} a year ago." if (k1, k0) != (m1, m0) else "")
    left = (f"This chart leaves out the large one-time items marked † in the table below, which touched {num(len(one))} carriers in one quarter or the other.{rep}" if one else "Neither quarter includes a large one-time item.")
    if any(r["raw"] for r in M):
        left += " † Still includes a one-time item, because its size isn't worked out yet."
    bl = [f'<a href="{u}" rel="noopener">{nm}</a>' for _, nm, _, _, u in BENCH]
    tile = lambda b, l, c, s: f'<div><b>{b}</b><div class="l">{l}</div><div class="c">{c}</div><div class="s">{s}</div></div>'
    flat = lambda v: "Flat" if abs(v) < .25 else sg(v)
    typ = lambda k: med([r[k] for r in S])
    body = f"""
<div class="kick">LTL Tracker · Carrier results: {C["quarter"]}</div>
<h1 class="t">{title}</h1>
<p class="head">The government's LTL price index, which includes fuel surcharges, {'rose' if g >= 0 else 'fell'} <b>{abs(g) * 100:.1f}%</b> in the year to {mon}. At the typical large carrier, revenue per hundredweight {moved(wf)} in the {Q} with fuel and {without(wf, xf)} without it. Carriers' results are <a href="#or">{verdict[0].lower() + verdict[1:]}</a>.</p>
<nav class="toc" aria-label="On this page"><a href="#price">Prices</a><a href="#ship">Shipments and yield</a>{'<a href="#cap">Capacity</a>' if cap else ''}<a href="#or">Carrier financial performance</a><a href="#method">Method</a></nav>
<div class="stats">
{tile(sg(g * 100), "LTL prices", "vs. a year ago, with fuel", f"BLS · {bt.mlabel(A[-1][0][:7], True)}")}
{tile(flat(xf), "Yield before fuel", "vs. a year ago", f"Typical carrier · {C['q']}")}
{tile(flat(typ("sdy")), "Shipments per day", "vs. a year ago", f"Typical carrier · {C['q']}")}
{tile(flat(typ("wty")), "Weight per shipment", "vs. a year ago", f"Typical carrier · {C['q']}")}
{tile(cents(m1), "LTL margin", f"{'up from ' + cents(m0) if m1 > m0 else 'down from ' + cents(m0) if m1 < m0 else 'same as'} a year ago", f"Typical carrier, per $1, before one-time items · {C['q']}")}
</div>
<h2 id="price">Prices</h2>
{price}
<h3 class="vh">{fuel_h}</h3>
<p class="dek">{fuel_say}{idx}</p>
{fuel_chart}
<h2 id="ship">Shipments and yield</h2>
<p class="head">{s1}</p>
{f"<p>{s2} {s3}</p>" if s2 or s3 else ""}
<div class="scroll"><table class="num ort brk"><thead><tr><th>Carrier or segment</th><th>Shipments per day</th><th>YoY</th><th>Tons per day, YoY</th><th>Weight per shipment, YoY</th><th>Yield before fuel</th><th>YoY</th><th>Revenue per shipment before fuel, YoY</th></tr></thead><tbody>{stats}</tbody></table></div>
<p class="note">{C["quarter"].capitalize()}. Yield is revenue per hundredweight (100 lb). Revenue per shipment is our calculation from the changes in yield and weight, so it can differ from a carrier's own figure by a tenth of a point or so.</p>
{f'<p class="note">* How to read these rows:</p><ul class="src">{notes}</ul>' if notes else ""}
{cap}
<h2 id="or">Carrier financial performance</h2>
{lead}
{margin_chart(M, C)}
<p class="note">{left}</p>
{why}
<h3 class="vh" id="ratios">Operating ratios</h3>
<p class="dek">Cents of operating cost per dollar of revenue. Lower is better. All are worked out the same way: total revenue including fuel, with nothing adjusted out. "Company adjusted" is each company's own latest figure.</p>
{tr.hist_table(C["quarters"], [(None, C["hist_ltl"])], "v", True, adj=True)}
<p class="note">FedEx Freight became a separate company in June 2026. Its figures are for calendar quarters, as recast in its filings. TFI's own ratio uses revenue before fuel, so it will not match the one here.</p>
<div class="brief"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, and what to watch next. Free.</p><div class="form">{bt.FORM}</div></div>
<h2 id="method">Sources and method</h2>
<p class="note">Prices are Bureau of Labor Statistics producer price indexes for long-distance general-freight LTL and truckload. Industrial production is from the Federal Reserve and diesel from the Energy Information Administration, all retrieved from FRED. The price indexes show direction, not dollars. They include fuel surcharges, and we can't separate fuel out of them, so we judge its share from the carriers' own figures with and without it. The index and the carriers' yields measure different things: yields also move with shipment weight and the mix of freight.</p>
<p class="note">"Typical" means the median: half of the carriers are higher and half are lower. Operating profit per dollar is operating income divided by total revenue. The margin chart and the text around it take out the large one-time items listed under the operating ratio table, using the amounts the companies give. The table itself takes nothing out.</p>
<p class="note">We call the LTL market healthy when the typical carrier keeps {HEALTHY} cents or more. That is higher than the {tr.HEALTHY} cents we use for truckload, because LTL carriers also have to pay for terminal networks. It is about what the typical carrier kept in the third quarter of 2021, and it matches the 15% margin <a href="https://www.freightwaves.com/news/fedex-freight-sets-goalposts-for-standalone-business" rel="noopener">FedEx Freight has set as its own medium-term target</a>. The 2021 figures come from the releases of {", ".join(bl[:-1])} and {bl[-1]}. FedEx's covers June through August, and Knight-Swift is left out because it entered LTL that quarter. Several of these companies have bought or reorganized businesses since, so it is a guide to scale, not an exact match.</p>
<p class="note">Operating ratio is 1 minus operating income divided by revenue, calculated from each company's earnings release. Shipments, weight and yield use each company's own definitions, so compare trends, not levels. Terminal counts are from annual reports, releases and presentations, and spare room is what each company has said.</p>
"""
    page = bt.page("LTL Tracker", "ltl", "LTL prices with and without fuel, shipments, yield, capacity and operating ratios for the major public carriers.", body)
    page = page.replace("</style></head>", tr.CSS + CSS + "</style></head>", 1).replace("</body>", tr.H8JS + "</body>", 1)
    os.makedirs(os.path.join(out, "ltl"), exist_ok=True)
    open(os.path.join(out, "ltl", "index.html"), "w", encoding="utf-8").write(page)


if __name__ == "__main__":
    a = sys.argv[1:]
    c = None
    if "--cache" in a:
        i = a.index("--cache"); c = a[i + 1]; del a[i:i + 2]
    build(a[0] if a else os.path.join(os.path.dirname(__file__), ".."), c)
