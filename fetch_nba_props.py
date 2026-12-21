"""
CourtEdge Pro — Daily NBA Slate & Player Props Generator
Sources:
  - ESPN Public Scoreboard API (daily matchups, tip-off times, spreads)
  - ESPN Public Injuries API (real-time injury status)
  - nba_api (official NBA Stats game logs for L10 + real H2H vs opponent)

Output:
  - props_data.json (consumed directly by index.html)
"""

import json
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple
# Accurate player watchlist (stars + high-value rotation/role players) with playstyle tags
WATCHLIST = [
    {"player": "Michael Porter Jr.", "espn_id": "4278104", "team": "NOP", "pos": "F", "category": "Threes", "stat_col": "FG3M", "trend_col": "FG3A", "line": 2.5, "playstyle": "Wing Catch & Shoot 3s"},
    {"player": "Mikal Bridges", "espn_id": "3147657", "team": "NYK", "pos": "F", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 14.5, "playstyle": "3-Level Wing Scorer"},
    {"player": "Andrew Nembhard", "espn_id": "4395712", "team": "IND", "pos": "G", "category": "Points", "stat_col": "PTS", "trend_col": "AST", "line": 13.5, "playstyle": "Catch & Shoot / Secondary Guard"},
    {"player": "Jamal Murray", "espn_id": "3936299", "team": "DEN", "pos": "G", "category": "Assists", "stat_col": "AST", "trend_col": "PTS", "line": 5.5, "playstyle": "PnR Ball Handler / Playmaker"},
    {"player": "Domantas Sabonis", "espn_id": "3155942", "team": "SAC", "pos": "C", "category": "Rebounds", "stat_col": "REB", "trend_col": "MIN", "line": 12.5, "playstyle": "Post Hub / Glass Cleaner"},
    {"player": "Bam Adebayo", "espn_id": "4066261", "team": "MIA", "pos": "C", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 19.5, "playstyle": "Interior / Paint Roll Man"},
    {"player": "Ja Morant", "espn_id": "4279888", "team": "POR", "pos": "G", "category": "Assists", "stat_col": "AST", "trend_col": "PTS", "line": 7.5, "playstyle": "Slasher / Paint Playmaker"},
    {"player": "Shai Gilgeous-Alexander", "espn_id": "4278073", "team": "OKC", "pos": "G", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 30.5, "playstyle": "Isolation / Mid-Range Scorer"},
    {"player": "Luka Doncic", "espn_id": "3945274", "team": "LAL", "pos": "G", "category": "Points", "trend_col": "PTS", "line": 28.5, "playstyle": "High-Usage PnR Scorer"},
    {"player": "Jayson Tatum", "espn_id": "4065648", "team": "BOS", "pos": "F", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 26.5, "playstyle": "3-Level Wing Scorer"},
    {"player": "Anthony Edwards", "espn_id": "4594268", "team": "MIN", "pos": "G", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 26.5, "playstyle": "Explosive Slasher / Pull-Up 3s"},
    {"player": "Giannis Antetokounmpo", "espn_id": "3032977", "team": "MIL", "pos": "F", "category": "Rebounds", "stat_col": "REB", "trend_col": "MIN", "line": 11.5, "playstyle": "Interior Force / Glass Cleaner"},
    # Rotation & role players (often where sportsbook lines are softer / slower to adjust)
    {"player": "Josh Hart", "espn_id": "3062679", "team": "NYK", "pos": "G", "category": "Rebounds", "stat_col": "REB", "trend_col": "MIN", "line": 7.5, "playstyle": "Connector / Crash Glass"},
    {"player": "Derrick White", "espn_id": "3078576", "team": "BOS", "pos": "G", "category": "Threes", "stat_col": "FG3M", "trend_col": "FG3A", "line": 2.5, "playstyle": "Combo Guard / Catch & Shoot 3s"},
    {"player": "Alex Caruso", "espn_id": "3113241", "team": "OKC", "pos": "G", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 7.5, "playstyle": "3-and-D / Transition"},
    {"player": "Naz Reid", "espn_id": "4396907", "team": "MIN", "pos": "C", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 13.5, "playstyle": "Stretch Big / Floor Spacer"},
    {"player": "Brook Lopez", "espn_id": "3448", "team": "MIL", "pos": "C", "category": "Rebounds", "stat_col": "REB", "trend_col": "MIN", "line": 5.5, "playstyle": "Drop Big / Box-Out"},
    {"player": "Austin Reaves", "espn_id": "4066457", "team": "LAL", "pos": "G", "category": "Assists", "stat_col": "AST", "trend_col": "PTS", "line": 5.5, "playstyle": "Secondary Playmaker / PnR"},
    {"player": "Christian Braun", "espn_id": "4431736", "team": "DEN", "pos": "G", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 11.5, "playstyle": "Cutter / Transition Finisher"},
    {"player": "Norman Powell", "espn_id": "2594922", "team": "LAC", "pos": "G", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 18.5, "playstyle": "Microwave Scorer / Pull-Up"},
    {"player": "Trey Murphy III", "espn_id": "4397002", "team": "NOP", "pos": "F", "category": "Threes", "stat_col": "FG3M", "trend_col": "FG3A", "line": 2.5, "playstyle": "High-Volume Wing 3s"},
    {"player": "Tyler Herro", "espn_id": "4395725", "team": "MIA", "pos": "G", "category": "Assists", "stat_col": "AST", "trend_col": "PTS", "line": 4.5, "playstyle": "PnR Creator / Secondary AST"},
    {"player": "Jalen Suggs", "espn_id": "4432166", "team": "ORL", "pos": "G", "category": "Assists", "stat_col": "AST", "trend_col": "PTS", "line": 3.5, "playstyle": " downhill Guard / Drive-and-Kick"},
    {"player": "Santi Aldama", "espn_id": "4432174", "team": "MEM", "pos": "F", "category": "Rebounds", "stat_col": "REB", "trend_col": "MIN", "line": 6.5, "playstyle": "Versatile Forward / Glass"},
]

