"""Render the 1200x630 link-preview images in og/ (used by LinkedIn, Slack, iMessage, X).

Usage: python3 scripts/make_og.py [SITE_DIR] [FONTS_DIR]   (needs playwright + chromium; rerun only when titles change)
"""
import asyncio
import os
import sys

CARDS = {
    "dashboard": ("The week in U.S. freight", "By mode: ocean, air, truckload, LTL, intermodal, ports, warehousing and cross-border. Plus the deals, financings and restructurings behind it."),
    "ports": ("Port tracker", "Monthly import volumes at the largest U.S. container ports, where the freight comes from, and what importers pay to move it."),
    "air": ("Air tracker", "Monthly air cargo at the top U.S. gateways, what is driving it, and what importers pay per kilo."),
    "truckload": ("Truckload & intermodal tracker", "Truck and rail prices, volumes and capacity, plus operating ratios and broker margins for the major public carriers."),
    "ltl": ("LTL tracker", "LTL prices, operating ratios, shipments, tonnage and yield for the major public carriers."),
    "macro": ("The economic activity that drives freight", "Demand, inventories, housing, freight activity, prices and tariffs: the indicators that drive U.S. freight."),
    "deals": ("Deals", "Every freight financing, restructuring, M&A and regulatory deal we've covered, with our Take on each."),
    "methods": ("How we calculate our numbers", "What importers pay per container and per kilo, port volume estimates, and where the rest of our data comes from."),
    "about": ("About Landed Freight", "Free U.S. freight news by mode, the deals behind it, and the data underneath."),
    "ports-congestion": ("Port congestion", "Ships waiting for a berth, how long import boxes sit, and truck times at the largest U.S. container ports."),
}

LOGO = ('<svg width="64" height="64" viewBox="0 0 60 60"><rect width="60" height="60" rx="4" fill="#0d7680"/>'
        '<rect x="11" y="17" width="38" height="19" fill="#fff"/><rect x="7" y="39" width="46" height="4" fill="#fff"/>'
        + "".join(f'<line x1="{x}" y1="20" x2="{x}" y2="33" stroke="#0d7680" stroke-width="2.4"/>' for x in (18.5, 26, 33.5, 41)) + "</svg>")


def html_for(title, sub, fonts):
    ff = "".join(f"@font-face{{font-family:LF;font-weight:{w};src:url('file://{fonts}/LibreFranklin-{n}.ttf')}}"
                 for w, n in ((400, "Regular"), (600, "SemiBold"), (700, "Bold"), (800, "ExtraBold")))
    return f"""<!DOCTYPE html><html><head><style>{ff}
*{{margin:0;box-sizing:border-box}}body{{width:1200px;height:630px;background:#f7ece6;font-family:LF,sans-serif;color:#1a1817;position:relative}}
.top{{position:absolute;left:72px;right:72px;top:64px;display:flex;align-items:center;gap:20px}}
.name{{font-weight:800;font-size:46px;letter-spacing:-.5px}}
.rule{{position:absolute;left:72px;right:72px;top:156px;border-top:5px solid #1a1817;height:9px;border-bottom:1.5px solid #1a1817}}
main{{position:absolute;left:72px;right:110px;top:206px;bottom:92px;display:flex;flex-direction:column;justify-content:center}}
h1{{font-weight:800;font-size:76px;line-height:1.05;letter-spacing:-1.5px}}
p{{margin-top:22px;font-size:31px;line-height:1.35;color:#3d3531}}
.foot{{position:absolute;left:0;right:0;bottom:0;height:62px;background:#0d7680;color:#fff;display:flex;align-items:center;justify-content:space-between;padding:0 72px;font-size:24px;font-weight:700}}
.foot span{{font-weight:400;opacity:.9}}
</style></head><body>
<div class="top">{LOGO}<div class="name">Landed Freight</div></div><div class="rule"></div>
<main><h1>{title}</h1><p>{sub}</p></main>
<div class="foot">landedfreight.com<span>Free weekly U.S. freight news by mode</span></div></body></html>"""


async def main(site, fonts):
    from playwright.async_api import async_playwright
    os.makedirs(os.path.join(site, "og"), exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1200, "height": 630})
        for key, (t, s) in CARDS.items():
            tmp = os.path.join(fonts, "_og_tmp.html")
            open(tmp, "w").write(html_for(t.replace("&", "&amp;"), s, fonts))
            await pg.goto("file://" + tmp)
            await pg.evaluate("document.fonts.ready")
            await pg.wait_for_timeout(150)
            await pg.screenshot(path=os.path.join(site, "og", f"{key}.png"))
            print("og/" + key + ".png")
        os.remove(os.path.join(fonts, "_og_tmp.html"))
        await b.close()


if __name__ == "__main__":
    site = sys.argv[1] if len(sys.argv) > 1 else "."
    fonts = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else "fonts")
    asyncio.run(main(site, fonts))
