"""Build the public landedfreight.com page from the editor's draft dashboard.

Usage: python3 scripts/build_public.py DRAFT.html index.html

Deals rows (the D array) carry a 9th element "ok" once the editor has
approved the Take. Rows without it are drafts and are left off the public page.
Everything else is copied as is.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def unwrap(s):
    """Drop the viewer shell a raw artifact read can add around the page
    (an extra <!doctype html><html><head>...<body> before the real
    <!DOCTYPE html>, and a trailing </body></html> after it)."""
    i = s.find("<!DOCTYPE html>")
    if i > 0:
        j = s.find("</html>", i)
        s = s[i:j + len("</html>")] + "\n" if j > 0 else s[i:]
    return s


def chart_of_week(s, site):
    """Fill the <!--COTW-->...<!--/COTW--> block from data/chart_of_week.json
    (the week's LinkedIn chart, put on the site once the editor approves it)."""
    f = os.path.join(site, "data", "chart_of_week.json")
    if "<!--COTW-->" not in s or not os.path.exists(f):
        return s
    import html
    d = json.load(open(f, encoding="utf-8"))
    e = lambda k: html.escape(d[k], quote=True)
    block = (f'<section class="cotw" aria-labelledby="cotw-h"><div class="in">\n'
             f'  <a href="{e("link")}"><img src="{e("img")}?v={e("date")}" width="1200" height="1200" alt="{e("alt")}"></a>\n'
             f'  <div>\n    <div class="k">Chart of the week</div>\n'
             f'    <h2 id="cotw-h">{e("headline")}</h2>\n    <p>{e("text")}</p>\n'
             f'    <a class="go" href="{e("link")}">{e("link_text")}</a>\n  </div>\n</div></section>')
    a = s.index("<!--COTW-->") + len("<!--COTW-->")
    b = s.index("<!--/COTW-->", a)
    return s[:a] + block + s[b:]


def game_links(s):
    """Load the word game's links (home page box and footer link). They show themselves from the date in sort-and-seg/links.js."""
    if "/sort-and-seg/links.js" in s or "</body>" not in s:
        return s
    i = s.rindex("</body>")
    return s[:i] + '<script defer src="/sort-and-seg/links.js"></script>\n' + s[i:]


def build(src, dst):
    s = game_links(unwrap(open(src, encoding="utf-8").read()))
    s = chart_of_week(s, os.path.dirname(os.path.abspath(dst)))
    start = s.index("const D=[\n") + len("const D=[\n")
    end = s.index("\n];", start)
    kept, dropped = [], []
    for line in s[start:end].split("\n"):
        body = line.strip().rstrip(",")
        if not body:
            continue
        row = json.loads(body)
        (kept if len(row) >= 9 and row[8] == "ok" else dropped).append(row)
    rows = ",\n".join(" " + json.dumps(r, ensure_ascii=False) for r in kept)
    out = s[:start] + rows + s[end:]
    open(dst, "w", encoding="utf-8").write(out)
    print(f"public page: {len(kept)} approved deals kept, {len(dropped)} drafts held back")
    for r in dropped:
        print("  held:", r[1])
    # Keep every approved deal in the archive at landedfreight.com/deals/ (data/deals.json + deals/index.html)
    import build_deals
    build_deals.update(os.path.dirname(os.path.abspath(dst)), kept)


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
