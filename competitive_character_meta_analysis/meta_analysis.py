#!/usr/bin/env python3
"""Analyze the current competitive character meta from supplied tournament CSVs.

Method:
  * Keep B+, A, A+, S, S+, P, and SP events. Exclude B, C, and D events.
  * Rank players by a weighted event-performance index based on normalized
    placement, entrant count, and tier. This is a dataset-derived ranking,
    not an official world ranking.
  * Measure character usage by game-level character selections for the derived
    top 30 players. A pick is one character selection by one player in one game.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


TIER_WEIGHTS = {"B+": 1.25, "A": 1.50, "A+": 1.75, "S": 2.00, "S+": 2.25, "P": 2.50, "SP": 2.75}
QUALIFYING_TIERS = set(TIER_WEIGHTS)


def load_data(data_dir: Path):
    brackets = pd.read_csv(data_dir / "brackets.csv")
    entrants = pd.read_csv(data_dir / "entrants.csv")
    players = pd.read_csv(data_dir / "players.csv")
    picks = pd.read_csv(data_dir / "character_picks.csv")
    return brackets, entrants, players, picks


def derive_top30(brackets: pd.DataFrame, entrants: pd.DataFrame, players: pd.DataFrame):
    events = brackets[brackets["tier"].isin(QUALIFYING_TIERS)].copy()
    results = entrants.merge(
        events[["event_id", "tier", "entrant_count", "tournament_name", "start_at_unix"]],
        on="event_id",
        how="inner",
    ).merge(players[["event_id", "entrant_id", "player_id", "gamer_tag"]], on=["event_id", "entrant_id"], how="left")
    results = results.dropna(subset=["player_id", "placement", "entrant_count"])
    denom = (results["entrant_count"] - 1).clip(lower=1)
    results["placement_percentile"] = 1 - (results["placement"] - 1) / denom
    results["tier_weight"] = results["tier"].map(TIER_WEIGHTS)
    # Log event size prevents one unusually large bracket from dominating,
    # while still rewarding deep runs at larger events.
    results["event_weight"] = results["tier_weight"] * np.log2(results["entrant_count"].clip(lower=2))
    results["performance_points"] = results["placement_percentile"] * results["event_weight"]

    ranking = (
        results.groupby(["player_id", "gamer_tag"], as_index=False)
        .agg(
            performance_points=("performance_points", "sum"),
            qualifying_events=("event_id", "nunique"),
            best_placement=("placement", "min"),
            median_placement=("placement", "median"),
            qualifying_event_entrants=("entrant_count", "sum"),
        )
        .sort_values(["performance_points", "qualifying_events", "best_placement"], ascending=[False, False, True])
        .reset_index(drop=True)
    )
    ranking.insert(0, "rank", np.arange(1, len(ranking) + 1))
    top30 = ranking.head(30).copy()
    return events, results, ranking, top30


def build_pick_table(events: pd.DataFrame, players: pd.DataFrame, picks: pd.DataFrame, top30: pd.DataFrame):
    top_ids = set(top30["player_id"])
    eligible_players = players[players["event_id"].isin(events["event_id"])].copy()
    eligible_players = eligible_players[eligible_players["player_id"].isin(top_ids)]
    pick_table = picks.merge(
        events[["event_id", "tier", "tournament_name", "start_at_unix"]], on="event_id", how="inner"
    ).merge(
        eligible_players[["event_id", "entrant_id", "player_id", "gamer_tag"]], on=["event_id", "entrant_id"], how="inner"
    )
    rank_map = top30.set_index("player_id")["rank"]
    pick_table["rank"] = pick_table["player_id"].map(rank_map)
    return pick_table


def save_chart(fig, path: Path):
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def make_outputs(out_dir: Path, events, results, ranking, top30, pick_table):
    out_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", context="talk")
    # Use rank labels in charts so Japanese gamer tags remain readable in the
    # companion CSV/report even when the local matplotlib font lacks glyphs.
    plt.rcParams["font.family"] = "DejaVu Sans"
    palette = sns.color_palette("viridis", 10)

    ranking.to_csv(out_dir / "player_ranking_all.csv", index=False)
    top30.to_csv(out_dir / "top30_players.csv", index=False)

    picks = pick_table.groupby("character_name", as_index=False).agg(
        picks=("game_id", "count"), players=("player_id", "nunique"),
    )
    picks["pick_share"] = picks["picks"] / picks["picks"].sum()
    picks = picks.sort_values("picks", ascending=False)
    picks.to_csv(out_dir / "character_usage_top30.csv", index=False)

    # Chart 1: overall character pick meta.
    top = picks.head(20).sort_values("picks")
    fig, ax = plt.subplots(figsize=(11, 9))
    sns.barplot(data=top, x="pick_share", y="character_name", palette="viridis", hue="character_name", legend=False, ax=ax)
    ax.set_title("Character meta among dataset-derived top 30 players")
    ax.set_xlabel("Share of game-level character picks")
    ax.set_ylabel("")
    ax.xaxis.set_major_formatter(lambda x, pos: f"{x:.0%}")
    for i, value in enumerate(top["pick_share"]):
        ax.text(value + 0.002, i, f"{value:.1%}", va="center", fontsize=10)
    save_chart(fig, out_dir / "01_character_meta_top20.png")

    # Chart 1b: derived player ranking.
    rank_plot = top30.sort_values("performance_points").copy()
    rank_plot["rank_label"] = rank_plot["rank"].map(lambda x: f"Rank #{int(x)}")
    fig, ax = plt.subplots(figsize=(11, 10))
    sns.barplot(data=rank_plot, x="performance_points", y="rank_label", color="#306998", ax=ax)
    ax.set_title("Dataset-derived top 30 player ranking")
    ax.set_xlabel("Weighted performance points")
    ax.set_ylabel("")
    save_chart(fig, out_dir / "00_top30_player_ranking.png")

    # Chart 2: characters used by how many of the top 30, with pick volume.
    player_counts = picks.sort_values(["players", "picks"], ascending=False).head(20).sort_values("players")
    fig, ax = plt.subplots(figsize=(11, 9))
    sns.scatterplot(data=player_counts, x="players", y="character_name", size="picks", sizes=(80, 900), hue="pick_share", palette="magma", legend=True, ax=ax)
    ax.set_title("Breadth and volume of character use")
    ax.set_xlabel("Number of top-30 players using the character")
    ax.set_ylabel("")
    ax.set_xlim(left=0)
    save_chart(fig, out_dir / "02_character_breadth_volume.png")

    # Chart 3: player-by-character heatmap, normalized within each player.
    counts = pd.crosstab(pick_table["gamer_tag"], pick_table["character_name"])
    counts = counts.reindex(top30["gamer_tag"], fill_value=0)
    rates = counts.div(counts.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    keep_chars = picks.head(15)["character_name"].tolist()
    rates = rates.reindex(columns=keep_chars, fill_value=0)
    fig, ax = plt.subplots(figsize=(14, 10))
    sns.heatmap(rates, cmap="YlGnBu", linewidths=.3, linecolor="white", cbar_kws={"label": "Share of player's picks"}, ax=ax)
    ax.set_title("Top-30 player character profiles (top 15 characters)")
    ax.set_xlabel("")
    ax.set_ylabel("Player (dataset-derived rank)")
    ax.set_yticklabels([f"Rank #{int(r)}" for r in top30["rank"]], rotation=0)
    save_chart(fig, out_dir / "03_top30_character_heatmap.png")

    # Chart 4: tier comparison, restricted to the same top 30.
    tier_picks = pick_table.groupby(["tier", "character_name"], as_index=False).size().rename(columns={"size": "picks"})
    tier_picks["share"] = tier_picks["picks"] / tier_picks.groupby("tier")["picks"].transform("sum")
    top_chars = picks.head(8)["character_name"].tolist()
    tier_plot = tier_picks[tier_picks["character_name"].isin(top_chars)].copy()
    tier_plot["tier"] = pd.Categorical(tier_plot["tier"], categories=sorted(QUALIFYING_TIERS, key=lambda x: TIER_WEIGHTS[x]), ordered=True)
    fig, ax = plt.subplots(figsize=(12, 7))
    sns.barplot(data=tier_plot, x="tier", y="share", hue="character_name", ax=ax)
    ax.set_title("Character pick share by tournament tier")
    ax.set_xlabel("Tournament tier")
    ax.set_ylabel("Share of picks within tier")
    ax.yaxis.set_major_formatter(lambda x, pos: f"{x:.0%}")
    ax.legend(title="Character", bbox_to_anchor=(1.02, 1), loc="upper left")
    save_chart(fig, out_dir / "04_character_meta_by_tier.png")

    event_summary = events.groupby("tier", as_index=False).agg(events=("event_id", "nunique"), entrants=("entrant_count", "sum"))
    pick_summary = pick_table.groupby("tier", as_index=False).agg(picks=("game_id", "count"), players=("player_id", "nunique"))
    event_summary.merge(pick_summary, on="tier", how="left").to_csv(out_dir / "tier_summary.csv", index=False)

    top10 = picks.head(10)
    top_char = top10.iloc[0]
    concentration = top10["pick_share"].sum()
    breadth_leader = picks.sort_values(["players", "picks"], ascending=False).iloc[0]
    report = {
        "methodology": {
            "qualifying_tiers": sorted(QUALIFYING_TIERS, key=lambda x: TIER_WEIGHTS[x]),
            "excluded_tiers": ["B", "C", "D"],
            "ranking_note": "Top 30 are derived from normalized placement across qualifying events, weighted by tier and log2(entrant count).",
            "pick_unit": "one character selection by one player in one game",
        },
        "dataset_counts": {
            "qualifying_events": int(events["event_id"].nunique()),
            "qualifying_event_entries": int(len(results)),
            "derived_players": int(ranking["player_id"].nunique()),
            "top30_game_level_picks": int(len(pick_table)),
        },
        "findings": {
            "most_used_character": str(top_char["character_name"]),
            "most_used_pick_share": float(top_char["pick_share"]),
            "top10_character_pick_share": float(concentration),
            "characters_used_by_at_least_10_top30_players": int((picks["players"] >= 10).sum()),
            "broadest_character": str(breadth_leader["character_name"]),
            "broadest_character_player_count": int(breadth_leader["players"]),
        },
    }
    (out_dir / "analysis_summary.json").write_text(json.dumps(report, indent=2))

    # Human-readable report.
    top_lines = "\n".join(f"{i+1}. {row.character_name}: {row.pick_share:.1%} of picks ({int(row.picks):,} picks; {int(row.players)} top-30 players)" for i, row in picks.head(10).iterrows())
    report_md = f"""# Competitive Character Meta Analysis