# Positional Defense vs Position (DvP) rankings (#1=toughest, #30=easiest)
TEAM_DVP: Dict[str, Dict[str, int]] = {
    "ATL": {"G": 25, "F": 20, "C": 22}, "BOS": {"G": 4, "F": 5, "C": 9},
    "BKN": {"G": 24, "F": 23, "C": 24}, "CHA": {"G": 26, "F": 25, "C": 27},
    "CHI": {"G": 21, "F": 25, "C": 30}, "CLE": {"G": 8, "F": 7, "C": 1},
    "DAL": {"G": 15, "F": 12, "C": 13}, "DEN": {"G": 16, "F": 16, "C": 15},
    "DET": {"G": 20, "F": 21, "C": 18}, "GSW": {"G": 12, "F": 14, "C": 21},
    "HOU": {"G": 7, "F": 8, "C": 7}, "IND": {"G": 29, "F": 25, "C": 25},
    "LAC": {"G": 21, "F": 15, "C": 11}, "LAL": {"G": 26, "F": 21, "C": 19},
    "MEM": {"G": 11, "F": 10, "C": 6}, "MIA": {"G": 9, "F": 8, "C": 12},
    "MIL": {"G": 16, "F": 13, "C": 10}, "MIN": {"G": 5, "F": 4, "C": 2},
    "NOP": {"G": 22, "F": 23, "C": 28}, "NYK": {"G": 10, "F": 12, "C": 14},
    "OKC": {"G": 2, "F": 5, "C": 5}, "ORL": {"G": 4, "F": 3, "C": 4},
    "PHI": {"G": 14, "F": 18, "C": 16}, "PHX": {"G": 18, "F": 17, "C": 23},
    "POR": {"G": 22, "F": 28, "C": 29}, "SAC": {"G": 14, "F": 19, "C": 17},
    "SAS": {"G": 21, "F": 22, "C": 8}, "TOR": {"G": 18, "F": 22, "C": 20},
    "UTA": {"G": 30, "F": 29, "C": 27}, "WAS": {"G": 28, "F": 27, "C": 26},
}


def fetch_json(url: str, timeout: int = 15) -> Optional[Dict[str, Any]]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CourtEdgePro/1.0",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as exc:
        print(f"[WARN] HTTP fetch failed for {url}: {exc}")
        return None


def get_espn_scoreboard(date_espn: str) -> List[Dict[str, Any]]:
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={date_espn}"
    data = fetch_json(url)
    if not data:
        return []

    games: List[Dict[str, Any]] = []
    for event in data.get("events", []):
        comps = event.get("competitions", [])
        if not comps:
            continue
        comp = comps[0]
        competitors = comp.get("competitors", [])
        home = next((c for c in competitors if c.get("homeAway") == "home"), None)
        away = next((c for c in competitors if c.get("homeAway") == "away"), None)
        if not home or not away:
            continue

        home_abbr = home.get("team", {}).get("abbreviation", "TBD")
        away_abbr = away.get("team", {}).get("abbreviation", "TBD")

        spread = 0.0
        odds_list = comp.get("odds", [])
        if odds_list and isinstance(odds_list[0].get("spread"), (int, float)):
            spread = float(odds_list[0]["spread"])

        games.append({
            "game": f"{away_abbr} @ {home_abbr}",
            "away": away_abbr,
            "home": home_abbr,
            "spread": spread,
        })
    return games


