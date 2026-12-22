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


def build(src, dst):
    s = unwrap(open(src, encoding="utf-8").read())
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
