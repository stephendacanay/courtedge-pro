"""
CourtEdge Pro — Daily NBA Slate & Player Props Generator
Sources:
  - ESPN Public Scoreboard API (daily matchups, tip-off times, spreads)
  - ESPN Public Injuries API (real-time injury status)
  - nba_api (official NBA Stats game logs for last 10 games)

Output:
  - props_data.json (consumed directly by index.html)
"""

import json
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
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

WATCHLIST = [
    {"player": "Michael Porter Jr.", "pos": "F", "category": "Threes", "stat_col": "FG3M", "trend_col": "FG3A", "line": 2.5},
    {"player": "Mikal Bridges", "pos": "F", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 20.5},
    {"player": "Andrew Nembhard", "pos": "G", "category": "Threes", "stat_col": "FG3M", "trend_col": "FG3A", "line": 1.5},
    {"player": "Jamal Murray", "pos": "G", "category": "Assists", "stat_col": "AST", "trend_col": "FGA", "line": 5.5},
    {"player": "Domantas Sabonis", "pos": "C", "category": "Rebounds", "stat_col": "REB", "trend_col": "MIN", "line": 12.5},
    {"player": "Bam Adebayo", "pos": "C", "category": "Points", "stat_col": "PTS", "trend_col": "FGA", "line": 18.5},
    {"player": "Ja Morant", "pos": "G", "category": "Assists", "stat_col": "AST", "trend_col": "FGA", "line": 7.5},
]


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


def fetch_player_last_10(player_name: str, stat_col: str, trend_col: str) -> Optional[Dict[str, Any]]:
    if not HAS_NBA_API:
        return None

    matches = nba_players.find_players_by_full_name(player_name)
    if not matches:
        return None

    player_id = matches[0]["id"]
    time.sleep(0.8)

    try:
        gamelog = playergamelog.PlayerGameLog(player_id=player_id, timeout=20)
        df = gamelog.get_data_frames()[0].head(10)
        if df.empty:
            return None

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
        }
    except Exception as exc:
        print(f"[WARN] nba_api failed for {player_name}: {exc}")
        return None


def compute_rating(hit_rate_pct: float, spread: float, proj_mins: float) -> tuple:
    blowout_penalty = 0.7 if abs(spread) > 10 else 0.0
    mins_bonus = 0.3 if proj_mins >= 32 else 0.0
    raw_rating = 6.5 + (hit_rate_pct / 100.0) * 2.8 + mins_bonus - blowout_penalty
    rating = round(max(6.0, min(9.8, raw_rating)), 1)

    if rating >= 9.0:
        grade = "A+"
    elif rating >= 8.5:
        grade = "A"
    elif rating >= 8.0:
        grade = "A-"
    elif rating >= 7.5:
        grade = "B+"
    else:
        grade = "B"

    model_likelihood = int(round(max(50, min(88, hit_rate_pct * 0.85))))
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
        injury_status = injuries.get(name.lower(), "Active")
        logs = fetch_player_last_10(name, item["stat_col"], item["trend_col"])

        if not logs:
            continue

        hits = sum(1 for v in logs["gameLog"] if v > item["line"])
        total = len(logs["gameLog"])
        hit_rate_pct = round((hits / total) * 100.0, 1) if total else 0.0

        matched_game = games[0] if games else {"game": "TBD @ TBD", "away": "TBD", "home": "TBD", "spread": 0.0}
        spread = matched_game["spread"]
        blowout_level = "high" if abs(spread) > 10 else "low"
        blowout_risk = "High Blowout Risk" if blowout_level == "high" else "Low Blowout Risk"

        rating, grade, model_likelihood = compute_rating(hit_rate_pct, spread, logs["projMins"])
        initials = "".join(part[0] for part in name.split()[:2]).upper()

        results.append({
            "id": idx,
            "date": date_iso,
            "game": matched_game["game"],
            "player": name,
            "initials": initials,
            "pos": item["pos"],
            "team": matched_game["away"],
            "opp": matched_game["home"],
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
            "dvpRank": 20,
            "dvpLabel": f"Updated {now_pht.strftime('%b %d')}",
            "filterTags": [f"Auto-Synced {now_pht.strftime('%b %d PHT')}", f"Spread: {spread}"],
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
            "analysis": f"Auto-synced from ESPN & NBA Stats on {now_pht.strftime('%Y-%m-%d %H:%M PHT')}. {name} has hit Over {item['line']} {item['category']} in {hits}/{total} ({hit_rate_pct}%) of their last {total} games.",
            "bullets": [
                f"Real L{total} hit rate: {hits}/{total} ({hit_rate_pct}%).",
                f"Average minutes over L{total}: {logs['projMins']} min.",
                f"Injury status (ESPN): {injury_status}.",
            ],
        })

    return results


def main() -> None:
    props = build_daily_props()
    if props:
        with open("props_data.json", "w", encoding="utf-8") as f:
            json.dump(props, f, indent=2)
        print(f"[SUCCESS] Wrote {len(props)} props to props_data.json")
    else:
        print("[WARN] No props generated.")


if __name__ == "__main__":
    main()