def get_espn_injuries() -> Dict[str, str]:
    url = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"
    data = fetch_json(url)
    if not data:
        return {}

    injuries: Dict[str, str] = {}
    for team_block in data.get("injuries", []):
        for item in team_block.get("injuries", []):
            athlete = item.get("athlete", {})
            name = str(athlete.get("displayName", "")).strip().lower()
            status = str(item.get("status", "Questionable")).strip()
            if name:
                injuries[name] = status
    return injuries


def fetch_espn_gamelog(
    espn_id: str,
    stat_col: str,
    trend_col: str,
    opp_abbr: str,
    line: float,
) -> Optional[Dict[str, Any]]:
    """
    Fast, GitHub-Actions-friendly game log fetcher using ESPN's public athlete gamelog API.
    Never blocks cloud IPs like stats.nba.com does.
    """
    url = f"https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{espn_id}/gamelog"
    data = fetch_json(url, timeout=15)
    if not data:
        return None

    labels = data.get("labels", [])
    events_map = data.get("events", {})
    season_types = data.get("seasonTypes", [])
    if not labels or not season_types:
        return None

    # Map internal stat keys to ESPN gamelog column labels
    col_map = {
        "MIN": "MIN",
        "PTS": "PTS",
        "AST": "AST",
        "REB": "REB",
        "FGA": "FG",
        "FG3M": "3PT",
        "FG3A": "3PT",
    }

    def parse_val(row_stats: List[str], key: str) -> float:
        lbl = col_map.get(key, key)
        if lbl not in labels:
            return 0.0
        raw = str(row_stats[labels.index(lbl)])
        if "-" in raw:
            parts = raw.split("-")
            try:
                return float(parts[0]) if key in ("FG3M",) else float(parts[1])
            except ValueError:
                return 0.0
        try:
            return float(raw)
        except ValueError:
            return 0.0

    # Collect regular-season game rows (newest first)
    all_rows = []
    for st in season_types:
        for cat in st.get("categories", []):
            for ev in cat.get("events", []):
                ev_id = str(ev.get("eventId", ""))
                row_stats = ev.get("stats", [])
                ev_info = events_map.get(ev_id, {})
                date_str = str(ev_info.get("gameDate", ""))[:10]
                opp = ev_info.get("opponent", {}).get("abbreviation", "OPP")
                if row_stats:
                    all_rows.append((date_str, opp, row_stats))

    if not all_rows:
        return None

    # Last 10 games (oldest -> newest for chart readability)
    last_10 = all_rows[:10][::-1]
    h2h_rows = [r for r in all_rows if r[1].upper() == opp_abbr.upper()]
    h2h_vals = [int(round(parse_val(r[2], stat_col))) for r in h2h_rows]
    h2h_hits = sum(1 for v in h2h_vals if v > line)
    h2h_avg = round(sum(h2h_vals) / len(h2h_vals), 1) if h2h_vals else None

    game_log = [int(round(parse_val(r[2], stat_col))) for r in last_10]
    trend_line = [round(parse_val(r[2], trend_col), 1) for r in last_10]
    dates = [r[0][5:] if len(r[0]) >= 10 else r[0] for r in last_10]
    opps = [r[1] for r in last_10]

    def avg_col(key: str) -> float:
        vals = [parse_val(r[2], key) for r in last_10]
        return round(sum(vals) / len(vals), 1) if vals else 0.0

    return {
        "gameLog": game_log,
        "trendLine": trend_line,
        "dates": dates,
        "opps": opps,
        "projMins": avg_col("MIN"),
        "ptsAvg": f"{avg_col('PTS'):.1f}",
        "astAvg": f"{avg_col('AST'):.1f}",
        "rebAvg": f"{avg_col('REB'):.1f}",
        "fg3mAvg": f"{avg_col('FG3M'):.1f}",
        "fg3aAvg": f"{avg_col('FG3A'):.1f}",
        "h2hVals": h2h_vals,
        "h2hHits": h2h_hits,
        "h2hTotal": len(h2h_vals),
        "h2hAvg": h2h_avg,
    }