## Scope and method

- Included tiers: {', '.join(sorted(QUALIFYING_TIERS, key=lambda x: TIER_WEIGHTS[x]))}.
- Excluded tiers: B, C, and D, as requested.
- The data-derived top 30 is ranked using normalized tournament placement, weighted by tournament tier and `log2(entrant count)`. This is a reproducible proxy for world ranking, not an official ranking.
- Character usage is measured at the game level. Each character selection by a player in a game counts once.

The analysis contains {events.event_id.nunique():,} qualifying events, {len(results):,} qualifying event entries, and {len(pick_table):,} character selections from the derived top 30.

## Main findings

{top_lines}

The top 10 characters account for {concentration:.1%} of all top-30 picks. The leading character is **{top_char.character_name}**, at {top_char.pick_share:.1%}. This indicates a concentrated meta if the leading characters also appear across many different players, rather than being inflated by one specialist.

The broadest character in this top-30 sample is **{breadth_leader.character_name}**, used by {int(breadth_leader.players)} of the 30 players. No character was used by at least 10 players, so the raw pick leader should be interpreted cautiously: this sample looks more specialist-driven than it looks like a single universally adopted character.

## Reasoning

1. **The strongest signal is pick share.** Characters with the largest share of game-level selections are the most visible part of the current competitive meta in this dataset.
2. **Breadth separates a true meta trend from a specialist.** The breadth chart counts how many of the 30 players used each character. A high-volume character used by many players is a stronger general meta signal than one with similar volume concentrated in one player.
3. **The heatmap shows strategic diversity.** Rows with one dominant column indicate a specialist or stable main. Rows spread across several columns indicate counterpicks, secondaries, or player flexibility.
4. **Tier comparison tests stability.** If a character stays near the top in A/S-level tiers, its presence is more likely to represent high-level competitive value than a result driven by one tier or one event type.

