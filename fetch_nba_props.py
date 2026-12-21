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
import urllib.request
import urllib.error

try:
    from nba_api.stats.endpoints import playergamelog
    from nba_api.stats.static import players as nba_players
    HAS_NBA_API = True
except ImportError:
    HAS_NBA_API = False

PHT = timezone(timedelta(hours=8))
DEFAULT_ODDS = 1.91

# Accurate player watchlist with playstyle tags for matchup modeling
WATCHLIST = [
    {"player": "Michael Porter Jr.", "team": "NOP", "pos": "F", "category": "Threes", "stat_col": "FG3M", "trend_col": "FG3A", "line": 2.5, "playstyle": "Wing Catch & Shoot 3s"},
    {"player": "Mikal Bridges", "team": "NYK", "pos": "F", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 14.5, "playstyle": "3-Level Wing Scorer"},
    {"player": "Andrew Nembhard", "team": "IND", "pos": "G", "category": "Points", "stat_col": "PTS", "trend_col": "AST", "line": 13.5, "playstyle": "Catch & Shoot / Secondary Guard"},
    {"player": "Jamal Murray", "team": "DEN", "pos": "G", "category": "Assists", "stat_col": "AST", "trend_col": "PTS", "line": 5.5, "playstyle": "PnR Ball Handler / Playmaker"},
    {"player": "Domantas Sabonis", "team": "SAC", "pos": "C", "category": "Rebounds", "stat_col": "REB", "trend_col": "MIN", "line": 12.5, "playstyle": "Post Hub / Glass Cleaner"},
    {"player": "Bam Adebayo", "team": "MIA", "pos": "C", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 19.5, "playstyle": "Interior / Paint Roll Man"},
    {"player": "Ja Morant", "team": "POR", "pos": "G", "category": "Assists", "stat_col": "AST", "trend_col": "PTS", "line": 7.5, "playstyle": "Slasher / Paint Playmaker"},
]

# Positional / playstyle DvP baseline ranks (#1 toughest, #30 easiest)
TEAM_DVP = {
    "ATL": {"G": 25, "F": 20, "C": 22}, "BOS": {"G": 4, "F": 3, "C": 9},
    "BKN": {"G": 24, "F": 23, "C": 24}, "CHA": {"G": 26, "F": 25, "C": 27},
    "CHI": {"G": 21, "F": 25, "C": 30}, "CLE": {"G": 8, "F": 7, "C": 1},
    "DAL": {"G": 15, "F": 12, "C": 13}, "DEN": {"G": 16, "F": 16, "C": 15},
    "DET": {"G": 20, "F": 21, "C": 18}, "GSW": {"G": 12, "F": 14, "C": 21},
    "HOU": {"G": 7, "F": 8, "C": 7},   "IND": {"G": 29, "F": 25, "C": 25},
    "LAC": {"G": 21, "F": 15, "C": 11}, "LAL": {"G": 26, "F": 21, "C": 19},
    "MEM": {"G": 11, "F": 10, "C": 6},  "MIA": {"G": 9, "F": 8, "C": 12},
    "MIL": {"G": 16, "F": 13, "C": 10}, "MIN": {"G": 5, "F": 4, "C": 2},
    "NOP": {"G": 22, "F": 24, "C": 28}, "NYK": {"G": 10, "F": 12, "C": 14},
    "OKC": {"G": 2, "F": 5, "C": 5},   "ORL": {"G": 4, "F": 3, "C": 4},
    "PHI": {"G": 14, "F": 18, "C": 16}, "PHX": {"G": 18, "F": 17, "C": 23},
    "POR": {"G": 21, "F": 28, "C": 29}, "SAC": {"G": 14, "F": 19, "C": 17},
    "SAS": {"G": 21, "F": 22, "C": 8},  "TOR": {"G": 18, "F": 22, "C": 20},
    "UTA": {"G": 30, "F": 29, "C": 27}, "WAS": {"G": 28, "F": 27, "C": 26},
}


def fetch_json(url: str, timeout: int = 15) -> Optional[Dict[str, Any]]:
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; CourtEdgePro/1.0)"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as exc:
        print(f"[WARN] Failed to fetch {url}: {exc}")
        return None