def fetch_player_logs(
    player_name: str,
    stat_col: str,
    trend_col: str,
    opp_abbr: str,
    line: float,
    espn_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    # Primary: ESPN public API (fast, works on GitHub Actions)
    if espn_id:
        espn_data = fetch_espn_gamelog(espn_id, stat_col, trend_col, opp_abbr, line)
        if espn_data:
            print(f"[OK] ESPN gamelog loaded for {player_name} ({len(espn_data['gameLog'])} games)")
            return espn_data

    # Fallback: nba_api (useful when running locally)
    if not HAS_NBA_API:
        return None

    matches = nba_players.find_players_by_full_name(player_name)
    if not matches:
        return None

    player_id = matches[0]["id"]
    time.sleep(0.8)

    try:
        gamelog = playergamelog.PlayerGameLog(player_id=player_id, timeout=20)
        full_df = gamelog.get_data_frames()[0]
        if full_df.empty:
            return None

        # Last 10 games (oldest -> newest for chart readability)
        df = full_df.head(10).iloc[::-1]

        # Real Head-to-Head games vs tonight's opponent this season
        h2h_df = full_df[full_df["MATCHUP"].str.endswith(opp_abbr)]
        h2h_vals = [int(v) for v in h2h_df[stat_col].tolist()] if not h2h_df.empty else []
        h2h_hits = sum(1 for v in h2h_vals if v > line)
        h2h_avg = round(sum(h2h_vals) / len(h2h_vals), 1) if h2h_vals else None

        return {
            "gameLog": [int(v) for v in df[stat_col].tolist()],
            "trendLine": [round(float(v), 1) for v in df[trend_col].tolist()],
            "dates": [str(d)[:6] for d in df["GAME_DATE"].tolist()],
            "opps": [str(m).split()[-1] for m in df["MATCHUP"].tolist()],
            "projMins": round(float(df["MIN"].mean()), 1),
            "ptsAvg": f"{df['PTS'].mean():.1f}",
            "astAvg": f"{df['AST'].mean():.1f}",
            "rebAvg": f"{df['REB'].mean():.1f}",
            "fg3mAvg": f"{df['FG3M'].mean():.1f}",
            "fg3aAvg": f"{df['FG3A'].mean():.1f}",
            "h2hVals": h2h_vals,
            "h2hHits": h2h_hits,
            "h2hTotal": len(h2h_vals),
            "h2hAvg": h2h_avg,
        }
    except Exception as exc:
        print(f"[WARN] nba_api failed for {player_name}: {exc}")
        return None


def compute_composite_model(
    hit_rate_pct: float,
    h2h_hits: int,
    h2h_total: int,
    dvp_rank: int,
    spread: float,
    proj_mins: float,
    odds: float = DEFAULT_ODDS,
) -> Tuple[float, str, int, str, float]:
    """
    Weighted probability, rating & EV model:
      50% L10 Hit Rate
      20% H2H Hit Rate vs tonight's opponent (falls back to L10 if no H2H yet)
      20% Opponent DvP / Playstyle Rank (#1=tough, #30=smash)
      10% Minutes & Blowout Spread Factor
    Also returns recommended side ('Over', 'Under', 'Pass') and edge vs implied odds.
    """
    h2h_pct = (h2h_hits / h2h_total) * 100.0 if h2h_total > 0 else hit_rate_pct
    dvp_pct = (dvp_rank / 30.0) * 100.0
    mins_factor = 70.0 if proj_mins >= 32 else 55.0 if proj_mins >= 26 else 35.0
    blowout_penalty = 8.0 if abs(spread) > 10 else 0.0

    composite = (0.50 * hit_rate_pct) + (0.20 * h2h_pct) + (0.20 * dvp_pct) + (0.10 * mins_factor) - blowout_penalty
    model_likelihood = int(round(max(25, min(88, composite))))

    implied_prob = (100.0 / odds) if odds > 1.0 else 52.4
    over_edge = round(model_likelihood - implied_prob, 1)
    under_likelihood = 100 - model_likelihood
    under_edge = round(under_likelihood - implied_prob, 1)

    if over_edge >= 5.0 and abs(spread) <= 10 and proj_mins >= 25:
        side = "Over"
        best_edge = over_edge
    elif under_edge >= 5.0 and proj_mins >= 25:
        side = "Under"
        best_edge = under_edge
    else:
        side = "Pass"
        best_edge = max(over_edge, under_edge)

    raw_rating = 4.5 + (model_likelihood / 100.0) * 5.2
    rating = round(max(5.0, min(9.8, raw_rating)), 1)

    if rating >= 9.0:
        grade = "A+"
    elif rating >= 8.5:
        grade = "A"
    elif rating >= 8.0:
        grade = "A-"
    elif rating >= 7.5:
        grade = "B+"
    elif rating >= 7.0:
        grade = "B"
    else:
        grade = "C"

    return rating, grade, model_likelihood, side, best_edge
        matched_game = next(
            (g for g in games if team in (g["home"], g["away"])),
            {"game": f"{team} (Check Slate)", "away": team, "home": "TBD", "spread": 0.0},
        )
        opp = matched_game["away"] if matched_game["home"] == team else matched_game["home"]
        spread = matched_game["spread"]

        logs = fetch_player_logs(
            name, item["stat_col"], item["trend_col"], opp, item["line"], item.get("espn_id")
        )
        if not logs:
            continue

        hits = sum(1 for v in logs["gameLog"] if v > item["line"])
        total = len(logs["gameLog"])
        hit_rate_pct = round((hits / total) * 100.0, 1) if total else 0.0

        dvp_rank = TEAM_DVP.get(opp, {}).get(item["pos"], 15)
        blowout_level = "high" if abs(spread) > 10 else "low"
        blowout_risk = "High Blowout Risk" if blowout_level == "high" else "Low Blowout Risk"

        rating, grade, model_likelihood, side, best_edge = compute_composite_model(
            hit_rate_pct, logs["h2hHits"], logs["h2hTotal"], dvp_rank, spread, logs["projMins"], DEFAULT_ODDS
        )
        initials = "".join(part[0] for part in name.split()[:2]).upper()
        h2h_note = (
            f"H2H vs {opp}: {logs['h2hHits']}/{logs['h2hTotal']} (avg {logs['h2hAvg']})"
            if logs["h2hTotal"] > 0
            else f"No H2H games vs {opp} yet this season"
        )
        market_label = f"{side} {item['line']} {item['category']}" if side != "Pass" else f"PASS • {item['line']} {item['category']}"

        results.append({
            "id": idx,
            "date": date_iso,
            "game": matched_game["game"],
            "player": name,
            "initials": initials,
            "pos": item["pos"],
            "team": team,
            "opp": opp,
            "category": item["category"],
            "side": side,
            "edgePct": best_edge,
            "market": market_label,
            "line": item["line"],
            "odds": DEFAULT_ODDS,
            "modelLikelihood": model_likelihood,
            "rating": rating,
            "grade": grade,
            "hitRatePct": hit_rate_pct,
            "hitRateFrac": f"{hits}/{total}",
            "projMins": logs["projMins"],
            "spread": spread,
            "blowoutRisk": blowout_risk,
            "blowoutLevel": blowout_level,
            "injury": injury_status,
            "dvpRank": dvp_rank,
            "dvpLabel": f"#{dvp_rank} vs {item['pos']} ({item['playstyle']})",
            "filterTags": [
                f"Auto-Synced {now_pht.strftime('%b %d PHT')}",
                f"Spread: {spread}",
                h2h_note,
            ],
            "stats": [
                {"label": "PTS", "val": logs["ptsAvg"], "delta": "L10", "pos": True},
                {"label": "AST", "val": logs["astAvg"], "delta": "L10", "pos": True},
                {"label": "REB", "val": logs["rebAvg"], "delta": "L10", "pos": True},
                {"label": "3PM", "val": logs["fg3mAvg"], "delta": "L10", "pos": True, "highlight": item["category"] == "Threes"},
                {"label": "MINS", "val": str(logs["projMins"]), "delta": "L10", "pos": True},
                {"label": "3PA", "val": logs["fg3aAvg"], "delta": "L10", "pos": True},
            ],
            "trendLabel": f"{item['trend_col']} [LAST {total} REAL GAMES]",
            "gameLog": logs["gameLog"],
            "trendLine": logs["trendLine"],
            "dates": logs["dates"],
            "opps": logs["opps"],
            "analysis": (
                f"Live NBA Stats & ESPN composite model ({now_pht.strftime('%Y-%m-%d %H:%M PHT')}). "
                f"{name} ({item['playstyle']}) faces {opp} (#{dvp_rank} vs {item['pos']}). "
                f"L{total} hit rate: {hits}/{total} ({hit_rate_pct}%). {h2h_note}."
            ),
            "bullets": [
                f"Real L{total} hit rate (nba_api): {hits}/{total} ({hit_rate_pct}%).",
                f"Playstyle matchup: {item['playstyle']} vs {opp} (#{dvp_rank} DvP).",
                f"{h2h_note}.",
                f"Injury status (ESPN): {injury_status}.",
            ],
        })

    return results


def main() -> None:
    props = build_daily_props()
    if props:
        with open("props_data.json", "w", encoding="utf-8") as f:
            json.dump(props, f, indent=2)
        print(f"[SUCCESS] Wrote {len(props)} real props to props_data.json")
    else:
        print("[WARN] No props generated.")


if __name__ == "__main__":
    main()
