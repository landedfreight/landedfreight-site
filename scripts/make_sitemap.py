"""Write sitemap.xml and robots.txt for landedfreight.com. Rerun when a page is added."""
import datetime as dt
import os
import sys

PAGES = ["", "ports/", "air/", "truckload/", "ltl/", "macro/", "deals/", "methods/", "about/"]


def main(site):
    today = dt.date.today().isoformat()
    urls = "\n".join(f"  <url><loc>https://landedfreight.com/{p}</loc><lastmod>{today}</lastmod></url>" for p in PAGES + ["ports/congestion/"])
    open(os.path.join(site, "sitemap.xml"), "w").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n')
    open(os.path.join(site, "robots.txt"), "w").write("User-agent: *\nAllow: /\n\nSitemap: https://landedfreight.com/sitemap.xml\n")
    print("wrote sitemap.xml and robots.txt")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
