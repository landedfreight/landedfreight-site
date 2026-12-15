"""Capital & Deals archive for landedfreight.com/deals/.

Every deal the editor approves on the dashboard is kept in data/deals.json, so the archive keeps growing after a deal
leaves the dashboard's 30-day window. build_public.py calls update(); this script can also be run on its own to
rebuild the page:  python3 scripts/build_deals.py [SITE_DIR]

data/deals.json rows: {id, kind, headline, source, date (YYYY-MM-DD), url, summary, take, ticker, first_seen}

data/deal_log.json is the full deal log (every qualifying U.S. transportation and logistics deal, with or without a Take):
rows {id, date (YYYY-MM-DD), target, buyer, seller, type, mode, value, summary, source, url, pe (bool), backfill (bool)}
  type: Buyout, Add-on, Strategic acquisition, Merger, Growth investment, Recap, Exit, Take-private, IPO,
        Financing, Credit, Restructuring, Bankruptcy, Regulatory
  mode: ocean, air, tl, ltl, rail, port, wh, xb, parcel, tech, equip, multi
  pe: true when a financial owner is the buyer or backs it, is the seller, or holds a stake in the target (the "PE-backed" filter).
      Financial owner = private equity sponsor, family office, infrastructure fund, sovereign wealth fund, or a lender or credit
      fund that has taken ownership. Minority stakes count, as do public companies where such an owner still holds a disclosed
      stake from its original investment. Lending alone, venture capital alone and ordinary public shareholders do not count.
      false or missing means no such owner is known.
  value: "" when undisclosed. add_log() merges new rows by url (or date+target).
"""
import datetime as dt
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trackers as bt  # noqa: E402

MON = {m[:3]: i + 1 for i, m in enumerate(bt.MONTHS)}


def iso_date(label, today):
    """'Dec 11' -> '2026-12-11'. Dashboard dates carry no year: a month later than this month belongs to last year."""
    m = re.match(r"([A-Z][a-z]{2})\w*\.?\s+(\d{1,2})", (label or "").strip())
    if not m or m.group(1) not in MON:
        return today.isoformat()
    mo, d = MON[m.group(1)], int(m.group(2))
    y = today.year - (1 if mo > today.month else 0)
    return dt.date(y, mo, d).isoformat()


def deal_id(row):
    return (row[4] or row[1]).strip().lower()


def update(site, approved_rows, today=None):
    """Merge approved dashboard rows into data/deals.json (new deals added; edited Takes or summaries updated)."""
    today = today or dt.date.today()
    path = os.path.join(site, "data", "deals.json")
    store = json.load(open(path)) if os.path.exists(path) else []
    by_id = {d["id"]: d for d in store}
    added = 0
    for r in approved_rows:
        kind, head, src, date, url, summ, take = r[:7]
        tick = r[7] if len(r) > 7 else ""
        i = deal_id(r)
        if i in by_id:
            by_id[i].update(kind=kind, headline=head, source=src, url=url, summary=summ, take=take, ticker=tick)
        else:
            by_id[i] = dict(id=i, kind=kind, headline=head, source=src, date=iso_date(date, today), url=url,
                            summary=summ, take=take, ticker=tick, first_seen=today.isoformat())
            added += 1
    rows = sorted(by_id.values(), key=lambda d: (d["date"], d["first_seen"]), reverse=True)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(rows, open(path, "w"), indent=1, ensure_ascii=False)
    build(site, rows)
    print(f"deals archive: {len(rows)} deals ({added} new)")
    return rows


MODE_LABEL = {"ocean": "Ocean", "air": "Air", "tl": "Truckload", "ltl": "LTL", "rail": "Intermodal & rail",
              "port": "Ports & drayage", "wh": "Warehousing & 3PL", "xb": "Cross-border", "parcel": "Parcel & last mile",
              "tech": "Freight tech", "equip": "Equipment & leasing", "multi": "Multimodal"}


def load_log(site):
    path = os.path.join(site, "data", "deal_log.json")
    return json.load(open(path)) if os.path.exists(path) else []


def log_id(r):
    return (r.get("url") or f'{r.get("date")} {r.get("target")}').strip().lower()