def get_espn_scoreboard(date_yyyymmdd: str) -> List[Dict[str, Any]]:
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={date_yyyymmdd}"
    data = fetch_json(url)
    if not data:
        return []

    games = []
    for event in data.get("events", []):
        comp = (event.get("competitions") or [{}])[0]
        competitors = comp.get("competitors", [])
        if len(competitors) < 2:
            continue

        home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
        away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])

        home_abbr = home.get("team", {}).get("abbreviation", "HOM")
        away_abbr = away.get("team", {}).get("abbreviation", "AWY")

        spread_val = 0.0
        odds_list = comp.get("odds") or []
        if odds_list:
            spread_raw = odds_list[0].get("spread")
            if spread_raw is not None:
                try:
                    spread_val = float(spread_raw)
                except ValueError:
                    spread_val = 0.0

        games.append({
            "game": f"{away_abbr} @ {home_abbr}",
            "home": home_abbr,
            "away": away_abbr,
            "spread": spread_val,
            "venue": comp.get("venue", {}).get("fullName", "TBD"),
        })
    return games


def get_espn_injuries() -> Dict[str, str]:
    url = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"
    data = fetch_json(url)
    if not data:
        return {}

    injuries: Dict[str, str] = {}
    for team_entry in data.get("injuries", []):
        for item in team_entry.get("injuries", []):
            athlete = item.get("athlete", {})
            name = athlete.get("displayName", "")
            status = item.get("status", "Active")
            if name:
                injuries[name.lower()] = status
    return injuries


def fetch_player_logs(
    player_name: str,
    stat_col: str,
    trend_col: str,
    opp_abbr: str,
    line: float,
) -> Optional[Dict[str, Any]]:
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
) -> Tuple[float, str, int]:
    """
    Weighted probability & rating model:
      50% L10 Hit Rate
      20% H2H Hit Rate vs tonight's opponent (falls back to L10 if no H2H yet)
      20% Opponent DvP / Playstyle Rank (#1=tough, #30=smash)
      10% Minutes & Blowout Spread Factor
    """
    h2h_pct = (h2h_hits / h2h_total) * 100.0 if h2h_total > 0 else hit_rate_pct
    dvp_pct = (dvp_rank / 30.0) * 100.0
    mins_factor = 70.0 if proj_mins >= 32 else 50.0 if proj_mins >= 26 else 35.0
    blowout_penalty = 8.0 if abs(spread) > 10 else 0.0

    composite = (0.50 * hit_rate_pct) + (0.20 * h2h_pct) + (0.20 * dvp_pct) + (0.10 * mins_factor) - blowout_penalty
    model_likelihood = int(round(max(25, min(88, composite))))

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

    return rating, grade, model_likelihood


def build_daily_props() -> List[Dict[str, Any]]:
    now_pht = datetime.now(PHT)
    date_iso = now_pht.strftime("%Y-%m-%d")
    date_espn = now_pht.strftime("%Y%m%d")

    games = get_espn_scoreboard(date_espn)
    injuries = get_espn_injuries()

    results: List[Dict[str, Any]] = []
    for idx, item in enumerate(WATCHLIST, start=1):
        name = item["player"]
        team = item["team"]
        injury_status = injuries.get(name.lower(), "Active")

        # Match player to their ACTUAL game on today's slate
        matched_game = next(
            (g for g in games if team in (g["home"], g["away"])),
            {"game": f"{team} (Check Slate)", "away": team, "home": "TBD", "spread": 0.0},
        )
        opp = matched_game["away"] if matched_game["home"] == team else matched_game["home"]
        spread = matched_game["spread"]

        logs = fetch_player_logs(name, item["stat_col"], item["trend_col"], opp, item["line"])
        if not logs:
            continue

        hits = sum(1 for v in logs["gameLog"] if v > item["line"])
        total = len(logs["gameLog"])
        hit_rate_pct = round((hits / total) * 100.0, 1) if total else 0.0

        dvp_rank = TEAM_DVP.get(opp, {}).get(item["pos"], 15)
        blowout_level = "high" if abs(spread) > 10 else "low"
        blowout_risk = "High Blowout Risk" if blowout_level == "high" else "Low Blowout Risk"

        rating, grade, model_likelihood = compute_composite_model(
            hit_rate_pct, logs["h2hHits"], logs["h2hTotal"], dvp_rank, spread, logs["projMins"]
        )
        initials = "".join(part[0] for part in name.split()[:2]).upper()
        h2h_note = (
            f"H2H vs {opp}: {logs['h2hHits']}/{logs['h2hTotal']} (avg {logs['h2hAvg']})"
            if logs["h2hTotal"] > 0
            else f"No H2H games vs {opp} yet this season"
        )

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
            "market": f"Over {item['line']} {item['category']}",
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