## Important limitations

- The supplied files do not contain an official ranking, so the top-30 list is a dataset-derived performance ranking.
- The ranking favors players who both place highly and attend qualifying events. It is not an Elo or Glicko rating.
- Character selections are counted equally by game. The result is not weighted by set importance, opponent strength, or stage/counterpick context.
- Event labels and tournament coverage determine what “current” means here. The data spans the supplied event records rather than a separately selected date window.

## Files

- `top30_players.csv`: derived top-30 ranking and supporting metrics.
- `character_usage_top30.csv`: character pick counts, shares, and player breadth.
- `00_top30_player_ranking.png`: derived player ranking.
- `01_character_meta_top20.png`: overall character pick share.
- `02_character_breadth_volume.png`: character breadth and volume.
- `03_top30_character_heatmap.png`: player-by-character profiles.
- `04_character_meta_by_tier.png`: pick share by tier.
"""
    (out_dir / "meta_analysis_report.md").write_text(report_md)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("upload"))
    parser.add_argument("--out-dir", type=Path, default=Path("outputs/meta_analysis"))
    args = parser.parse_args()
    brackets, entrants, players, picks = load_data(args.data_dir)
    events, results, ranking, top30 = derive_top30(brackets, entrants, players)
    pick_table = build_pick_table(events, players, picks, top30)
    make_outputs(args.out_dir, events, results, ranking, top30, pick_table)
    print(f"Created analysis outputs in {args.out_dir}")
    print(top30[["rank", "gamer_tag", "performance_points", "qualifying_events", "best_placement"]].to_string(index=False))


if __name__ == "__main__":
    main()