def add_log(site, new_rows, today=None):
    """Merge rows into data/deal_log.json (dedupe by url, else date+target) and rebuild the page."""
    today = today or dt.date.today()
    store = load_log(site)
    by_id = {r["id"]: r for r in store}
    added = 0
    for r in new_rows:
        r = dict(r)
        r["id"] = log_id(r)
        r.setdefault("backfill", False)
        for k in ("target", "buyer", "seller", "type", "mode", "value", "summary", "source", "url"):
            r.setdefault(k, "")
        if r["id"] in by_id:
            by_id[r["id"]].update({k: v for k, v in r.items() if v not in ("", None)})
        else:
            r.setdefault("first_seen", today.isoformat())
            by_id[r["id"]] = r
            added += 1
    rows = sorted(by_id.values(), key=lambda d: (d["date"], d.get("target", "")), reverse=True)
    path = os.path.join(site, "data", "deal_log.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(rows, open(path, "w"), indent=1, ensure_ascii=False)
    build(site)
    print(f"deal log: {len(rows)} deals ({added} new)")
    return rows


def log_html(log):
    if not log:
        return ""
    types = sorted({d["type"] for d in log if d.get("type")})
    modes = sorted({d["mode"] for d in log if d.get("mode")}, key=lambda m: MODE_LABEL.get(m, m))
    months = []
    for d in log:
        m = d["date"][:7]
        if not months or months[-1][0] != m:
            months.append((m, []))
        months[-1][1].append(d)
    blocks = []
    for m, ds in months:
        rows = []
        for d in ds:
            parties = []
            if d.get("buyer"):
                parties.append(f'<span class="by">Buyer/investor:</span> {html.escape(d["buyer"])}')
            if d.get("seller"):
                parties.append(f'<span class="by">Seller:</span> {html.escape(d["seller"])}')
            val = f' · {html.escape(d["value"])}' if d.get("value") else ""
            pe_attr, pe_tag = (' data-pe="1"', " · PE-backed") if d.get("pe") is True else ("", "")
            q = " ".join(str(d.get(k, "")) for k in ("target", "buyer", "seller", "summary", "type")).lower()
            rows.append(
                f'<li class="lg" data-t="{html.escape(d.get("type",""))}" data-m="{html.escape(d.get("mode",""))}"{pe_attr} data-q="{html.escape(q)}">'
                f'<span class="ld">{bt.MONTHS[int(d["date"][5:7]) - 1][:3]} {int(d["date"][8:])}</span>'
                f'<div class="lb"><div class="lh"><a href="{html.escape(d["url"])}" rel="noopener">{html.escape(d.get("target",""))}</a>'
                f' <span class="lt">{html.escape(d.get("type",""))} · {html.escape(MODE_LABEL.get(d.get("mode",""), d.get("mode","")))}{val}{pe_tag}</span></div>'
                f'<div class="lp">{" · ".join(parties)}</div>'
                f'<div class="ls">{md(d.get("summary",""))} <span class="src">{html.escape(d.get("source",""))}</span></div></div></li>')
        blocks.append(f'<section class="lmo"><h3>{bt.mlabel(m)}</h3><ul>{"".join(rows)}</ul></section>')
    topts = "".join(f'<option value="{html.escape(t)}">{html.escape(t)}</option>' for t in types)
    mopts = "".join(f'<option value="{html.escape(m)}">{html.escape(MODE_LABEL.get(m, m))}</option>' for m in modes)
    has_pe = any(d.get("pe") is True for d in log)
    pe_box = '<label class="pe"><input type="checkbox" id="lpe"> PE-backed</label>\n' if has_pe else ""
    pe_note = " PE-backed means a financial owner (private equity, a family office, an infrastructure or sovereign fund, or a lender that took ownership) is the buyer or backs it, is the seller, or holds a stake in the target, including a minority stake or one kept after an IPO." if has_pe else ""
    bf = [d["date"] for d in log if d.get("backfill")]
    note = ""
    if bf:
        note = (f'<p class="note">Deals before {nice_date(max(bf))} were compiled from public announcements (company and sponsor '
                'press releases, SEC filings and trade press) when we launched; coverage of smaller deals in that period is incomplete.</p>')
    return f"""
<h2 id="log">Deal log</h2>
<p class="dek2">Every U.S. transportation and logistics deal we track: buyouts, add-ons, strategic acquisitions, financings, restructurings and bankruptcies. Facts only; each links to its source.{pe_note}</p>
<div class="fbar"><select id="lt" aria-label="Deal type"><option value="">All types</option>{topts}</select>
<select id="lm" aria-label="Mode"><option value="">All modes</option>{mopts}</select>
{pe_box}<input type="search" id="lq" placeholder="Search companies, buyers, sponsors" aria-label="Search the deal log">
<span class="cnt" id="lc">{len(log)} {"deal" if len(log) == 1 else "deals"}</span></div>
{''.join(blocks)}
<p class="none" id="lnone" hidden>No deals match.</p>
{note}"""


def md(t):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(t or ""))


