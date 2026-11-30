# Competitive Character Meta Analysis

## Scope and method

- Included tiers: B+, A, A+, S, S+, P, SP.
- Excluded tiers: B, C, and D, as requested.
- The data-derived top 30 is ranked using normalized tournament placement, weighted by tournament tier and `log2(entrant count)`. This is a reproducible proxy for world ranking, not an official ranking.
- Character usage is measured at the game level. Each character selection by a player in a game counts once.

The analysis contains 70 qualifying events, 26,625 qualifying event entries, and 6,250 character selections from the derived top 30.

## Main findings

31. Ryu: 8.2% of picks (514 picks; 1 top-30 players)
35. Sonic: 6.8% of picks (425 picks; 4 top-30 players)
34. Snake: 6.1% of picks (381 picks; 1 top-30 players)
10. Ice Climbers: 6.0% of picks (378 picks; 2 top-30 players)
26. Pichu: 6.0% of picks (372 picks; 1 top-30 players)
24. Olimar: 5.8% of picks (364 picks; 1 top-30 players)
22. Mr. Game & Watch: 5.4% of picks (339 picks; 2 top-30 players)
6. Donkey Kong: 5.0% of picks (315 picks; 3 top-30 players)
41. Yoshi: 4.5% of picks (281 picks; 1 top-30 players)
32. Samus: 4.5% of picks (279 picks; 2 top-30 players)

The top 10 characters account for 58.4% of all top-30 picks. The leading character is **Ryu**, at 8.2%. This indicates a concentrated meta if the leading characters also appear across many different players, rather than being inflated by one specialist.

The broadest character in this top-30 sample is **Sonic**, used by 4 of the 30 players. No character was used by at least 10 players, so the raw pick leader should be interpreted cautiously: this sample looks more specialist-driven than it looks like a single universally adopted character.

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
