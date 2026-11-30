import csv
import re
import unicodedata
from collections import Counter, defaultdict
from urllib.parse import unquote, urlsplit
from openpyxl import load_workbook

def normalize(name):
    text = unicodedata.normalize("NFKD", name.casefold())
    return "".join(char for char in text if char.isalnum())

workbook = load_workbook("work/ultrank.xlsx", data_only=True)
by_name = defaultdict(set)
by_tournament = defaultdict(set)
for sheet in list(workbook)[:2]:
    for name, _, region, date, tier, value in sheet.iter_rows(min_row=2, max_col=6):
        if not name.hyperlink or not isinstance(name.value, str) or not date.value:
            continue
        url = urlsplit(name.hyperlink.target)
        if url.hostname not in {"www.start.gg", "start.gg", "www.smash.gg", "smash.gg"}:
            continue
        match = re.match(r"/(tournament/[^/]+)/event/([^/]+)", unquote(url.path))
        if not match:
            continue
        tournament, event = match.groups()
        slug = f"{tournament}/event/{event}"
        by_name[normalize(name.value)].add(slug)
        by_tournament[tournament].add(slug)

with open("work/ultrank_2026_manifest.csv", encoding="utf-8") as source:
    rows = list(csv.DictReader(source))
manual = {
    "Power Esports Conference Finals Bracket": "tournament/power-esports-conference-finals-bracket/event/ssbu-singles",
    "Downtown Mashers": "tournament/downtown-mashers-by-the-keep-it-chill-team/event/ssbu-1v1",
    "What's the Daily Smash Advice? NUMBER TWO": "tournament/citadel-asks-newundertakingsmakebetterexecutionreachable-takewhatopp-wtdsa/event/ultimate-singles-saturday-sunday",
}
for row in rows:
    override = manual.get(row["tournament"])
    if override:
        assert override in by_tournament[override.split("/event/")[0]]
        row["ranked_bracket_slug"] = override
        row["mapping_status"] = "UltRank spreadsheet link (manual match)"
        continue
    candidates = set()
    for slug in row["startgg_tournament_candidates"].split(" | "):
        candidates.update(by_tournament[slug])
    exact = by_name[normalize(row["tournament"])]
    supported = exact & candidates
    matches = supported or (exact if not candidates else candidates if not exact else set())
    if len(matches) == 1:
        row["ranked_bracket_slug"] = next(iter(matches))
        row["mapping_status"] = "UltRank spreadsheet link"
    else:
        row["ranked_bracket_slug"] = ""
        row["mapping_status"] = "needs review"
with open("work/ultrank_2026_brackets.csv", "w", newline="", encoding="utf-8") as output:
    writer = csv.DictWriter(output, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
print(Counter(row["mapping_status"] for row in rows))
print(Counter(row["source_page"] for row in rows if row["ranked_bracket_slug"]))
print("Unique bracket slugs:", len({row["ranked_bracket_slug"] for row in rows if row["ranked_bracket_slug"]}))
