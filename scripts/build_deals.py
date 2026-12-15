"""Capital & Deals archive for landedfreight.com/deals/.

Every deal the editor approves on the dashboard is kept in data/deals.json, so the archive keeps growing after a deal
leaves the dashboard's 30-day window. build_public.py calls update(); this script can also be run on its own to
rebuild the page:  python3 scripts/build_deals.py [SITE_DIR]

data/deals.json rows: {id, kind, headline, source, date (YYYY-MM-DD), url, summary, take, ticker, first_seen}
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
    body = f"""
<div class="kick">Capital &amp; Deals · Archive</div>
<h1 class="t">Every deal we've covered</h1>
<p class="dek">The financings, restructurings, M&amp;A, sponsor moves and regulatory decisions behind U.S. freight, with our Take on each, since {since}. Newest first. Each headline links to the original reporting; the Take is our analysis, not reporting.</p>
<div class="fbar" role="group" aria-label="Filter by kind"><button type="button" class="f on" data-k="" aria-pressed="true">All <span>{len(rows)}</span></button>{chips}
<input type="search" id="q" placeholder="Search companies, tickers, words" aria-label="Search deals"></div>
<p class="none" id="none" hidden>No deals match.</p>
{''.join(blocks)}
<div class="brief"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, and what to watch next. Free.</p><div class="form">{bt.FORM}</div></div>
<h2>About this archive</h2>
<p class="note">Deals appear here once the editor has reviewed the Take. Headlines and summaries are written in our own words and link to the original source. Takes are analysis, not investment, legal or financial advice. Corrections and tips: <a href="mailto:geoff@landedfreight.com">geoff@landedfreight.com</a>.</p>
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
})();
</script>
"""
    page = bt.page("Capital & Deals archive", "deals",
                   "Every freight financing, restructuring, M&A and regulatory deal Landed Freight has covered, with our Take on what each means.", body)
    page = page.replace("</style></head>", css + "</style></head>", 1).replace("</body>", js + "</body>", 1)
    os.makedirs(os.path.join(site, "deals"), exist_ok=True)
    open(os.path.join(site, "deals", "index.html"), "w", encoding="utf-8").write(page)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
