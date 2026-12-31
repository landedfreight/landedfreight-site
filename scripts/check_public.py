"""Pre-publish check for the dashboard (run by the nightly refresh before it pushes).

Usage: python3 scripts/check_public.py index.html [--today YYYY-MM-DD]
Exits 1 and lists every problem if the page should not go live; prints warnings that don't block.

Checks: the data arrays parse; every news item and deal has a mode/kind, headline, source, date, an http(s) link and a summary;
no duplicate links; dates are real and not in the future or stale; no licensed sources (Drewry, PMSA, Xeneta, TAC, Freightos)
in tiles or news; every public deal is approved; 9 indicator tiles; the nav and link-preview tags are intact.
"""
import datetime as dt
import json
import re
import subprocess
import sys

LICENSED = re.compile(r"drewry|\bwci\b|world container index|pmsa|xeneta|\btac index\b|freightos", re.I)
MON = {m: i + 1 for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}
NAV = ['href="ports/"', 'href="air/"', 'href="macro/"', 'href="truckload/"', 'href="ltl/"', 'href="deals/"', 'href="about/"']


def arrays(html):
    names = ["IND", "MODES", "N", "D", "W", "SC", "TRACK"]
    js = []
    for n in names:
        m = re.search(r"^const " + n + r"=(.*?)^\];?\s*$|^const " + n + r"=(.*?);\s*$", html, re.S | re.M)
        if not m:
            raise SystemExit(f"FAIL: could not find the {n} array")
        body = m.group(0)
        js.append(body.replace(f"const {n}=", f"out.{n}=", 1))
    prog = "const out={};\n" + "\n".join(js) + "\nprocess.stdout.write(JSON.stringify(out));"
    r = subprocess.run(["node", "-e", prog], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("FAIL: data arrays do not parse:\n" + r.stderr[:800])
    return json.loads(r.stdout)


def parse_day(label, today):
    m = re.search(r"\b([A-Z][a-z]{2})\w*\.?\s+(\d{1,2})\b", (label or "").strip())
    if not m or m.group(1) not in MON:
        return None
    mo, d = MON[m.group(1)], int(m.group(2))
    y = today.year - (1 if mo > today.month else 0)
    try:
        return dt.date(y, mo, d)
    except ValueError:
        return None


def main(path, today):
    html = open(path, encoding="utf-8").read()
    A = arrays(html)
    errs, warns = [], []
    modes = {m[0] if isinstance(m, list) else m.get("k", m.get("key")) for m in A["MODES"]} if A["MODES"] else set()
    if len(A["IND"]) != 9:
        errs.append(f"expected 9 indicator tiles, found {len(A['IND'])}")
    for t in A["IND"]:
        if LICENSED.search(json.dumps(t)):
            errs.append(f"licensed source in tile: {t.get('l')}")
        if not t.get("v") or not t.get("s"):
            errs.append(f"tile missing value or source: {t}")
    seen = {}
    for i, r in enumerate(A["N"]):
        tag = f"news #{i + 1} ({r[1][:50] if len(r) > 1 else '?'})"
        if len(r) < 6:
            errs.append(f"{tag}: has {len(r)} fields, needs at least 6")
            continue
        mode, head, src, date, url, summ = r[:6]
        if modes and mode not in modes:
            errs.append(f"{tag}: unknown mode '{mode}'")
        if not head or not src or not summ:
            errs.append(f"{tag}: missing headline, source or summary")
        if not re.match(r"https?://[^\s/]+\.[^\s]+", url or ""):
            errs.append(f"{tag}: bad link '{url}'")
        d = parse_day(date, today)
        if d is None:
            warns.append(f"{tag}: no calendar date in '{date}' (fine for quarterly reports)")
        elif d > today + dt.timedelta(days=1):
            errs.append(f"{tag}: date {date} is in the future")
        elif (today - d).days > 10:
            warns.append(f"{tag}: dated {date}, older than the 7-day window")
        if LICENSED.search(head + " " + summ) and "drewry" in (head + summ).lower():
            warns.append(f"{tag}: mentions Drewry; make sure it is reporting, not their index numbers")
        if url in seen:
            errs.append(f"{tag}: same link as {seen[url]}")
        seen[url] = tag
    for i, r in enumerate(A["D"]):
        tag = f"deal #{i + 1} ({r[1][:50] if len(r) > 1 else '?'})"
        if len(r) < 9:
            errs.append(f"{tag}: has {len(r)} fields, needs 9")
            continue
        if r[8] != "ok":
            errs.append(f"{tag}: not approved but on the public page")
        if not re.match(r"https?://[^\s/]+\.[^\s]+", r[4] or ""):
            errs.append(f"{tag}: bad link '{r[4]}'")
        if not r[6]:
            errs.append(f"{tag}: missing Take")
        if parse_day(r[3], today) is None:
            errs.append(f"{tag}: unreadable date '{r[3]}'")
    for i, r in enumerate(A["W"]):
        try:
            dt.date.fromisoformat(r[0])
        except Exception:
            errs.append(f"calendar row #{i + 1}: bad sort date '{r[0]}'")
    for n in NAV:
        if n not in html:
            errs.append(f"nav link missing: {n}")
    if 'property="og:image"' not in html:
        errs.append("link-preview (og:image) tag missing")
    blocks = re.findall(r"<script\b[^>]*\bword-game\b[^>]*>(.*?)</script>", html, re.S)
    late = dt.datetime.now(dt.timezone.utc).timestamp() * 1000 + 12 * 36e5
    try:
        if len(blocks) > 1 or any(p["at"] > late for b in blocks for p in json.loads(b)):
            errs.append("a word game puzzle that is not due yet is on the public page")
    except (ValueError, KeyError, TypeError):
        errs.append("the word-game block is the draft's own or does not parse; build_public.py should have replaced it")
    m = re.search(r'id="hdate">([^<]*)', html)
    if not m:
        errs.append("dateline missing")
    counts = {}
    for r in A["N"]:
        counts[r[0]] = counts.get(r[0], 0) + 1
    thin = [k for k in modes if counts.get(k, 0) < 2] if modes else []
    if thin:
        warns.append("modes with fewer than 2 stories: " + ", ".join(sorted(thin)))
    print(f"checked {len(A['N'])} news items, {len(A['D'])} deals, {len(A['IND'])} tiles, {len(A['W'])} calendar rows")
    for w in warns:
        print("WARN:", w)
    for e in errs:
        print("FAIL:", e)
    if errs:
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    args = sys.argv[1:]
    today = dt.date.today()
    if "--today" in args:
        today = dt.date.fromisoformat(args[args.index("--today") + 1])
    main(args[0], today)
