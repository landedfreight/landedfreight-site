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
<p>Freight is covered well as news and poorly as business. Landed Freight puts the week's U.S. freight stories in one place, organized the way operators think about them: by mode. Alongside the news, it tracks the financings, restructurings, sponsor moves and regulatory decisions that change who owns what and who can still pay their lenders.</p>

<h2>What you'll find</h2>
<ul class="list">
<li><a href="../"><b>Dashboard.</b></a> The week's stories across ocean, air, truckload, LTL, intermodal and rail, ports and drayage, warehousing and 3PL, and cross-border Mexico and Canada, with key indicators and a calendar of what's coming.</li>
<li><a href="../#deals-panel"><b>Capital &amp; Deals.</b></a> M&amp;A, financings, Chapter 11 filings, liability management and regulatory decisions, each with our Take on what it means.</li>
<li><a href="../ports/"><b>Port tracker</b></a> and <a href="../air/"><b>Air tracker</b></a>. Monthly import volumes at the largest U.S. container ports and air gateways, where the freight is coming from, and what shippers are paying to move it.</li>
<li><a href="../macro/"><b>Macro tracker.</b></a> The demand, inventory, housing, freight-activity and price indicators that drive U.S. freight.</li>
<li><a href="https://landedfreight.beehiiv.com/"><b>The weekly newsletter.</b></a> The stories that mattered, the deals behind them and what to watch next, in your inbox every Monday.</li>
</ul>

<h2>Who's behind it</h2>
<p>Landed Freight is edited by Geoff Anderman. He is the former CEO of a leading multimodal transportation and logistics provider, where he earlier served as President and CFO and led the company through a balance-sheet restructuring. Before that, he worked in corporate restructuring and private equity operations. That mix of operating, capital-structure and restructuring work shapes how Landed Freight reads the industry: what a deal means for credit, competition and the people running the trucks, terminals and warehouses.</p>

<h2>How we work</h2>
<p>We link to the original reporting and write every headline and summary in our own words. Indicators come from public government, port and industry sources, or are calculated by our data desk from public data; each one is labeled with its source and date. A Take is our analysis of a deal, not reporting: it reflects the editor's read and is reviewed by him before it is published. We use software, including AI tools, to gather stories and data and to draft summaries.</p>
<p>Landed Freight is for research and information only. Nothing here is investment, legal or financial advice.</p>

<h2>Get in touch</h2>
<p>Tips, corrections and deal news are welcome: <a href="mailto:geoff@landedfreight.com">geoff@landedfreight.com</a>.</p>
</div>

<div class="brief"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, and what to watch next. Free.</p><div class="form">{bt.FORM}</div></div>
"""

EXTRA_CSS = """
.about{max-width:68ch}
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
