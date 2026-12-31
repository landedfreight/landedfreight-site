"""Build methods/index.html: how Landed Freight calculates its own numbers, where the rest comes from, and corrections.

Usage: python3 scripts/build_methods.py [SITE_DIR]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trackers as bt  # noqa: E402

BODY = f"""
<div class="kick">Methods</div>
<h1 class="t">How we calculate our numbers</h1>
<p class="dek">Most figures on Landed Freight come straight from public sources and are labeled with their source and date. A few are our own calculations from public data. This page explains those, what goes into everything else, and how we handle corrections.</p>
<nav class="toc" aria-label="On this page"><a href="#ocean">Ocean freight paid</a><a href="#ports">Port volumes</a><a href="#air">Air cargo</a><a href="#other">Other data</a><a href="#news">News and deals</a><a href="#corrections">Corrections</a></nav>

<div class="about">
<h2 id="ocean">Ocean freight paid, per import TEU</h2>
<p>This is what importers actually paid to move a loaded import container, as opposed to a quoted rate. It appears on the home page as "Ocean freight paid, per import TEU", shown as a three-month average, and on the <a href="../ports/">Port tracker</a>.</p>
<ul class="list">
<li><b>Source.</b> The freight and insurance charges importers declare to U.S. Customs on containerized imports, published monthly by the Census Bureau.</li>
<li><b>Calculation.</b> For each port, we take charges per kilogram in its customs district, multiply by the containerized weight unloaded at that port, and divide by the port's loaded import TEUs. Using weight unloaded at the port, rather than where goods cleared customs, captures cargo that moves inland by rail before it clears. The Top 10 figure averages the ten largest container ports.</li>
<li><b>What it is and isn't.</b> It is a blend of contract and spot prices across every importer, not a quote for a new shipment. It includes fuel surcharges, which reset in contracts with a lag.</li>
<li><b>How well it holds up.</b> In normal years it lands within about 10% of Hapag-Lloyd's reported transpacific revenue per container. During the 2021–22 spike it captured only about 70% of the carrier's rate, so read it as a floor when rates jump.</li>
<li><b>Timing.</b> Census data runs about five to six weeks behind the month, so this figure trails port volumes by roughly a month.</li>
<li><b>Three-month average.</b> Customs weight and port container counts do not always land in the same month, so a single month can swing on timing alone. The home page and the headline figures on the Port tracker therefore show the latest three months combined (total charges divided by total containers), compared with the same three months a year earlier. The table on the Port tracker also lists the latest month on its own, marked "only".</li>
</ul>

<h2 id="ports">Port volumes and estimates</h2>
<ul class="list">
<li><b>Source.</b> Loaded import and export TEUs as each port authority reports them. Where we don't have a month's release, we use the Bureau of Transportation Statistics' count for that port.</li>
<li><b>Estimates.</b> When a port has not yet reported a month, we estimate it and mark it "(est.)". Once the National Retail Federation publishes its 13-port total for that month, our estimates are scaled so the total matches; every estimate is replaced when the port reports. Where all ports have reported, our 13-port totals land within about 1% of NRF's.</li>
<li><b>Weight versus containers.</b> Census reports weight and value, not containers, so sections on commodities, countries of origin and inland clearance are in metric tons or dollars.</li>
</ul>

<h2 id="air">Air cargo</h2>
<ul class="list">
<li><b>Entered versus flown.</b> "Entered" tonnage is what was formally entered with U.S. Customs (Census). "Flown" tonnage is freight carried on international flights (Bureau of Transportation Statistics T-100). They differ, especially for low-value e-commerce parcels, so we say which one every figure measures.</li>
<li><b>What importers pay per kilo.</b> Census air import charges (freight and insurance) divided by air shipping weight. Insurance scales with the value of the goods, so the headline figure moves with the mix of what is flown; we also track a fixed-mix version for price moves.</li>
<li><b>Check.</b> The fixed-mix series is compared with the Bureau of Labor Statistics inbound air freight price index. It tracks direction well but captures only part of sharp market swings, so read it for direction, and as a floor when rates spike.</li>
</ul>

<h2 id="other">Other data on the site</h2>
<ul class="list">
<li><b>Government data.</b> Census, Federal Reserve, Bureau of Labor Statistics, Bureau of Transportation Statistics, Energy Information Administration and FMCSA data, mostly retrieved through FRED (Federal Reserve Bank of St. Louis). Each tile and card shows its source and data month.</li>
<li><b>Copyrighted series we cite with credit.</b> Existing home sales (National Association of Realtors) and the Cass Freight Index (Cass Information Systems), both via FRED, which marks them as citation required.</li>
<li><b>Industry figures in the news.</b> Readings such as spot rates and freight indexes reported by trade press, credited to the source and linked.</li>
<li><b>What we leave out.</b> We don't republish proprietary indices or data that require a license unless we have permission.</li>
<li><b>Year-over-year changes</b> compare the latest reading with the same month (or week) a year earlier. Series that are not seasonally adjusted should only be compared that way.</li>
</ul>

<h2 id="news">News and deals</h2>
<p>Every headline and summary is written in our own words and links to the original reporting. A Take is our analysis of what a deal means, not reporting, and the editor reviews each one before it is published; the full record is in the <a href="../deals/">deals archive</a>. We use software, including AI tools, to gather stories and data and to draft summaries. Nothing here is investment, legal or financial advice.</p>

<h2 id="corrections">Corrections</h2>
<p>When we get something wrong, we fix it and say so. Data revisions from the original source (for example, a port restating a month) are picked up automatically at the next update. To report an error or send a tip, email <a href="mailto:geoff@landedfreight.com">geoff@landedfreight.com</a>.</p>
</div>

<div class="brief"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, and what to watch next. Free.</p><div class="form">{bt.FORM}</div></div>
"""

CSS = """
.about p{font-size:16px;line-height:1.6;margin:0 0 14px}
.about h2{margin-top:30px;scroll-margin-top:16px}
.about .list{padding-left:20px;margin:0 0 14px}
.about .list li{font-size:16px;line-height:1.55;margin:0 0 10px}
.about a{color:var(--teal)}
"""


def build(out):
    page = bt.page("Methods", "methods",
                   "How Landed Freight calculates its own numbers, where the rest of its data comes from, and how it handles corrections.", BODY)
    page = page.replace("</style></head>", CSS + "</style></head>", 1)
    os.makedirs(os.path.join(out, "methods"), exist_ok=True)
    open(os.path.join(out, "methods", "index.html"), "w", encoding="utf-8").write(page)
    print("built methods/")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
