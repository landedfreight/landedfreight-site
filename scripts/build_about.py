"""Build about/index.html with the shared tracker-page shell.

Usage: python3 scripts/build_about.py [SITE_DIR]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import build_trackers as bt  # noqa: E402

BODY = f"""
<div class="kick">About</div>
<h1 class="t">About Landed Freight</h1>
<p class="dek">U.S. freight news by mode, the deals behind it, and the data underneath. Free, every week.</p>

<div class="about">
<h2>What this is</h2>
<p>Landed Freight puts the week's U.S. freight stories in one place, organized the way operators think about them: by mode. Alongside the news, it tracks the financings, restructurings, sponsor moves and regulatory decisions that impact who owns what and who can still pay their lenders.</p>

<h2>What you'll find</h2>
<ul class="list">
<li><a href="../"><b>Home page.</b></a> The week's stories across ocean, air, truckload, LTL, intermodal and rail, ports and drayage, warehousing and 3PL, and cross-border Mexico and Canada, with key indicators and a calendar of what's coming.</li>
<li><a href="../#deals-panel"><b>Deals.</b></a> M&amp;A, financings, Chapter 11 filings, and related regulatory decisions, each with our Take on what it means.</li>
<li><a href="../ports/"><b>Port tracker</b></a> and <a href="../air/"><b>Air tracker</b></a>. Monthly volumes at the largest U.S. container ports and air gateways, where the freight is coming from, and what shippers are paying to move it.</li>
<li><a href="../ports/congestion/"><b>Port congestion.</b></a> Ships waiting for a berth, how long import boxes sit, and truck times at the largest container ports, each marked against normal.</li>
<li><a href="../truckload/"><b>Truckload &amp; intermodal tracker</b></a> and <a href="../ltl/"><b>LTL tracker</b></a>. Prices, volumes, capacity, and the operating ratios, broker margins and shipment data that the major public carriers report.</li>
<li><a href="../macro/"><b>Macro tracker.</b></a> Indicators of the key drivers of freight demand: retail sales and inventory, housing, and industrial activity, among others.</li>
<li><a href="https://landedfreight.beehiiv.com/"><b>The weekly newsletter.</b></a> The stories that matter, the deals behind them and what to watch next, in your inbox every Monday.</li>
</ul>

<h2>Who's behind it</h2>
<p>Landed Freight is edited by Geoff Anderman. He is the former CEO of a leading multimodal transportation and logistics provider, where he led the company through significant profitable growth, the Great Freight Recession and ultimately a significant balance sheet restructuring. Before that, he worked in other financial and operational leadership roles, private equity and M&amp;A. That mix of operating and investment experience shapes how Landed Freight reads the industry.</p>

<h2>How we work</h2>
<p>We link to the original reporting and write every headline and summary in our own words. Indicators come from public government, port and industry sources, or are calculated by our data desk from public data; each one is labeled with its source and date. A Take is our analysis of a deal, not reporting: it reflects the editor's read. We use software, including AI tools, to gather stories and data and to draft summaries. <a href="../methods/">How we calculate our numbers</a>.</p>
<p>Landed Freight is for research and information only. Nothing here is investment, legal or financial advice.</p>

<h2>Get in touch</h2>
<p>Tips, corrections and deal news are welcome: <a href="mailto:geoff@landedfreight.com">geoff@landedfreight.com</a>.</p>
</div>

<div class="brief"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, and what to watch next. Free.</p><div class="form">{bt.FORM}</div></div>
"""

EXTRA_CSS = """
.about p{font-size:16px;line-height:1.6;margin:0 0 14px}
.about h2{margin-top:28px}
.about .list{padding-left:20px;margin:0 0 14px}
.about .list li{font-size:16px;line-height:1.55;margin:0 0 10px}
.about a{color:var(--teal)}
"""


def build(out):
    page = bt.page("About", "about",
                   "Who's behind Landed Freight, what you'll find here, and how we work.", BODY)
    page = page.replace("</style></head>", EXTRA_CSS + "</style></head>", 1)
    os.makedirs(os.path.join(out, "about"), exist_ok=True)
    open(os.path.join(out, "about", "index.html"), "w", encoding="utf-8").write(page)
    print("built about/")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
