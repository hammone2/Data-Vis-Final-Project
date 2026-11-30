"""Fetch the ranked Ultimate brackets recorded in the adjacent UltRank manifest."""
import csv
import getpass
import json
import os
import sqlite3
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
API = "https://api.start.gg/gql/alpha"
next_request_at = 0.0
EVENT = """query ($slug: String!) {
  event(slug: $slug) {
    id slug name startAt state numEntrants
    videogame { id }
    tournament { id name slug startAt endAt }
  }
}"""
CONNECTIONS = {
    "entrants": ("entrants(query: {page: $page, perPage: $size})",
                 "id name participants { id gamerTag player { id } }", 40),
    "standings": ("standings(query: {page: $page, perPage: $size})",
                  "id placement entrant { id }", 50),
    "sets": ("sets(page: $page, perPage: $size, sortType: STANDARD)",
             """id state winnerId displayScore completedAt round fullRoundText
                slots { entrant { id } }
                games { id orderNum winnerId entrant1Score entrant2Score
                  selections { id entrant { id } participant { id } character { id name } }
                }""", 40),
}


class ComplexityError(RuntimeError):
    pass


def request(token, query, **variables):
    global next_request_at
    req = Request(API, headers={"Authorization": f"Bearer {token}",
                                "Content-Type": "application/json"},
                  data=json.dumps({"query": query, "variables": variables}).encode())
    for attempt in range(6):
        time.sleep(max(0, next_request_at - time.monotonic()))
        next_request_at = time.monotonic() + 0.85
        try:
            with urlopen(req, timeout=45) as response:
                status, body = response.status, json.load(response)
        except HTTPError as error:
            status = error.code
            try:
                body = json.load(error)
            except ValueError:
                body = {}
        except (URLError, TimeoutError, ValueError):
            if attempt == 5:
                raise
            time.sleep(2 ** attempt)
            continue
        message = str(body.get("errors") or body.get("message") or "")
        if "complexity" in message.lower():
            raise ComplexityError(message)
        limited = status == 429 or "rate limit" in message.lower()
        if (limited or status >= 500) and attempt < 5:
            time.sleep(60 if limited else 2 ** attempt)
            continue
        if status != 200 or body.get("errors") or not body.get("data"):
            raise RuntimeError(f"start.gg HTTP {status}: {message}")
        return body["data"]


def collect_connection(token, db, event_id, kind):
    field, fields, size = CONNECTIONS[kind]
    query = (
        "query ($id: ID!, $page: Int!, $size: Int!) { event(id: $id) { "
        f"{field} {{ pageInfo {{ totalPages total }} nodes {{ {fields} }} }}"
        " } }"
    )
    while True:
        try:
            page, rows = 1, {}
            while True:
                connection = request(token, query, id=event_id, page=page, size=size)["event"][kind]
                for row in connection["nodes"] or []:
                    if row is not None:
                        if kind == "standings" and row["entrant"] is None:
                            continue
                        row_id = row["entrant"]["id"] if kind == "standings" else row["id"]
                        rows[str(row_id)] = row
                info = connection["pageInfo"]
                pages = info.get("totalPages")
                if pages is None:
                    pages = (info["total"] + size - 1) // size
                if page >= pages:
                    break
                page += 1
            break
        except ComplexityError:
            if size == 1:
                raise
            size = max(1, size // 2)
    with db:
        db.executemany("INSERT OR REPLACE INTO records VALUES (?, ?, ?, ?)",
                       ((event_id, kind, row_id, json.dumps(row))
                        for row_id, row in rows.items()))
        db.execute("INSERT INTO completed VALUES (?, ?)", (event_id, kind))


def main():
    token = os.getenv("STARTGG_TOKEN") or getpass.getpass("start.gg developer token: ").strip()
    if not token:
        sys.exit("A start.gg developer token is required.")
    request(token, "{ __typename }")
    with (HERE / "ultrank_2026_brackets.csv").open(encoding="utf-8") as source:
        manifest = list(csv.DictReader(source))

    with sqlite3.connect(HERE / "ultrank_2026.sqlite") as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS events (
            slug TEXT PRIMARY KEY, event_id TEXT NOT NULL, metadata TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS records (
            event_id TEXT, kind TEXT, id TEXT, data TEXT NOT NULL,
            PRIMARY KEY (event_id, kind, id)
        );
        CREATE TABLE IF NOT EXISTS completed (
            event_id TEXT, kind TEXT, PRIMARY KEY (event_id, kind)
        );
        """)
        failures = []
        for index, item in enumerate(manifest, 1):
            slug = item["ranked_bracket_slug"]
            try:
                previous = db.execute("SELECT event_id FROM events WHERE slug = ?", (slug,)).fetchone()
                if previous:
                    event_id = previous[0]
                else:
                    event = request(token, EVENT, slug=slug)["event"]
                    if not event or not event["videogame"] or str(event["videogame"]["id"]) != "1386":
                        raise RuntimeError("The slug did not resolve to an Ultimate bracket.")
                    event_id = str(event["id"])
                    with db:
                        db.execute("INSERT INTO events VALUES (?, ?, ?)",
                                   (slug, event_id, json.dumps({"listing": item, "event": event})))
                for kind in CONNECTIONS:
                    if not db.execute("SELECT 1 FROM completed WHERE event_id = ? AND kind = ?",
                                      (event_id, kind)).fetchone():
                        collect_connection(token, db, event_id, kind)
            except (RuntimeError, OSError, ValueError, TypeError, KeyError) as error:
                failures.append(slug)
                print(f"{slug}: {error}", file=sys.stderr, flush=True)
            if index % 25 == 0 or index == len(manifest):
                print(f"Processed {index}/{len(manifest)} brackets. Failures: {len(failures)}.",
                      flush=True)
        if failures:
            sys.exit("Some brackets failed. Rerun to retry them.")


if __name__ == "__main__":
    main()
