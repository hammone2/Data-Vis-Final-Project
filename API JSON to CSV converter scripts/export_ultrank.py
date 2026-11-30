"""Export the collected UltRank data to joinable CSV tables."""
import csv
import json
import sqlite3
from contextlib import ExitStack
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
EXPORT = ROOT / "ultrank_2026_csv"
TABLES = {
    "brackets": "event_id event_name event_slug tournament_id tournament_name start_at_unix event_state tier region listed_date entrant_count",
    "entrants": "event_id entrant_id entrant_name placement",
    "players": "event_id entrant_id participant_id player_id gamer_tag",
    "sets": "event_id set_id state winner_entrant_id score completed_at_unix round round_name entrant_ids",
    "games": "event_id set_id game_id game_number winner_entrant_id entrant1_stocks entrant2_stocks",
    "character_picks": "event_id set_id game_id selection_id entrant_id participant_id character_id character_name",
}


def export():
    EXPORT.mkdir(exist_ok=True)
    with ExitStack() as stack:
        db = stack.enter_context(sqlite3.connect(
            (ROOT / "ultrank_2026.sqlite").as_uri() + "?mode=ro", uri=True
        ))
        writers = {}
        for name, columns in TABLES.items():
            file = stack.enter_context((EXPORT / f"{name}.csv").open(
                "w", newline="", encoding="utf-8"
            ))
            writers[name] = csv.writer(file)
            writers[name].writerow(columns.split())

        for event_id, metadata in db.execute("SELECT event_id, metadata FROM events ORDER BY event_id"):
            metadata = json.loads(metadata)
            event, listing = metadata["event"], metadata["listing"]
            tournament = event.get("tournament") or {}
            writers["brackets"].writerow((
                event_id, event["name"], event["slug"], tournament.get("id"), tournament.get("name"),
                event["startAt"], event["state"], listing["tier"], listing["region"], listing["date"],
                event["numEntrants"],
            ))
            places = {
                entrant_id: json.loads(data)["placement"] for entrant_id, data in db.execute(
                    "SELECT id, data FROM records WHERE event_id = ? AND kind = 'standings'", (event_id,)
                )
            }
            for kind, row_id, data in db.execute(
                "SELECT kind, id, data FROM records WHERE event_id = ? "
                "AND kind IN ('entrants','sets') ORDER BY kind, id", (event_id,)
            ):
                row = json.loads(data)
                if kind == "entrants":
                    writers["entrants"].writerow((event_id, row_id, row["name"], places.get(row_id)))
                    for participant in row["participants"] or []:
                        if participant:
                            writers["players"].writerow((
                                event_id, row_id, participant["id"], (participant.get("player") or {}).get("id"),
                                participant["gamerTag"],
                            ))
                    continue
                entrant_ids = [(slot["entrant"] or {}).get("id") for slot in row["slots"] or [] if slot]
                writers["sets"].writerow((
                    event_id, row_id, row["state"], row["winnerId"], row["displayScore"],
                    row["completedAt"], row["round"], row["fullRoundText"], json.dumps(entrant_ids),
                ))
                for game in row["games"] or []:
                    if not game:
                        continue
                    game_id = game["id"]
                    writers["games"].writerow((
                        event_id, row_id, game_id, game["orderNum"], game["winnerId"],
                        game["entrant1Score"], game["entrant2Score"],
                    ))
                    for selection in game["selections"] or []:
                        if not selection or not selection.get("character"):
                            continue
                        character = selection["character"]
                        writers["character_picks"].writerow((
                            event_id, row_id, game_id, selection["id"],
                            (selection.get("entrant") or {}).get("id"),
                            (selection.get("participant") or {}).get("id"),
                            character["id"], character["name"],
                        ))

    with ZipFile(ROOT / "ultrank_2026_csv.zip", "w", compression=ZIP_DEFLATED) as archive:
        for table in TABLES:
            archive.write(EXPORT / f"{table}.csv", f"{table}.csv")


if __name__ == "__main__":
    export()