def nice_date(iso):
    d = dt.date.fromisoformat(iso)
    return f"{bt.MONTHS[d.month - 1][:3]} {d.day}, {d.year}"


def build(site, rows=None):
    if rows is None:
        path = os.path.join(site, "data", "deals.json")
        rows = json.load(open(path)) if os.path.exists(path) else []
    kinds = sorted({d["kind"] for d in rows})
    counts = {k: sum(1 for d in rows if d["kind"] == k) for k in kinds}
    months = []
    for d in rows:
        m = d["date"][:7]
        if not months or months[-1][0] != m:
            months.append((m, []))
        months[-1][1].append(d)
    blocks = []
    for m, ds in months:
        items = []
        for d in ds:
            tick = f'<span class="tk">{html.escape(d["ticker"])}</span>' if d.get("ticker") else ""
            items.append(
                f'<article class="dl" data-k="{html.escape(d["kind"])}" data-q="{html.escape((d["headline"] + " " + d["summary"] + " " + d["take"] + " " + d.get("ticker", "")).lower())}">'
                f'<div class="dm"><span class="kd">{html.escape(d["kind"])}</span>{tick}<span class="dd">{nice_date(d["date"])}</span></div>'
                f'<h3><a href="{html.escape(d["url"])}" rel="noopener">{html.escape(d["headline"])}</a></h3>'
                f'<p class="ds">{md(d["summary"])} <span class="src">{html.escape(d["source"])}</span></p>'
                f'<p class="tkn"><b>Take:</b> {md(d["take"])}</p></article>')
        blocks.append(f'<section class="mo" data-m="{m}"><h2>{bt.mlabel(m)}</h2>{"".join(items)}</section>')
    chips = "".join(f'<button type="button" class="f" data-k="{html.escape(k)}" aria-pressed="false">{html.escape(k)} <span>{counts[k]}</span></button>' for k in kinds)
    since = nice_date(min(d["date"] for d in rows)) if rows else ""
    log = load_log(site)
    log_block = log_html(log)
    jump = ' <a href="#log">Jump to the deal log</a>.' if log else ""
    body = f"""
<div class="kick">Capital &amp; Deals</div>
<h1 class="t">Freight deals</h1>
<p class="dek">The financings, restructurings, M&amp;A, sponsor moves and regulatory decisions behind U.S. freight. Our Takes on the deals that matter most come first, then the full deal log.{jump}</p>
<h2 id="takes">Our Takes</h2>
<p class="dek2">Our analysis of the deals that matter most, since {since}. Each headline links to the original reporting; the Take is our analysis, not reporting.</p>
<div class="fbar" role="group" aria-label="Filter by kind"><button type="button" class="f on" data-k="" aria-pressed="true">All <span>{len(rows)}</span></button>{chips}
<input type="search" id="q" placeholder="Search companies, tickers, words" aria-label="Search deals"></div>
<p class="none" id="none" hidden>No Takes match.</p>
{''.join(blocks)}
{log_block}
<div class="brief"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, and what to watch next. Free.</p><div class="form">{bt.FORM}</div></div>
<h2>About this archive</h2>
<p class="note">Takes appear here once the editor has reviewed them; the deal log is facts only. Headlines and summaries are written in our own words and link to the original source. Takes are analysis, not investment, legal or financial advice. Corrections and tips: <a href="mailto:geoff@landedfreight.com">geoff@landedfreight.com</a>.</p>
"""
    css = """
.fbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:18px 0 8px}
.f{font:inherit;font-size:13px;font-weight:600;border:1px solid var(--rule);background:var(--card);color:var(--ink);padding:5px 11px;border-radius:999px;cursor:pointer}
.f span{color:var(--mute);font-weight:500;margin-left:2px}.f.on{background:var(--teal);border-color:var(--teal);color:#fff}.f.on span{color:#fff;opacity:.85}
#q{font:inherit;font-size:14px;flex:1 1 220px;min-width:180px;padding:6px 10px;border:1px solid var(--rule);background:var(--card);color:var(--ink);border-radius:4px}
.mo h2{margin-top:28px}
.dl{background:var(--card);padding:14px 16px;margin:10px 0;border-left:4px solid var(--s2)}
.dm{display:flex;gap:10px;align-items:center;font-size:12px;color:var(--mute);flex-wrap:wrap}
.kd{font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--s2)}
.tk{font-weight:700;color:var(--ink)}.dd{margin-left:auto}
.dl h3{font-size:17px;line-height:1.3;margin:6px 0 4px}.dl h3 a{color:var(--ink);text-decoration:none}.dl h3 a:hover{text-decoration:underline}
.ds{font-size:15px;line-height:1.5;margin:0 0 6px}.src{color:var(--mute);font-size:13px}
.tkn{font-size:15px;line-height:1.5;margin:0;padding-left:10px;border-left:3px solid var(--teal)}
.none{color:var(--mute)}
.dek2{color:var(--mute);margin:4px 0 8px}
.fbar select{font:inherit;font-size:14px;padding:6px 8px;border:1px solid var(--rule);background:var(--card);color:var(--ink);border-radius:4px}
.pe{display:inline-flex;align-items:center;gap:6px;min-height:34px;font-size:14px;font-weight:600;cursor:pointer}
.pe input{width:18px;height:18px;margin:0;accent-color:var(--teal)}
.cnt{font-size:13px;color:var(--mute)}
.lmo h3{font-size:15px;text-transform:uppercase;letter-spacing:.05em;color:var(--mute);margin:22px 0 6px;border-bottom:1px solid var(--rule);padding-bottom:4px}
.lmo ul{list-style:none;margin:0;padding:0}
.lg{display:flex;gap:14px;padding:9px 0;border-bottom:1px solid var(--rule)}
.lg[hidden]{display:none}
.ld{flex:0 0 52px;font-size:13px;font-weight:700;color:var(--mute);padding-top:2px}
.lb{flex:1;min-width:0}
.lh a{font-weight:700;color:var(--ink);text-decoration:none}.lh a:hover{text-decoration:underline}
.lt{font-size:12px;font-weight:600;color:var(--s2);text-transform:uppercase;letter-spacing:.03em}
.lp{font-size:14px;margin-top:2px}.by{color:var(--mute)}
.ls{font-size:14px;line-height:1.45;margin-top:2px}
"""
    js = """<script>
(function(){
  var k = '', q = document.getElementById('q'), fs = document.querySelectorAll('.f');
  function apply(){
    var t = (q.value || '').toLowerCase().trim(), shown = 0;
    document.querySelectorAll('.mo').forEach(function(sec){
      var n = 0;
      sec.querySelectorAll('.dl').forEach(function(a){
        var ok = (!k || a.dataset.k === k) && (!t || a.dataset.q.indexOf(t) >= 0);
        a.hidden = !ok; if (ok) n++;
      });
      sec.hidden = !n; shown += n;
    });
    document.getElementById('none').hidden = !!shown;
  }
  fs.forEach(function(b){ b.addEventListener('click', function(){
    k = b.dataset.k; fs.forEach(function(x){ var on = x === b; x.classList.toggle('on', on); x.setAttribute('aria-pressed', on); }); apply();
  }); });
  q.addEventListener('input', apply);
  var lt = document.getElementById('lt'); if (!lt) return;
  var lm = document.getElementById('lm'), lq = document.getElementById('lq'), lpe = document.getElementById('lpe');
  function lapply(){
    var t = lt.value, m = lm.value, pe = lpe && lpe.checked, s = (lq.value || '').toLowerCase().trim(), shown = 0;
    document.querySelectorAll('.lmo').forEach(function(sec){
      var n = 0;
      sec.querySelectorAll('.lg').forEach(function(li){
        var ok = (!t || li.dataset.t === t) && (!m || li.dataset.m === m) && (!pe || li.dataset.pe === '1') && (!s || li.dataset.q.indexOf(s) >= 0);
        li.hidden = !ok; if (ok) n++;
      });
      sec.hidden = !n; shown += n;
    });
    document.getElementById('lc').textContent = shown + (shown === 1 ? ' deal' : ' deals');
    document.getElementById('lnone').hidden = !!shown;
  }
  [lt, lm, lpe].forEach(function(e){ if (e) e.addEventListener('change', lapply); }); lq.addEventListener('input', lapply);
})();
</script>
"""
    page = bt.page("Capital & Deals archive", "deals",
                   "Every freight financing, restructuring, M&A and regulatory deal Landed Freight has covered, with our Take on what each means.", body)
    page = page.replace("</style></head>", css + "</style></head>", 1).replace("</body>", js + "</body>", 1)
    os.makedirs(os.path.join(site, "deals"), exist_ok=True)
    open(os.path.join(site, "deals", "index.html"), "w", encoding="utf-8").write(page)


if __name__ == "__main__":
    # python3 scripts/build_deals.py [SITE_DIR]                      rebuild the page
    # python3 scripts/build_deals.py SITE_DIR --add-log rows.json   merge deal-log rows (a JSON list) and rebuild
    a = sys.argv[1:]
    site = a[0] if a and not a[0].startswith("--") else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    if "--add-log" in a:
        add_log(site, json.load(open(a[a.index("--add-log") + 1])))
    else:
        build(site)
