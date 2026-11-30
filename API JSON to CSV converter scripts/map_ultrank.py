import csv
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request, urlopen
from lxml import html

BASE = "https://www.ssbwiki.com/"
rows = []
for page in ("UltRank_Half_Year_2026", "UltRank_2026"):
    doc = html.parse(f"work/{page}.html")
    for row in doc.xpath('//table[.//tr/th[1][normalize-space()="Tournament"]]//tr[td]'):
        cells = row.xpath("./td")
        if len(cells) != 4:
            continue
        name, region, date, tier = (cell.text_content().strip() for cell in cells)
        hrefs = cells[0].xpath('.//a[starts-with(@href,"/Tournament:")]/@href')
        rows.append((name, region, date, tier, page, urljoin(BASE, hrefs[0]) if hrefs else ""))


def resolve(row):
    url = row[-1]
    if not url:
        return (*row, "no wiki tournament page", "", "")
    try:
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=12) as response:
            doc = html.fromstring(response.read())
    except (OSError, ValueError) as error:
        return (*row, f"wiki fetch failed: {error}", "", "")
    tournaments, events = set(), set()
    for href in doc.xpath("//a[@href]/@href"):
        link = urlsplit(href)
        if link.hostname not in {"start.gg", "www.start.gg", "smash.gg", "www.smash.gg"}:
            continue
        match = re.match(r"/tournament/([^/]+)(?:/event/([^/]+))?", unquote(link.path))
        if not match:
            continue
        tournament, event = match.groups()
        tournaments.add("tournament/" + tournament)
        if event:
            events.add(f"tournament/{tournament}/event/{event}")
    status = "start.gg candidates found" if tournaments else "no start.gg tournament link found"
    return (*row, status, " | ".join(sorted(tournaments)), " | ".join(sorted(events)))


with open("work/ultrank_2026_manifest.csv", "w", newline="", encoding="utf-8") as output:
    writer = csv.writer(output)
    writer.writerow(["tournament", "region", "date", "tier", "source_page", "wiki_url",
                     "status", "startgg_tournament_candidates", "startgg_event_candidates"])
    with ThreadPoolExecutor(max_workers=6) as executor:
        writer.writerows(executor.map(resolve, rows))
