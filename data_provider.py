import threading
import os
import json
import requests
import re
import time
import unicodedata
from datetime import datetime, timezone, timedelta
import importlib
try:
    import config
except ImportError:
    config = None

def get_config():
    global config
    try:
        if config is not None:
            importlib.reload(config)
        else:
            import config
    except Exception:
        config = None
    return config

_TEAM_LOGOS = {}
_TEAM_LOGOS_NORM = {}

def load_team_logos():
    global _TEAM_LOGOS, _TEAM_LOGOS_NORM
    if _TEAM_LOGOS:
        return _TEAM_LOGOS, _TEAM_LOGOS_NORM
    base_dir = os.path.dirname(os.path.abspath(__file__))
    fpath = os.path.join(base_dir, "data", "team_logos.json")
    if os.path.exists(fpath):
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
                _TEAM_LOGOS = data.get("logos", {})
                _TEAM_LOGOS_NORM = data.get("normalized", {})
        except Exception:
            pass
    return _TEAM_LOGOS, _TEAM_LOGOS_NORM

_NHL_ABBR_LOGOS = {
    "anaheim ducks": "ana", "boston bruins": "bos", "buffalo sabres": "buf", "calgary flames": "cgy",
    "carolina hurricanes": "car", "chicago blackhawks": "chi", "colorado avalanche": "col",
    "columbus blue jackets": "cbj", "dallas stars": "dal", "detroit red wings": "det",
    "edmonton oilers": "edm", "florida panthers": "fla", "los angeles kings": "la",
    "minnesota wild": "min", "montreal canadiens": "mtl", "nashville predators": "nsh",
    "new jersey devils": "nj", "new york islanders": "nyi", "new york rangers": "nyr",
    "ottawa senators": "ott", "philadelphia flyers": "phi", "pittsburgh penguins": "pit",
    "san jose sharks": "sj", "seattle kraken": "sea", "st. louis blues": "stl",
    "tampa bay lightning": "tb", "toronto maple leafs": "tor", "utah mammoth": "utah",
    "utah hockey club": "utah", "vancouver canucks": "van", "vegas golden knights": "vgk",
    "washington capitals": "wsh", "winnipeg jets": "wpg",
}


from functools import lru_cache


@lru_cache(maxsize=4096)
def get_team_logo(team_name, sport="football", team_id=None):
    if team_id:
        return f"https://images.fotmob.com/image_resources/logo/teamlogo/{team_id}.png"
    if not team_name:
        return ""
    norm = unicodedata.normalize("NFKD", str(team_name)).encode("ASCII", "ignore").decode("utf-8").lower().strip()
    if sport == "nhl" or any(k in norm or norm in k for k in _NHL_ABBR_LOGOS):
        for k, abbr in _NHL_ABBR_LOGOS.items():
            if k in norm or norm in k:
                return f"https://a.espncdn.com/i/teamlogos/nhl/500/{abbr}.png"
    logos, norm_logos = load_team_logos()
    if team_name in logos:
        return logos[team_name]
    if norm in norm_logos:
        return norm_logos[norm]
    # Búsqueda parcial o insensible
    for k, v in norm_logos.items():
        if k and (k in norm or norm in k):
            return v
    return ""

def enrich_h2h_with_logos(h2h_data, home_team=None, away_team=None, home_logo="", away_logo=""):
    if not isinstance(h2h_data, dict):
        return h2h_data
    
    for sub_match in h2h_data.get("home_last_5", []):
        m_home = sub_match.get("match_home")
        m_away = sub_match.get("match_away")
        if not m_home and sub_match.get("venue") == "Local":
            m_home = home_team
            m_away = sub_match.get("opponent")
        elif not m_home and sub_match.get("venue") == "Visitante":
            m_home = sub_match.get("opponent")
            m_away = home_team
        
        if not sub_match.get("home_logo"):
            sub_match["home_logo"] = home_logo if (m_home == home_team and home_logo) else get_team_logo(m_home)
        if not sub_match.get("away_logo"):
            sub_match["away_logo"] = away_logo if (m_away == away_team and away_logo) else get_team_logo(m_away)

    for sub_match in h2h_data.get("away_last_5", []):
        m_home = sub_match.get("match_home")
        m_away = sub_match.get("match_away")
        if not m_home and sub_match.get("venue") == "Local":
            m_home = away_team
            m_away = sub_match.get("opponent")
        elif not m_home and sub_match.get("venue") == "Visitante":
            m_home = sub_match.get("opponent")
            m_away = away_team

        if not sub_match.get("home_logo"):
            sub_match["home_logo"] = home_logo if (m_home == home_team and home_logo) else get_team_logo(m_home)
        if not sub_match.get("away_logo"):
            sub_match["away_logo"] = away_logo if (m_away == away_team and away_logo) else get_team_logo(m_away)

    for d in h2h_data.get("head_to_head", []):
        m_home = d.get("match_home") or d.get("home_team") or home_team
        m_away = d.get("match_away") or d.get("away_team") or away_team
        if not d.get("home_logo"):
            d["home_logo"] = home_logo if (m_home == home_team and home_logo) else get_team_logo(m_home)
        if not d.get("away_logo"):
            d["away_logo"] = away_logo if (m_away == away_team and away_logo) else get_team_logo(m_away)

    return h2h_data


from prediction_engine import (
    calculate_match_probabilities,
    calculate_live_probabilities,
    calculate_nba_probabilities,
    calculate_nba_live_probabilities,
    calculate_nhl_probabilities,
    calculate_nhl_live_probabilities,
    get_football_team_ratings,
    get_nba_team_ratings,
    get_nhl_team_ratings,
    generate_match_h2h,
    deterministic_hash,
    detect_league_and_country
)
from ai_analyzer import (
    generate_ai_analysis,
    generate_live_ai_analysis,
    generate_nba_ai_analysis,
    generate_nba_live_ai_analysis,
    generate_nhl_ai_analysis,
    generate_nhl_live_ai_analysis
)

# ==============================================================
# CATÁLOGO DE FÚTBOL (SOCCER)
# ==============================================================
SOCCER_LIVE_MATCHES = [
    {
        "id": "soc_live_001",
        "sport": "football",
        "league": "UEFA Champions League",
        "league_flag": "🏆",
        "home_team": "Real Madrid",
        "away_team": "Bayern Múnich",
        "minute": 68,
        "score_home": 2,
        "score_away": 1,
        "home_stats": {"attack": 2.4, "defense": 0.9},
        "away_stats": {"attack": 2.1, "defense": 1.2},
        "live_stats": {
            "possession_home": 58,
            "possession_away": 42,
            "shots_on_target_home": 7,
            "shots_on_target_away": 4,
            "total_shots_home": 14,
            "total_shots_away": 9,
            "corners_home": 6,
            "corners_away": 3,
            "fouls_home": 9,
            "fouls_away": 12,
            "yellow_cards_home": 1,
            "yellow_cards_away": 2,
            "dangerous_attacks_home": 54,
            "dangerous_attacks_away": 38
        }
    },
    {
        "id": "soc_live_002",
        "sport": "football",
        "league": "Premier League",
        "league_flag": "🏴󠁧󠁢󠁥󠁮󠁧󠁿",
        "home_team": "Manchester City",
        "away_team": "Arsenal",
        "minute": 79,
        "score_home": 1,
        "score_away": 1,
        "home_stats": {"attack": 2.6, "defense": 0.8},
        "away_stats": {"attack": 2.2, "defense": 0.9},
        "live_stats": {
            "possession_home": 65,
            "possession_away": 35,
            "shots_on_target_home": 8,
            "shots_on_target_away": 3,
            "total_shots_home": 18,
            "total_shots_away": 6,
            "corners_home": 9,
            "corners_away": 2,
            "fouls_home": 7,
            "fouls_away": 11,
            "yellow_cards_home": 2,
            "yellow_cards_away": 3,
            "dangerous_attacks_home": 68,
            "dangerous_attacks_away": 27
        }
    },
    {
        "id": "soc_live_003",
        "sport": "football",
        "league": "LaLiga EA Sports",
        "league_flag": "🇪🇸",
        "home_team": "FC Barcelona",
        "away_team": "Atlético de Madrid",
        "minute": 34,
        "score_home": 1,
        "score_away": 0,
        "home_stats": {"attack": 2.5, "defense": 1.0},
        "away_stats": {"attack": 1.6, "defense": 0.8},
        "live_stats": {
            "possession_home": 62,
            "possession_away": 38,
            "shots_on_target_home": 4,
            "shots_on_target_away": 1,
            "total_shots_home": 8,
            "total_shots_away": 3,
            "corners_home": 4,
            "corners_away": 1,
            "fouls_home": 5,
            "fouls_away": 8,
            "yellow_cards_home": 0,
            "yellow_cards_away": 1,
            "dangerous_attacks_home": 32,
            "dangerous_attacks_away": 16
        }
    },
    {
        "id": "soc_live_004",
        "sport": "football",
        "league": "Eliminatorias CONMEBOL (Selecciones)",
        "league_flag": "🌎",
        "home_team": "Argentina",
        "away_team": "Brasil",
        "minute": 63,
        "score_home": 1,
        "score_away": 0,
        "home_stats": {"attack": 2.3, "defense": 0.5},
        "away_stats": {"attack": 1.9, "defense": 0.8},
        "live_stats": {
            "possession_home": 54,
            "possession_away": 46,
            "shots_on_target_home": 6,
            "shots_on_target_away": 3,
            "total_shots_home": 12,
            "total_shots_away": 7,
            "corners_home": 5,
            "corners_away": 4,
            "fouls_home": 14,
            "fouls_away": 16,
            "yellow_cards_home": 2,
            "yellow_cards_away": 3,
            "dangerous_attacks_home": 46,
            "dangerous_attacks_away": 39
        }
    },
    {
        "id": "soc_live_005",
        "sport": "football",
        "league": "UEFA Nations League (Selecciones)",
        "league_flag": "🏆",
        "home_team": "España",
        "away_team": "Francia",
        "minute": 74,
        "score_home": 2,
        "score_away": 2,
        "home_stats": {"attack": 2.4, "defense": 0.9},
        "away_stats": {"attack": 2.2, "defense": 1.0},
        "live_stats": {
            "possession_home": 61,
            "possession_away": 39,
            "shots_on_target_home": 7,
            "shots_on_target_away": 6,
            "total_shots_home": 15,
            "total_shots_away": 11,
            "corners_home": 8,
            "corners_away": 4,
            "fouls_home": 8,
            "fouls_away": 10,
            "yellow_cards_home": 1,
            "yellow_cards_away": 2,
            "dangerous_attacks_home": 60,
            "dangerous_attacks_away": 48
        }
    }
]

SOCCER_UPCOMING_MATCHES = [
    {
        "id": "soc_up_101",
        "sport": "football",
        "league": "Premier League",
        "league_flag": "🏴󠁧󠁢󠁥󠁮󠁧󠁿",
        "home_team": "Liverpool",
        "away_team": "Chelsea",
        "date": "Mañana - 16:30",
        "home_stats": {"attack": 2.3, "defense": 1.1},
        "away_stats": {"attack": 1.7, "defense": 1.4},
        "market_odds": {"1": 1.70, "X": 4.10, "2": 4.50}
    },
    {
        "id": "soc_up_102",
        "sport": "football",
        "league": "Serie A",
        "league_flag": "🇮🇹",
        "home_team": "Inter Milán",
        "away_team": "Juventus",
        "date": "Mañana - 18:45",
        "home_stats": {"attack": 2.0, "defense": 0.7},
        "away_stats": {"attack": 1.4, "defense": 0.7},
        "market_odds": {"1": 1.90, "X": 3.30, "2": 4.40}
    },
    {
        "id": "soc_up_103",
        "sport": "football",
        "league": "Bundesliga",
        "league_flag": "🇩🇪",
        "home_team": "Bayer Leverkusen",
        "away_team": "Borussia Dortmund",
        "date": "Mañana - 15:30",
        "home_stats": {"attack": 2.5, "defense": 1.0},
        "away_stats": {"attack": 2.0, "defense": 1.5},
        "market_odds": {"1": 1.80, "X": 4.00, "2": 3.90}
    },
    {
        "id": "soc_up_104",
        "sport": "football",
        "league": "Ligue 1",
        "league_flag": "🇫🇷",
        "home_team": "Paris Saint-Germain",
        "away_team": "Olympique Marsella",
        "date": "Domingo - 20:45",
        "home_stats": {"attack": 2.6, "defense": 0.9},
        "away_stats": {"attack": 1.8, "defense": 1.2},
        "market_odds": {"1": 1.55, "X": 4.50, "2": 5.50}
    },
    {
        "id": "soc_up_105",
        "sport": "football",
        "league": "Liga MX",
        "league_flag": "🇲🇽",
        "home_team": "Club América",
        "away_team": "Chivas Guadalajara",
        "date": "Sábado - 21:05",
        "home_stats": {"attack": 2.1, "defense": 1.0},
        "away_stats": {"attack": 1.5, "defense": 1.2},
        "market_odds": {"1": 1.85, "X": 3.50, "2": 4.20}
    },
    {
        "id": "soc_up_106",
        "sport": "football",
        "league": "Copa Libertadores",
        "league_flag": "🌎",
        "home_team": "Flamengo",
        "away_team": "River Plate",
        "date": "Jueves - 19:30",
        "home_stats": {"attack": 2.2, "defense": 0.8},
        "away_stats": {"attack": 1.8, "defense": 0.9},
        "market_odds": {"1": 1.95, "X": 3.40, "2": 3.90}
    },
    {
        "id": "soc_up_107",
        "sport": "football",
        "league": "Clasificatorias Concacaf (Selecciones)",
        "league_flag": "🏆",
        "home_team": "México",
        "away_team": "Estados Unidos",
        "date": "Sábado - 20:00",
        "home_stats": {"attack": 2.0, "defense": 0.8},
        "away_stats": {"attack": 1.9, "defense": 0.9},
        "market_odds": {"1": 2.15, "X": 3.25, "2": 3.40}
    },
    {
        "id": "soc_up_108",
        "sport": "football",
        "league": "Eliminatorias CONMEBOL (Selecciones)",
        "league_flag": "🌎",
        "home_team": "Colombia",
        "away_team": "Uruguay",
        "date": "Jueves - 17:30",
        "home_stats": {"attack": 2.1, "defense": 0.7},
        "away_stats": {"attack": 2.0, "defense": 0.8},
        "market_odds": {"1": 2.10, "X": 3.20, "2": 3.60}
    },
    {
        "id": "soc_up_109",
        "sport": "football",
        "league": "UEFA Nations League (Selecciones)",
        "league_flag": "🏆",
        "home_team": "Inglaterra",
        "away_team": "Alemania",
        "date": "Domingo - 20:45",
        "home_stats": {"attack": 2.3, "defense": 0.9},
        "away_stats": {"attack": 2.1, "defense": 1.1},
        "market_odds": {"1": 2.00, "X": 3.40, "2": 3.70}
    }
]

# ==============================================================
# CATÁLOGO DE NBA (BALONCESTO)
# ==============================================================
NBA_LIVE_MATCHES = [
    {
        "id": "nba_live_001",
        "sport": "nba",
        "league": "NBA - Conferencia Oeste",
        "league_flag": "🏀",
        "home_team": "Los Angeles Lakers",
        "away_team": "Golden State Warriors",
        "quarter": "3Q 7:45",
        "mins_remaining": 19.5,
        "score_home": 82,
        "score_away": 78,
        "home_stats": {"off_rating": 116.8, "def_rating": 114.2, "pace": 101.5},
        "away_stats": {"off_rating": 117.2, "def_rating": 115.0, "pace": 100.8},
        "live_stats": {
            "q_scores": {"Q1": "28-26", "Q2": "30-29", "Q3": "24-23"},
            "fg_pct_home": 49.2,
            "fg_pct_away": 46.5,
            "three_pct_home": 38.5,
            "three_pct_away": 41.2,
            "rebounds_home": 34,
            "rebounds_away": 30,
            "assists_home": 22,
            "assists_away": 24,
            "turnovers_home": 8,
            "turnovers_away": 11
        }
    },
    {
        "id": "nba_live_002",
        "sport": "nba",
        "league": "NBA - Conferencia Este",
        "league_flag": "🏀",
        "home_team": "Boston Celtics",
        "away_team": "Milwaukee Bucks",
        "quarter": "4Q 3:10",
        "mins_remaining": 3.1,
        "score_home": 108,
        "score_away": 104,
        "home_stats": {"off_rating": 122.0, "def_rating": 110.5, "pace": 98.2},
        "away_stats": {"off_rating": 118.5, "def_rating": 115.0, "pace": 99.0},
        "live_stats": {
            "q_scores": {"Q1": "31-28", "Q2": "29-27", "Q3": "26-29", "Q4": "22-20"},
            "fg_pct_home": 51.0,
            "fg_pct_away": 48.3,
            "three_pct_home": 42.1,
            "three_pct_away": 36.8,
            "rebounds_home": 41,
            "rebounds_away": 39,
            "assists_home": 27,
            "assists_away": 21,
            "turnovers_home": 9,
            "turnovers_away": 13
        }
    }
]

NBA_UPCOMING_MATCHES = [
    {
        "id": "nba_up_201",
        "sport": "nba",
        "league": "NBA - Conferencia Oeste",
        "league_flag": "🏀",
        "home_team": "Denver Nuggets",
        "away_team": "Phoenix Suns",
        "date": "Hoy - 21:00",
        "home_stats": {"off_rating": 119.5, "def_rating": 112.0, "pace": 97.5},
        "away_stats": {"off_rating": 116.8, "def_rating": 114.5, "pace": 98.8},
        "market_odds": {"home_ml": 1.62, "away_ml": 2.40}
    },
    {
        "id": "nba_up_202",
        "sport": "nba",
        "league": "NBA - Conferencia Oeste",
        "league_flag": "🏀",
        "home_team": "Dallas Mavericks",
        "away_team": "LA Clippers",
        "date": "Hoy - 21:30",
        "home_stats": {"off_rating": 118.0, "def_rating": 113.8, "pace": 99.2},
        "away_stats": {"off_rating": 117.5, "def_rating": 112.5, "pace": 98.0},
        "market_odds": {"home_ml": 1.85, "away_ml": 2.00}
    },
    {
        "id": "nba_up_203",
        "sport": "nba",
        "league": "NBA - Conferencia Este",
        "league_flag": "🏀",
        "home_team": "New York Knicks",
        "away_team": "Philadelphia 76ers",
        "date": "Mañana - 19:30",
        "home_stats": {"off_rating": 117.2, "def_rating": 111.8, "pace": 96.0},
        "away_stats": {"off_rating": 116.5, "def_rating": 113.0, "pace": 98.5},
        "market_odds": {"home_ml": 1.72, "away_ml": 2.15}
    },
    {
        "id": "nba_up_204",
        "sport": "nba",
        "league": "NBA - Conferencia Este",
        "league_flag": "🏀",
        "home_team": "Miami Heat",
        "away_team": "Indiana Pacers",
        "date": "Mañana - 20:00",
        "home_stats": {"off_rating": 113.5, "def_rating": 111.0, "pace": 96.8},
        "away_stats": {"off_rating": 121.0, "def_rating": 118.5, "pace": 102.5},
        "market_odds": {"home_ml": 1.90, "away_ml": 1.95}
    }
]

def try_fetch_external_football():
    """
    Intenta conectar a Football-Data.org si USE_LIVE_API = True en config.py.
    Si no hay conexión o no hay clave, regresa None para usar el catálogo local.
    """
ESPN_LEAGUES_BY_ID = {
    # España
    "740": ("LaLiga EA Sports", "España", "🇪🇸"),
    "741": ("LaLiga Hypermotion", "España", "🇪🇸"),
    "3951": ("Copa del Rey", "España", "🇪🇸"),
    # Inglaterra
    "700": ("Premier League", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    "382": ("Premier League", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    "3914": ("Championship", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    "3917": ("National League", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    "3920": ("Carabao Cup (EFL Cup)", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    "3918": ("FA Cup", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    # Alemania
    "720": ("Bundesliga", "Alemania", "🇩🇪"),
    "3927": ("2. Bundesliga", "Alemania", "🇩🇪"),
    "3954": ("Copa de Alemania (DFB-Pokal)", "Alemania", "🇩🇪"),
    # Francia
    "710": ("Ligue 1", "Francia", "🇫🇷"),
    "3926": ("Ligue 2", "Francia", "🇫🇷"),
    # Italia
    "730": ("Serie A", "Italia", "🇮🇹"),
    "705": ("Serie A", "Italia", "🇮🇹"),
    "3931": ("Serie B", "Italia", "🇮🇹"),
    "3956": ("Copa de Italia (Coppa Italia)", "Italia", "🇮🇹"),
    "8103": ("Supercopa de Italia", "Italia", "🇮🇹"),
    # Países Bajos
    "725": ("Eredivisie", "Países Bajos", "🇳🇱"),
    "3933": ("Keuken Kampioen Divisie", "Países Bajos", "🇳🇱"),
    # Portugal
    "715": ("Primeira Liga", "Portugal", "🇵🇹"),
    # Bélgica
    "3901": ("Jupiler Pro League", "Bélgica", "🇧🇪"),
    # Suiza y Austria y Grecia
    "3944": ("Super League Suiza", "Suiza", "🇨🇭"),
    "3947": ("Super League Suiza", "Suiza", "🇨🇭"),
    "5363": ("Challenge League Suiza", "Suiza", "🇨🇭"),
    "3907": ("Bundesliga de Austria", "Austria", "🇦🇹"),
    "3955": ("Super League de Grecia", "Grecia", "🇬🇷"),
    # Turquía
    "3946": ("Süper Lig", "Turquía", "🇹🇷"),
    # Suecia
    "3945": ("Allsvenskan", "Suecia", "🇸🇪"),
    # Noruega
    "3960": ("Eliteserien", "Noruega", "🇳🇴"),
    # Dinamarca
    "3913": ("Superligaen", "Dinamarca", "🇩🇰"),
    # Rusia
    "3939": ("Russian Premier League", "Rusia", "🇷🇺"),
    # México y USA
    "760": ("Liga MX", "México", "🇲🇽"),
    "3932": ("Liga de Expansión MX", "México", "🇲🇽"),
    "23541": ("Liga MX Femenil", "México", "🇲🇽"),
    "770": ("Major League Soccer (MLS)", "Estados Unidos", "🇺🇸"),
    # Centroamérica
    "3943": ("Primera División de El Salvador", "El Salvador", "🇸🇻"),
    "4005": ("Primera División de Costa Rica", "Costa Rica", "🇨🇷"),
    "3929": ("Liga Nacional de Honduras", "Honduras", "🇭🇳"),
    "3928": ("Liga Nacional de Guatemala", "Guatemala", "🇬🇹"),
    "3930": ("Liga Nacional de Guatemala", "Guatemala", "🇬🇹"),
    "3942": ("Liga Panameña de Fútbol (LPF)", "Panamá", "🇵🇦"),
    "3941": ("Liga Primera de Nicaragua", "Nicaragua", "🇳🇮"),
    # Sudamérica
    "650": ("Liga BetPlay Dimayor", "Colombia", "🇨🇴"),
    "670": ("Liga 1 Perú", "Perú", "🇵🇪"),
    "660": ("LigaPro Serie A", "Ecuador", "🇪🇨"),
    "620": ("División Profesional (Bolivia)", "Bolivia", "🇧🇴"),
    "745": ("Liga Profesional Argentina", "Argentina", "🇦🇷"),
    "3904": ("Primera B Metropolitana", "Argentina", "🇦🇷"),
    "680": ("Primera División de Uruguay", "Uruguay", "🇺🇾"),
    "640": ("Primera División de Chile", "Chile", "🇨🇱"),
    "3934": ("Primera División de Paraguay", "Paraguay", "🇵🇾"),
    "3949": ("Liga FUTVE", "Venezuela", "🇻🇪"),
    "630": ("Brasileirão Série A", "Brasil", "🇧🇷"),
    "268": ("Brasileirão Série A", "Brasil", "🇧🇷"),
    # Europa y Copas Continentales
    "775": ("UEFA Champions League", "Europa", "🇪🇺"),
    "776": ("UEFA Europa League", "Europa", "🇪🇺"),
    "20296": ("UEFA Conference League", "Europa", "🇪🇺"),
    "783": ("Copa Libertadores", "Sudamérica", "🌎"),
    "5454": ("Copa Sudamericana", "Sudamérica", "🌎"),
    "5699": ("Concacaf Champions Cup", "Norte y Centroamérica", "🌎"),
    # Asia y Medio Oriente
    "750": ("J1 League", "Japón", "🇯🇵"),
    "8376": ("Chinese Super League", "China", "🇨🇳"),
    "21231": ("Saudi Pro League", "Arabia Saudita", "🇸🇦"),
    # Estados Unidos
    "4002": ("USL Championship", "Estados Unidos", "🇺🇸"),
    "5487": ("NCAA Soccer", "Estados Unidos", "🇺🇸"),
    # Torneos / Selecciones y ligas adicionales
    "20649": ("UEFA Nations League / Eliminatorias", "Europa", "🇪🇺"),
    "3923": ("Amistoso Internacional", "Internacional", "🌎"),
    "3922": ("Amistoso Internacional", "Internacional", "🌎"),
    "22902": ("Copa Intercontinental FIFA", "Internacional", "🏆"),
    "5697": ("Copa Mundial Sub-17 FIFA", "Internacional", "🏆"),
    "18481": ("EFL Trophy", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    "3937": ("Premiership de Sudáfrica", "Sudáfrica", "🇿🇦"),
    "20956": ("Liga F (Femenil)", "España", "🇪🇸"),
    "3921": ("LaLiga Hypermotion", "España", "🇪🇸"),
    "8316": ("Indian Super League", "India", "🇮🇳"),
    "18505": ("I-League", "India", "🇮🇳"),
    "18992": ("A-League Men", "Australia", "🇦🇺"),
    "5499": ("NCAA Soccer (Femenil)", "Estados Unidos", "🇺🇸"),
    "2466": ("AFC Champions League Two", "Asia", "🏆"),
}

ESPN_SLUG_PREFIXES = [
    ("slv.", "Primera División de El Salvador", "El Salvador", "🇸🇻"),
    ("crc.", "Primera División de Costa Rica", "Costa Rica", "🇨🇷"),
    ("hon.", "Liga Nacional de Honduras", "Honduras", "🇭🇳"),
    ("gua.", "Liga Nacional de Guatemala", "Guatemala", "🇬🇹"),
    ("pan.", "Liga Panameña de Fútbol (LPF)", "Panamá", "🇵🇦"),
    ("nic.", "Liga Primera de Nicaragua", "Nicaragua", "🇳🇮"),
    ("ven.", "Liga FUTVE", "Venezuela", "🇻🇪"),
    ("col.", "Liga BetPlay Dimayor", "Colombia", "🇨🇴"),
    ("per.", "Liga 1 Perú", "Perú", "🇵🇪"),
    ("bol.", "División Profesional (Bolivia)", "Bolivia", "🇧🇴"),
    ("ecu.", "LigaPro Serie A", "Ecuador", "🇪🇨"),
    ("arg.", "Liga Profesional Argentina", "Argentina", "🇦🇷"),
    ("uru.", "Primera División de Uruguay", "Uruguay", "🇺🇾"),
    ("chi.", "Primera División de Chile", "Chile", "🇨🇱"),
    ("par.", "Primera División de Paraguay", "Paraguay", "🇵🇾"),
    ("bra.", "Brasileirão Série A", "Brasil", "🇧🇷"),
    ("mex.w.", "Liga MX Femenil", "México", "🇲🇽"),
    ("mex.", "Liga MX", "México", "🇲🇽"),
    ("esp.w.", "Liga F (Femenil)", "España", "🇪🇸"),
    ("esp.super_cup", "Supercopa de España", "España", "🇪🇸"),
    ("esp.copa_del_rey", "Copa del Rey", "España", "🇪🇸"),
    ("esp.2", "LaLiga Hypermotion", "España", "🇪🇸"),
    ("esp.1", "LaLiga EA Sports", "España", "🇪🇸"),
    ("esp.", "LaLiga EA Sports", "España", "🇪🇸"),
    ("eng.w.league_cup", "English WSL Cup (Femenil)", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.w.", "FA Women's Super League (WSL)", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.charity", "Community Shield", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.fa", "FA Cup", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.league_cup", "Carabao Cup (EFL Cup)", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.trophy", "EFL Trophy", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.1", "Premier League", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.2", "Championship", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.3", "League One", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.4", "League Two", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.5", "National League", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("eng.", "Premier League", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"),
    ("ger.super_cup", "Supercopa de Alemania", "Alemania", "🇩🇪"),
    ("ger.dfb_pokal", "Copa de Alemania (DFB-Pokal)", "Alemania", "🇩🇪"),
    ("ger.cup", "Copa de Alemania (DFB-Pokal)", "Alemania", "🇩🇪"),
    ("ger.2", "2. Bundesliga", "Alemania", "🇩🇪"),
    ("ger.", "Bundesliga", "Alemania", "🇩🇪"),
    ("fra.super_cup", "Trophée des Champions", "Francia", "🇫🇷"),
    ("fra.2", "Ligue 2", "Francia", "🇫🇷"),
    ("fra.", "Ligue 1", "Francia", "🇫🇷"),
    ("ita.super_cup", "Supercopa de Italia", "Italia", "🇮🇹"),
    ("ita.coppa_italia", "Copa de Italia (Coppa Italia)", "Italia", "🇮🇹"),
    ("ita.cup", "Copa de Italia (Coppa Italia)", "Italia", "🇮🇹"),
    ("ita.2", "Serie B", "Italia", "🇮🇹"),
    ("ita.", "Serie A", "Italia", "🇮🇹"),
    ("por.", "Primeira Liga", "Portugal", "🇵🇹"),
    ("ned.2", "Keuken Kampioen Divisie", "Países Bajos", "🇳🇱"),
    ("ned.", "Eredivisie", "Países Bajos", "🇳🇱"),
    ("bel.", "Jupiler Pro League", "Bélgica", "🇧🇪"),
    ("sui.", "Super League Suiza", "Suiza", "🇨🇭"),
    ("jpn.3", "J3 League", "Japón", "🇯🇵"),
    ("jpn.2", "J2 League", "Japón", "🇯🇵"),
    ("jpn.", "J1 League", "Japón", "🇯🇵"),
    ("tur.", "Süper Lig", "Turquía", "🇹🇷"),
    ("swe.", "Allsvenskan", "Suecia", "🇸🇪"),
    ("nor.", "Eliteserien", "Noruega", "🇳🇴"),
    ("den.", "Superligaen", "Dinamarca", "🇩🇰"),
    ("chn.", "Chinese Super League", "China", "🇨🇳"),
    ("ksa.", "Saudi Pro League", "Arabia Saudita", "🇸🇦"),
    ("uefa.nations", "UEFA Nations League", "Europa", "🇪🇺"),
    ("concacaf.nations", "Concacaf Nations League", "Concacaf", "🌎"),
    ("fifa.worldq.conmebol", "Eliminatorias CONMEBOL", "Sudamérica", "🌎"),
    ("fifa.worldq.concacaf", "Clasificatorias Concacaf", "Concacaf", "🌎"),
    ("fifa.worldq.uefa", "Clasificatorias UEFA", "Europa", "🇪🇺"),
    ("fifa.friendly", "Amistoso Internacional", "Internacional", "🌎"),
    ("uefa.champions", "UEFA Champions League", "Europa", "🏆"),
    ("uefa.europa.conf", "UEFA Conference League", "Europa", "🏆"),
    ("uefa.europa", "UEFA Europa League", "Europa", "🏆"),
    ("uefa.super_cup", "Supercopa de Europa (UEFA)", "Europa", "🏆"),
    ("conmebol.libertadores", "Copa CONMEBOL Libertadores", "Sudamérica", "🏆"),
    ("conmebol.sudamericana", "Copa CONMEBOL Sudamericana", "Sudamérica", "🏆"),
    ("concacaf.champions", "Concacaf Champions Cup", "Concacaf", "🏆"),
]

_COUNTRY_TO_CODE = {
    "España": "es", "Inglaterra": "gb-eng", "Alemania": "de", "Francia": "fr",
    "Italia": "it", "Países Bajos": "nl", "Portugal": "pt", "Bélgica": "be",
    "Suiza": "ch", "Turquía": "tr", "Suecia": "se", "Noruega": "no",
    "Dinamarca": "dk", "Rusia": "ru", "México": "mx", "El Salvador": "sv",
    "Costa Rica": "cr", "Honduras": "hn", "Guatemala": "gt", "Panamá": "pa",
    "Nicaragua": "ni", "Colombia": "co", "Perú": "pe", "Ecuador": "ec",
    "Bolivia": "bo", "Argentina": "ar", "Uruguay": "uy", "Chile": "cl",
    "Paraguay": "py", "Venezuela": "ve", "Brasil": "br", "Japón": "jp",
    "China": "cn", "Arabia Saudita": "sa", "Estados Unidos": "us", "Europa": "eu",
    "Sudáfrica": "za", "India": "in", "Australia": "au", "Armenia": "am",
    "Austria": "at", "Grecia": "gr",
}

def _get_country_code(country_name: str) -> str:
    return _COUNTRY_TO_CODE.get(country_name or "", "")

def get_league_and_country_info(comp_name, sport="football", home_team="", away_team="", espn_league_id=""):
    comp_lower = (comp_name or "").lower().strip()

    # 1. Resolver primero por prefijo de slug explícito de ESPN (evita colisiones de ID como gua.1/esp.2)
    for pfx, t_name, c_name, flag in ESPN_SLUG_PREFIXES:
        if comp_lower.startswith(pfx) or f"/{pfx}" in comp_lower or f"_{pfx}" in comp_lower or f"-{pfx}" in comp_lower:
            return t_name, c_name, flag

    # 2. Si viene ESPN League ID directo
    if espn_league_id and str(espn_league_id) in ESPN_LEAGUES_BY_ID:
        t, c, f = ESPN_LEAGUES_BY_ID[str(espn_league_id)]
        return t, c, f

    # 2. Casos directos por nombre explícito de país o liga
    # Copas Nacionales Principales
    if "copa del rey" in comp_lower or "copa-del-rey" in comp_lower or "copa rey" in comp_lower:
        return "Copa del Rey", "España", "🇪🇸"
    if "carabao" in comp_lower or "efl cup" in comp_lower or ("league cup" in comp_lower and "wsl" not in comp_lower and "women" not in comp_lower):
        return "Carabao Cup (EFL Cup)", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"
    if "fa cup" in comp_lower or "the fa cup" in comp_lower or "facup" in comp_lower:
        return "FA Cup", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"
    if "coppa italia" in comp_lower or "copa italia" in comp_lower or "copa de italia" in comp_lower:
        return "Copa de Italia (Coppa Italia)", "Italia", "🇮🇹"
    if "dfb-pokal" in comp_lower or "dfb pokal" in comp_lower or "copa de alemania" in comp_lower or "copa alemana" in comp_lower or "german cup" in comp_lower:
        return "Copa de Alemania (DFB-Pokal)", "Alemania", "🇩🇪"
    if sport == "nba" or "nba" in comp_lower:
        return "NBA", "Estados Unidos", "🏀"
    if sport == "nhl" or "nhl" in comp_lower:
        return "NHL", "Estados Unidos", "🏒"
    if "salvador" in comp_lower or "slv.1" in comp_lower:
        return "Primera División de El Salvador", "El Salvador", "🇸🇻"
    if "costa rica" in comp_lower or "crc.1" in comp_lower or "promerica" in comp_lower:
        return "Primera División de Costa Rica", "Costa Rica", "🇨🇷"
    if "hondur" in comp_lower or "hon.1" in comp_lower or "betcris" in comp_lower:
        return "Liga Nacional de Honduras", "Honduras", "🇭🇳"
    if "guatemal" in comp_lower or "gua.1" in comp_lower or "banrural" in comp_lower or "liga guate" in comp_lower:
        return "Liga Nacional de Guatemala", "Guatemala", "🇬🇹"
    if "panam" in comp_lower or "pan.1" in comp_lower or "lpf" in comp_lower:
        return "Liga Panameña de Fútbol (LPF)", "Panamá", "🇵🇦"
    if "nicarag" in comp_lower or "nic.1" in comp_lower or "liga primera" in comp_lower:
        return "Liga Primera de Nicaragua", "Nicaragua", "🇳🇮"
    if "venezuel" in comp_lower or "ven.1" in comp_lower or "futve" in comp_lower:
        return "Liga FUTVE", "Venezuela", "🇻🇪"
    if "peru" in comp_lower or "perú" in comp_lower or "per.1" in comp_lower or "liga 1" in comp_lower or "liga1" in comp_lower:
        return "Liga 1 Perú", "Perú", "🇵🇪"
    if "boliv" in comp_lower or "bol.1" in comp_lower:
        return "División Profesional (Bolivia)", "Bolivia", "🇧🇴"
    if "suiz" in comp_lower or "switzer" in comp_lower or "swiss" in comp_lower or "sui.1" in comp_lower:
        return "Super League Suiza", "Suiza", "🇨🇭"
    if "bélgic" in comp_lower or "belgic" in comp_lower or "belgium" in comp_lower or "bel.1" in comp_lower or "jupiler" in comp_lower:
        return "Jupiler Pro League", "Bélgica", "🇧🇪"
    if "j3" in comp_lower or "j.league 3" in comp_lower or "j league 3" in comp_lower or "jpn.3" in comp_lower:
        return "J3 League", "Japón", "🇯🇵"
    if "j2" in comp_lower or "j.league 2" in comp_lower or "j league 2" in comp_lower or "jpn.2" in comp_lower:
        return "J2 League", "Japón", "🇯🇵"
    if "japón" in comp_lower or "japon" in comp_lower or "japan" in comp_lower or "jpn.1" in comp_lower or "j1" in comp_lower:
        return "J1 League", "Japón", "🇯🇵"
    if "mex.w" in comp_lower or ("femenil" in comp_lower and ("mex" in comp_lower or "liga mx" in comp_lower)):
        return "Liga MX Femenil", "México", "🇲🇽"
    if "wsl" in comp_lower or "players cup" in comp_lower or "w.league" in comp_lower:
        return "English WSL Cup (Femenil)", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"
    if "women" in comp_lower or "femenil" in comp_lower or "fem." in comp_lower:
        return "Competición Femenil", "Inglaterra" if ("eng" in comp_lower or "birmingham" in comp_lower) else "Internacional", "⚽"
    if "south-african" in comp_lower or "south african" in comp_lower or "rsa." in comp_lower:
        return "Premiership de Sudáfrica", "Sudáfrica", "🇿🇦"
    if "premier league" in comp_lower or comp_lower == "premier":
        return "Premier League", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"
    if "championship" in comp_lower:
        return "Championship", "Inglaterra", "🏴󠁧󠁢󠁥󠁮󠁧󠁿"
    if "brasileir" in comp_lower or "brazil" in comp_lower or "bra.1" in comp_lower:
        return "Brasileirão Série A", "Brasil", "🇧🇷"
    if "serie a" in comp_lower and "brasil" not in comp_lower and "brazil" not in comp_lower:
        return "Serie A", "Italia", "🇮🇹"
    if "bundesliga" in comp_lower:
        return "Bundesliga", "Alemania", "🇩🇪"
    if "ligue 1" in comp_lower:
        return "Ligue 1", "Francia", "🇫🇷"
    if "ligue 2" in comp_lower or "ligue-2" in comp_lower:
        return "Ligue 2", "Francia", "🇫🇷"
    if "primeira liga" in comp_lower or "portugal" in comp_lower:
        return "Primeira Liga", "Portugal", "🇵🇹"
    if "eredivisie" in comp_lower or "netherlands" in comp_lower:
        return "Eredivisie", "Países Bajos", "🇳🇱"
    if "keuken" in comp_lower or "kampioen" in comp_lower:
        return "Keuken Kampioen Divisie", "Países Bajos", "🇳🇱"
    if "argentin" in comp_lower or "arg.1" in comp_lower:
        return "Liga Profesional Argentina", "Argentina", "🇦🇷"
    if "colomb" in comp_lower or "col.1" in comp_lower or "betplay" in comp_lower:
        return "Liga BetPlay Dimayor", "Colombia", "🇨🇴"
    if "chile" in comp_lower or "chi.1" in comp_lower:
        return "Primera División de Chile", "Chile", "🇨🇱"
    if "uruguay" in comp_lower or "uru.1" in comp_lower:
        return "Primera División de Uruguay", "Uruguay", "🇺🇾"
    if "paraguay" in comp_lower or "par.1" in comp_lower:
        return "Primera División de Paraguay", "Paraguay", "🇵🇾"
    if "ecuador" in comp_lower or "ecu.1" in comp_lower or "ligapro" in comp_lower:
        return "LigaPro Serie A", "Ecuador", "🇪🇨"
    if "mexic" in comp_lower or "méxic" in comp_lower or "liga mx" in comp_lower or "mex.1" in comp_lower:
        return "Liga MX", "México", "🇲🇽"
    if "mls" in comp_lower or "major league soccer" in comp_lower or "usl" in comp_lower or "ncaa" in comp_lower or "usa" in comp_lower:
        return "Major League Soccer (MLS)", "Estados Unidos", "🇺🇸"
    if "saudi" in comp_lower or "arab" in comp_lower or "ksa.1" in comp_lower:
        return "Saudi Pro League", "Arabia Saudita", "🇸🇦"
    if "super-lig" in comp_lower or "süper lig" in comp_lower or "turqu" in comp_lower:
        return "Süper Lig", "Turquía", "🇹🇷"
    if "allsvenskan" in comp_lower or "suecia" in comp_lower or "sweden" in comp_lower:
        return "Allsvenskan", "Suecia", "🇸🇪"
    if "eliteserien" in comp_lower or "noruega" in comp_lower or "norway" in comp_lower:
        return "Eliteserien", "Noruega", "🇳🇴"
    if "superliga" in comp_lower or "dinamarca" in comp_lower or "denmark" in comp_lower:
        return "Superligaen", "Dinamarca", "🇩🇰"
    if "chinese" in comp_lower or "china" in comp_lower or "csl" in comp_lower:
        return "Chinese Super League", "China", "🇨🇳"
    if "libertadores" in comp_lower:
        return "Copa CONMEBOL Libertadores", "Sudamérica", "🏆"
    if "sudamericana" in comp_lower:
        return "Copa CONMEBOL Sudamericana", "Sudamérica", "🏆"
    if "champions" in comp_lower:
        return "UEFA Champions League", "Europa", "🏆"
    if "concacaf" in comp_lower and "nations" in comp_lower:
        return "Concacaf Nations League", "Concacaf", "🌎"
    if "nations" in comp_lower or "uefa" in comp_lower:
        if "league d" in comp_lower or "nations_d" in comp_lower or "league_d" in comp_lower:
            t_uefa = "UEFA Nations League D"
        elif "league c" in comp_lower or "nations_c" in comp_lower or "league_c" in comp_lower:
            t_uefa = "UEFA Nations League C"
        elif "league b" in comp_lower or "nations_b" in comp_lower or "league_b" in comp_lower:
            t_uefa = "UEFA Nations League B"
        else:
            t_uefa = "UEFA Nations League"
        return t_uefa, "Europa", "🇪🇺"
    if "africa cup" in comp_lower or "afcon" in comp_lower or "copa africana" in comp_lower:
        return "Eliminatorias Copa Africana (Selecciones)", "África", "🌍"
    if "conmebol" in comp_lower or "sudameric" in comp_lower:
        return "Eliminatorias CONMEBOL", "Sudamérica", "🌎"
    if "selección" in comp_lower or "amistoso" in comp_lower or "fifa" in comp_lower or "friendly" in comp_lower or "friendlies" in comp_lower:
        return "Selecciones FIFA", "Internacional", "🌎"

    # España: ÚNICAMENTE si dice explícitamente LaLiga, España o EA Sports
    if "laliga" in comp_lower or "hypermotion" in comp_lower or (("la liga" in comp_lower or "primera division" in comp_lower) and any(k in comp_lower for k in ["españ", "spain", "ea sports", "santander"])):
        t_spain = "LaLiga Hypermotion" if ("hypermotion" in comp_lower or "segunda" in comp_lower) else "LaLiga EA Sports"
        return t_spain, "España", "🇪🇸"

    # 3. Detector experto si tenemos equipos o slug técnico
    t_clean, c_name, flag, _ = detect_league_and_country(home_team, away_team, sport, comp_name, "")
    if c_name and c_name != "Internacional" and t_clean != "Competición Oficial":
        return t_clean, c_name, flag

    # 4. Fallback limpio
    clean_title = comp_name if (comp_name and not comp_name.lower().startswith("202") and comp_name.lower() not in ("regular-season", "pre-season", "post-season", "oficial", "desconocida", "first-stage", "group-stage", "fall-season")) else "Competición Oficial"
    return clean_title, "Internacional", "⚽"

LEAGUE_TOTAL_ROUNDS = {
    "liga_mx": 17,
    "liga_mx_femenil": 17,
    "expansion_mx": 15,
    "guatemala": 22,
    "colombia": 20,
    "peru": 17,
    "argentina": 27,
    "brasileirao": 38,
    "suecia": 30,
    "eliteserien": 30,
    "j1_league": 38,
    "j2_league": 38,
    "j3_league": 38,
    "premier_league": 38,
    "laliga": 38,
    "serie_a": 38,
    "bundesliga": 34,
    "francia": 34,
    "holanda": 34,
    "liga_portugal": 34,
    "belgica": 30,
    "suiza": 38,
    "austria": 22,
    "superligaen": 22,
    "grecia": 26,
    "turquia": 38,
    "uefa_nations_league": 6,
    "uefa_nations_league_b": 6,
    "uefa_nations_league_c": 6,
    "uefa_nations_league_d": 6,
    "champions_league": 8,
    "europa_league": 8,
    "conference_league": 6,
}

def analyze_season_phase(league_slug: str, league_name: str, round_val: str, date_iso: str = "") -> dict:
    """
    Identifica si un torneo está en su recta final, últimas fechas o fase de playoffs/copa.
    Alerta sobre descompresión competitiva, rotación de plantillas y merma de rendimiento
    en clubes sin objetivos pendientes o ya campeones.
    """
    import re
    r_str = str(round_val or "").lower().strip()
    is_playoff = any(k in r_str for k in ["final", "semi", "cuartos", "playoff", "octavos", "1/8", "1/4", "repechaje", "play-in"])
    if is_playoff:
        rnd_title = str(round_val).title() if round_val else "Playoffs"
        return {
            "is_closing_phase": True,
            "phase_type": "playoff",
            "stage_label": f"Fase Final ({rnd_title})",
            "alert_title": "🏆 Eliminatoria Directa / Playoffs",
            "alert_message": "Duelo de eliminación directa o fase de copa. Suele primar el orden defensivo, mayor tensión táctica y menor margen de goles.",
            "badge_bg": "bg-purple-950/90 text-purple-300 border-purple-600/60"
        }

    num_match = re.search(r'\b(\d{1,2})\b', r_str)
    cur_round = int(num_match.group(1)) if num_match else None

    l_key = f"{(league_slug or '').lower()} {(league_name or '').lower()}"
    tot_rounds = None
    for k, v in LEAGUE_TOTAL_ROUNDS.items():
        if k in l_key or k.replace("_", " ") in l_key:
            tot_rounds = v
            break

    is_annual_closing_month = False
    if date_iso and len(date_iso) >= 7:
        month = date_iso[5:7]
        if month in ("11", "12"):
            annual_leagues = ["brasil", "brasileir", "suecia", "allsvenskan", "noruega", "eliteserien", "japon", "j1", "j2", "j3", "mls", "bolivia", "peru", "guatemala"]
            if any(al in l_key for al in annual_leagues):
                is_annual_closing_month = True
        elif month == "04" and "nhl" in l_key:
            is_annual_closing_month = True

    if cur_round and tot_rounds:
        pct = cur_round / float(tot_rounds)
        remaining = tot_rounds - cur_round
        if remaining <= 2 and remaining >= 0:
            return {
                "is_closing_phase": True,
                "phase_type": "critical_end",
                "stage_label": f"Últimas Fechas ({cur_round}/{tot_rounds})",
                "alert_title": "⚠️ Alerta Fin de Temporada & Descompresión",
                "alert_message": f"Faltan solo {remaining} fechas para concluir el torneo. Atención con la descompresión competitiva: clubes sin riesgo de descenso o con objetivos asegurados tienden a rotar titulares y bajar intensidad física.",
                "badge_bg": "bg-rose-950/90 text-rose-300 border-rose-600/60"
            }
        elif pct >= 0.76 or is_annual_closing_month:
            return {
                "is_closing_phase": True,
                "phase_type": "closing_stretch",
                "stage_label": f"Recta Final ({cur_round}/{tot_rounds})",
                "alert_title": "🏁 Recta Final de Temporada",
                "alert_message": f"Jornada {cur_round} de {tot_rounds}. Evalúa la motivación: clubes que pelean títulos o permanencia rinden al límite, mientras que equipos en zona media sin objetivos suelen registrar desempeños irregulares.",
                "badge_bg": "bg-amber-950/90 text-amber-300 border-amber-600/60"
            }

    if is_annual_closing_month:
        return {
            "is_closing_phase": True,
            "phase_type": "closing_stretch",
            "stage_label": "Tramo Final de Torneo",
            "alert_title": "🏁 Cierre de Año Calendario",
            "alert_message": "Torneo en sus semanas decisivas de fin de año. Revisa los objetivos puntuales de cada equipo antes de apostar a cuotas desbalanceadas.",
            "badge_bg": "bg-amber-950/90 text-amber-300 border-amber-600/60"
        }

    return {
        "is_closing_phase": False,
        "phase_type": "regular",
        "stage_label": f"Jornada {cur_round}" if cur_round else "",
        "alert_title": "",
        "alert_message": "",
        "badge_bg": ""
    }

def generate_dynamic_live_stats(home_name: str, away_name: str, score_h: int, score_a: int, minute: int, h_ratings: dict = None, a_ratings: dict = None) -> dict:
    """
    Genera estadísticas de partido en vivo completamente dinámicas, asimétricas y realistas
    para tiros a puerta, tiros totales, córners, faltas y posesión.
    Garantiza que tiros a puerta >= goles, tiros totales > tiros a puerta, y que ambos
    equipos tengan cifras diferenciadas y coherentes con el flujo del juego.
    """
    h_hash = deterministic_hash(home_name)
    a_hash = deterministic_hash(away_name)
    comb_hash = deterministic_hash(f"{home_name}_{away_name}_{minute}")

    h_att = h_ratings.get("attack", 2.1) if h_ratings else 2.1
    a_att = a_ratings.get("attack", 1.8) if a_ratings else 1.8

    diff = score_h - score_a
    base_poss = 51 + (diff * 2) + int((h_att - a_att) * 7) + ((h_hash % 7) - 3)
    poss_h = max(36, min(68, base_poss))
    poss_a = 100 - poss_h

    m_factor = max(0.15, minute / 90.0)

    # Tiros a puerta: garantizado mayor o igual a los goles anotados
    shots_h = max(score_h, round(m_factor * (h_att * 2.7 + (poss_h / 12.0) + (h_hash % 3))))
    shots_a = max(score_a, round(m_factor * (a_att * 2.4 + (poss_a / 13.0) + (a_hash % 3))))
    if shots_h == shots_a:
        if poss_h >= poss_a:
            shots_h += 1
        else:
            shots_a += 1

    # Tiros totales: siempre mayor a tiros a puerta
    extra_h = max(2, round(shots_h * 1.25) + (comb_hash % 4))
    extra_a = max(2, round(shots_a * 1.15) + ((comb_hash // 4) % 4))
    total_shots_h = shots_h + extra_h
    total_shots_a = shots_a + extra_a

    # Córners: asimétricos y crecientes con el minuto
    corners_h = max(1, round(m_factor * (3.8 + (poss_h / 14.0) + (h_hash % 3))))
    corners_a = max(0, round(m_factor * (2.7 + (poss_a / 16.0) + (a_hash % 3))))
    if corners_h == corners_a:
        corners_h += 1

    # Faltas y tarjetas
    fouls_h = max(2, round(m_factor * (7 + (a_hash % 5))))
    fouls_a = max(3, round(m_factor * (8 + (h_hash % 5))))
    yellows_h = 1 if minute > 28 and (h_hash % 3 == 0) else (2 if minute > 70 else 0)
    yellows_a = 1 if minute > 32 else (2 if minute > 65 and (a_hash % 2 == 0) else 0)

    return {
        "possession_home": poss_h,
        "possession_away": poss_a,
        "shots_on_target_home": shots_h,
        "shots_on_target_away": shots_a,
        "total_shots_home": total_shots_h,
        "total_shots_away": total_shots_a,
        "corners_home": corners_h,
        "corners_away": corners_a,
        "fouls_home": fouls_h,
        "fouls_away": fouls_a,
        "yellow_cards_home": yellows_h,
        "yellow_cards_away": yellows_a,
        "dangerous_attacks_home": round(poss_h * 0.88 + (minute * 0.18)),
        "dangerous_attacks_away": round(poss_a * 0.82 + (minute * 0.14))
    }

_espn_event_cache = {}

def fetch_espn_event_real_stats(event_id: str, allow_network: bool = True) -> dict:
    """
    Consulta las estadísticas oficiales en vivo de ESPN (boxscore en tiempo real):
    tiros a puerta, tiros totales, córners reales, posesión exacta, faltas y tarjetas.
    Usa caché con TTL de 30s para máxima rapidez.
    """
    global _espn_event_cache
    now = time.time()
    if event_id in _espn_event_cache:
        cached = _espn_event_cache[event_id]
        if now - cached["timestamp"] < 45:
            return cached["data"]

    if not allow_network:
        return None

    if len(_espn_event_cache) > 40:
        oldest_k = next(iter(_espn_event_cache))
        _espn_event_cache.pop(oldest_k, None)

    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/all/summary?event={event_id}"
    try:
        resp = requests.get(url, timeout=2.5)
        if resp.status_code == 200:
            data = resp.json()
            header = data.get("header", {})
            league_obj = header.get("league", {})
            season_obj = header.get("season", {})
            league_name = league_obj.get("name", "") or season_obj.get("name", "")
            league_id = str(league_obj.get("id", ""))
            league_slug = str(league_obj.get("slug", ""))

            boxscore = data.get("boxscore", {})
            teams = boxscore.get("teams", [])
            header_comps = header.get("competitions", [{}])[0].get("competitors", [])

            home_id = next((str(c.get("id")) for c in header_comps if c.get("homeAway") == "home"), None)
            away_id = next((str(c.get("id")) for c in header_comps if c.get("homeAway") == "away"), None)

            home_team_stats = None
            away_team_stats = None

            for t in teams:
                t_id = str(t.get("team", {}).get("id", ""))
                if home_id and t_id == home_id:
                    home_team_stats = t
                elif away_id and t_id == away_id:
                    away_team_stats = t

            if not home_team_stats and len(teams) >= 1:
                home_team_stats = teams[0]
            if not away_team_stats and len(teams) >= 2:
                away_team_stats = teams[1]

            def extract_team_stats(t_obj):
                if not t_obj:
                    return {}
                st = {}
                for s in t_obj.get("statistics", []):
                    st[s.get("name", "")] = s.get("displayValue", "")
                return st

            st_h = extract_team_stats(home_team_stats)
            st_a = extract_team_stats(away_team_stats)

            def parse_stat_int(val, default=0):
                try:
                    return int(str(val).split(".")[0].strip())
                except Exception:
                    return default

            def parse_stat_float(val, default=50.0):
                try:
                    return float(str(val).replace("%", "").strip())
                except Exception:
                    return default

            poss_h = round(parse_stat_float(st_h.get("possessionPct"), 50.0))
            poss_a = 100 - poss_h
            shots_h = parse_stat_int(st_h.get("shotsOnTarget"), 0)
            shots_a = parse_stat_int(st_a.get("shotsOnTarget"), 0)
            tot_h = parse_stat_int(st_h.get("totalShots"), shots_h)
            tot_a = parse_stat_int(st_a.get("totalShots"), shots_a)
            corn_h = parse_stat_int(st_h.get("wonCorners"), 0)
            corn_a = parse_stat_int(st_a.get("wonCorners"), 0)
            fouls_h = parse_stat_int(st_h.get("foulsCommitted"), 0)
            fouls_a = parse_stat_int(st_a.get("foulsCommitted"), 0)
            yc_h = parse_stat_int(st_h.get("yellowCards"), 0)
            yc_a = parse_stat_int(st_a.get("yellowCards"), 0)

            res = {
                "league_name": league_name,
                "league_id": league_id,
                "league_slug": league_slug,
                "stats": {
                    "possession_home": poss_h,
                    "possession_away": poss_a,
                    "shots_on_target_home": shots_h,
                    "shots_on_target_away": shots_a,
                    "total_shots_home": tot_h,
                    "total_shots_away": tot_a,
                    "corners_home": corn_h,
                    "corners_away": corn_a,
                    "fouls_home": fouls_h,
                    "fouls_away": fouls_a,
                    "yellow_cards_home": yc_h,
                    "yellow_cards_away": yc_a,
                    "dangerous_attacks_home": round(poss_h * 0.9),
                    "dangerous_attacks_away": round(poss_a * 0.9),
                    "is_real_live": True
                }
            }
            _espn_event_cache[event_id] = {"data": res, "timestamp": now}
            return res
    except Exception as ex:
        _espn_event_cache[event_id] = {"data": None, "timestamp": now}
        print(f"[ESPN] Error fetching event stats {event_id}: {ex}")
    return None

def find_scraped_h2h(home_name: str, away_name: str):
    """
    Busca si el partido en vivo ya existe en la base de datos oficial escrapeada (data/*.json).
    Si existe, devuelve su H2H verificado oficial de FotMob para que coincida exactamente 1:1
    entre la tarjeta pre-partido y la tarjeta en vivo.
    """
    def clean_team_key(name):
        return re.sub(r'[^a-z0-9]', '', (name or '').lower())

    h_norm = clean_team_key(home_name)
    a_norm = clean_team_key(away_name)
    if not h_norm or not a_norm:
        return None

    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base_dir, "data")
    if not os.path.exists(data_dir):
        return None

    for fname in os.listdir(data_dir):
        if fname.endswith("_real.json"):
            fpath = os.path.join(data_dir, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    payload = json.load(f)
                matches = payload.get("upcoming_matches", [])
                for m in matches:
                    mh = clean_team_key(m.get("home_team", ""))
                    ma = clean_team_key(m.get("away_team", ""))
                    if ((h_norm in mh or mh in h_norm) and (a_norm in ma or ma in a_norm)) or \
                       ((h_norm in ma or ma in h_norm) and (a_norm in mh or mh in a_norm)):
                        h2h = m.get("h2h")
                        if h2h and (h2h.get("head_to_head") or h2h.get("home_last_5")):
                            return h2h
            except Exception:
                continue
    return None

def fetch_espn_live_soccer():
    """
    Obtiene partidos de fútbol en vivo transmitidos por ESPN (incluye selecciones como México, Concacaf, Conmebol, etc.).
    Soporta reconocimiento nativo de medio tiempo (descanso/HT) y vinculación con el H2H oficial pre-partido.
    """
    try:
        url = "https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard"
        resp = requests.get(url, timeout=3.5)
        if resp.status_code == 200:
            events = resp.json().get("events", [])
            live_events = [e for e in events if e.get("status", {}).get("type", {}).get("state") == "in"]
            
            # Prefetch no-bloqueante de detalles y estadísticas para eventos en vivo
            event_ids = [str(e.get("id")) for e in live_events if e.get("id")]
            if event_ids:
                try:
                    from concurrent.futures import ThreadPoolExecutor, wait
                    executor = ThreadPoolExecutor(max_workers=4)
                    futures = [executor.submit(fetch_espn_event_real_stats, eid, True) for eid in event_ids[:6]]
                    wait(futures, timeout=2.0)
                    executor.shutdown(wait=False, cancel_futures=True)
                except Exception:
                    pass

            live_list = []
            for e in live_events:
                    comp = e.get("competitions", [{}])[0]
                    competitors = comp.get("competitors", [])
                    home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0] if competitors else {})
                    away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1] if len(competitors) > 1 else {})

                    home_name = home.get("team", {}).get("displayName", "Local")
                    away_name = away.get("team", {}).get("displayName", "Visitante")
                    score_h = int(home.get("score", 0) or 0)
                    score_a = int(away.get("score", 0) or 0)

                    # Detección precisa de Medio Tiempo / Descanso (Halftime)
                    status_type = e.get("status", {}).get("type", {})
                    state_name = str(status_type.get("name", "")).upper()
                    state_desc = str(status_type.get("description", "")).lower()
                    state_detail = str(status_type.get("detail", "")).upper()
                    state_short = str(status_type.get("shortDetail", "")).upper()
                    clock_raw = str(e.get("status", {}).get("displayClock", "")).strip()

                    is_halftime = (
                        state_name in ("STATUS_HALFTIME", "STATUS_END_OF_HALF", "STATUS_INTERMISSION")
                        or any(k in state_desc for k in ["halftime", "half time", "descanso", "medio tiempo", "entretiempo"])
                        or state_detail in ("HT", "HALFTIME")
                        or state_short in ("HT", "HALFTIME")
                        or "ht" in clock_raw.lower()
                    )

                    if is_halftime:
                        minute = 45
                        display_clock = "Descanso (HT)"
                        clock_label = "HT"
                    else:
                        clean_clock = clock_raw.replace("'", "").strip()
                        if "+" in clean_clock:
                            try:
                                minute = int(clean_clock.split("+")[0].strip())
                            except Exception:
                                minute = 45
                            display_clock = clock_raw
                        else:
                            digits = re.findall(r'\d+', clean_clock)
                            minute = int(digits[0]) if digits else 65
                            display_clock = f"{minute}'"
                        clock_label = display_clock

                    event_id = str(e.get('id', ''))
                    real_event_info = fetch_espn_event_real_stats(event_id, allow_network=False) if event_id else None

                    espn_lid = ""
                    uid = e.get("uid", "")
                    if "~l:" in uid:
                        try:
                            espn_lid = uid.split("~l:")[1].split("~")[0]
                        except Exception:
                            pass
                    if not espn_lid and real_event_info and real_event_info.get("league_id"):
                        espn_lid = real_event_info["league_id"]

                    league_slug = ""
                    if real_event_info and real_event_info.get("league_slug"):
                        league_slug = real_event_info["league_slug"]
                    if not league_slug and espn_lid:
                        league_slug = _ESPN_ID_TO_SOCCER_SLUG.get(str(espn_lid), "")

                    raw_league = ""
                    if league_slug:
                        raw_league = league_slug
                    elif real_event_info and real_event_info.get("league_name") and real_event_info.get("league_name").lower() not in ("clausura", "apertura", "regular-season", "league-phase", "group-stage"):
                        raw_league = real_event_info["league_name"]
                    elif real_event_info and real_event_info.get("league_name"):
                        raw_league = real_event_info["league_name"]
                    if not raw_league or raw_league.lower() in ("clausura", "apertura", "regular-season", "pre-season"):
                        raw_league = e.get("season", {}).get("slug", "") or comp.get("league", {}).get("description", "Amistoso Internacional")
                    if "mexico" in home_name.lower() or "chile" in away_name.lower() or "méxico" in home_name.lower():
                        raw_league = "Selecciones FIFA - Amistoso Internacional"

                    league_title, country_name, flag = get_league_and_country_info(raw_league, "football", home_name, away_name, espn_league_id=espn_lid)
                    if not league_slug:
                        league_slug = _infer_soccer_slug_from_title(league_title)
                    if not _is_allowed_espn_soccer_event(espn_lid, league_slug):
                        continue
                    home_id_str = str(home.get("team", {}).get("id", home.get("id", "")) or "")
                    away_id_str = str(away.get("team", {}).get("id", away.get("id", "")) or "")
                    c_code = _get_country_code(country_name)

                    # Garantizar que el H2H en vivo coincida 1:1 con el H2H de pre-partido si existe en el sistema
                    matched_h2h = find_scraped_h2h(home_name, away_name)
                    if matched_h2h and (matched_h2h.get("head_to_head") or matched_h2h.get("home_last_5")):
                        h2h_data = matched_h2h
                    else:
                        h2h_data = generate_match_h2h(home_name, away_name, "football", league_title, country=country_name)

                    h_ratings = get_football_team_ratings(home_name, league_title, recent_matches=h2h_data.get("home_last_5"), venue_role="home")
                    a_ratings = get_football_team_ratings(away_name, league_title, recent_matches=h2h_data.get("away_last_5"), venue_role="away")

                    if real_event_info and real_event_info.get("stats"):
                        live_stats = real_event_info["stats"]
                    else:
                        live_stats = generate_dynamic_live_stats(home_name, away_name, score_h, score_a, minute, h_ratings, a_ratings)

                    pred = calculate_live_probabilities(score_h, score_a, minute, h_ratings, a_ratings, live_stats, is_halftime=is_halftime)
                    ai_resp = generate_live_ai_analysis({
                        "home_team": home_name,
                        "away_team": away_name,
                        "league": league_title,
                        "is_halftime": is_halftime,
                        "display_clock": display_clock
                    }, pred, live_stats)

                    home_logo = home.get("team", {}).get("logo") or get_team_logo(home_name, "football")
                    away_logo = away.get("team", {}).get("logo") or get_team_logo(away_name, "football")
                    enrich_h2h_with_logos(h2h_data, home_team=home_name, away_team=away_name, home_logo=home_logo, away_logo=away_logo)

                    live_list.append({
                        "id": f"espn_soc_{event_id}",
                        "match_id": event_id,
                        "espn_league_slug": league_slug,
                        "sport": "football",
                        "league": league_title,
                        "country": country_name,
                        "country_code": c_code,
                        "league_flag": flag,
                        "country_flag": flag,
                        "home_team": home_name,
                        "away_team": away_name,
                        "home_id": home_id_str,
                        "away_id": away_id_str,
                        "home_logo": home_logo,
                        "away_logo": away_logo,
                        "minute": minute,
                        "display_clock": display_clock,
                        "clock_label": clock_label,
                        "is_halftime": is_halftime,
                        "score_home": score_h,
                        "score_away": score_a,
                        "home_stats": h_ratings,
                        "away_stats": a_ratings,
                        "data_quality": h_ratings.get("data_quality", "real_stats"),
                        "live_stats": live_stats,
                        "prediction": pred,
                        "season_phase": analyze_season_phase(raw_league, league_title, "", str(e.get("date", ""))[:10]),
                        "h2h": h2h_data,
                        "ai_analysis": ai_resp,
                        "is_live": True,
                        "is_external": True,
                        "source_api": "ESPN Live"
                    })
            if live_list:
                print(f"[ESPN REAL] Se cargaron {len(live_list)} partidos de fútbol en vivo (incluyendo Selecciones).")
            return live_list
    except Exception as ex:
        print(f"[ESPN] Error al consultar fútbol en vivo: {ex}")
    return []

_NBA_STANDINGS_LOCK = threading.Lock()
_nba_standings_cache = {"data": {}, "timestamp": 0}
_NBA_TEAM_SCHEDULE_LOCK = threading.Lock()
_nba_team_schedule_cache = {}  # {team_id_season: {"events": [...], "timestamp": ts}}
_NBA_EVENT_Q1_LOCK = threading.Lock()
_nba_event_q1_cache = {}  # {event_id: {"home_q1": int, "away_q1": int, "total_q1": int}}


def _fetch_espn_nba_q1_scores(event_ids: list) -> dict:
    """
    Obtiene de ESPN Summary los puntos reales del 1º cuarto (Q1) para una lista de event_ids NBA,
    con caché en memoria (partidos finalizados no cambian) y consultas concurrentes.
    """
    unique_ids = []
    seen = set()
    for eid in (event_ids or []):
        s_id = str(eid or "").strip()
        if s_id and s_id not in seen:
            seen.add(s_id)
            unique_ids.append(s_id)

    if not unique_ids:
        return {}

    results = {}
    missing = []
    with _NBA_EVENT_Q1_LOCK:
        for s_id in unique_ids:
            if s_id in _nba_event_q1_cache:
                results[s_id] = _nba_event_q1_cache[s_id]
            else:
                missing.append(s_id)

    if not missing:
        return results

    def _fetch_one(s_id: str):
        url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={s_id}"
        try:
            resp = requests.get(url, timeout=6)
            if resp.status_code != 200:
                return s_id, None
            data = resp.json()
            comp = ((data.get("header") or {}).get("competitions") or [{}])[0]
            comps = comp.get("competitors") or []
            if len(comps) < 2:
                return s_id, None
            h_c = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
            a_c = next((c for c in comps if c.get("homeAway") == "away"), comps[1])

            def _extract_q1(c):
                ls = c.get("linescores") or []
                if not ls:
                    return None
                first = ls[0]
                if isinstance(first, dict):
                    val = first.get("value") if first.get("value") is not None else first.get("displayValue")
                else:
                    val = first
                if val is None or val == "":
                    return None
                try:
                    return int(round(float(val)))
                except Exception:
                    return None

            q1_h = _extract_q1(h_c)
            q1_a = _extract_q1(a_c)
            if q1_h is None or q1_a is None:
                return s_id, None
            return s_id, {
                "home_q1": q1_h,
                "away_q1": q1_a,
                "total_q1": q1_h + q1_a,
            }
        except Exception:
            return s_id, None

    try:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(8, len(missing))) as executor:
            for s_id, parsed in executor.map(_fetch_one, missing):
                if parsed is not None:
                    results[s_id] = parsed
                    with _NBA_EVENT_Q1_LOCK:
                        _nba_event_q1_cache[s_id] = parsed
    except Exception as ex:
        print(f"[ESPN NBA Q1] Error obteniendo Q1 en paralelo: {ex}")

    return results


_NBA_INJURIES_LOCK = threading.Lock()
_nba_injuries_cache = {"data": {}, "timestamp": 0}
_NBA_FF_LOCK = threading.Lock()
_nba_ff_cache = {}  # {team_id: {"data": {...}, "timestamp": ts}}
_NHL_INJURIES_LOCK = threading.Lock()
_nhl_injuries_cache = {"data": {}, "timestamp": 0}


def _norm_team_key(name: str) -> str:
    return "".join(ch for ch in (name or "").lower() if ch.isalnum() or ch == " ").strip()


def fetch_espn_nba_injuries(force: bool = False) -> dict:
    """
    Obtiene el reporte oficial de lesiones/bajas de toda la NBA desde ESPN en una sola petición (caché 15 min).
    """
    now = time.time()
    if not force and _nba_injuries_cache["data"] and (now - _nba_injuries_cache["timestamp"] < 900):
        return _nba_injuries_cache["data"]

    with _NBA_INJURIES_LOCK:
        now = time.time()
        if not force and _nba_injuries_cache["data"] and (now - _nba_injuries_cache["timestamp"] < 900):
            return _nba_injuries_cache["data"]
        try:
            r = requests.get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries", timeout=7)
            if r.status_code == 200:
                mapping = {}
                for team_blk in r.json().get("injuries", []):
                    t_name = team_blk.get("displayName") or ""
                    t_id = str(team_blk.get("id") or "")
                    players = []
                    for item in team_blk.get("injuries", []):
                        ath = item.get("athlete") or {}
                        pname = ath.get("displayName") or ath.get("shortName") or ""
                        pos = ((ath.get("position") or {}).get("abbreviation") or "").strip()
                        status = str(item.get("status") or "").strip()
                        detail = str(((item.get("details") or {}).get("type") or item.get("shortComment") or "")).strip()
                        if pname and status:
                            players.append({
                                "player": pname,
                                "position": pos,
                                "status": status,
                                "detail": detail[:90]
                            })
                    if t_name:
                        mapping[_norm_team_key(t_name)] = players
                    if t_id:
                        mapping[f"id_{t_id}"] = players
                _nba_injuries_cache["data"] = mapping
                _nba_injuries_cache["timestamp"] = now
        except Exception as ex:
            print(f"[ESPN NBA INJURIES] Error: {ex}")
        return _nba_injuries_cache.get("data", {}) or {}


def get_nba_team_injuries(team_name: str, team_id=None, inj_map: dict = None) -> dict:
    """
    Retorna resumen estructurado de lesionados y penalización calibrada Off/Def para un equipo NBA.
    """
    data = inj_map if inj_map is not None else fetch_espn_nba_injuries()
    players = []
    if team_id and f"id_{team_id}" in data:
        players = data[f"id_{team_id}"]
    else:
        nk = _norm_team_key(team_name)
        if nk in data:
            players = data[nk]
        else:
            for k, v in data.items():
                if not k.startswith("id_") and (nk in k or k in nk):
                    players = v
                    break

    out_list = []
    q_list = []
    for p in players:
        st_l = (p.get("status") or "").lower()
        if "out" in st_l or "susp" in st_l or "doubtful" in st_l:
            out_list.append(p)
        elif "day" in st_l or "question" in st_l or "prob" in st_l:
            q_list.append(p)

    # Impacto calibrado con rendimientos decrecientes y tope seguro
    eff_out = len(out_list) + 0.35 * len(q_list)
    if eff_out <= 0:
        off_pen, def_pen = 0.0, 0.0
    else:
        first_two = min(2.0, eff_out)
        extra = max(0.0, eff_out - 2.0)
        off_pen = round(min(3.5, first_two * 0.90 + extra * 0.40), 2)
        def_pen = round(min(2.4, first_two * 0.60 + extra * 0.25), 2)

    return {
        "out_count": len(out_list),
        "q_count": len(q_list),
        "off_penalty": off_pen,
        "def_penalty": def_pen,
        "players": (out_list + q_list)[:6]
    }


def fetch_espn_nba_team_four_factors(team_id: str) -> dict:
    """
    Calcula los Cuatro Factores reales de temporada (eFG%, TOV%, ORB%, FTR) y Pace estimado
    desde ESPN Team Statistics (caché 2h por equipo).
    """
    tid = str(team_id or "").strip()
    if not tid:
        return {}
    now = time.time()
    cached = _nba_ff_cache.get(tid)
    if cached and (now - cached.get("timestamp", 0) < 7200):
        return cached.get("data", {})

    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{tid}/statistics", timeout=6)
        if r.status_code != 200:
            return {}
        cats = (((r.json().get("results") or {}).get("stats") or {}).get("categories") or [])
        smap = {}
        for c in cats:
            for s in (c.get("stats") or []):
                if s.get("name") and s.get("value") is not None:
                    try:
                        smap[s["name"]] = float(s["value"])
                    except Exception:
                        pass

        fgm = smap.get("avgFieldGoalsMade")
        fga = smap.get("avgFieldGoalsAttempted")
        tpm = smap.get("avgThreePointFieldGoalsMade") or 0.0
        fta = smap.get("avgFreeThrowsAttempted") or 0.0
        orb = smap.get("avgOffensiveRebounds") or 0.0
        tov = smap.get("avgTurnovers") or 0.0
        drb = smap.get("avgDefensiveRebounds") or 32.5
        gp = smap.get("gamesPlayed") or 0.0

        if not (fgm and fga and fga > 20 and gp >= 3):
            return {}

        efg_pct = round(((fgm + 0.5 * tpm) / fga) * 100.0, 1)
        denom_tov = fga + 0.44 * fta + tov
        tov_pct = round((tov / denom_tov) * 100.0, 1) if denom_tov > 0 else 13.5
        orb_pct = round((orb / (orb + max(28.0, drb * 0.98))) * 100.0, 1)
        ftr = round(fta / fga, 3)
        pace_est = round(max(94.5, min(105.5, fga - orb + tov + 0.44 * fta)), 1)

        ff = {
            "efg_pct": efg_pct,
            "tov_pct": tov_pct,
            "orb_pct": orb_pct,
            "ftr": ftr,
            "pace_est": pace_est,
        }
        with _NBA_FF_LOCK:
            _nba_ff_cache[tid] = {"data": ff, "timestamp": now}
        return ff
    except Exception:
        return {}


def fetch_espn_nhl_injuries(force: bool = False) -> dict:
    """
    Obtiene el reporte oficial de lesiones de toda la NHL desde ESPN en una sola petición (caché 15 min).
    """
    now = time.time()
    if not force and _nhl_injuries_cache["data"] and (now - _nhl_injuries_cache["timestamp"] < 900):
        return _nhl_injuries_cache["data"]

    with _NHL_INJURIES_LOCK:
        now = time.time()
        if not force and _nhl_injuries_cache["data"] and (now - _nhl_injuries_cache["timestamp"] < 900):
            return _nhl_injuries_cache["data"]
        try:
            r = requests.get("https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries", timeout=7)
            if r.status_code == 200:
                mapping = {}
                for team_blk in r.json().get("injuries", []):
                    t_name = team_blk.get("displayName") or ""
                    t_id = str(team_blk.get("id") or "")
                    players = []
                    for item in team_blk.get("injuries", []):
                        ath = item.get("athlete") or {}
                        pname = ath.get("displayName") or ath.get("shortName") or ""
                        pos = ((ath.get("position") or {}).get("abbreviation") or "").strip()
                        status = str(item.get("status") or "").strip()
                        detail = str(((item.get("details") or {}).get("type") or item.get("shortComment") or "")).strip()
                        if pname and status:
                            players.append({
                                "player": pname,
                                "position": pos,
                                "status": status,
                                "detail": detail[:90]
                            })
                    if t_name:
                        mapping[_norm_team_key(t_name)] = players
                    if t_id:
                        mapping[f"id_{t_id}"] = players
                _nhl_injuries_cache["data"] = mapping
                _nhl_injuries_cache["timestamp"] = now
        except Exception as ex:
            print(f"[ESPN NHL INJURIES] Error: {ex}")
        return _nhl_injuries_cache.get("data", {}) or {}


def get_nhl_team_injuries(team_name: str, team_id=None, inj_map: dict = None) -> dict:
    data = inj_map if inj_map is not None else fetch_espn_nhl_injuries()
    players = []
    if team_id and f"id_{team_id}" in data:
        players = data[f"id_{team_id}"]
    else:
        nk = _norm_team_key(team_name)
        if nk in data:
            players = data[nk]
        else:
            for k, v in data.items():
                if not k.startswith("id_") and (nk in k or k in nk):
                    players = v
                    break

    out_list = []
    q_list = []
    goalie_out = False
    for p in players:
        st_l = (p.get("status") or "").lower()
        pos_u = (p.get("position") or "").upper()
        if "out" in st_l or "ir" in st_l or "injured reserve" in st_l or "susp" in st_l:
            out_list.append(p)
            if pos_u == "G":
                goalie_out = True
        elif "day" in st_l or "question" in st_l:
            q_list.append(p)

    skater_eff = max(0.0, len(out_list) - (1 if goalie_out else 0)) + 0.35 * len(q_list)
    gf_pen = round(min(0.24, skater_eff * 0.04), 2)
    ga_pen = round(min(0.22, skater_eff * 0.03 + (0.12 if goalie_out else 0.0)), 2)
    sv_pen = 0.8 if goalie_out else 0.0
    return {
        "out_count": len(out_list),
        "q_count": len(q_list),
        "goalie_out": goalie_out,
        "gf_penalty": gf_pen,
        "ga_penalty": ga_pen,
        "sv_penalty": sv_pen,
        "players": (out_list + q_list)[:6]
    }


def fetch_espn_nba_standings(force: bool = False) -> dict:
    """
    Obtiene estadísticas oficiales de temporada de todos los equipos NBA desde ESPN Standings
    (avgPointsFor, avgPointsAgainst, record overall/Home/Road, streak, diferencial). Caché de 1h.
    """
    global _nba_standings_cache
    now = time.time()
    if not force and _nba_standings_cache["data"] and (now - _nba_standings_cache["timestamp"] < 3600):
        return _nba_standings_cache["data"]

    with _NBA_STANDINGS_LOCK:
        now = time.time()
        if not force and _nba_standings_cache["data"] and (now - _nba_standings_cache["timestamp"] < 3600):
            return _nba_standings_cache["data"]
        try:
            url = "https://site.api.espn.com/apis/v2/sports/basketball/nba/standings"
            resp = requests.get(url, timeout=7)
            if resp.status_code == 200:
                sd = resp.json()
                mapping = {}
                for ch in sd.get("children", []):
                    entries = ch.get("standings", {}).get("entries", [])
                    for entry in entries:
                        t_obj = entry.get("team", {}) or {}
                        tid = str(t_obj.get("id", "") or "")
                        dname = str(t_obj.get("displayName", "") or "")
                        sname = str(t_obj.get("shortDisplayName", "") or "")
                        abbr = str(t_obj.get("abbreviation", "") or "")
                        logo = t_obj.get("logo") or ((t_obj.get("logos") or [{}])[0].get("href", ""))

                        info = {
                            "team_id": tid,
                            "displayName": dname,
                            "shortDisplayName": sname,
                            "abbreviation": abbr,
                            "logo": logo,
                        }
                        for st in entry.get("stats", []):
                            name = st.get("name")
                            if not name:
                                continue
                            val = st.get("value")
                            disp = st.get("displayValue")
                            if name in ("avgPointsFor", "avgPointsAgainst", "differential", "winPercent", "wins", "losses", "playoffSeed"):
                                try:
                                    info[name] = float(val if val is not None else disp)
                                except Exception:
                                    pass
                            elif name in ("overall", "Home", "Road", "Last Ten Games", "streak"):
                                info[name] = disp or (str(val) if val is not None else "")

                        if tid:
                            mapping[f"id:{tid}"] = info
                        if dname:
                            mapping[dname.lower()] = info
                        if sname:
                            mapping[sname.lower()] = info
                        if abbr:
                            mapping[f"abbr:{abbr.lower()}"] = info

                if mapping:
                    _nba_standings_cache["data"] = mapping
                    _nba_standings_cache["timestamp"] = now
                    return mapping
        except Exception as ex:
            print(f"[ESPN NBA STANDINGS] Error al consultar clasificación NBA: {ex}")
        return _nba_standings_cache.get("data", {}) or {}


def get_nba_standing_for_team(standings_map: dict, team_name: str, team_id=None):
    if not standings_map:
        return None
    if team_id:
        res = standings_map.get(f"id:{str(team_id)}")
        if res:
            return res
    t_low = (team_name or "").lower().strip()
    if t_low in standings_map:
        return standings_map[t_low]
    for k, v in standings_map.items():
        if k.startswith("id:") or k.startswith("abbr:"):
            continue
        if k in t_low or t_low in k:
            return v
    # Último intento por apodo (última palabra)
    words = [w for w in t_low.split() if len(w) > 3]
    for w in words:
        if w in standings_map:
            return standings_map[w]
    return None


def _extract_espn_nba_stat(stats_list: list, candidate_names: list, default=0.0) -> float:
    if not stats_list:
        return float(default)
    cand_lower = [c.lower() for c in candidate_names]
    for c_name in cand_lower:
        for st in stats_list:
            nm = str(st.get("name", "")).lower()
            if nm == c_name:
                raw = st.get("displayValue") if st.get("displayValue") is not None else st.get("value")
                try:
                    return float(str(raw).replace("%", "").strip())
                except Exception:
                    pass
    return float(default)


def _extract_espn_record_summary(competitor: dict) -> str:
    for r in (competitor.get("records") or []):
        if str(r.get("name", "")).lower() in ("overall", "ytd") or str(r.get("type", "")).lower() in ("total", "ytd"):
            if r.get("summary"):
                return str(r["summary"])
    return ""


def fetch_espn_nba_team_schedule(team_id: str, season: int = None) -> list:
    """
    Obtiene partidos finalizados recientes reales desde el calendario oficial de ESPN para un equipo NBA.
    """
    if not team_id:
        return []
    cache_key = f"{team_id}_{season or 'cur'}"
    now = time.time()
    cached = _nba_team_schedule_cache.get(cache_key)
    if cached and (now - cached.get("timestamp", 0) < 1800):
        return cached.get("events", [])

    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team_id}/schedule"
    if season:
        url += f"?season={season}"

    parsed = []
    try:
        resp = requests.get(url, timeout=6)
        if resp.status_code == 200:
            data = resp.json()
            for e in data.get("events", []):
                comp = (e.get("competitions") or [{}])[0]
                st_type = (comp.get("status") or {}).get("type") or {}
                if not st_type.get("completed"):
                    continue
                comps = comp.get("competitors") or []
                if len(comps) < 2:
                    continue
                h_c = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
                a_c = next((c for c in comps if c.get("homeAway") == "away"), comps[1])

                def _parse_sc(c):
                    sc = c.get("score")
                    if isinstance(sc, dict):
                        val = sc.get("value") if sc.get("value") is not None else sc.get("displayValue", 0)
                        return int(round(float(val or 0)))
                    try:
                        return int(round(float(sc or 0)))
                    except Exception:
                        return 0

                sc_h = _parse_sc(h_c)
                sc_a = _parse_sc(a_c)
                h_team_obj = h_c.get("team", {}) or {}
                a_team_obj = a_c.get("team", {}) or {}
                h_id = str(h_team_obj.get("id", h_c.get("id", "")) or "")
                a_id = str(a_team_obj.get("id", a_c.get("id", "")) or "")
                h_name = h_team_obj.get("displayName") or h_team_obj.get("shortDisplayName", "Local")
                a_name = a_team_obj.get("displayName") or a_team_obj.get("shortDisplayName", "Visitante")

                def _tlogo(t_obj):
                    if t_obj.get("logo"):
                        return t_obj["logo"]
                    logos = t_obj.get("logos") or []
                    if logos and isinstance(logos, list):
                        return logos[0].get("href", "")
                    return ""

                raw_date = e.get("date", "")
                date_ddmm = raw_date[:10]
                try:
                    dt_utc = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                    dt_gt = dt_utc.astimezone(timezone(timedelta(hours=-6)))
                    date_ddmm = dt_gt.strftime("%d/%m")
                except Exception:
                    pass

                parsed.append({
                    "id": str(e.get("id", "")),
                    "date": date_ddmm,
                    "raw_date": raw_date,
                    "home_id": h_id,
                    "away_id": a_id,
                    "home_team": h_name,
                    "away_team": a_name,
                    "home_score": sc_h,
                    "away_score": sc_a,
                    "home_logo": _tlogo(h_team_obj),
                    "away_logo": _tlogo(a_team_obj),
                    "winner": h_name if sc_h >= sc_a else a_name
                })
            # Más recientes primero
            parsed.sort(key=lambda x: x.get("raw_date", ""), reverse=True)
            with _NBA_TEAM_SCHEDULE_LOCK:
                _nba_team_schedule_cache[cache_key] = {"events": parsed, "timestamp": now}
    except Exception as ex:
        print(f"[ESPN NBA SCHEDULE] Error consultando equipo {team_id}: {ex}")
        if cached:
            return cached.get("events", [])
    return parsed


def fetch_espn_nba_team_h2h(home_id: str, away_id: str, home_name: str, away_name: str) -> dict:
    """
    Construye el historial real de últimos 5 partidos y duelos directos (Cara a Cara) NBA desde ESPN,
    incluyendo los puntos reales anotados y permitidos en el 1º cuarto (Q1) de cada encuentro.
    """
    fallback = generate_match_h2h(home_name, away_name, "nba", "NBA", country="Estados Unidos")
    if not home_id or not away_id:
        return fallback

    home_sched = fetch_espn_nba_team_schedule(str(home_id))
    away_sched = fetch_espn_nba_team_schedule(str(away_id))

    def _is_direct(ev, tid_a, tid_b):
        ids = {ev.get("home_id"), ev.get("away_id")}
        return str(tid_a) in ids and str(tid_b) in ids

    direct_evs = [ev for ev in home_sched if _is_direct(ev, home_id, away_id)]
    if len(direct_evs) < 3:
        # Complementar con temporada regular anterior en ESPN para tener hasta 5 duelos directos reales
        try:
            cur_year = datetime.now().year
            prev_season = cur_year if datetime.now().month >= 10 else cur_year - 1
            prev_sched = fetch_espn_nba_team_schedule(str(home_id), season=prev_season)
            seen_d = {ev["id"] for ev in direct_evs}
            for ev in prev_sched:
                if ev["id"] not in seen_d and _is_direct(ev, home_id, away_id):
                    direct_evs.append(ev)
                    seen_d.add(ev["id"])
        except Exception:
            pass

    q1_target_ids = (
        [ev.get("id") for ev in home_sched[:5]]
        + [ev.get("id") for ev in away_sched[:5]]
        + [ev.get("id") for ev in direct_evs[:5]]
    )
    q1_map = _fetch_espn_nba_q1_scores(q1_target_ids)

    def _to_last5(sched, tid, tname):
        out = []
        tname_l = (tname or "").lower()
        for ev in sched[:5]:
            is_h = (ev["home_id"] == str(tid)) or (ev["home_team"].lower() == tname_l)
            opp = ev["away_team"] if is_h else ev["home_team"]
            my_sc = ev["home_score"] if is_h else ev["away_score"]
            opp_sc = ev["away_score"] if is_h else ev["home_score"]
            item = {
                "date": ev["date"],
                "opponent": opp,
                "venue": "Local" if is_h else "Visitante",
                "match_home": ev["home_team"],
                "match_away": ev["away_team"],
                "home_score": ev["home_score"],
                "away_score": ev["away_score"],
                "score": f"{ev['home_score']} - {ev['away_score']}",
                "result": "W" if my_sc >= opp_sc else "L",
                "home_logo": ev.get("home_logo", ""),
                "away_logo": ev.get("away_logo", ""),
                "competition": "NBA"
            }
            q1 = q1_map.get(str(ev.get("id", "")))
            if q1:
                q1_h = q1["home_q1"]
                q1_a = q1["away_q1"]
                item["q1_home"] = q1_h
                item["q1_away"] = q1_a
                item["q1_team"] = q1_h if is_h else q1_a
                item["q1_opp"] = q1_a if is_h else q1_h
                item["q1_total"] = q1_h + q1_a
                item["q1_score"] = f"{q1_h} - {q1_a}"
            out.append(item)
        return out

    home_last_5 = _to_last5(home_sched, home_id, home_name)
    away_last_5 = _to_last5(away_sched, away_id, away_name)

    direct_list = []
    for ev in direct_evs[:5]:
        d_item = {
            "date": ev["date"],
            "competition": "NBA",
            "tournament": "NBA",
            "match_home": ev["home_team"],
            "match_away": ev["away_team"],
            "home_score": ev["home_score"],
            "away_score": ev["away_score"],
            "score": f"{ev['home_score']} - {ev['away_score']}",
            "winner": ev["winner"],
            "home_team": ev["home_team"],
            "away_team": ev["away_team"],
            "home_logo": ev.get("home_logo", ""),
            "away_logo": ev.get("away_logo", "")
        }
        q1 = q1_map.get(str(ev.get("id", "")))
        if q1:
            d_item["q1_home"] = q1["home_q1"]
            d_item["q1_away"] = q1["away_q1"]
            d_item["q1_total"] = q1["total_q1"]
            d_item["q1_score"] = f"{q1['home_q1']} - {q1['away_q1']}"
        direct_list.append(d_item)

    is_real_recent = bool(home_last_5 and away_last_5)
    final_home_5 = home_last_5 if home_last_5 else fallback["home_last_5"]
    final_away_5 = away_last_5 if away_last_5 else fallback["away_last_5"]
    final_direct = direct_list if direct_list else fallback["head_to_head"]

    h_q1_items = [m for m in home_last_5 if m.get("q1_team") is not None]
    a_q1_items = [m for m in away_last_5 if m.get("q1_team") is not None]
    q1_summary = {}
    if h_q1_items:
        q1_summary["home_q1_for"] = round(sum(m["q1_team"] for m in h_q1_items) / len(h_q1_items), 1)
        q1_summary["home_q1_against"] = round(sum(m["q1_opp"] for m in h_q1_items) / len(h_q1_items), 1)
        q1_summary["home_q1_total"] = round(sum(m["q1_total"] for m in h_q1_items) / len(h_q1_items), 1)
        q1_summary["home_q1_sample"] = len(h_q1_items)
    if a_q1_items:
        q1_summary["away_q1_for"] = round(sum(m["q1_team"] for m in a_q1_items) / len(a_q1_items), 1)
        q1_summary["away_q1_against"] = round(sum(m["q1_opp"] for m in a_q1_items) / len(a_q1_items), 1)
        q1_summary["away_q1_total"] = round(sum(m["q1_total"] for m in a_q1_items) / len(a_q1_items), 1)
        q1_summary["away_q1_sample"] = len(a_q1_items)
    if q1_summary.get("home_q1_for") is not None and q1_summary.get("away_q1_for") is not None:
        q1_summary["combined_q1_avg"] = round(q1_summary["home_q1_for"] + q1_summary["away_q1_for"], 1)
        q1_summary["matchup_q1_est"] = round(
            ((q1_summary["home_q1_for"] + q1_summary["away_q1_against"]) + (q1_summary["away_q1_for"] + q1_summary["home_q1_against"])) / 2.0,
            1
        )

    w_h = sum(1 for m in final_direct if m["winner"] == home_name or (home_name.lower() in str(m.get("winner", "")).lower()))
    w_a = sum(1 for m in final_direct if m["winner"] == away_name or (away_name.lower() in str(m.get("winner", "")).lower()))
    avg_pts = round(sum(m["home_score"] + m["away_score"] for m in final_direct) / float(len(final_direct) or 1), 1)

    return {
        "home_last_5": final_home_5,
        "away_last_5": final_away_5,
        "head_to_head": final_direct,
        "is_real": bool(is_real_recent or direct_list),
        "is_real_recent": is_real_recent,
        "has_q1_stats": bool(h_q1_items or a_q1_items),
        "q1_summary": q1_summary,
        "summary": {
            "home_wins": w_h,
            "draws": 0,
            "away_wins": w_a,
            "avg_goals": avg_pts,
            "text": f"{home_name} {w_h} victorias • {away_name} {w_a} victorias (últimos {len(final_direct)})"
        }
    }


def enrich_nba_match_with_real_h2h(match: dict) -> dict:
    """
    Enriquece bajo demanda un partido NBA (al abrir su modal /api/match/<id>) con H2H real de ESPN
    y recalibra ratings/predicción con sus últimos 5 partidos oficiales sin frenar la carga inicial.
    """
    if not match or match.get("sport") != "nba":
        return match
    if (match.get("h2h") or {}).get("is_real") and (match.get("h2h") or {}).get("has_q1_stats"):
        return match

    standings = fetch_espn_nba_standings()
    home_name = match.get("home_team", "")
    away_name = match.get("away_team", "")
    home_id = match.get("home_id")
    away_id = match.get("away_id")

    h_stand = get_nba_standing_for_team(standings, home_name, home_id)
    a_stand = get_nba_standing_for_team(standings, away_name, away_id)
    if not home_id and h_stand:
        home_id = h_stand.get("team_id")
    if not away_id and a_stand:
        away_id = a_stand.get("team_id")

    h2h_data = fetch_espn_nba_team_h2h(home_id, away_id, home_name, away_name)
    enrich_h2h_with_logos(
        h2h_data,
        home_team=home_name,
        away_team=away_name,
        home_logo=match.get("home_logo", ""),
        away_logo=match.get("away_logo", "")
    )
    match["h2h"] = h2h_data

    if h2h_data.get("is_real_recent") or h_stand or a_stand:
        inj_map = fetch_espn_nba_injuries()
        h_inj = get_nba_team_injuries(home_name, home_id, inj_map=inj_map)
        a_inj = get_nba_team_injuries(away_name, away_id, inj_map=inj_map)
        h_ff, a_ff = {}, {}
        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=2) as ff_ex:
                f_h = ff_ex.submit(fetch_espn_nba_team_four_factors, home_id)
                f_a = ff_ex.submit(fetch_espn_nba_team_four_factors, away_id)
                h_ff = f_h.result() or {}
                a_ff = f_a.result() or {}
        except Exception:
            pass

        h_ratings = get_nba_team_ratings(
            home_name,
            recent_matches=h2h_data.get("home_last_5"),
            venue_role="home",
            standing_info=h_stand,
            real_recent=bool(h2h_data.get("is_real_recent")),
            target_date=match.get("date_iso"),
            injuries_info=h_inj,
            four_factors=h_ff
        )
        a_ratings = get_nba_team_ratings(
            away_name,
            recent_matches=h2h_data.get("away_last_5"),
            venue_role="away",
            standing_info=a_stand,
            real_recent=bool(h2h_data.get("is_real_recent")),
            target_date=match.get("date_iso"),
            injuries_info=a_inj,
            four_factors=a_ff
        )
        q1_sum = h2h_data.get("q1_summary") or {}
        if q1_sum.get("home_q1_for") is not None:
            h_ratings["q1_avg_for"] = q1_sum["home_q1_for"]
            h_ratings["q1_avg_against"] = q1_sum["home_q1_against"]
            h_ratings["q1_avg_total"] = q1_sum["home_q1_total"]
            h_ratings["q1_sample"] = q1_sum.get("home_q1_sample", 0)
        if q1_sum.get("away_q1_for") is not None:
            a_ratings["q1_avg_for"] = q1_sum["away_q1_for"]
            a_ratings["q1_avg_against"] = q1_sum["away_q1_against"]
            a_ratings["q1_avg_total"] = q1_sum["away_q1_total"]
            a_ratings["q1_sample"] = q1_sum.get("away_q1_sample", 0)
        match["home_stats"] = h_ratings
        match["away_stats"] = a_ratings
        match["injuries"] = {
            "home": h_inj,
            "away": a_inj,
            "total_out": int(h_inj.get("out_count", 0)) + int(a_inj.get("out_count", 0))
        }
        if not match.get("is_live"):
            pred = calculate_nba_probabilities(h_ratings, a_ratings, home_team=home_name, away_team=away_name)
            match["prediction"] = pred
            match["data_quality"] = pred.get("data_quality", "real_stats")
            if not (match.get("ai_analysis") or {}).get("is_gemini"):
                match["ai_analysis"] = generate_nba_ai_analysis(match, pred)
            try:
                from calibration_tracker import record_prematch_snapshots
                record_prematch_snapshots([match], allow_update_pending=True)
            except Exception:
                pass

    return match


def _fetch_espn_scoreboard_events(sport_path: str, day_offsets=(0, 1, 2), include_default: bool = True, timeout: int = 8):
    """
    Consulta ESPN Scoreboard combinando el endpoint por defecto + fechas explícitas en hora de Guatemala (GMT-6),
    evitando que ESPN devuelva solo la jornada de ayer o se salte los partidos de hoy antes del mediodía.
    Retorna (events_dedup, fetch_ok).
    """
    from concurrent.futures import ThreadPoolExecutor

    gt_now = datetime.now(timezone(timedelta(hours=-6)))
    urls = []
    base = f"https://site.api.espn.com/apis/site/v2/sports/{sport_path}/scoreboard"
    if include_default:
        urls.append(base)
    seen_dates = set()
    for off in (day_offsets or ()):
        d_str = (gt_now + timedelta(days=int(off))).strftime("%Y%m%d")
        if d_str not in seen_dates:
            seen_dates.add(d_str)
            urls.append(f"{base}?dates={d_str}")

    def _grab(u):
        try:
            r = requests.get(u, timeout=timeout)
            if r.status_code == 200:
                return True, (r.json().get("events", []) or [])
        except Exception:
            pass
        return False, []

    events = []
    seen_ids = set()
    fetch_ok = False
    with ThreadPoolExecutor(max_workers=max(1, min(4, len(urls)))) as ex:
        for ok, evs in ex.map(_grab, urls):
            if ok:
                fetch_ok = True
            for ev in evs:
                eid = str(ev.get("id") or "")
                if eid and eid not in seen_ids:
                    seen_ids.add(eid)
                    events.append(ev)
                elif not eid:
                    events.append(ev)

    return events, fetch_ok


def fetch_espn_live_nba():
    """
    Obtiene partidos de la NBA en vivo transmitidos por ESPN con estadísticas reales de tiro/rebotes/asistencias,
    reloj exacto por cuarto/HT/OT y ratings oficiales de temporada.
    """
    try:
        standings = fetch_espn_nba_standings()
        events, fetch_ok = _fetch_espn_scoreboard_events("basketball/nba", day_offsets=(0,), include_default=True, timeout=7)
        if fetch_ok or events:
            live_list = []
            for e in events:
                status_obj = e.get("status", {}) or {}
                status_type = status_obj.get("type", {}) or {}
                state = status_type.get("state")
                if state == "in":
                    comp = (e.get("competitions") or [{}])[0]
                    competitors = comp.get("competitors", [])
                    if len(competitors) < 2:
                        continue
                    home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
                    away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])

                    home_team_obj = home.get("team", {}) or {}
                    away_team_obj = away.get("team", {}) or {}
                    home_id = str(home_team_obj.get("id", home.get("id", "")) or "")
                    away_id = str(away_team_obj.get("id", away.get("id", "")) or "")
                    home_name = home_team_obj.get("displayName", "Local")
                    away_name = away_team_obj.get("displayName", "Visitante")
                    score_h = int(float(home.get("score", 0) or 0))
                    score_a = int(float(away.get("score", 0) or 0))

                    period = int(status_obj.get("period", 1) or 1)
                    clock_secs = float(status_obj.get("clock", 0) or 0)
                    display_clock = str(status_obj.get("displayClock", "0:00") or "0:00")
                    st_name = str(status_type.get("name", "")).upper()
                    st_detail = str(status_type.get("shortDetail", "")).upper()
                    is_halftime = ("HALFTIME" in st_name) or ("HALFTIME" in st_detail) or ("HALF" in st_detail)

                    if is_halftime:
                        q_label = "HT (Descanso)"
                        q_param = "HT (Descanso)"
                        mins_rem = 24.0
                    elif period <= 4:
                        q_label = f"{period}Q {display_clock}"
                        q_param = f"Q{period}"
                        mins_rem = max(0.05, ((4 - period) * 12.0) + (clock_secs / 60.0))
                    else:
                        ot_n = period - 4
                        ot_tag = "OT" if ot_n == 1 else f"OT{ot_n}"
                        q_label = f"{ot_tag} {display_clock}"
                        q_param = ot_tag
                        mins_rem = max(0.05, clock_secs / 60.0)

                    home_lines = [int(round(float(l.get("value", 0) or 0))) for l in (home.get("linescores") or [])]
                    away_lines = [int(round(float(l.get("value", 0) or 0))) for l in (away.get("linescores") or [])]
                    q_scores = {}
                    for i in range(1, 5):
                        if i <= period and (i - 1 < len(home_lines) or i - 1 < len(away_lines)):
                            h_q = home_lines[i - 1] if i - 1 < len(home_lines) else 0
                            a_q = away_lines[i - 1] if i - 1 < len(away_lines) else 0
                            q_scores[f"{i}Q"] = f"{h_q}-{a_q}"
                        else:
                            q_scores[f"{i}Q"] = "-"
                    if period > 4 and len(home_lines) > 4 and len(away_lines) > 4:
                        for ot_idx in range(4, min(len(home_lines), len(away_lines))):
                            ot_lbl = "OT" if ot_idx == 4 else f"OT{ot_idx - 3}"
                            q_scores[ot_lbl] = f"{home_lines[ot_idx]}-{away_lines[ot_idx]}"

                    h_stand = get_nba_standing_for_team(standings, home_name, home_id)
                    a_stand = get_nba_standing_for_team(standings, away_name, away_id)
                    nba_inj_map = fetch_espn_nba_injuries()
                    h_inj = get_nba_team_injuries(home_name, home_id, inj_map=nba_inj_map)
                    a_inj = get_nba_team_injuries(away_name, away_id, inj_map=nba_inj_map)
                    h2h_data = generate_match_h2h(home_name, away_name, "nba", "NBA", country="Estados Unidos")
                    h_ratings = get_nba_team_ratings(home_name, venue_role="home", standing_info=h_stand, injuries_info=h_inj)
                    a_ratings = get_nba_team_ratings(away_name, venue_role="away", standing_info=a_stand, injuries_info=a_inj)

                    home_record = _extract_espn_record_summary(home) or (h_stand or {}).get("overall", "")
                    away_record = _extract_espn_record_summary(away) or (a_stand or {}).get("overall", "")

                    h_st_list = home.get("statistics") or []
                    a_st_list = away.get("statistics") or []
                    fg_h = round(_extract_espn_nba_stat(h_st_list, ["fieldGoalPct"], 45.5), 1)
                    fg_a = round(_extract_espn_nba_stat(a_st_list, ["fieldGoalPct"], 44.5), 1)
                    three_h = round(_extract_espn_nba_stat(h_st_list, ["threePointPct", "threePointFieldGoalPct"], 34.5), 1)
                    three_a = round(_extract_espn_nba_stat(a_st_list, ["threePointPct", "threePointFieldGoalPct"], 33.5), 1)
                    reb_h = int(round(_extract_espn_nba_stat(h_st_list, ["rebounds", "avgRebounds"], 16 + period * 7)))
                    reb_a = int(round(_extract_espn_nba_stat(a_st_list, ["rebounds", "avgRebounds"], 15 + period * 7)))
                    ast_h = int(round(_extract_espn_nba_stat(h_st_list, ["assists", "avgAssists"], 9 + period * 5)))
                    ast_a = int(round(_extract_espn_nba_stat(a_st_list, ["assists", "avgAssists"], 8 + period * 5)))
                    tov_h = int(round(_extract_espn_nba_stat(h_st_list, ["turnovers"], 3 + period * 3)))
                    tov_a = int(round(_extract_espn_nba_stat(a_st_list, ["turnovers"], 3 + period * 3)))

                    live_stats = {
                        "q_scores": q_scores,
                        "is_halftime": is_halftime,
                        "fg_pct_home": fg_h,
                        "fg_pct_away": fg_a,
                        "three_pct_home": three_h,
                        "three_pct_away": three_a,
                        "field_goal_pct_home": fg_h,
                        "field_goal_pct_away": fg_a,
                        "three_point_pct_home": three_h,
                        "three_point_pct_away": three_a,
                        "rebounds_home": reb_h,
                        "rebounds_away": reb_a,
                        "assists_home": ast_h,
                        "assists_away": ast_a,
                        "turnovers_home": tov_h,
                        "turnovers_away": tov_a,
                        "current_run": f"{home_name if score_h >= score_a else away_name} +{abs(score_h - score_a)}"
                    }

                    pred = calculate_nba_live_probabilities(
                        current_h=score_h,
                        current_a=score_a,
                        quarter=q_param,
                        mins_remaining=mins_rem,
                        home_stats=h_ratings,
                        away_stats=a_ratings,
                        live_stats=live_stats
                    )
                    ai_resp = generate_nba_live_ai_analysis({
                        "home_team": home_name,
                        "away_team": away_name,
                        "home_stats": h_ratings,
                        "away_stats": a_ratings,
                        "home_record": home_record,
                        "away_record": away_record
                    }, pred, live_stats)

                    home_logo = home_team_obj.get("logo") or get_team_logo(home_name, "nba")
                    away_logo = away_team_obj.get("logo") or get_team_logo(away_name, "nba")
                    enrich_h2h_with_logos(h2h_data, home_team=home_name, away_team=away_name, home_logo=home_logo, away_logo=away_logo)

                    season_obj = e.get("season", {}) or {}
                    is_playoff = (season_obj.get("type") == 3) or ("playoff" in str(season_obj.get("slug", "")).lower())

                    live_list.append({
                        "id": f"espn_nba_{e.get('id')}",
                        "match_id": str(e.get("id")),
                        "sport": "nba",
                        "league": "NBA",
                        "country": "Estados Unidos",
                        "country_code": "us",
                        "league_flag": "🏀",
                        "country_flag": "🇺🇸",
                        "home_team": home_name,
                        "away_team": away_name,
                        "home_id": home_id,
                        "away_id": away_id,
                        "home_record": home_record,
                        "away_record": away_record,
                        "home_logo": home_logo,
                        "away_logo": away_logo,
                        "quarter": q_label,
                        "display_clock": q_label,
                        "is_halftime": is_halftime,
                        "score_home": score_h,
                        "score_away": score_a,
                        "home_stats": h_ratings,
                        "away_stats": a_ratings,
                        "injuries": {
                            "home": h_inj,
                            "away": a_inj,
                            "total_out": int(h_inj.get("out_count", 0)) + int(a_inj.get("out_count", 0))
                        },
                        "data_quality": h_ratings.get("data_quality", "real_stats"),
                        "live_stats": live_stats,
                        "prediction": pred,
                        "season_phase": analyze_season_phase("nba", "NBA", "Playoffs" if is_playoff else "", str(e.get("date", ""))[:10]),
                        "h2h": h2h_data,
                        "ai_analysis": ai_resp,
                        "is_live": True,
                        "is_external": True,
                        "source_api": "ESPN Live"
                    })
            if live_list:
                print(f"[ESPN REAL] Se cargaron {len(live_list)} partidos de la NBA en vivo con estadísticas reales.")
            return live_list
    except Exception as ex:
        print(f"[ESPN] Error al consultar NBA en vivo: {ex}")
    return []


_NHL_STANDINGS_LOCK = threading.Lock()
_nhl_standings_cache = {"data": {}, "timestamp": 0}
_NHL_TEAM_SCHEDULE_LOCK = threading.Lock()
_nhl_team_schedule_cache = {}
_NHL_BOX_CACHE = {}


def fetch_espn_nhl_standings(force: bool = False) -> dict:
    """
    Obtiene estadísticas oficiales de temporada de los 32 equipos NHL desde ESPN Standings
    (pointsFor, pointsAgainst, gamesPlayed, wins, losses, otLosses, points, overall, streak). Caché 1h.
    """
    global _nhl_standings_cache
    now = time.time()
    if not force and _nhl_standings_cache["data"] and (now - _nhl_standings_cache["timestamp"] < 3600):
        return _nhl_standings_cache["data"]

    with _NHL_STANDINGS_LOCK:
        now = time.time()
        if not force and _nhl_standings_cache["data"] and (now - _nhl_standings_cache["timestamp"] < 3600):
            return _nhl_standings_cache["data"]
        try:
            url = "https://site.api.espn.com/apis/v2/sports/hockey/nhl/standings"
            resp = requests.get(url, timeout=7)
            if resp.status_code == 200:
                sd = resp.json()
                mapping = {}
                for ch in sd.get("children", []):
                    entries = ch.get("standings", {}).get("entries", [])
                    conf_size = len(entries)
                    for pos, entry in enumerate(entries, 1):
                        t_obj = entry.get("team", {}) or {}
                        tid = str(t_obj.get("id", "") or "")
                        dname = str(t_obj.get("displayName", "") or "")
                        sname = str(t_obj.get("shortDisplayName", "") or "")
                        abbr = str(t_obj.get("abbreviation", "") or "")
                        logo = t_obj.get("logo") or ((t_obj.get("logos") or [{}])[0].get("href", ""))

                        info = {
                            "team_id": tid,
                            "displayName": dname,
                            "shortDisplayName": sname,
                            "abbreviation": abbr,
                            "logo": logo,
                            "conference_size": conf_size,
                            "conf_pos": pos,
                        }
                        for st in entry.get("stats", []):
                            name = st.get("name")
                            if not name:
                                continue
                            val = st.get("value")
                            disp = st.get("displayValue")
                            if name in ("gamesPlayed", "pointsFor", "pointsAgainst", "differential", "wins", "losses", "otLosses", "points", "regWins", "playoffSeed"):
                                try:
                                    info[name] = float(val if val is not None else disp)
                                except Exception:
                                    pass
                            elif name in ("overall", "Home", "Road", "Last Ten Games", "streak"):
                                info[name] = disp or (str(val) if val is not None else "")

                        if info.get("overall") and "," in info["overall"]:
                            info["record_short"] = info["overall"].split(",")[0].strip()
                        else:
                            info["record_short"] = info.get("overall", "")

                        if tid:
                            mapping[f"id:{tid}"] = info
                        if dname:
                            mapping[dname.lower()] = info
                        if sname:
                            mapping[sname.lower()] = info
                        if abbr:
                            mapping[f"abbr:{abbr.lower()}"] = info

                if mapping:
                    _nhl_standings_cache["data"] = mapping
                    _nhl_standings_cache["timestamp"] = now
                    return mapping
        except Exception as ex:
            print(f"[ESPN NHL STANDINGS] Error al consultar clasificación NHL: {ex}")
        return _nhl_standings_cache.get("data", {}) or {}


def get_nhl_standing_for_team(standings_map: dict, team_name: str, team_id=None):
    return get_nba_standing_for_team(standings_map, team_name, team_id)


def fetch_espn_nhl_team_schedule(team_id: str, season: int = None) -> list:
    """
    Obtiene partidos finalizados recientes reales desde el calendario oficial de ESPN para un equipo NHL.
    """
    if not team_id:
        return []
    cache_key = f"{team_id}_{season or 'cur'}"
    now = time.time()
    cached = _nhl_team_schedule_cache.get(cache_key)
    if cached and (now - cached.get("timestamp", 0) < 1800):
        return cached.get("events", [])

    url = f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/teams/{team_id}/schedule"
    if season:
        url += f"?season={season}"

    parsed = []
    try:
        resp = requests.get(url, timeout=6)
        if resp.status_code == 200:
            data = resp.json()
            for e in data.get("events", []):
                comp = (e.get("competitions") or [{}])[0]
                st_type = (comp.get("status") or {}).get("type") or {}
                if not st_type.get("completed"):
                    continue
                comps = comp.get("competitors") or []
                if len(comps) < 2:
                    continue
                h_c = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
                a_c = next((c for c in comps if c.get("homeAway") == "away"), comps[1])

                def _parse_sc(c):
                    sc = c.get("score")
                    if isinstance(sc, dict):
                        val = sc.get("value") if sc.get("value") is not None else sc.get("displayValue", 0)
                        return int(round(float(val or 0)))
                    try:
                        return int(round(float(sc or 0)))
                    except Exception:
                        return 0

                sc_h = _parse_sc(h_c)
                sc_a = _parse_sc(a_c)
                h_team_obj = h_c.get("team", {}) or {}
                a_team_obj = a_c.get("team", {}) or {}
                h_id = str(h_team_obj.get("id", h_c.get("id", "")) or "")
                a_id = str(a_team_obj.get("id", a_c.get("id", "")) or "")
                h_name = h_team_obj.get("displayName") or h_team_obj.get("shortDisplayName", "Local")
                a_name = a_team_obj.get("displayName") or a_team_obj.get("shortDisplayName", "Visitante")

                def _tlogo(t_obj, tname):
                    if t_obj.get("logo"):
                        return t_obj["logo"]
                    logos = t_obj.get("logos") or []
                    if logos and isinstance(logos, list):
                        return logos[0].get("href", "")
                    return get_team_logo(tname, "nhl")

                raw_date = e.get("date", "")
                date_ddmm = raw_date[:10]
                try:
                    dt_utc = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                    dt_gt = dt_utc.astimezone(timezone(timedelta(hours=-6)))
                    date_ddmm = dt_gt.strftime("%d/%m")
                except Exception:
                    pass

                sh_det = str(st_type.get("shortDetail", "") or "")
                ot_tag = " (SO)" if "SO" in sh_det else (" (OT)" if "OT" in sh_det else "")

                parsed.append({
                    "id": str(e.get("id", "")),
                    "date": date_ddmm,
                    "raw_date": raw_date,
                    "home_id": h_id,
                    "away_id": a_id,
                    "home_team": h_name,
                    "away_team": a_name,
                    "home_score": sc_h,
                    "away_score": sc_a,
                    "home_logo": _tlogo(h_team_obj, h_name),
                    "away_logo": _tlogo(a_team_obj, a_name),
                    "ot_tag": ot_tag,
                    "winner": h_name if sc_h >= sc_a else a_name
                })
            parsed.sort(key=lambda x: x.get("raw_date", ""), reverse=True)
            with _NHL_TEAM_SCHEDULE_LOCK:
                _nhl_team_schedule_cache[cache_key] = {"events": parsed, "timestamp": now}
    except Exception as ex:
        print(f"[ESPN NHL SCHEDULE] Error consultando equipo {team_id}: {ex}")
        if cached:
            return cached.get("events", [])
    return parsed


def fetch_espn_nhl_team_h2h(home_id: str, away_id: str, home_name: str, away_name: str) -> dict:
    """
    Construye el historial real de últimos 5 partidos y duelos directos (Cara a Cara) NHL desde ESPN.
    """
    fallback = generate_match_h2h(home_name, away_name, "nhl", "NHL", country="Estados Unidos")
    if not home_id or not away_id:
        return fallback

    home_sched = fetch_espn_nhl_team_schedule(str(home_id))
    away_sched = fetch_espn_nhl_team_schedule(str(away_id))

    def _to_last5(sched, tid, tname):
        out = []
        tname_l = (tname or "").lower()
        for ev in sched[:5]:
            is_h = (ev["home_id"] == str(tid)) or (ev["home_team"].lower() == tname_l)
            opp = ev["away_team"] if is_h else ev["home_team"]
            my_sc = ev["home_score"] if is_h else ev["away_score"]
            opp_sc = ev["away_score"] if is_h else ev["home_score"]
            out.append({
                "date": ev["date"],
                "opponent": opp,
                "venue": "Local" if is_h else "Visitante",
                "match_home": ev["home_team"],
                "match_away": ev["away_team"],
                "home_score": ev["home_score"],
                "away_score": ev["away_score"],
                "score": f"{ev['home_score']} - {ev['away_score']}{ev.get('ot_tag', '')}",
                "result": "W" if my_sc >= opp_sc else "L",
                "home_logo": ev.get("home_logo", ""),
                "away_logo": ev.get("away_logo", ""),
                "competition": "NHL"
            })
        return out

    home_last_5 = _to_last5(home_sched, home_id, home_name)
    away_last_5 = _to_last5(away_sched, away_id, away_name)

    def _is_direct(ev, tid_a, tid_b):
        ids = {ev.get("home_id"), ev.get("away_id")}
        return str(tid_a) in ids and str(tid_b) in ids

    direct_evs = [ev for ev in home_sched if _is_direct(ev, home_id, away_id)]
    if len(direct_evs) < 3:
        try:
            cur_year = datetime.now().year
            prev_season = cur_year if datetime.now().month >= 10 else cur_year - 1
            prev_sched = fetch_espn_nhl_team_schedule(str(home_id), season=prev_season)
            seen_d = {ev["id"] for ev in direct_evs}
            for ev in prev_sched:
                if ev["id"] not in seen_d and _is_direct(ev, home_id, away_id):
                    direct_evs.append(ev)
                    seen_d.add(ev["id"])
        except Exception:
            pass

    direct_list = []
    for ev in direct_evs[:5]:
        direct_list.append({
            "date": ev["date"],
            "competition": "NHL",
            "tournament": "NHL",
            "match_home": ev["home_team"],
            "match_away": ev["away_team"],
            "home_score": ev["home_score"],
            "away_score": ev["away_score"],
            "score": f"{ev['home_score']} - {ev['away_score']}{ev.get('ot_tag', '')}",
            "winner": ev["winner"],
            "home_team": ev["home_team"],
            "away_team": ev["away_team"],
            "home_logo": ev.get("home_logo", ""),
            "away_logo": ev.get("away_logo", "")
        })

    is_real_recent = bool(home_last_5 and away_last_5)
    final_home_5 = home_last_5 if home_last_5 else fallback["home_last_5"]
    final_away_5 = away_last_5 if away_last_5 else fallback["away_last_5"]
    final_direct = direct_list if direct_list else fallback["head_to_head"]

    w_h = sum(1 for m in final_direct if m["winner"] == home_name or (home_name.lower() in str(m.get("winner", "")).lower()))
    w_a = sum(1 for m in final_direct if m["winner"] == away_name or (away_name.lower() in str(m.get("winner", "")).lower()))
    avg_goals = round(sum(m["home_score"] + m["away_score"] for m in final_direct) / float(len(final_direct) or 1), 1)

    return {
        "home_last_5": final_home_5,
        "away_last_5": final_away_5,
        "head_to_head": final_direct,
        "is_real": bool(is_real_recent or direct_list),
        "is_real_recent": is_real_recent,
        "summary": {
            "home_wins": w_h,
            "draws": 0,
            "away_wins": w_a,
            "avg_goals": avg_goals,
            "text": f"{home_name} {w_h} victorias • {away_name} {w_a} victorias (últimos {len(final_direct)})"
        }
    }


def enrich_nhl_match_with_real_h2h(match: dict) -> dict:
    """
    Enriquece bajo demanda un partido NHL (al abrir su modal /api/match/<id>) con H2H real de ESPN
    y recalibra ratings/predicción con sus últimos 5 partidos oficiales sin frenar la carga inicial.
    """
    if not match or match.get("sport") != "nhl":
        return match
    if (match.get("h2h") or {}).get("is_real"):
        return match

    standings = fetch_espn_nhl_standings()
    home_name = match.get("home_team", "")
    away_name = match.get("away_team", "")
    home_id = match.get("home_id")
    away_id = match.get("away_id")

    h_stand = get_nhl_standing_for_team(standings, home_name, home_id)
    a_stand = get_nhl_standing_for_team(standings, away_name, away_id)
    if not home_id and h_stand:
        home_id = h_stand.get("team_id")
    if not away_id and a_stand:
        away_id = a_stand.get("team_id")

    h2h_data = fetch_espn_nhl_team_h2h(home_id, away_id, home_name, away_name)
    enrich_h2h_with_logos(
        h2h_data,
        home_team=home_name,
        away_team=away_name,
        home_logo=match.get("home_logo", ""),
        away_logo=match.get("away_logo", "")
    )
    match["h2h"] = h2h_data

    if h2h_data.get("is_real_recent") or h_stand or a_stand:
        nhl_inj_map = fetch_espn_nhl_injuries()
        h_inj = get_nhl_team_injuries(home_name, home_id, inj_map=nhl_inj_map)
        a_inj = get_nhl_team_injuries(away_name, away_id, inj_map=nhl_inj_map)
        h_ratings = get_nhl_team_ratings(
            home_name,
            recent_matches=h2h_data.get("home_last_5"),
            venue_role="home",
            standing_info=h_stand,
            real_recent=bool(h2h_data.get("is_real_recent")),
            target_date=match.get("date_iso"),
            injuries_info=h_inj
        )
        a_ratings = get_nhl_team_ratings(
            away_name,
            recent_matches=h2h_data.get("away_last_5"),
            venue_role="away",
            standing_info=a_stand,
            real_recent=bool(h2h_data.get("is_real_recent")),
            target_date=match.get("date_iso"),
            injuries_info=a_inj
        )
        match["home_stats"] = h_ratings
        match["away_stats"] = a_ratings
        match["injuries"] = {
            "home": h_inj,
            "away": a_inj,
            "total_out": int(h_inj.get("out_count", 0)) + int(a_inj.get("out_count", 0))
        }
        if not match.get("is_live"):
            pred = calculate_nhl_probabilities(h_ratings, a_ratings, home_team=home_name, away_team=away_name)
            match["prediction"] = pred
            match["data_quality"] = pred.get("data_quality", "real_stats")
            if not (match.get("ai_analysis") or {}).get("is_gemini"):
                match["ai_analysis"] = generate_nhl_ai_analysis(match, pred)

    return match


def fetch_espn_nhl_boxscore(event_id: str, home_id: str = "", away_id: str = "") -> dict:
    """
    Obtiene el boxscore oficial en vivo de un partido NHL (shotsTotal SOG, hits, powerPlayPct,
    powerPlayGoals, powerPlayOpportunities, blockedShots, faceoffPercent, penaltyMinutes). Caché 25s.
    """
    if not event_id:
        return {}
    now = time.time()
    cached = _NHL_BOX_CACHE.get(event_id)
    if cached and (now - cached.get("timestamp", 0) < 25):
        return cached.get("data", {})

    out = {}
    try:
        url = f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/summary?event={event_id}"
        resp = requests.get(url, timeout=4.5)
        if resp.status_code == 200:
            data = resp.json()
            teams = (data.get("boxscore") or {}).get("teams") or []
            for b in teams:
                tid = str((b.get("team") or {}).get("id", "") or "")
                side = "home" if (home_id and tid == str(home_id)) else ("away" if (away_id and tid == str(away_id)) else None)
                if side is None:
                    ha = b.get("homeAway")
                    side = ha if ha in ("home", "away") else ("away" if not out.get("away") else "home")
                st_map = {}
                for st in (b.get("statistics") or []):
                    nm = st.get("name")
                    if nm:
                        raw = st.get("displayValue") if st.get("displayValue") is not None else st.get("value")
                        try:
                            st_map[nm] = float(str(raw).replace("%", "").strip())
                        except Exception:
                            pass
                out[side] = st_map
            _NHL_BOX_CACHE[event_id] = {"data": out, "timestamp": now}
    except Exception:
        if cached:
            return cached.get("data", {})
    return out


def fetch_espn_live_nhl():
    """
    Obtiene partidos NHL en vivo transmitidos por ESPN Scoreboard + Boxscore en tiempo real
    (SOG, Atajadas SV%, Power Play%, Hits, Faceoffs, reloj por periodo 1P/2P/3P/OT/SO).
    """
    try:
        standings = fetch_espn_nhl_standings()
        events, fetch_ok = _fetch_espn_scoreboard_events("hockey/nhl", day_offsets=(0,), include_default=True, timeout=7)
        if fetch_ok or events:
            live_events = [e for e in events if ((e.get("status") or {}).get("type") or {}).get("state") == "in"]
            if not live_events:
                return []

            # Fetch boxscores en paralelo para velocidad optima
            box_map = {}
            try:
                from concurrent.futures import ThreadPoolExecutor
                def _grab_box(ev):
                    eid = str(ev.get("id", ""))
                    comp = (ev.get("competitions") or [{}])[0]
                    comps = comp.get("competitors") or []
                    hc = next((c for c in comps if c.get("homeAway") == "home"), comps[0] if comps else {})
                    ac = next((c for c in comps if c.get("homeAway") == "away"), comps[1] if len(comps) > 1 else {})
                    hid = str((hc.get("team") or {}).get("id", hc.get("id", "")) or "")
                    aid = str((ac.get("team") or {}).get("id", ac.get("id", "")) or "")
                    return eid, fetch_espn_nhl_boxscore(eid, hid, aid)
                with ThreadPoolExecutor(max_workers=min(6, len(live_events))) as ex:
                    for eid, bdata in ex.map(_grab_box, live_events):
                        box_map[eid] = bdata
            except Exception:
                pass

            live_list = []
            for e in live_events:
                eid = str(e.get("id", ""))
                comp = (e.get("competitions") or [{}])[0]
                competitors = comp.get("competitors", [])
                if len(competitors) < 2:
                    continue
                home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
                away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])

                home_team_obj = home.get("team", {}) or {}
                away_team_obj = away.get("team", {}) or {}
                home_id = str(home_team_obj.get("id", home.get("id", "")) or "")
                away_id = str(away_team_obj.get("id", away.get("id", "")) or "")
                home_name = home_team_obj.get("displayName", "Local")
                away_name = away_team_obj.get("displayName", "Visitante")
                score_h = int(float(home.get("score", 0) or 0))
                score_a = int(float(away.get("score", 0) or 0))

                status_obj = e.get("status", {}) or {}
                status_type = status_obj.get("type", {}) or {}
                period = int(status_obj.get("period", 1) or 1)
                clock_secs = float(status_obj.get("clock", 0) or 0)
                display_clock = str(status_obj.get("displayClock", "0:00") or "0:00")
                st_name = str(status_type.get("name", "")).upper()
                st_detail = str(status_type.get("shortDetail", "")).upper()
                is_int = ("END" in st_name) or ("END OF" in st_detail)
                is_so = ("SO" in st_detail and period >= 4) or ("SHOOTOUT" in st_detail) or (period >= 5)

                if is_so:
                    q_label = "SO (Penaltis)"
                    q_param = "SO"
                    mins_rem = 0.05
                elif is_int and period <= 3:
                    q_label = f"Fin {period}P"
                    q_param = f"Fin {period}P"
                    mins_rem = max(0.05, (3 - period) * 20.0) if period < 3 else 5.0
                elif period <= 3:
                    q_label = f"{period}P {display_clock}"
                    q_param = f"{period}P"
                    mins_rem = max(0.05, ((3 - period) * 20.0) + (clock_secs / 60.0))
                else:
                    q_label = f"OT {display_clock}"
                    q_param = "OT"
                    mins_rem = max(0.05, clock_secs / 60.0)

                home_lines = [int(round(float(l.get("value", 0) or 0))) for l in (home.get("linescores") or [])]
                away_lines = [int(round(float(l.get("value", 0) or 0))) for l in (away.get("linescores") or [])]
                q_scores = {}
                for i in range(1, 4):
                    if i <= period and (i - 1 < len(home_lines) or i - 1 < len(away_lines)):
                        hq = home_lines[i - 1] if i - 1 < len(home_lines) else 0
                        aq = away_lines[i - 1] if i - 1 < len(away_lines) else 0
                        q_scores[f"{i}P"] = f"{hq}-{aq}"
                    else:
                        q_scores[f"{i}P"] = "-"
                if period >= 4 and len(home_lines) >= 4 and len(away_lines) >= 4:
                    q_scores["OT"] = f"{home_lines[3]}-{away_lines[3]}"

                h_stand = get_nhl_standing_for_team(standings, home_name, home_id)
                a_stand = get_nhl_standing_for_team(standings, away_name, away_id)
                nhl_inj_map = fetch_espn_nhl_injuries()
                h_inj = get_nhl_team_injuries(home_name, home_id, inj_map=nhl_inj_map)
                a_inj = get_nhl_team_injuries(away_name, away_id, inj_map=nhl_inj_map)
                h2h_data = generate_match_h2h(home_name, away_name, "nhl", "NHL", country="Estados Unidos")
                h_ratings = get_nhl_team_ratings(home_name, venue_role="home", standing_info=h_stand, injuries_info=h_inj)
                a_ratings = get_nhl_team_ratings(away_name, venue_role="away", standing_info=a_stand, injuries_info=a_inj)

                home_record = _extract_espn_record_summary(home) or (h_stand or {}).get("record_short", "")
                away_record = _extract_espn_record_summary(away) or (a_stand or {}).get("record_short", "")

                # Combinar boxscore oficial + saves del scoreboard
                bdata = box_map.get(eid) or fetch_espn_nhl_boxscore(eid, home_id, away_id)
                bh = bdata.get("home") or {}
                ba = bdata.get("away") or {}
                h_st_list = home.get("statistics") or []
                a_st_list = away.get("statistics") or []
                sb_sav_h = int(round(_extract_espn_nba_stat(h_st_list, ["saves"], 0)))
                sb_sav_a = int(round(_extract_espn_nba_stat(a_st_list, ["saves"], 0)))

                sog_h = int(round(bh.get("shotsTotal", sb_sav_a + score_h)))
                sog_a = int(round(ba.get("shotsTotal", sb_sav_h + score_a)))
                saves_h = max(0, sog_a - score_a) if sog_a >= score_a else sb_sav_h
                saves_a = max(0, sog_h - score_h) if sog_h >= score_h else sb_sav_a
                sv_pct_h = round((saves_h / float(sog_a)) * 100.0, 1) if sog_a > 0 else round(_extract_espn_nba_stat(h_st_list, ["savePct"], 90.5), 1)
                sv_pct_a = round((saves_a / float(sog_h)) * 100.0, 1) if sog_h > 0 else round(_extract_espn_nba_stat(a_st_list, ["savePct"], 90.5), 1)
                if sv_pct_h <= 1.0 and sv_pct_h > 0:
                    sv_pct_h = round(sv_pct_h * 100.0, 1)
                if sv_pct_a <= 1.0 and sv_pct_a > 0:
                    sv_pct_a = round(sv_pct_a * 100.0, 1)

                pp_pct_h = round(float(bh.get("powerPlayPct", h_ratings.get("pp_pct", 20.0))), 1)
                pp_pct_a = round(float(ba.get("powerPlayPct", a_ratings.get("pp_pct", 20.0))), 1)

                live_stats = {
                    "q_scores": q_scores,
                    "is_halftime": is_int,
                    "shots_home": sog_h,
                    "shots_away": sog_a,
                    "saves_home": saves_h,
                    "saves_away": saves_a,
                    "save_pct_home": sv_pct_h,
                    "save_pct_away": sv_pct_a,
                    "pp_goals_home": int(round(bh.get("powerPlayGoals", 0))),
                    "pp_goals_away": int(round(ba.get("powerPlayGoals", 0))),
                    "pp_opps_home": int(round(bh.get("powerPlayOpportunities", 0))),
                    "pp_opps_away": int(round(ba.get("powerPlayOpportunities", 0))),
                    "pp_pct_home": pp_pct_h,
                    "pp_pct_away": pp_pct_a,
                    "hits_home": int(round(bh.get("hits", 12))),
                    "hits_away": int(round(ba.get("hits", 12))),
                    "blocked_shots_home": int(round(bh.get("blockedShots", 6))),
                    "blocked_shots_away": int(round(ba.get("blockedShots", 6))),
                    "faceoff_pct_home": round(float(bh.get("faceoffPercent", 50.0)), 1),
                    "faceoff_pct_away": round(float(ba.get("faceoffPercent", 50.0)), 1),
                    "penalty_mins_home": int(round(bh.get("penaltyMinutes", 4))),
                    "penalty_mins_away": int(round(ba.get("penaltyMinutes", 4))),
                }

                pred = calculate_nhl_live_probabilities(
                    current_h=score_h,
                    current_a=score_a,
                    period_str=q_param,
                    mins_remaining=mins_rem,
                    home_stats=h_ratings,
                    away_stats=a_ratings,
                    live_stats=live_stats
                )
                ai_resp = generate_nhl_live_ai_analysis({
                    "home_team": home_name,
                    "away_team": away_name,
                    "home_stats": h_ratings,
                    "away_stats": a_ratings,
                    "home_record": home_record,
                    "away_record": away_record
                }, pred, live_stats)

                home_logo = home_team_obj.get("logo") or get_team_logo(home_name, "nhl")
                away_logo = away_team_obj.get("logo") or get_team_logo(away_name, "nhl")
                enrich_h2h_with_logos(h2h_data, home_team=home_name, away_team=away_name, home_logo=home_logo, away_logo=away_logo)

                season_obj = e.get("season", {}) or {}
                is_playoff = (season_obj.get("type") == 3) or ("playoff" in str(season_obj.get("slug", "")).lower())

                live_list.append({
                    "id": f"espn_nhl_{eid}",
                    "match_id": eid,
                    "sport": "nhl",
                    "league": "NHL",
                    "country": "Estados Unidos",
                    "country_code": "us",
                    "league_flag": "🏒",
                    "country_flag": "🏒",
                    "home_team": home_name,
                    "away_team": away_name,
                    "home_id": home_id,
                    "away_id": away_id,
                    "home_record": home_record,
                    "away_record": away_record,
                    "home_logo": home_logo,
                    "away_logo": away_logo,
                    "quarter": q_label,
                    "display_clock": q_label,
                    "is_halftime": is_int,
                    "score_home": score_h,
                    "score_away": score_a,
                    "home_stats": h_ratings,
                    "away_stats": a_ratings,
                    "injuries": {
                        "home": h_inj,
                        "away": a_inj,
                        "total_out": int(h_inj.get("out_count", 0)) + int(a_inj.get("out_count", 0))
                    },
                    "data_quality": h_ratings.get("data_quality", "real_stats"),
                    "live_stats": live_stats,
                    "prediction": pred,
                    "season_phase": analyze_season_phase("nhl", "NHL", "Playoffs" if is_playoff else "", str(e.get("date", ""))[:10]),
                    "h2h": h2h_data,
                    "ai_analysis": ai_resp,
                    "is_live": True,
                    "is_external": True,
                    "source_api": "ESPN NHL Live"
                })
            if live_list:
                print(f"[ESPN REAL] Se cargaron {len(live_list)} partidos NHL en vivo con boxscore real.")
            return live_list
    except Exception as ex:
        print(f"[ESPN] Error al consultar NHL en vivo: {ex}")
    return []

def try_fetch_external_live_football():
    """
    Intenta obtener partidos de fútbol REALES que estén en juego en este momento (status IN_PLAY o PAUSED).
    """
    cfg = get_config()
    if not (cfg and getattr(cfg, "USE_LIVE_API", False)):
        return None

    api_key = getattr(cfg, "FOOTBALL_DATA_API_KEY", "") or os.environ.get("FOOTBALL_DATA_API_KEY", "")
    if not api_key:
        return None

    try:
        url = "https://api.football-data.org/v4/matches?status=IN_PLAY"
        headers = {"X-Auth-Token": api_key}
        resp = requests.get(url, headers=headers, timeout=3)
        if resp.status_code == 200:
            data = resp.json().get("matches", [])
            live_matches = []
            for item in data:
                home_name = item.get("homeTeam", {}).get("name", "Local")
                away_name = item.get("awayTeam", {}).get("name", "Visitante")
                comp = item.get("competition", {}).get("name", "Competición")
                score = item.get("score", {}).get("fullTime", {})
                score_h = score.get("home") if score.get("home") is not None else 0
                score_a = score.get("away") if score.get("away") is not None else 0
                minute = item.get("minute", 45) or 45

                h2h_data = generate_match_h2h(home_name, away_name, "football", comp)
                h_ratings = get_football_team_ratings(home_name, comp, recent_matches=h2h_data.get("home_last_5"), venue_role="home")
                a_ratings = get_football_team_ratings(away_name, comp, recent_matches=h2h_data.get("away_last_5"), venue_role="away")
                live_stats = generate_dynamic_live_stats(home_name, away_name, score_h, score_a, minute, h_ratings, a_ratings)
                pred = calculate_live_probabilities(score_h, score_a, minute, h_ratings, a_ratings, live_stats)
                ai_resp = generate_live_ai_analysis({"home_team": home_name, "away_team": away_name, "league": comp}, pred, live_stats)
                live_matches.append({
                    "id": f"ext_live_{item.get('id')}",
                    "sport": "football",
                    "league": comp,
                    "league_flag": "⚽",
                    "home_team": home_name,
                    "away_team": away_name,
                    "minute": minute,
                    "score_home": score_h,
                    "score_away": score_a,
                    "live_stats": live_stats,
                    "prediction": pred,
                    "h2h": h2h_data,
                    "ai_analysis": ai_resp,
                    "is_live": True,
                    "is_external": True,
                    "source_api": "Football-Data.org (En Vivo)"
                })
            return live_matches
    except Exception as e:
        print(f"[INFO] Error al consultar partidos en vivo de Football-Data ({e}).")
    return None

import time

_football_cache = {"data": None, "timestamp": 0}
_nba_cache = {"data": None, "timestamp": 0}

def try_fetch_external_football(date_from=None, date_to=None):
    """
    Intenta conectar a Football-Data.org para traer partidos reales programados.
    """
    global _football_cache
    now = time.time()
    if not date_from and not date_to:
        if _football_cache["data"] and (now - _football_cache["timestamp"] < 180):
            return _football_cache["data"]

    cfg = get_config()
    if not (cfg and getattr(cfg, "USE_LIVE_API", False)):
        return None

    api_key = getattr(cfg, "FOOTBALL_DATA_API_KEY", "") or os.environ.get("FOOTBALL_DATA_API_KEY", "")
    if not api_key:
        print("[INFO] USE_LIVE_API está activo pero no has configurado FOOTBALL_DATA_API_KEY en config.py.")
        return None

    try:
        from datetime import timedelta
        today = datetime.now()
        if not date_from:
            date_from = today.strftime("%Y-%m-%d")
        if not date_to:
            date_to = (today + timedelta(days=7)).strftime("%Y-%m-%d")

        url = f"https://api.football-data.org/v4/matches?dateFrom={date_from}&dateTo={date_to}"
        headers = {"X-Auth-Token": api_key}
        resp = requests.get(url, headers=headers, timeout=8)
        if resp.status_code == 200:
            data = resp.json().get("matches", [])
            matches_list = []
            for item in data[:45]:
                home_name = item.get("homeTeam", {}).get("name", "Local")
                away_name = item.get("awayTeam", {}).get("name", "Visitante")
                comp = item.get("competition", {}).get("name", "Competición")
                raw_date = item.get("utcDate", "")
                date_iso = raw_date[:10] if len(raw_date) >= 10 else date_from
                time_str = raw_date[11:16] if len(raw_date) >= 16 else "00:00"

                try:
                    dt_obj = datetime.strptime(date_iso, "%Y-%m-%d")
                    dias_semana = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
                    meses = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
                    dia_nombre = dias_semana[dt_obj.weekday()]
                    mes_nombre = meses[dt_obj.month - 1]
                    pretty_date = f"{dia_nombre} {dt_obj.day} {mes_nombre}, {time_str}"
                except Exception:
                    pretty_date = f"{date_iso} {time_str}"

                league_clean, country_name, flag = get_league_and_country_info(comp, "football", home_name, away_name)
                h2h_data = generate_match_h2h(home_name, away_name, "football", league_clean, country=country_name)
                home_stats = get_football_team_ratings(home_name, league_clean, recent_matches=h2h_data.get("home_last_5"), venue_role="home", target_date=date_iso)
                away_stats = get_football_team_ratings(away_name, league_clean, recent_matches=h2h_data.get("away_last_5"), venue_role="away", target_date=date_iso)
                pred = calculate_match_probabilities(home_stats, away_stats, home_team=home_name, away_team=away_name)
                analysis = generate_ai_analysis({"home_team": home_name, "away_team": away_name, "league": league_clean}, pred)

                matches_list.append({
                    "id": f"ext_{item.get('id')}",
                    "sport": "football",
                    "league": league_clean,
                    "country": country_name,
                    "league_flag": flag,
                    "country_flag": flag,
                    "home_team": home_name,
                    "away_team": away_name,
                    "date": pretty_date,
                    "date_iso": date_iso,
                    "time": time_str,
                    "home_stats": home_stats,
                    "away_stats": away_stats,
                    "prediction": pred,
                    "h2h": h2h_data,
                    "ai_analysis": analysis,
                    "is_live": False,
                    "is_external": True,
                    "source_api": "Football-Data.org"
                })

            # Complementar con partidos de ESPN Scoreboard para cubrir TODAS las ligas del mundo (Brasileirão, Liga MX, MLS, Selecciones, etc.)
            try:
                existing_keys = set(f"{m['home_team'].lower()}_{m['away_team'].lower()}" for m in matches_list)
                dias_semana = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
                meses = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
                
                # Consultar próximos 3 días en ESPN Scoreboard
                for day_offset in range(0, 3):
                    target_dt = today + timedelta(days=day_offset)
                    espn_date_str = target_dt.strftime("%Y%m%d")
                    espn_url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard?dates={espn_date_str}"
                    espn_resp = requests.get(espn_url, timeout=3)
                    if espn_resp.status_code == 200:
                        espn_events = espn_resp.json().get("events", [])
                        for e in espn_events:
                            state = e.get("status", {}).get("type", {}).get("state")
                            if state == "pre":
                                comp_info = e.get("competitions", [{}])[0]
                                comps = comp_info.get("competitors", [])
                                h_team = next((c for c in comps if c.get("homeAway") == "home"), comps[0] if comps else {})
                                a_team = next((c for c in comps if c.get("homeAway") == "away"), comps[1] if len(comps) > 1 else {})
                                h_name = h_team.get("team", {}).get("displayName", "Local")
                                a_name = a_team.get("team", {}).get("displayName", "Visitante")

                                m_key = f"{h_name.lower()}_{a_name.lower()}"
                                if m_key in existing_keys:
                                    continue
                                existing_keys.add(m_key)

                                espn_lid = ""
                                uid = e.get("uid", "")
                                if "~l:" in uid:
                                    try:
                                        espn_lid = uid.split("~l:")[1].split("~")[0]
                                    except Exception:
                                        pass

                                raw_slug = e.get("season", {}).get("slug", "") or comp_info.get("league", {}).get("description", "Oficial")
                                l_clean, c_name, c_flag = get_league_and_country_info(raw_slug, "football", h_name, a_name, espn_league_id=espn_lid)

                                raw_dt = e.get("date", "")
                                d_iso = raw_dt[:10] if len(raw_dt) >= 10 else target_dt.strftime("%Y-%m-%d")
                                t_str = raw_dt[11:16] if len(raw_dt) >= 16 else "18:00"

                                try:
                                    dt_o = datetime.strptime(d_iso, "%Y-%m-%d")
                                    p_date = f"{dias_semana[dt_o.weekday()]} {dt_o.day} {meses[dt_o.month - 1]}, {t_str}"
                                except Exception:
                                    p_date = f"{d_iso} {t_str}"

                                e_h2h = generate_match_h2h(h_name, a_name, "football", l_clean, country=c_name)
                                h_stats = get_football_team_ratings(h_name, l_clean, recent_matches=e_h2h.get("home_last_5"), venue_role="home", target_date=d_iso)
                                a_stats = get_football_team_ratings(a_name, l_clean, recent_matches=e_h2h.get("away_last_5"), venue_role="away", target_date=d_iso)
                                e_pred = calculate_match_probabilities(h_stats, a_stats, home_team=h_name, away_team=a_name)
                                e_analysis = generate_ai_analysis({"home_team": h_name, "away_team": a_name, "league": l_clean}, e_pred)

                                matches_list.append({
                                    "id": f"espn_pre_{e.get('id')}",
                                    "sport": "football",
                                    "league": l_clean,
                                    "country": c_name,
                                    "league_flag": c_flag,
                                    "country_flag": c_flag,
                                    "home_team": h_name,
                                    "away_team": a_name,
                                    "date": p_date,
                                    "date_iso": d_iso,
                                    "time": t_str,
                                    "home_stats": h_stats,
                                    "away_stats": a_stats,
                                    "prediction": e_pred,
                                    "h2h": e_h2h,
                                    "ai_analysis": e_analysis,
                                    "is_live": False,
                                    "is_external": True,
                                    "source_api": "ESPN Scoreboard"
                                })
            except Exception as ex:
                print(f"[ESPN Scoreboard] Info al complementar ligas mundiales: {ex}")

            if matches_list:
                _football_cache["data"] = matches_list
                _football_cache["timestamp"] = now
                print(f"[API REAL] Se cargaron {len(matches_list)} partidos reales de todas las ligas.")
                return matches_list
    except Exception as e:
        print(f"[INFO] Error al conectar API externa ({e}).")
    return None

def try_fetch_external_nba():
    """
    Intenta conectar a Balldontlie NBA API si USE_LIVE_API = True en config.py.
    """
    global _nba_cache
    now = time.time()
    if _nba_cache["data"] and (now - _nba_cache["timestamp"] < 180):
        return _nba_cache["data"]

    cfg = get_config()
    if not (cfg and getattr(cfg, "USE_LIVE_API", False)):
        return None

    api_key = getattr(cfg, "NBA_API_KEY", "") or os.environ.get("NBA_API_KEY", "")
    if not api_key:
        return None

    try:
        url = "https://api.balldontlie.io/v1/games?seasons[]=2024&per_page=12"
        headers = {"Authorization": api_key}
        resp = requests.get(url, headers=headers, timeout=5)
        if resp.status_code == 200:
            games = resp.json().get("data", [])
            nba_matches = []
            for g in games[:12]:
                home_team = g.get("home_team", {}).get("full_name", "Local")
                away_team = g.get("visitor_team", {}).get("full_name", "Visitante")
                raw_date = g.get("date", "")
                date_iso = raw_date[:10] if len(raw_date) >= 10 else "2024-10-22"
                try:
                    dt_obj = datetime.strptime(date_iso, "%Y-%m-%d")
                    dias_semana = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
                    meses = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
                    pretty_date = f"{dias_semana[dt_obj.weekday()]} {dt_obj.day} {meses[dt_obj.month - 1]}"
                except Exception:
                    pretty_date = date_iso

                h2h_data = generate_match_h2h(home_team, away_team, "nba", "NBA", country="Estados Unidos")
                home_stats = get_nba_team_ratings(home_team, recent_matches=h2h_data.get("home_last_5"), venue_role="home")
                away_stats = get_nba_team_ratings(away_team, recent_matches=h2h_data.get("away_last_5"), venue_role="away")
                pred = calculate_nba_probabilities(home_stats, away_stats, home_team=home_team, away_team=away_team)
                nba_matches.append({
                    "id": f"nba_ext_{g.get('id')}",
                    "sport": "nba",
                    "league": "NBA",
                    "country": "Estados Unidos",
                    "league_flag": "🏀",
                    "country_flag": "🇺🇸",
                    "home_team": home_team,
                    "away_team": away_team,
                    "date": pretty_date,
                    "date_iso": date_iso,
                    "time": "TBD",
                    "home_stats": home_stats,
                    "away_stats": away_stats,
                    "prediction": pred,
                    "h2h": h2h_data,
                    "ai_analysis": generate_nba_ai_analysis({"home_team": home_team, "away_team": away_team}, pred),
                    "is_live": False,
                    "is_external": True,
                    "source_api": "Balldontlie NBA"
                })
            if nba_matches:
                _nba_cache["data"] = nba_matches
                _nba_cache["timestamp"] = now
                print(f"[API REAL] Se cargaron {len(nba_matches)} partidos reales desde Balldontlie NBA.")
                return nba_matches
    except Exception as e:
        print(f"[INFO] Error al conectar Balldontlie NBA ({e}).")
    return None

_live_cache = {"data": {}, "timestamp": 0, "updating": False, "updating_start": 0}
_LIVE_FETCH_LOCK = threading.Lock()
_LIVE_CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "live_cache_persist.json")

def _load_persisted_live_cache():
    global _live_cache
    if os.path.exists(_LIVE_CACHE_FILE):
        try:
            with open(_LIVE_CACHE_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if isinstance(saved, dict) and saved.get("schema_v") == 3:
                    saved_ts = saved.get("timestamp", 0)
                    if (time.time() - saved_ts) < 300:
                        if "matches" in saved:
                            all_list = saved["matches"]
                            _live_cache["data"]["all"] = all_list
                            _live_cache["data"]["football"] = [m for m in all_list if m.get("sport") == "football"]
                            _live_cache["data"]["nba"] = [m for m in all_list if m.get("sport") == "nba"]
                            _live_cache["data"]["nhl"] = [m for m in all_list if m.get("sport") == "nhl"]
                        elif "data" in saved:
                            for k, v in saved.get("data", {}).items():
                                _live_cache["data"][k] = v
                        _live_cache["timestamp"] = saved_ts
                    else:
                        _live_cache["data"] = {}
                        _live_cache["timestamp"] = 0
                else:
                    _live_cache["data"] = {}
                    _live_cache["timestamp"] = 0
        except Exception:
            pass

def _save_persisted_live_cache():
    try:
        os.makedirs(os.path.dirname(_LIVE_CACHE_FILE), exist_ok=True)
        all_list = _live_cache.get("data", {}).get("all")
        if all_list is None:
            all_list = (
                (_live_cache.get("data", {}).get("football", []) or [])
                + (_live_cache.get("data", {}).get("nba", []) or [])
                + (_live_cache.get("data", {}).get("nhl", []) or [])
            )
        with open(_LIVE_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "schema_v": 3,
                "matches": all_list,
                "timestamp": _live_cache.get("timestamp", 0)
            }, f, ensure_ascii=False)
    except Exception:
        pass

# Cargar cache persistente de disco de inmediato si existe
_load_persisted_live_cache()

def _refresh_live_cache_worker(sport_filter="all"):
    """
    Actualiza la cache de partidos en vivo con lock seguro y sincronizacion multi-deporte.
    """
    global _live_cache
    now = time.time()

    # Auto-desbloqueo: si lleva mas de 15s en 'updating', considerar hilo muerto
    if _live_cache.get("updating"):
        if (now - _live_cache.get("updating_start", 0)) < 15:
            return

    with _LIVE_FETCH_LOCK:
        now = time.time()
        _live_cache["updating"] = True
        _live_cache["updating_start"] = now
        try:
            live_results = []
            if sport_filter in ("all", "football"):
                live_results.extend(fetch_espn_live_soccer() or [])
            if sport_filter in ("all", "nba"):
                live_results.extend(fetch_espn_live_nba() or [])
            if sport_filter in ("all", "nhl"):
                live_results.extend(fetch_espn_live_nhl() or [])

            now = time.time()
            _attach_league_ranks_to_matches(live_results)
            _live_cache["data"][sport_filter] = live_results

            # Sincronizar sub-filtros si se consulto all
            if sport_filter == "all":
                _live_cache["data"]["football"] = [m for m in live_results if m.get("sport") == "football"]
                _live_cache["data"]["nba"] = [m for m in live_results if m.get("sport") == "nba"]
                _live_cache["data"]["nhl"] = [m for m in live_results if m.get("sport") == "nhl"]

            _live_cache["timestamp"] = now
            _save_persisted_live_cache()
        except Exception as ex:
            print(f"[LIVE CACHE REFRESH ERROR]: {ex}")
        finally:
            _live_cache["updating"] = False

def fetch_live_matches_data(sport_filter="all", force_refresh=False):
    """
    Obtiene los partidos en vivo oficiales reales (ESPN Futbol & NBA).
    - Si force_refresh=True: actualiza sincrónicamente para entrega inmediata.
    - Si cache fresca (<35s): respuesta inmediata ultra-rapida.
    - Si arranque en frio mientras otro hilo actualiza: espera brevemente para evitar listas vacias / 404.
    """
    global _live_cache
    now = time.time()
    cfg = get_config()
    is_live_api = bool(cfg and getattr(cfg, "USE_LIVE_API", False))

    if is_live_api:
        # Auto-desbloqueo preventivo
        if _live_cache.get("updating") and (now - _live_cache.get("updating_start", 0) > 15):
            _live_cache["updating"] = False

        if force_refresh:
            # Si hay otro worker en curso, esperar brevemente antes o refrescar directamente
            deadline = time.time() + 8.0
            while _live_cache.get("updating") and time.time() < deadline:
                time.sleep(0.12)
            _refresh_live_cache_worker(sport_filter)
            return _live_cache.get("data", {}).get(sport_filter, [])

        cache_age = now - _live_cache.get("timestamp", 0)

        # 1. Si ya tenemos datos en memoria (Stale-While-Revalidate):
        if sport_filter in _live_cache.get("data", {}) and _live_cache["data"][sport_filter] is not None:
            if cache_age >= 35 and not _live_cache.get("updating"):
                threading.Thread(target=_refresh_live_cache_worker, args=(sport_filter,), daemon=True).start()
            return _live_cache["data"][sport_filter]

        # 2. Si memoria esta vacia, cargar cache persistida en disco
        _load_persisted_live_cache()
        if sport_filter in _live_cache.get("data", {}) and _live_cache["data"][sport_filter] is not None:
            _attach_league_ranks_to_matches(_live_cache["data"][sport_filter])
            if not _live_cache.get("updating"):
                threading.Thread(target=_refresh_live_cache_worker, args=(sport_filter,), daemon=True).start()
            return _live_cache["data"][sport_filter]

        # 3. Si otro hilo ya está actualizando en arranque en frío, esperar hasta que pueble
        if _live_cache.get("updating"):
            deadline = time.time() + 8.0
            while _live_cache.get("updating") and time.time() < deadline:
                if sport_filter in _live_cache.get("data", {}) and _live_cache["data"][sport_filter] is not None:
                    return _live_cache["data"][sport_filter]
                time.sleep(0.12)

        # 4. Arranque en frio absoluto sin cache previa: sincronizar
        _refresh_live_cache_worker(sport_filter)
        return _live_cache.get("data", {}).get(sport_filter, [])

    # Catalogo simulado (SOLO cuando USE_LIVE_API = False):
    results = []
    if sport_filter in ("all", "football"):
        for item in SOCCER_LIVE_MATCHES:
            l_clean, c_name, c_flag = get_league_and_country_info(item["league"], "football", item["home_team"], item["away_team"])
            h2h_data = generate_match_h2h(item["home_team"], item["away_team"], "football", l_clean, country=c_name)
            home_stats = get_football_team_ratings(item["home_team"], l_clean, recent_matches=h2h_data.get("home_last_5"), venue_role="home")
            away_stats = get_football_team_ratings(item["away_team"], l_clean, recent_matches=h2h_data.get("away_last_5"), venue_role="away")
            pred = calculate_live_probabilities(
                current_h=item["score_home"],
                current_a=item["score_away"],
                minute=item["minute"],
                home_stats=home_stats,
                away_stats=away_stats,
                live_stats=item["live_stats"]
            )
            ai_resp = generate_live_ai_analysis(item, pred, item["live_stats"])
            h_logo = get_team_logo(item["home_team"], "football")
            a_logo = get_team_logo(item["away_team"], "football")
            enrich_h2h_with_logos(h2h_data, home_team=item["home_team"], away_team=item["away_team"], home_logo=h_logo, away_logo=a_logo)
            c_code_map = {"Brasil": "br", "España": "es", "Inglaterra": "gb-eng", "Italia": "it", "Alemania": "de", "Francia": "fr", "Estados Unidos": "us", "México": "mx", "Argentina": "ar", "Colombia": "co"}
            c_code = c_code_map.get(c_name, "")
            results.append({
                "id": item["id"],
                "sport": "football",
                "league": l_clean,
                "country": c_name,
                "country_code": c_code,
                "league_flag": c_flag,
                "country_flag": c_flag,
                "home_team": item["home_team"],
                "away_team": item["away_team"],
                "home_logo": h_logo,
                "away_logo": a_logo,
                "minute": item["minute"],
                "score_home": item["score_home"],
                "score_away": item["score_away"],
                "home_stats": home_stats,
                "away_stats": away_stats,
                "live_stats": item["live_stats"],
                "prediction": pred,
                "h2h": h2h_data,
                "ai_analysis": ai_resp,
                "is_live": True
            })

    if sport_filter in ("all", "nba"):
        for item in NBA_LIVE_MATCHES:
            h2h_data = generate_match_h2h(item["home_team"], item["away_team"], "nba", "NBA", country="Estados Unidos")
            home_stats = get_nba_team_ratings(item["home_team"], recent_matches=h2h_data.get("home_last_5"), venue_role="home")
            away_stats = get_nba_team_ratings(item["away_team"], recent_matches=h2h_data.get("away_last_5"), venue_role="away")
            pred = calculate_nba_live_probabilities(
                current_h=item["score_home"],
                current_a=item["score_away"],
                quarter=item["quarter"],
                mins_remaining=item["mins_remaining"],
                home_stats=home_stats,
                away_stats=away_stats,
                live_stats=item["live_stats"]
            )
            ai_resp = generate_nba_live_ai_analysis(item, pred, item["live_stats"])
            h_logo = get_team_logo(item["home_team"], "nba")
            a_logo = get_team_logo(item["away_team"], "nba")
            enrich_h2h_with_logos(h2h_data, home_team=item["home_team"], away_team=item["away_team"], home_logo=h_logo, away_logo=a_logo)
            results.append({
                "id": item["id"],
                "sport": "nba",
                "league": "NBA",
                "country": "Estados Unidos",
                "country_code": "us",
                "league_flag": "🏀",
                "country_flag": "🇺🇸",
                "home_team": item["home_team"],
                "away_team": item["away_team"],
                "home_logo": h_logo,
                "away_logo": a_logo,
                "quarter": item["quarter"],
                "score_home": item["score_home"],
                "score_away": item["score_away"],
                "home_stats": home_stats,
                "away_stats": away_stats,
                "live_stats": item["live_stats"],
                "prediction": pred,
                "h2h": h2h_data,
                "ai_analysis": ai_resp,
                "is_live": True
            })

    return results



def fetch_espn_nba_team_four_factors(team_id: str) -> dict:
    """
    Calcula los Cuatro Factores reales de temporada (eFG%, TOV%, ORB%, FTR) y Pace estimado
    desde ESPN Team Statistics (caché 2h por equipo).
    """
    tid = str(team_id or "").strip()
    if not tid:
        return {}
    now = time.time()
    cached = _nba_ff_cache.get(tid)
    if cached and (now - cached.get("timestamp", 0) < 7200):
        return cached.get("data", {})

    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{tid}/statistics", timeout=6)
        if r.status_code != 200:
            return {}
        cats = (((r.json().get("results") or {}).get("stats") or {}).get("categories") or [])
        smap = {}
        for c in cats:
            for s in (c.get("stats") or []):
                if s.get("name") and s.get("value") is not None:
                    try:
                        smap[s["name"]] = float(s["value"])
                    except Exception:
                        pass

        fgm = smap.get("avgFieldGoalsMade")
        fga = smap.get("avgFieldGoalsAttempted")
        tpm = smap.get("avgThreePointFieldGoalsMade") or 0.0
        fta = smap.get("avgFreeThrowsAttempted") or 0.0
        orb = smap.get("avgOffensiveRebounds") or 0.0
        tov = smap.get("avgTurnovers") or 0.0
        drb = smap.get("avgDefensiveRebounds") or 32.5
        gp = smap.get("gamesPlayed") or 0.0

        if not (fgm and fga and fga > 20 and gp >= 3):
            return {}

        efg_pct = round(((fgm + 0.5 * tpm) / fga) * 100.0, 1)
        denom_tov = fga + 0.44 * fta + tov
        tov_pct = round((tov / denom_tov) * 100.0, 1) if denom_tov > 0 else 13.5
        orb_pct = round((orb / (orb + max(28.0, drb * 0.98))) * 100.0, 1)
        ftr = round(fta / fga, 3)
        pace_est = round(max(94.5, min(105.5, fga - orb + tov + 0.44 * fta)), 1)

        ff = {
            "efg_pct": efg_pct,
            "tov_pct": tov_pct,
            "orb_pct": orb_pct,
            "ftr": ftr,
            "pace_est": pace_est,
        }
        with _NBA_FF_LOCK:
            _nba_ff_cache[tid] = {"data": ff, "timestamp": now}
        return ff
    except Exception:
        return {}


def fetch_espn_nhl_injuries(force: bool = False) -> dict:
    """
    Obtiene el reporte oficial de lesiones de toda la NHL desde ESPN en una sola petición (caché 15 min).
    """
    now = time.time()
    if not force and _nhl_injuries_cache["data"] and (now - _nhl_injuries_cache["timestamp"] < 900):
        return _nhl_injuries_cache["data"]

    with _NHL_INJURIES_LOCK:
        now = time.time()
        if not force and _nhl_injuries_cache["data"] and (now - _nhl_injuries_cache["timestamp"] < 900):
            return _nhl_injuries_cache["data"]
        try:
            r = requests.get("https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries", timeout=7)
            if r.status_code == 200:
                mapping = {}
                for team_blk in r.json().get("injuries", []):
                    t_name = team_blk.get("displayName") or ""
                    t_id = str(team_blk.get("id") or "")
                    players = []
                    for item in team_blk.get("injuries", []):
                        ath = item.get("athlete") or {}
                        pname = ath.get("displayName") or ath.get("shortName") or ""
                        pos = ((ath.get("position") or {}).get("abbreviation") or "").strip()
                        status = str(item.get("status") or "").strip()
                        detail = str(((item.get("details") or {}).get("type") or item.get("shortComment") or "")).strip()
                        if pname and status:
                            players.append({
                                "player": pname,
                                "position": pos,
                                "status": status,
                                "detail": detail[:90]
                            })
                    if t_name:
                        mapping[_norm_team_key(t_name)] = players
                    if t_id:
                        mapping[f"id_{t_id}"] = players
                _nhl_injuries_cache["data"] = mapping
                _nhl_injuries_cache["timestamp"] = now
        except Exception as ex:
            print(f"[ESPN NHL INJURIES] Error: {ex}")
        return _nhl_injuries_cache.get("data", {}) or {}


def get_nhl_team_injuries(team_name: str, team_id=None, inj_map: dict = None) -> dict:
    data = inj_map if inj_map is not None else fetch_espn_nhl_injuries()
    players = []
    if team_id and f"id_{team_id}" in data:
        players = data[f"id_{team_id}"]
    else:
        nk = _norm_team_key(team_name)
        if nk in data:
            players = data[nk]
        else:
            for k, v in data.items():
                if not k.startswith("id_") and (nk in k or k in nk):
                    players = v
                    break

    out_list = []
    q_list = []
    goalie_out = False
    for p in players:
        st_l = (p.get("status") or "").lower()
        pos_u = (p.get("position") or "").upper()
        if "out" in st_l or "ir" in st_l or "injured reserve" in st_l or "susp" in st_l:
            out_list.append(p)
            if pos_u == "G":
                goalie_out = True
        elif "day" in st_l or "question" in st_l:
            q_list.append(p)

    skater_eff = max(0.0, len(out_list) - (1 if goalie_out else 0)) + 0.35 * len(q_list)
    gf_pen = round(min(0.24, skater_eff * 0.04), 2)
    ga_pen = round(min(0.22, skater_eff * 0.03 + (0.12 if goalie_out else 0.0)), 2)
    sv_pen = 0.8 if goalie_out else 0.0
    return {
        "out_count": len(out_list),
        "q_count": len(q_list),
        "goalie_out": goalie_out,
        "gf_penalty": gf_pen,
        "ga_penalty": ga_pen,
        "sv_penalty": sv_pen,
        "players": (out_list + q_list)[:6]
    }

_last_auto_scrape_check = 0

def check_and_auto_update_scraped_matches(max_age_hours=6):
    """
    Verifica si los datos oficiales escrapeados tienen más de `max_age_hours` horas.
    Si están desactualizados o faltan, lanza los scrapers en un hilo en segundo plano,
    sin bloquear la carga de la página ni la experiencia del usuario.
    """
    # En la nube (Render con 512MB RAM), el scraping lo realiza GitHub Actions de forma aislada.
    # Evitamos ejecutar scrapers pesados en el proceso web para no exceder la memoria.
    if os.environ.get("RENDER") or os.environ.get("RENDER_EXTERNAL_URL"):
        return

    global _last_auto_scrape_check
    import time
    now = time.time()
    if now - _last_auto_scrape_check < 300:  # Como máximo revisar cada 5 min
        return
    _last_auto_scrape_check = now

    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base_dir, "data")
    try:
        from scraper_engine import SUPPORTED_LEAGUES, scrape_single_league, load_match_cache, save_match_cache
        missing_leagues = []
        for l in SUPPORTED_LEAGUES:
            fpath = os.path.join(data_dir, f"{l['slug']}_real.json")
            if not os.path.exists(fpath):
                missing_leagues.append(l)
            else:
                try:
                    age_h = (now - os.path.getmtime(fpath)) / 3600.0
                    if age_h > max_age_hours:
                        missing_leagues.append(l)
                except Exception:
                    pass

        if missing_leagues:
            import threading
            def run_bg():
                cache = load_match_cache()
                for lg in missing_leagues:
                    try:
                        scrape_single_league(lg, cache)
                        save_match_cache(cache)
                        invalidate_scraped_matches_cache()
                    except Exception as err:
                        print(f"[AUTO-SCRAPER] Error en {lg['name']}: {err}")
            threading.Thread(target=run_bg, daemon=True).start()
            print(f"[AUTO-SCRAPER] Actualización en segundo plano iniciada para {len(missing_leagues)} ligas")
    except Exception as e:
        print(f"[AUTO-SCRAPER] Error comprobando ligas: {e}")

_SCRAPED_MATCHES_CACHE = None
_SCRAPED_MATCHES_CACHE_TIME = 0

def invalidate_scraped_matches_cache():
    global _SCRAPED_MATCHES_CACHE, _SCRAPED_MATCHES_CACHE_TIME
    _SCRAPED_MATCHES_CACHE = None
    _SCRAPED_MATCHES_CACHE_TIME = 0

def load_scraped_matches(force_reload=False):
    """
    Carga partidos oficiales reales obtenidos por web scraping especializado de FotMob
    (Brasileirão Série A, Liga BetPlay Dimayor y otras ligas clave).
    Prioriza estos partidos con estadísticas 100% verificadas, H2H oficial y córners reales.
    Usa caché en memoria de 60 segundos para respuestas instantáneas.
    """
    global _SCRAPED_MATCHES_CACHE, _SCRAPED_MATCHES_CACHE_TIME
    now = time.time()
    if not force_reload and _SCRAPED_MATCHES_CACHE is not None and (now - _SCRAPED_MATCHES_CACHE_TIME < 1800):
        return _SCRAPED_MATCHES_CACHE

    check_and_auto_update_scraped_matches(max_age_hours=6)

    scraped_list = []
    gt_now_dt = datetime.now(timezone(timedelta(hours=-6)))
    gt_today_iso = gt_now_dt.strftime("%Y-%m-%d")
    gt_max_iso = (gt_now_dt + timedelta(days=10)).strftime("%Y-%m-%d")
    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base_dir, "data")
    if not os.path.exists(data_dir):
        return scraped_list

    for fname in os.listdir(data_dir):
        if fname.endswith("_real.json"):
            fpath = os.path.join(data_dir, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    payload = json.load(f)

                # Ignorar cachés congelados de FotMob (48h en Liga MX Femenil, 72h en el resto) para dar paso a ESPN actualizado
                max_age_secs = (48 * 3600) if fname == "liga_mx_femenil_real.json" else (72 * 3600)
                try:
                    upd_dt = datetime.fromisoformat(str(payload.get("last_updated") or ""))
                    ref_now = datetime.now(upd_dt.tzinfo) if upd_dt.tzinfo is not None else datetime.now()
                    if (ref_now - upd_dt).total_seconds() > max_age_secs:
                        continue
                except Exception:
                    continue

                upcoming = payload.get("upcoming_matches", [])
                for item in upcoming:
                    item_date_iso = str(item.get("date_iso") or "")[:10]
                    item_ts = float(item.get("timestamp") or 0)
                    if item_date_iso and (item_date_iso < gt_today_iso or item_date_iso > gt_max_iso):
                        continue
                    elif not item_date_iso and item_ts > 0 and item_ts < (now - 86400):
                        continue
                    h_name = str(item.get("home_team") or "").strip()
                    a_name = str(item.get("away_team") or "").strip()
                    if not h_name or not a_name or "tbd" in h_name.lower() or "tbd" in a_name.lower():
                        continue
                    if ("/" in h_name and len(h_name) > 20) or ("/" in a_name and len(a_name) > 20):
                        continue
                    h2h_data = item.get("h2h", {})
                    league = item.get("league", "Brasileirão Série A")
                    country = item.get("country", "Brasil")
                    if not h2h_data.get("head_to_head"):
                        sim = generate_match_h2h(h_name, a_name, "football", league, country=country)
                        if sim and sim.get("head_to_head"):
                            h2h_data["head_to_head"] = sim["head_to_head"]
                        if not h2h_data.get("home_last_5") and sim.get("home_last_5"):
                            h2h_data["home_last_5"] = sim["home_last_5"]
                        if not h2h_data.get("away_last_5") and sim.get("away_last_5"):
                            h2h_data["away_last_5"] = sim["away_last_5"]

                    dir_matches = h2h_data.get("head_to_head", [])
                    if "summary" not in h2h_data or h2h_data["summary"].get("home_wins", 0) + h2h_data["summary"].get("draws", 0) + h2h_data["summary"].get("away_wins", 0) == 0:
                        w_h = sum(1 for m in dir_matches if m.get("winner") == h_name or (h_name.lower() in (m.get("winner") or "").lower()))
                        w_d = sum(1 for m in dir_matches if m.get("winner") == "Empate")
                        w_a = sum(1 for m in dir_matches if m.get("winner") == a_name or (a_name.lower() in (m.get("winner") or "").lower()))
                        total_g = sum(m.get("home_score", 0) + m.get("away_score", 0) for m in dir_matches)
                        count_dir = len(dir_matches) or 1
                        h2h_data["summary"] = {
                            "home_wins": w_h,
                            "draws": w_d,
                            "away_wins": w_a,
                            "avg_goals": round(total_g / float(count_dir), 1),
                            "text": f"{h_name} {w_h} victorias • {w_d} empates • {a_name} {w_a} victorias"
                        }

                    ref_info = item.get("referee")
                    home_stats = get_football_team_ratings(h_name, league, recent_matches=h2h_data.get("home_last_5"), venue_role="home", target_date=item.get("date_iso"), season_stats=item.get("home_season_stats"))
                    away_stats = get_football_team_ratings(a_name, league, recent_matches=h2h_data.get("away_last_5"), venue_role="away", target_date=item.get("date_iso"), season_stats=item.get("away_season_stats"))
                    pred = calculate_match_probabilities(home_stats, away_stats, home_team=h_name, away_team=a_name, referee=ref_info, include_matrix=False)
                    analysis = generate_ai_analysis(item, pred)

                    c_code = item.get("country_code") or ""
                    l_flag = item.get("league_flag") or "⚽"
                    c_flag = item.get("country_flag") or "⚽"
                    h_logo = item.get("home_logo") or get_team_logo(h_name, "football", item.get("home_id"))
                    a_logo = item.get("away_logo") or get_team_logo(a_name, "football", item.get("away_id"))
                    enrich_h2h_with_logos(h2h_data, home_team=h_name, away_team=a_name, home_logo=h_logo, away_logo=a_logo)
                    scraped_list.append({
                        "id": item.get("id"),
                        "match_id": item.get("match_id"),
                        "sport": "football",
                        "league": league,
                        "country": country,
                        "country_code": c_code,
                        "league_flag": l_flag,
                        "country_flag": c_flag,
                        "home_team": h_name,
                        "away_team": a_name,
                        "home_logo": h_logo,
                        "away_logo": a_logo,
                        "home_id": item.get("home_id"),
                        "away_id": item.get("away_id"),
                        "home_season_stats": item.get("home_season_stats"),
                        "away_season_stats": item.get("away_season_stats"),
                        "date": item.get("date"),
                        "date_iso": item.get("date_iso"),
                        "time": item.get("time"),
                        "timestamp": item.get("timestamp") or 0,
                        "timezone": item.get("timezone", "America/Guatemala"),
                        "round": item.get("round", ""),
                        "season_phase": analyze_season_phase(fname.replace("_real.json", ""), league, item.get("round", ""), item.get("date_iso", "")),
                        "home_stats": home_stats,
                        "away_stats": away_stats,
                        "prediction": pred,
                        "data_quality": pred.get("data_quality", "real_stats"),
                        "h2h": h2h_data,
                        "ai_analysis": analysis,
                        "referee": ref_info,
                        "is_live": False,
                        "is_external": True,
                        "source_api": "FotMob (Scraping Oficial)"
                    })
            except Exception as e:
                print(f"[SCRAPING DATA] Error procesando archivo {fname}: {e}")

    # Ordenar cronológicamente por hora/timestamp de Guatemala (los más próximos primero)
    scraped_list.sort(key=lambda m: (m.get("timestamp") or 0, m.get("date_iso") or "", m.get("time") or ""))
    _SCRAPED_MATCHES_CACHE = scraped_list
    _SCRAPED_MATCHES_CACHE_TIME = time.time()
    return scraped_list

_ESPN_UPCOMING_NBA_CACHE = {"data": None, "timestamp": 0}
_ESPN_UPCOMING_NBA_LOCK = threading.Lock()

def _parse_espn_nba_datetime(iso_str):
    try:
        clean = iso_str.replace("Z", "+00:00")
        dt_utc = datetime.fromisoformat(clean)
        gt_tz = timezone(timedelta(hours=-6))
        dt_gt = dt_utc.astimezone(gt_tz)
        days_es = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
        months_es = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
        day_name = days_es[dt_gt.weekday()]
        month_name = months_es[dt_gt.month - 1]
        date_formatted = f"{day_name} {dt_gt.day} {month_name}, {dt_gt.hour:02d}:{dt_gt.minute:02d}"
        date_iso = dt_gt.strftime("%Y-%m-%d")
        time_str = f"{dt_gt.hour:02d}:{dt_gt.minute:02d}"
        timestamp = int(dt_utc.timestamp())
        return date_formatted, date_iso, time_str, timestamp
    except Exception:
        now_dt = datetime.now()
        return "Hoy", now_dt.strftime("%Y-%m-%d"), "19:00", int(now_dt.timestamp())

def fetch_espn_upcoming_nba(force: bool = False):
    """
    Obtiene los partidos programados oficiales de la NBA directamente desde ESPN Scoreboard.
    Usa ESPN Standings reales para calibrar Offensive/Defensive Ratings y records oficiales.
    """
    global _ESPN_UPCOMING_NBA_CACHE
    now = time.time()
    if not force and _ESPN_UPCOMING_NBA_CACHE["data"] and (now - _ESPN_UPCOMING_NBA_CACHE["timestamp"] < 900):
        return _ESPN_UPCOMING_NBA_CACHE["data"]

    with _ESPN_UPCOMING_NBA_LOCK:
        now = time.time()
        if not force and _ESPN_UPCOMING_NBA_CACHE["data"] and (now - _ESPN_UPCOMING_NBA_CACHE["timestamp"] < 900):
            return _ESPN_UPCOMING_NBA_CACHE["data"]

        standings = fetch_espn_nba_standings()
        events = []
        fetch_ok = False
        try:
            events, fetch_ok = _fetch_espn_scoreboard_events("basketball/nba", day_offsets=(0, 1, 2), include_default=True, timeout=8)
        except Exception as ex:
            print(f"[ESPN NBA] Error al consultar scoreboard: {ex}")
            if not events and _ESPN_UPCOMING_NBA_CACHE["data"]:
                return _ESPN_UPCOMING_NBA_CACHE["data"]

        if not fetch_ok and not events and _ESPN_UPCOMING_NBA_CACHE["data"]:
            return _ESPN_UPCOMING_NBA_CACHE["data"]

        seen_ids = set()
        upcoming_list = []

        for e in events:
            eid = e.get("id")
            if not eid or eid in seen_ids:
                continue
            seen_ids.add(eid)

            state = e.get("status", {}).get("type", {}).get("state")
            if state != "pre":
                continue

            comp = e.get("competitions", [{}])[0]
            competitors = comp.get("competitors", [])
            if len(competitors) < 2:
                continue

            home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
            away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])

            home_team_data = home.get("team", {})
            away_team_data = away.get("team", {})
            home_id = str(home_team_data.get("id", home.get("id", "")) or "")
            away_id = str(away_team_data.get("id", away.get("id", "")) or "")
            home_name = home_team_data.get("displayName", "Local")
            away_name = away_team_data.get("displayName", "Visitante")

            home_logo = home_team_data.get("logo") or get_team_logo(home_name, "nba")
            away_logo = away_team_data.get("logo") or get_team_logo(away_name, "nba")

            raw_date = e.get("date", "")
            date_formatted, date_iso, time_str, timestamp = _parse_espn_nba_datetime(raw_date)

            h_stand = get_nba_standing_for_team(standings, home_name, home_id)
            a_stand = get_nba_standing_for_team(standings, away_name, away_id)
            nba_inj_map = fetch_espn_nba_injuries()
            h_inj = get_nba_team_injuries(home_name, home_id, inj_map=nba_inj_map)
            a_inj = get_nba_team_injuries(away_name, away_id, inj_map=nba_inj_map)
            home_record = _extract_espn_record_summary(home) or (h_stand or {}).get("overall", "")
            away_record = _extract_espn_record_summary(away) or (a_stand or {}).get("overall", "")

            h2h_data = generate_match_h2h(home_name, away_name, "nba", "NBA", country="Estados Unidos")
            h_ratings = get_nba_team_ratings(home_name, venue_role="home", standing_info=h_stand, injuries_info=h_inj)
            a_ratings = get_nba_team_ratings(away_name, venue_role="away", standing_info=a_stand, injuries_info=a_inj)
            pred = calculate_nba_probabilities(h_ratings, a_ratings, home_team=home_name, away_team=away_name)
            ai_resp = generate_nba_ai_analysis({
                "home_team": home_name,
                "away_team": away_name,
                "home_stats": h_ratings,
                "away_stats": a_ratings,
                "home_record": home_record,
                "away_record": away_record
            }, pred)
            enrich_h2h_with_logos(h2h_data, home_team=home_name, away_team=away_name, home_logo=home_logo, away_logo=away_logo)

            season_obj = e.get("season", {}) or {}
            is_playoff = (season_obj.get("type") == 3) or ("playoff" in str(season_obj.get("slug", "")).lower())

            upcoming_list.append({
                "id": f"espn_nba_{eid}",
                "match_id": str(eid),
                "sport": "nba",
                "league": "NBA",
                "country": "Estados Unidos",
                "country_code": "us",
                "league_flag": "🏀",
                "country_flag": "🇺🇸",
                "home_team": home_name,
                "away_team": away_name,
                "home_logo": home_logo,
                "away_logo": away_logo,
                "home_id": home_id,
                "away_id": away_id,
                "home_record": home_record,
                "away_record": away_record,
                "date": date_formatted,
                "date_iso": date_iso,
                "time": time_str,
                "timestamp": timestamp,
                "timezone": "America/Guatemala",
                "home_stats": h_ratings,
                "away_stats": a_ratings,
                "injuries": {
                    "home": h_inj,
                    "away": a_inj,
                    "total_out": int(h_inj.get("out_count", 0)) + int(a_inj.get("out_count", 0))
                },
                "data_quality": pred.get("data_quality", "real_stats"),
                "prediction": pred,
                "season_phase": analyze_season_phase("nba", "NBA", "Playoffs" if is_playoff else "", date_iso),
                "h2h": h2h_data,
                "ai_analysis": ai_resp,
                "referee": None,
                "is_live": False,
                "is_external": True,
                "source_api": "ESPN NBA (Oficial)"
            })

        upcoming_list.sort(key=lambda m: (m.get("timestamp") or 0, m.get("date_iso") or "", m.get("time") or ""))
        _ESPN_UPCOMING_NBA_CACHE["data"] = upcoming_list
        _ESPN_UPCOMING_NBA_CACHE["timestamp"] = time.time()
        if upcoming_list:
            print(f"[ESPN NBA] Se sincronizaron {len(upcoming_list)} partidos oficiales programados de la NBA.")
        return upcoming_list


_ESPN_UPCOMING_NHL_CACHE = {"data": None, "timestamp": 0}
_ESPN_UPCOMING_NHL_LOCK = threading.Lock()


def fetch_espn_upcoming_nhl(force: bool = False):
    """
    Obtiene los partidos programados oficiales de la NHL directamente desde ESPN Scoreboard.
    Usa ESPN NHL Standings reales para calibrar GF/GA, SOG, Power Play% y records W-L-OTL.
    """
    global _ESPN_UPCOMING_NHL_CACHE
    now = time.time()
    if not force and _ESPN_UPCOMING_NHL_CACHE["data"] and (now - _ESPN_UPCOMING_NHL_CACHE["timestamp"] < 900):
        return _ESPN_UPCOMING_NHL_CACHE["data"]

    with _ESPN_UPCOMING_NHL_LOCK:
        now = time.time()
        if not force and _ESPN_UPCOMING_NHL_CACHE["data"] and (now - _ESPN_UPCOMING_NHL_CACHE["timestamp"] < 900):
            return _ESPN_UPCOMING_NHL_CACHE["data"]

        standings = fetch_espn_nhl_standings()
        events = []
        fetch_ok = False
        try:
            events, fetch_ok = _fetch_espn_scoreboard_events("hockey/nhl", day_offsets=(0, 1, 2), include_default=True, timeout=8)
        except Exception as ex:
            print(f"[ESPN NHL] Error al consultar scoreboard: {ex}")
            if not events and _ESPN_UPCOMING_NHL_CACHE["data"]:
                return _ESPN_UPCOMING_NHL_CACHE["data"]

        if not fetch_ok and not events and _ESPN_UPCOMING_NHL_CACHE["data"]:
            return _ESPN_UPCOMING_NHL_CACHE["data"]

        seen_ids = set()
        upcoming_list = []

        for e in events:
            eid = e.get("id")
            if not eid or eid in seen_ids:
                continue
            seen_ids.add(eid)

            state = e.get("status", {}).get("type", {}).get("state")
            if state != "pre":
                continue

            comp = e.get("competitions", [{}])[0]
            competitors = comp.get("competitors", [])
            if len(competitors) < 2:
                continue

            home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
            away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])

            home_team_data = home.get("team", {})
            away_team_data = away.get("team", {})
            home_id = str(home_team_data.get("id", home.get("id", "")) or "")
            away_id = str(away_team_data.get("id", away.get("id", "")) or "")
            home_name = home_team_data.get("displayName", "Local")
            away_name = away_team_data.get("displayName", "Visitante")

            home_logo = home_team_data.get("logo") or get_team_logo(home_name, "nhl")
            away_logo = away_team_data.get("logo") or get_team_logo(away_name, "nhl")

            raw_date = e.get("date", "")
            date_formatted, date_iso, time_str, timestamp = _parse_espn_nba_datetime(raw_date)

            h_stand = get_nhl_standing_for_team(standings, home_name, home_id)
            a_stand = get_nhl_standing_for_team(standings, away_name, away_id)
            nhl_inj_map = fetch_espn_nhl_injuries()
            h_inj = get_nhl_team_injuries(home_name, home_id, inj_map=nhl_inj_map)
            a_inj = get_nhl_team_injuries(away_name, away_id, inj_map=nhl_inj_map)
            home_record = _extract_espn_record_summary(home) or (h_stand or {}).get("record_short", "")
            away_record = _extract_espn_record_summary(away) or (a_stand or {}).get("record_short", "")

            h2h_data = generate_match_h2h(home_name, away_name, "nhl", "NHL", country="Estados Unidos")
            h_ratings = get_nhl_team_ratings(home_name, venue_role="home", standing_info=h_stand, injuries_info=h_inj)
            a_ratings = get_nhl_team_ratings(away_name, venue_role="away", standing_info=a_stand, injuries_info=a_inj)
            pred = calculate_nhl_probabilities(h_ratings, a_ratings, home_team=home_name, away_team=away_name)
            ai_resp = generate_nhl_ai_analysis({
                "home_team": home_name,
                "away_team": away_name,
                "home_stats": h_ratings,
                "away_stats": a_ratings,
                "home_record": home_record,
                "away_record": away_record
            }, pred)
            enrich_h2h_with_logos(h2h_data, home_team=home_name, away_team=away_name, home_logo=home_logo, away_logo=away_logo)

            season_obj = e.get("season", {}) or {}
            is_playoff = (season_obj.get("type") == 3) or ("playoff" in str(season_obj.get("slug", "")).lower())

            upcoming_list.append({
                "id": f"espn_nhl_{eid}",
                "match_id": str(eid),
                "sport": "nhl",
                "league": "NHL",
                "country": "Estados Unidos",
                "country_code": "us",
                "league_flag": "🏒",
                "country_flag": "🏒",
                "home_team": home_name,
                "away_team": away_name,
                "home_logo": home_logo,
                "away_logo": away_logo,
                "home_id": home_id,
                "away_id": away_id,
                "home_record": home_record,
                "away_record": away_record,
                "date": date_formatted,
                "date_iso": date_iso,
                "time": time_str,
                "timestamp": timestamp,
                "timezone": "America/Guatemala",
                "home_stats": h_ratings,
                "away_stats": a_ratings,
                "injuries": {
                    "home": h_inj,
                    "away": a_inj,
                    "total_out": int(h_inj.get("out_count", 0)) + int(a_inj.get("out_count", 0))
                },
                "data_quality": pred.get("data_quality", "real_stats"),
                "prediction": pred,
                "season_phase": analyze_season_phase("nhl", "NHL", "Playoffs" if is_playoff else "", date_iso),
                "h2h": h2h_data,
                "ai_analysis": ai_resp,
                "referee": None,
                "is_live": False,
                "is_external": True,
                "source_api": "ESPN NHL (Oficial)"
            })

        upcoming_list.sort(key=lambda m: (m.get("timestamp") or 0, m.get("date_iso") or "", m.get("time") or ""))
        _ESPN_UPCOMING_NHL_CACHE["data"] = upcoming_list
        _ESPN_UPCOMING_NHL_CACHE["timestamp"] = time.time()
        if upcoming_list:
            print(f"[ESPN NHL] Se sincronizaron {len(upcoming_list)} partidos oficiales programados de la NHL.")
        return upcoming_list


ESPN_SOCCER_PRIORITY_SLUGS = [
    "col.1", "per.1", "gua.1", "mex.1", "mex.w.1", "arg.1", "bra.1", "chi.1", "ecu.1", "uru.1",
    "eng.1", "esp.1", "esp.2", "ger.1", "ita.1", "fra.1", "por.1", "ned.1", "tur.1", "usa.1",
    "uefa.champions", "uefa.europa", "uefa.europa.conf", "conmebol.libertadores", "conmebol.sudamericana",
]

_ESPN_ID_TO_SOCCER_SLUG = {
    "650": "col.1", "670": "per.1", "3928": "gua.1", "3930": "gua.1",
    "760": "mex.1", "3932": "mex.2", "23541": "mex.w.1", "770": "usa.1",
    "745": "arg.1", "630": "bra.1", "268": "bra.1", "640": "chi.1",
    "660": "ecu.1", "680": "uru.1", "620": "bol.1", "3934": "par.1",
    "3949": "ven.1", "4005": "crc.1", "3929": "hon.1", "3943": "slv.1",
    "3942": "pan.1", "700": "eng.1", "382": "eng.1", "3914": "eng.2",
    "3918": "eng.fa", "3920": "eng.league_cup", "18481": "eng.trophy", "740": "esp.1",
    "3951": "esp.copa_del_rey", "720": "ger.1", "3927": "ger.2",
    "3954": "ger.dfb_pokal", "730": "ita.1", "705": "ita.1",
    "3956": "ita.coppa_italia", "8103": "ita.super_cup", "710": "fra.1", "715": "por.1",
    "725": "ned.1", "3901": "bel.1", "3944": "sui.1", "3947": "sui.1",
    "3907": "aut.1", "3955": "gre.1", "3946": "tur.1", "3960": "nor.1", "3945": "swe.1",
    "3913": "den.1", "750": "jpn.1", "775": "uefa.champions",
    "776": "uefa.europa", "20296": "uefa.europa.conf", "20649": "uefa.nations",
    "783": "conmebol.libertadores", "5454": "conmebol.sudamericana",
    "5699": "concacaf.champions", "3922": "fifa.friendly", "3923": "fifa.friendly",
    "22902": "fifa.intercontinental_cup",
}

_ALLOWED_SOCCER_SLUGS = {
    # Europa Top + Ligas Curadas
    "eng.1", "eng.2", "eng.fa", "eng.league_cup", "eng.trophy", "eng.charity",
    "esp.1", "esp.copa_del_rey", "esp.super_cup",
    "ita.1", "ita.coppa_italia", "ita.super_cup",
    "ger.1", "ger.2", "ger.dfb_pokal", "ger.super_cup",
    "fra.1", "fra.super_cup", "por.1", "ned.1", "bel.1",
    "sui.1", "aut.1", "gre.1", "tur.1", "nor.1", "swe.1", "den.1", "arm.1",
    # América (México, USA MLS, Centroamérica, Sudamérica)
    "mex.1", "mex.2", "mex.w.1", "usa.1",
    "gua.1", "crc.1", "hon.1", "slv.1", "pan.1",
    "col.1", "per.1", "arg.1", "bra.1", "uru.1", "bol.1", "ecu.1", "chi.1", "par.1", "ven.1",
    # Asia curada (Japón)
    "jpn.1", "jpn.2", "jpn.3",
    # Copas Continentales y Selecciones
    "uefa.champions", "uefa.europa", "uefa.europa.conf", "uefa.super_cup", "uefa.nations", "uefa.euro", "uefa.worldq",
    "conmebol.libertadores", "conmebol.sudamericana", "conmebol.america", "conmebol.worldq",
    "concacaf.champions", "concacaf.nations", "concacaf.gold", "concacaf.worldq",
    "caf.nations", "caf.nations_qual", "caf.worldq",
    "fifa.world", "fifa.friendly", "fifa.intercontinental_cup",
}
_ALLOWED_ESPN_SOCCER_LIDS = {lid for lid, sl in _ESPN_ID_TO_SOCCER_SLUG.items() if sl in _ALLOWED_SOCCER_SLUGS}

def _is_allowed_espn_soccer_event(espn_lid: str, resolved_slug: str) -> bool:
    """Restringe ESPN únicamente a las ligas curadas soportadas (evita Australia, Suiza 2ª div, etc.)."""
    sl = str(resolved_slug or "").strip().lower()
    if sl in _ALLOWED_SOCCER_SLUGS:
        return True
    lid = str(espn_lid or "").strip()
    if lid and lid in _ALLOWED_ESPN_SOCCER_LIDS:
        return True
    return False

_ESPN_SOCCER_STANDINGS_CACHE = {"data": {}, "timestamp": 0}
_ESPN_SOCCER_STANDINGS_LOCK = threading.Lock()
_ESPN_SOCCER_SCHEDULE_CACHE = {}
_ESPN_SOCCER_SCHEDULE_LOCK = threading.Lock()
_ESPN_SOCCER_1T_CACHE = {}
_ESPN_SOCCER_BOX_CACHE = {}
_ESPN_SOCCER_1T_LOCK = threading.Lock()
_ESPN_SOCCER_TEAMS_CACHE = {}
_ESPN_SOCCER_TEAMS_LOCK = threading.Lock()
_ESPN_SOCCER_TEAM_SEARCH_CACHE = {}
_ESPN_UPCOMING_FOOTBALL_CACHE = {"data": None, "timestamp": 0}
_ESPN_UPCOMING_FOOTBALL_LOCK = threading.Lock()


def _strip_accents_key(text: str) -> str:
    import unicodedata
    s = str(text or "")
    for src, dst in (("ø", "o"), ("Ø", "O"), ("æ", "ae"), ("Æ", "AE"), ("œ", "oe"), ("Œ", "OE"), ("ß", "ss"), ("ł", "l"), ("Ł", "L"), ("đ", "d"), ("Đ", "D")):
        s = s.replace(src, dst)
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    for sep in ("'", "’", "-", ".", "/", "_"):
        s = s.replace(sep, " ")
    return " ".join(ch for ch in "".join(c for c in s.lower() if c.isalnum() or c == " ").split()).strip()


_CLUB_NOISE_TOKENS = {
    "fc", "cf", "sc", "cd", "cs", "ca", "ac", "as", "ss", "us", "sv", "sk",
    "fk", "bk", "ik", "if", "nk", "gnk", "vfb", "tsg", "kaa", "aif", "rsc",
    "afc", "club", "de", "del", "la", "el", "d", "f", "linz", "w"
}
_TEAM_CORE_ALIASES = {
    "internazionale": "inter",
    "inter milan": "inter",
    "be er": "beer",
    "bayer 04 leverkusen": "bayer leverkusen",
    "chivas": "guadalajara",
    "oud heverlee leuven": "oh leuven",
    "hertha berlin": "hertha bsc",
    "rapid vienna": "rapid wien",
    "sk rapid wien": "rapid wien",
    "austria vienna": "austria wien",
}


from functools import lru_cache

@lru_cache(maxsize=4096)
def _canon_football_team(name: str):
    cleaned = _strip_accents_key(name)
    for k, v in _TEAM_CORE_ALIASES.items():
        cleaned = cleaned.replace(k, v)
    toks = [t for t in cleaned.split() if t and t not in _CLUB_NOISE_TOKENS]
    if not toks:
        toks = cleaned.split()
    return set(toks), " ".join(toks)


def _same_football_team(name_a: str, name_b: str) -> bool:
    ta, ca = _canon_football_team(name_a)
    tb, cb = _canon_football_team(name_b)
    if not ca or not cb:
        return False
    if ca == cb:
        return True
    if (len(ca) >= 4 and ca in cb) or (len(cb) >= 4 and cb in ca):
        return True
    if ta and tb and (ta == tb or ta.issubset(tb) or tb.issubset(ta)):
        return True
    return False


def is_same_football_fixture(m1: dict, m2: dict, allow_live_window: bool = False) -> bool:
    """
    Detecta si dos objetos de partido de fútbol (ej. FotMob vs ESPN) corresponden exactamente al mismo duelo.
    """
    if not m1 or not m2:
        return False
    ts1 = float(m1.get("timestamp") or 0)
    ts2 = float(m2.get("timestamp") or 0)
    d1 = str(m1.get("date_iso") or "")[:10]
    d2 = str(m2.get("date_iso") or "")[:10]

    if not allow_live_window:
        if d1 and d2 and d1 != d2:
            if not (ts1 > 0 and ts2 > 0 and abs(ts1 - ts2) <= 7200):
                return False
        elif ts1 > 0 and ts2 > 0 and abs(ts1 - ts2) > 10800:
            return False
    else:
        now_ts = time.time()
        up_ts = ts2 if ts2 > 0 else ts1
        if up_ts > 0 and abs(now_ts - up_ts) > 18000:
            return False

    h1, a1 = m1.get("home_team", ""), m1.get("away_team", "")
    h2, a2 = m2.get("home_team", ""), m2.get("away_team", "")
    return _same_football_team(h1, h2) and _same_football_team(a1, a2)


def _extract_espn_soccer_score(score_obj) -> int:
    try:
        if isinstance(score_obj, dict):
            v = score_obj.get("value")
            if v is None:
                v = score_obj.get("displayValue")
            return int(round(float(v or 0)))
        if score_obj is None or score_obj == "":
            return 0
        return int(round(float(score_obj)))
    except Exception:
        return 0


def _infer_soccer_slug_from_title(league_title: str) -> str:
    t = (league_title or "").lower()
    mapping = [
        ("colombia", "col.1"), ("betplay", "col.1"),
        ("perú", "per.1"), ("peru", "per.1"), ("liga 1", "per.1"),
        ("guatemala", "gua.1"), ("costa rica", "crc.1"), ("honduras", "hon.1"),
        ("el salvador", "slv.1"), ("panamá", "pan.1"), ("panama", "pan.1"),
        ("liga mx femenil", "mex.w.1"), ("expansión mx", "mex.2"), ("liga mx", "mex.1"),
        ("argentina", "arg.1"), ("brasileir", "bra.1"),
        ("chile", "chi.1"), ("ecuador", "ecu.1"), ("ligapro", "ecu.1"),
        ("uruguay", "uru.1"), ("bolivia", "bol.1"), ("paraguay", "par.1"), ("futve", "ven.1"),
        ("premier league", "eng.1"), ("fa cup", "eng.fa"), ("carabao", "eng.league_cup"),
        ("usl championship", ""), ("scottish championship", ""), ("championship", "eng.2"),
        ("hypermotion", "esp.2"), ("laliga ea sports", "esp.1"), ("laliga", "esp.1"), ("copa del rey", "esp.copa_del_rey"),
        ("bundesliga de austria", "aut.1"), ("2. bundesliga", "ger.2"), ("bundesliga", "ger.1"), ("dfb-pokal", "ger.dfb_pokal"),
        ("serie b", "ita.2"), ("serie a", "ita.1"), ("coppa italia", "ita.coppa_italia"),
        ("ligue 2", "fra.2"), ("ligue 1", "fra.1"), ("primeira", "por.1"),
        ("keuken kampioen", "ned.2"), ("eredivisie", "ned.1"),
        ("jupiler", "bel.1"), ("pro league de bélgica", "bel.1"),
        ("super league suiza", "sui.1"), ("challenge league", "sui.2"),
        ("süper lig", "tur.1"), ("super lig", "tur.1"), ("turqu", "tur.1"),
        ("grecia", "gre.1"), ("eliteserien", "nor.1"), ("allsvenskan", "swe.1"), ("superligaen", "den.1"),
        ("major league soccer", "usa.1"), ("mls", "usa.1"),
        ("j1 league", "jpn.1"), ("j2 league", "jpn.2"), ("j3 league", "jpn.3"),
        ("champions league", "uefa.champions"), ("europa league", "uefa.europa"),
        ("conference league", "uefa.europa.conf"), ("nations league", "uefa.nations"),
        ("libertadores", "conmebol.libertadores"), ("sudamericana", "conmebol.sudamericana"),
        ("concacaf champions", "concacaf.champions"), ("intercontinental fifa", "fifa.intercontinental_cup"),
        ("amistoso internacional", "fifa.friendly"),
    ]
    for needle, slug in mapping:
        if needle in t:
            return slug
    return ""


_ESPN_HTTP_SESSION = None
_ESPN_HTTP_LOCK = threading.Lock()

def _get_espn_session():
    global _ESPN_HTTP_SESSION
    if _ESPN_HTTP_SESSION is None:
        with _ESPN_HTTP_LOCK:
            if _ESPN_HTTP_SESSION is None:
                from requests.adapters import HTTPAdapter
                s = requests.Session()
                adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16)
                s.mount("https://", adapter)
                s.mount("http://", adapter)
                _ESPN_HTTP_SESSION = s
    return _ESPN_HTTP_SESSION


def fetch_espn_soccer_standings_map(force: bool = False, target_slugs=None) -> dict:
    """
    Descarga las tablas de posiciones oficiales de las ligas activas de fútbol en ESPN (caché 1h).
    Retorna dict indexado por (slug, 'id_' + team_id) y (slug, norm_name) con season_played/season_gf_pg/season_ga_pg.
    """
    now = time.time()
    cached_data = _ESPN_SOCCER_STANDINGS_CACHE.get("data") or {}
    if not force and cached_data and (now - _ESPN_SOCCER_STANDINGS_CACHE["timestamp"] < 3600):
        if not target_slugs:
            return cached_data
        missing = [s for s in target_slugs if s and not any(k.startswith(f"{s}|") for k in cached_data)]
        if not missing:
            return cached_data

    with _ESPN_SOCCER_STANDINGS_LOCK:
        now = time.time()
        cached_data = _ESPN_SOCCER_STANDINGS_CACHE.get("data") or {}
        slugs_to_fetch = list(target_slugs) if target_slugs else list(ESPN_SOCCER_PRIORITY_SLUGS)
        if not force and cached_data and (now - _ESPN_SOCCER_STANDINGS_CACHE["timestamp"] < 3600):
            slugs_to_fetch = [s for s in slugs_to_fetch if s and not any(k.startswith(f"{s}|") for k in cached_data)]
            if not slugs_to_fetch:
                return cached_data

        from concurrent.futures import ThreadPoolExecutor

        sess = _get_espn_session()

        def _fetch_one(slug):
            out = {}
            try:
                url = f"https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings"
                r = sess.get(url, timeout=4.0)
                if r.status_code != 200:
                    return slug, out
                data = r.json() or {}
                groups = data.get("children") or ([data] if data.get("standings") else [])
                for grp in groups:
                    entries = (grp.get("standings") or {}).get("entries") or []
                    grp_size = len(entries)
                    for pos, ent in enumerate(entries, 1):
                        t_obj = ent.get("team") or {}
                        tid = str(t_obj.get("id") or "")
                        tname = str(t_obj.get("displayName") or t_obj.get("name") or "").strip()
                        st = {}
                        for s in (ent.get("stats") or []):
                            nm = s.get("name")
                            if nm:
                                try:
                                    st[nm] = float(s.get("value") if s.get("value") is not None else 0.0)
                                except Exception:
                                    pass
                        gp = int(st.get("gamesPlayed", 0) or 0)
                        if gp <= 0:
                            continue
                        gf = float(st.get("pointsFor", 0.0) or 0.0)
                        ga = float(st.get("pointsAgainst", 0.0) or 0.0)
                        rank_val = int(st.get("rank") or 0) or pos
                        info = {
                            "team_id": tid,
                            "team_name": tname,
                            "season_played": gp,
                            "season_gf_pg": round(gf / gp, 3),
                            "season_ga_pg": round(ga / gp, 3),
                            "wins": int(st.get("wins", 0) or 0),
                            "ties": int(st.get("ties", 0) or 0),
                            "losses": int(st.get("losses", 0) or 0),
                            "league_rank": rank_val,
                            "league_size": grp_size,
                        }
                        if tid:
                            out[f"{slug}|id_{tid}"] = info
                        if tname:
                            out[f"{slug}|{_strip_accents_key(tname)}"] = info
            except Exception:
                pass
            return slug, out

        merged = dict(_ESPN_SOCCER_STANDINGS_CACHE.get("data") or {})
        try:
            with ThreadPoolExecutor(max_workers=8) as ex:
                for _slug, chunk in ex.map(_fetch_one, slugs_to_fetch):
                    merged.update(chunk)
        except Exception:
            pass

        if merged:
            _ESPN_SOCCER_STANDINGS_CACHE["data"] = merged
            _ESPN_SOCCER_STANDINGS_CACHE["timestamp"] = now
        return _ESPN_SOCCER_STANDINGS_CACHE.get("data", {}) or merged


def _lookup_soccer_standing(standings_map: dict, slug: str, team_name: str, team_id: str = ""):
    if not standings_map or not slug:
        return None
    if team_id and f"{slug}|id_{team_id}" in standings_map:
        return standings_map[f"{slug}|id_{team_id}"]
    nk = _strip_accents_key(team_name)
    if nk and f"{slug}|{nk}" in standings_map:
        return standings_map[f"{slug}|{nk}"]
    pfx = f"{slug}|"
    for k, v in standings_map.items():
        if k.startswith(pfx) and not k[len(pfx):].startswith("id_"):
            cand = k[len(pfx):]
            if nk and (nk in cand or cand in nk):
                return v
    return None


def _parse_espn_date_iso_from_str(date_str: str) -> str:
    s = str(date_str or "").strip()
    if not s:
        return ""
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return s[:10]
    if len(s) >= 10 and s[2] == "/" and s[5] == "/":
        return f"{s[6:10]}-{s[3:5]}-{s[0:2]}"
    return ""


def _resolve_espn_soccer_team_id(team_name: str, slug_hint: str = "", is_women: bool = False) -> str:
    """Busca el ID oficial de ESPN para un club de fútbol (vía liga/teams en caché o búsqueda global)."""
    t_str = str(team_name or "").strip()
    if not t_str:
        return ""
    slug = str(slug_hint or "").strip().lower()
    cache_key = f"{slug}|{'w' if is_women else 'm'}|{_strip_accents_key(t_str)}"
    if cache_key in _ESPN_SOCCER_TEAM_SEARCH_CACHE:
        return _ESPN_SOCCER_TEAM_SEARCH_CACHE[cache_key]

    sess = _get_espn_session()

    # 1. Buscar primero en la lista de equipos de la liga ESPN (caché 24h)
    if slug:
        now = time.time()
        with _ESPN_SOCCER_TEAMS_LOCK:
            cached = _ESPN_SOCCER_TEAMS_CACHE.get(slug)
        team_entries = cached.get("teams") if (cached and now - cached.get("timestamp", 0) < 86400) else None
        if team_entries is None:
            team_entries = []
            try:
                r = sess.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams", timeout=4.5)
                if r.status_code == 200:
                    d = r.json() or {}
                    raw_t = (((d.get("sports") or [{}])[0].get("leagues") or [{}])[0].get("teams") or [])
                    for item in raw_t:
                        t_obj = item.get("team") or item or {}
                        tid = str(t_obj.get("id") or "").strip()
                        if tid:
                            team_entries.append({
                                "id": tid,
                                "name": str(t_obj.get("displayName") or t_obj.get("name") or ""),
                                "short": str(t_obj.get("shortDisplayName") or ""),
                            })
            except Exception:
                pass
            if team_entries:
                with _ESPN_SOCCER_TEAMS_LOCK:
                    _ESPN_SOCCER_TEAMS_CACHE[slug] = {"teams": team_entries, "timestamp": now}
        for te in (team_entries or []):
            if _same_football_team(te["name"], t_str) or (te["short"] and _same_football_team(te["short"], t_str)):
                _ESPN_SOCCER_TEAM_SEARCH_CACHE[cache_key] = te["id"]
                return te["id"]

    # 2. Fallback: búsqueda global ESPN Soccer (cubre Copas, Champions, Suiza, Austria, Armenia, etc.)
    try:
        r = sess.get(
            "https://site.web.api.espn.com/apis/common/v3/search",
            params={"query": t_str, "limit": 8, "type": "team", "sport": "soccer"},
            timeout=4.0,
        )
        if r.status_code == 200:
            items = (r.json() or {}).get("items") or []
            best_id = ""
            best_score = -1
            for it in items:
                lg_s = str(it.get("league") or "").lower()
                is_w_item = (".w." in lg_s) or ("wchampions" in lg_s) or ("women" in lg_s) or ("femen" in str(it.get("displayName") or "").lower())
                if is_w_item != is_women:
                    continue
                disp = str(it.get("displayName") or "")
                if not _same_football_team(disp, t_str):
                    continue
                sc = 10 if (slug and lg_s == slug) else 5
                if _strip_accents_key(disp) == _strip_accents_key(t_str):
                    sc += 4
                if sc > best_score:
                    best_score = sc
                    best_id = str(it.get("id") or "")
            if best_id:
                _ESPN_SOCCER_TEAM_SEARCH_CACHE[cache_key] = best_id
                return best_id
    except Exception:
        pass

    _ESPN_SOCCER_TEAM_SEARCH_CACHE[cache_key] = ""
    return ""


def _is_espn_1t_clock(clock_obj) -> bool:
    if not isinstance(clock_obj, dict):
        return False
    disp = str(clock_obj.get("displayValue") or "").strip()
    if disp:
        m = re.match(r"^\s*(\d+)", disp)
        if m:
            try:
                return int(m.group(1)) <= 45
            except Exception:
                pass
    try:
        val = float(clock_obj.get("value") or 0)
        return 0 < val <= 2700
    except Exception:
        return False


def _parse_espn_stat_int(val):
    """Convierte un valor numérico de boxscore ESPN a entero, o None si no es válido."""
    if val is None or val == "":
        return None
    try:
        return int(float(str(val).replace("%", "").strip()))
    except Exception:
        return None


def _extract_espn_soccer_boxscore_stats(data: dict, h_tid: str = "", a_tid: str = "", h_nm: str = "", a_nm: str = "") -> dict:
    """Extrae córners, tarjetas, faltas y remates por equipo desde `boxscore.teams` del resumen ESPN."""
    teams = (data.get("boxscore") or {}).get("teams") or []
    if len(teams) < 2:
        return {}
    home_obj, away_obj = None, None
    for t in teams:
        ha = str(t.get("homeAway") or "").lower()
        t_info = t.get("team") or {}
        tid = str(t_info.get("id") or "")
        tnm = str(t_info.get("displayName") or t_info.get("name") or "")
        if ha == "home":
            home_obj = t
        elif ha == "away":
            away_obj = t
        elif h_tid and tid == h_tid:
            home_obj = t
        elif a_tid and tid == a_tid:
            away_obj = t
        elif h_nm and _same_football_team(tnm, h_nm):
            home_obj = t
        elif a_nm and _same_football_team(tnm, a_nm):
            away_obj = t
    if not home_obj and len(teams) >= 2:
        home_obj = teams[0] if teams[0] is not away_obj else teams[1]
    if not away_obj and len(teams) >= 2:
        away_obj = teams[1] if teams[1] is not home_obj else teams[0]

    def _parse_side(t_obj):
        if not t_obj:
            return {}
        st = {}
        for s in (t_obj.get("statistics") or []):
            nm = s.get("name")
            if nm:
                st[nm] = s.get("displayValue")
        if not st:
            return {}
        out = {}
        mapping = {
            "wonCorners": "corners",
            "yellowCards": "yellow_cards",
            "redCards": "red_cards",
            "foulsCommitted": "fouls",
            "totalShots": "total_shots",
            "shotsOnTarget": "shots_on_target",
        }
        for espn_key, out_key in mapping.items():
            if espn_key in st:
                val = _parse_espn_stat_int(st.get(espn_key))
                if val is not None:
                    out[out_key] = val
        return out

    h_stats = _parse_side(home_obj)
    a_stats = _parse_side(away_obj)
    if not h_stats and not a_stats:
        return {}
    return {"home": h_stats, "away": a_stats}


def fetch_espn_soccer_event_summary_stats(
    event_id: str,
    home_name: str = "",
    away_name: str = "",
    home_id: str = "",
    away_id: str = "",
    ft_home=None,
    ft_away=None,
    want_box: bool = False,
):
    """
    Obtiene `(ht_tuple, box_dict)` para un partido finalizado en ESPN (`summary?event={id}`):
    - `ht_tuple`: `(ht_home, ht_away)` del 1er Tiempo o `None`
    - `box_dict`: `{"home": {...}, "away": {...}}` con córners, tarjetas, faltas y remates (si `want_box` o disponible)
    """
    eid = str(event_id or "").strip()
    if not eid or not eid.isdigit():
        return None, None
    if not want_box and ft_home == 0 and ft_away == 0:
        return (0, 0), None

    with _ESPN_SOCCER_1T_LOCK:
        has_1t = eid in _ESPN_SOCCER_1T_CACHE
        has_box = eid in _ESPN_SOCCER_BOX_CACHE
        if has_1t and (not want_box or has_box):
            return _ESPN_SOCCER_1T_CACHE.get(eid), _ESPN_SOCCER_BOX_CACHE.get(eid)

    sess = _get_espn_session()
    try:
        resp = sess.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/all/summary?event={eid}", timeout=4.0)
        if resp.status_code != 200:
            return None, None
        data = resp.json() or {}
        header_comp = ((data.get("header") or {}).get("competitions") or [{}])[0]
        comps = header_comp.get("competitors") or []
        if len(comps) < 2:
            return None, None
        h_comp = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
        a_comp = next((c for c in comps if c.get("homeAway") == "away"), comps[1])
        h_tid = str((h_comp.get("team") or {}).get("id") or h_comp.get("id") or home_id or "")
        a_tid = str((a_comp.get("team") or {}).get("id") or a_comp.get("id") or away_id or "")
        h_nm = str((h_comp.get("team") or {}).get("displayName") or home_name or "")
        a_nm = str((a_comp.get("team") or {}).get("displayName") or away_name or "")

        box_res = _extract_espn_soccer_boxscore_stats(data, h_tid, a_tid, h_nm, a_nm)

        fin_h = _extract_espn_soccer_score(h_comp.get("score")) if ft_home is None else int(ft_home)
        fin_a = _extract_espn_soccer_score(a_comp.get("score")) if ft_away is None else int(ft_away)
        ht_res = None

        if fin_h == 0 and fin_a == 0:
            ht_res = (0, 0)
        else:
            # 1. Intentar conteo exacto por minuto desde `details` o `keyEvents` (evita fallo de linescores en ligas MX/W)
            details = header_comp.get("details") or []
            if not details:
                details = [k for k in (data.get("keyEvents") or []) if k.get("scoringPlay")]
            scoring_plays = [d for d in details if d.get("scoringPlay")]
            if scoring_plays and len(scoring_plays) >= (fin_h + fin_a):
                d_h1, d_a1, unresolved = 0, 0, False
                for sp in scoring_plays:
                    if not _is_espn_1t_clock(sp.get("clock")):
                        continue
                    t_obj = sp.get("team") or {}
                    sp_tid = str(t_obj.get("id") or "")
                    sp_nm = str(t_obj.get("displayName") or "")
                    if sp_tid and sp_tid == h_tid:
                        d_h1 += 1
                    elif sp_tid and sp_tid == a_tid:
                        d_a1 += 1
                    elif sp_nm and _same_football_team(sp_nm, h_nm):
                        d_h1 += 1
                    elif sp_nm and _same_football_team(sp_nm, a_nm):
                        d_a1 += 1
                    else:
                        unresolved = True
                        break
                if not unresolved and 0 <= d_h1 <= fin_h and 0 <= d_a1 <= fin_a:
                    ht_res = (d_h1, d_a1)

            # 2. Fallback directo a linescores[0] (1er Tiempo)
            if ht_res is None:
                h_ls = h_comp.get("linescores") or []
                a_ls = a_comp.get("linescores") or []
                if h_ls and a_ls:
                    ls_h1 = _extract_espn_soccer_score(h_ls[0])
                    ls_a1 = _extract_espn_soccer_score(a_ls[0])
                    if 0 <= ls_h1 <= fin_h and 0 <= ls_a1 <= fin_a:
                        ht_res = (ls_h1, ls_a1)

        with _ESPN_SOCCER_1T_LOCK:
            _ESPN_SOCCER_BOX_CACHE[eid] = box_res
            if ht_res is not None:
                _ESPN_SOCCER_1T_CACHE[eid] = ht_res
        return ht_res, box_res
    except Exception:
        pass
    return None, None


def fetch_espn_soccer_event_1t_goals(
    event_id: str,
    home_name: str = "",
    away_name: str = "",
    home_id: str = "",
    away_id: str = "",
    ft_home=None,
    ft_away=None,
):
    """
    Obtiene los goles reales del Primer Tiempo (1T) para un partido finalizado en ESPN (`summary?event={id}`).
    Retorna `(ht_home, ht_away)` o `None` si no está disponible.
    """
    ht_res, _ = fetch_espn_soccer_event_summary_stats(
        event_id, home_name=home_name, away_name=away_name,
        home_id=home_id, away_id=away_id, ft_home=ft_home, ft_away=ft_away,
        want_box=False,
    )
    return ht_res


def _compute_football_1t_summary(h2h_data: dict) -> None:
    """Calcula estadísticas resumidas de 1er Tiempo (1T) y 2do Tiempo (2T) para UI y análisis."""
    if not isinstance(h2h_data, dict):
        return

    def _agg_team(items):
        valid = [m for m in (items or []) if isinstance(m, dict) and m.get("ht_team") is not None and m.get("ht_opp") is not None]
        if not valid:
            return None
        n = float(len(valid))
        sum_for = sum(int(m["ht_team"]) for m in valid)
        sum_ag = sum(int(m["ht_opp"]) for m in valid)
        over05 = sum(1 for m in valid if (int(m["ht_team"]) + int(m["ht_opp"])) >= 1)
        scored_games = sum(1 for m in valid if int(m["ht_team"]) >= 1)
        valid_2t = [m for m in valid if m.get("ht2_team") is not None and m.get("ht2_opp") is not None]
        n2 = float(len(valid_2t)) if valid_2t else 1.0
        sum_2t_for = sum(int(m["ht2_team"]) for m in valid_2t) if valid_2t else 0
        sum_2t_ag = sum(int(m["ht2_opp"]) for m in valid_2t) if valid_2t else 0
        over05_2t = sum(1 for m in valid_2t if (int(m["ht2_team"]) + int(m["ht2_opp"])) >= 1)
        scored_2t_games = sum(1 for m in valid_2t if int(m["ht2_team"]) >= 1)
        return {
            "sum_for": sum_for,
            "sum_against": sum_ag,
            "avg_for": round(sum_for / n, 2),
            "avg_against": round(sum_ag / n, 2),
            "avg_total": round((sum_for + sum_ag) / n, 2),
            "over05": over05,
            "scored_games": scored_games,
            "sum_2t_for": sum_2t_for,
            "sum_2t_against": sum_2t_ag,
            "avg_2t_for": round(sum_2t_for / n2, 2) if valid_2t else 0.0,
            "avg_2t_against": round(sum_2t_ag / n2, 2) if valid_2t else 0.0,
            "avg_2t_total": round((sum_2t_for + sum_2t_ag) / n2, 2) if valid_2t else 0.0,
            "over05_2t": over05_2t,
            "scored_2t_games": scored_2t_games,
            "sample": len(valid),
        }

    h_stat = _agg_team(h2h_data.get("home_last_5"))
    a_stat = _agg_team(h2h_data.get("away_last_5"))
    dir_valid = [
        m for m in (h2h_data.get("head_to_head") or [])
        if isinstance(m, dict) and m.get("ht_home") is not None and m.get("ht_away") is not None
    ]
    dir_stat = None
    if dir_valid:
        nd = float(len(dir_valid))
        tot_h = sum(int(m["ht_home"]) for m in dir_valid)
        tot_a = sum(int(m["ht_away"]) for m in dir_valid)
        over05_d = sum(1 for m in dir_valid if (int(m["ht_home"]) + int(m["ht_away"])) >= 1)
        btts_1t = sum(1 for m in dir_valid if int(m["ht_home"]) >= 1 and int(m["ht_away"]) >= 1)
        dir_2t = [m for m in dir_valid if m.get("ht2_home") is not None and m.get("ht2_away") is not None]
        nd2 = float(len(dir_2t)) if dir_2t else 1.0
        tot_2h = sum(int(m["ht2_home"]) for m in dir_2t) if dir_2t else 0
        tot_2a = sum(int(m["ht2_away"]) for m in dir_2t) if dir_2t else 0
        over05_2t_d = sum(1 for m in dir_2t if (int(m["ht2_home"]) + int(m["ht2_away"])) >= 1)
        btts_2t = sum(1 for m in dir_2t if int(m["ht2_home"]) >= 1 and int(m["ht2_away"]) >= 1)
        dir_stat = {
            "avg_home": round(tot_h / nd, 2),
            "avg_away": round(tot_a / nd, 2),
            "avg_total": round((tot_h + tot_a) / nd, 2),
            "over05": over05_d,
            "btts_1t": btts_1t,
            "avg_2t_home": round(tot_2h / nd2, 2) if dir_2t else 0.0,
            "avg_2t_away": round(tot_2a / nd2, 2) if dir_2t else 0.0,
            "avg_2t_total": round((tot_2h + tot_2a) / nd2, 2) if dir_2t else 0.0,
            "over05_2t": over05_2t_d,
            "btts_2t": btts_2t,
            "sample": len(dir_valid),
        }

    if h_stat or a_stat or dir_stat:
        h2h_data["has_ht_stats"] = True
        h2h_data["ht_summary"] = {
            "home": h_stat,
            "away": a_stat,
            "h2h": dir_stat,
        }


def _populate_football_h2h_with_1t(h2h_data: dict, home_name: str, away_name: str) -> None:
    """Descarga en paralelo marcadores 1T y estadísticas de boxscore (córners, tarjetas, faltas, remates) de ESPN."""
    if not isinstance(h2h_data, dict):
        return
    jobs = {}
    for bucket in ("home_last_5", "away_last_5", "head_to_head"):
        is_recent = bucket in ("home_last_5", "away_last_5")
        for item in (h2h_data.get(bucket) or []):
            if not isinstance(item, dict):
                continue
            eid = str(item.get("espn_event_id") or "").strip()
            if not eid or not eid.isdigit():
                continue
            need_ht = item.get("ht_home") is None
            need_box = is_recent and (item.get("corners_for") is None and item.get("yellow_cards") is None)
            if not need_ht and not need_box:
                continue
            prev = jobs.get(eid)
            prev_wb = prev[6] if prev else False
            jobs[eid] = (
                item.get("match_home") or item.get("home_team") or "",
                item.get("match_away") or item.get("away_team") or "",
                item.get("home_id") or "",
                item.get("away_id") or "",
                item.get("home_score"),
                item.get("away_score"),
                bool(prev_wb or need_box),
            )

    ht_results = {}
    box_results = {}
    if jobs:
        from concurrent.futures import ThreadPoolExecutor
        def _run(kv):
            eid, args = kv
            ht_r, bx_r = fetch_espn_soccer_event_summary_stats(
                eid,
                home_name=args[0],
                away_name=args[1],
                home_id=args[2],
                away_id=args[3],
                ft_home=args[4],
                ft_away=args[5],
                want_box=args[6],
            )
            return eid, ht_r, bx_r
        with ThreadPoolExecutor(max_workers=10) as ex:
            for eid, ht_r, bx_r in ex.map(_run, jobs.items()):
                if ht_r is not None:
                    ht_results[eid] = ht_r
                if bx_r:
                    box_results[eid] = bx_r

    def _apply_bucket(items, target_name=None):
        for item in (items or []):
            if not isinstance(item, dict):
                continue
            eid = str(item.get("espn_event_id") or "").strip()
            is_target_home = True
            if target_name is not None:
                m_home = item.get("match_home") or ""
                m_away = item.get("match_away") or ""
                venue = str(item.get("venue") or "").lower()
                if m_home and _same_football_team(m_home, target_name):
                    is_target_home = True
                elif m_away and _same_football_team(m_away, target_name):
                    is_target_home = False
                else:
                    is_target_home = ("local" in venue)

            res = ht_results.get(eid)
            if res is None and item.get("ht_home") is not None and item.get("ht_away") is not None:
                res = (int(item["ht_home"]), int(item["ht_away"]))
            if res is not None:
                h1, a1 = int(res[0]), int(res[1])
                item["ht_home"] = h1
                item["ht_away"] = a1
                item["ht_score"] = f"{h1} - {a1}"
                item["ht_total"] = h1 + a1
                ft_h = item.get("home_score")
                ft_a = item.get("away_score")
                has_2t = (ft_h is not None and ft_a is not None)
                if has_2t:
                    h2 = max(0, int(ft_h) - h1)
                    a2 = max(0, int(ft_a) - a1)
                    item["ht2_home"] = h2
                    item["ht2_away"] = a2
                    item["ht2_score"] = f"{h2} - {a2}"
                    item["ht2_total"] = h2 + a2
                if target_name is not None:
                    item["ht_team"] = h1 if is_target_home else a1
                    item["ht_opp"] = a1 if is_target_home else h1
                    if has_2t:
                        item["ht2_team"] = h2 if is_target_home else a2
                        item["ht2_opp"] = a2 if is_target_home else h2

            box = box_results.get(eid)
            if target_name is not None and box and item.get("corners_for") is None and item.get("yellow_cards") is None:
                team_side = "home" if is_target_home else "away"
                opp_side = "away" if is_target_home else "home"
                t_st = box.get(team_side) or {}
                o_st = box.get(opp_side) or {}
                if "corners" in t_st:
                    cf = int(t_st["corners"])
                    ca = int(o_st.get("corners", 0))
                    item["corners_for"] = cf
                    item["corners_against"] = ca
                    item["total_corners"] = cf + ca
                if "yellow_cards" in t_st or "red_cards" in t_st:
                    yc = int(t_st.get("yellow_cards", 0))
                    rc = int(t_st.get("red_cards", 0))
                    item["yellow_cards"] = yc
                    item["red_cards"] = rc
                    item["total_cards"] = yc + rc + int(o_st.get("yellow_cards", 0)) + int(o_st.get("red_cards", 0))
                if "fouls" in t_st:
                    item["fouls"] = int(t_st["fouls"])
                if "shots_on_target" in t_st:
                    item["shots_on_target"] = int(t_st["shots_on_target"])
                if "total_shots" in t_st:
                    item["total_shots"] = int(t_st["total_shots"])

    _apply_bucket(h2h_data.get("home_last_5"), target_name=home_name)
    _apply_bucket(h2h_data.get("away_last_5"), target_name=away_name)
    _apply_bucket(h2h_data.get("head_to_head"), target_name=None)
    h2h_data["has_box_checked"] = True
    _compute_football_1t_summary(h2h_data)


def fetch_espn_soccer_team_schedule(league_slug: str, team_id: str, force: bool = False, season=None, all_comps: bool = True) -> list:
    """
    Consulta el calendario oficial de un club en ESPN Soccer (`teams/{id}/schedule`, caché 30 min)
    y retorna sus partidos finalizados ordenados del más reciente al más antiguo.
    """
    slug = str(league_slug or "").strip()
    tid = str(team_id or "").strip()
    if (not slug and not all_comps) or not tid:
        return []

    ep_slug = "all" if all_comps else (slug or "all")
    season_str = str(season or "").strip()
    cache_key = f"{ep_slug}:{tid}:{season_str}"
    now = time.time()
    with _ESPN_SOCCER_SCHEDULE_LOCK:
        cached = _ESPN_SOCCER_SCHEDULE_CACHE.get(cache_key)
        if not force and cached and (now - cached.get("timestamp", 0) < 1800):
            return cached.get("events", [])

    sess = _get_espn_session()
    parsed = []
    try:
        q_sfx = f"?season={season_str}" if season_str else ""
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{ep_slug}/teams/{tid}/schedule{q_sfx}"
        resp = sess.get(url, timeout=5.5)
        if (resp.status_code != 200 or not (resp.json() or {}).get("events")) and all_comps and slug and slug != "all":
            url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams/{tid}/schedule{q_sfx}"
            resp = sess.get(url, timeout=5.5)
        if resp.status_code == 200:
            data = resp.json() or {}
            default_comp = ((data.get("team") or {}).get("defaultLeague") or {}).get("name") or slug
            for ev in (data.get("events") or []):
                comp = (ev.get("competitions") or [{}])[0]
                st_type = ((comp.get("status") or ev.get("status") or {}).get("type") or {})
                if not (st_type.get("completed") or st_type.get("state") == "post"):
                    continue
                comps = comp.get("competitors") or []
                if len(comps) < 2:
                    continue
                h_c = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
                a_c = next((c for c in comps if c.get("homeAway") == "away"), comps[1])
                h_t = h_c.get("team") or {}
                a_t = a_c.get("team") or {}
                h_id = str(h_t.get("id") or h_c.get("id") or "")
                a_id = str(a_t.get("id") or a_c.get("id") or "")
                h_name = str(h_t.get("displayName") or "Local")
                a_name = str(a_t.get("displayName") or "Visitante")
                sc_h = _extract_espn_soccer_score(h_c.get("score"))
                sc_a = _extract_espn_soccer_score(a_c.get("score"))

                raw_date = str(ev.get("date") or "")
                date_ddmm = raw_date[:10]
                date_iso = raw_date[:10]
                try:
                    dt_utc = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                    dt_gt = dt_utc.astimezone(timezone(timedelta(hours=-6)))
                    date_ddmm = dt_gt.strftime("%d/%m/%Y")
                    date_iso = dt_gt.strftime("%Y-%m-%d")
                except Exception:
                    pass

                comp_label = ((ev.get("league") or {}).get("name")) or ((ev.get("season") or {}).get("displayName")) or default_comp
                if str(comp_label).lower() in ("clausura", "apertura", "regular-season", "season"):
                    comp_label = get_league_and_country_info(slug, "football")[0]

                def _t_logo(t_obj, t_nm):
                    logos = t_obj.get("logos") or []
                    if logos and isinstance(logos, list):
                        return logos[0].get("href", "")
                    return t_obj.get("logo") or get_team_logo(t_nm, "football")

                winner_name = "Empate" if sc_h == sc_a else (h_name if sc_h > sc_a else a_name)
                parsed.append({
                    "id": str(ev.get("id") or ""),
                    "date": date_ddmm,
                    "date_iso": date_iso,
                    "raw_date": raw_date,
                    "competition": comp_label,
                    "home_id": h_id,
                    "away_id": a_id,
                    "home_team": h_name,
                    "away_team": a_name,
                    "home_score": sc_h,
                    "away_score": sc_a,
                    "home_logo": _t_logo(h_t, h_name),
                    "away_logo": _t_logo(a_t, a_name),
                    "winner": winner_name,
                })
            parsed.sort(key=lambda x: x.get("raw_date", ""), reverse=True)
            with _ESPN_SOCCER_SCHEDULE_LOCK:
                _ESPN_SOCCER_SCHEDULE_CACHE[cache_key] = {"events": parsed, "timestamp": now}
    except Exception as ex:
        print(f"[ESPN SOCCER SCHEDULE] Error consultando {ep_slug}/{tid}: {ex}")
        if cached:
            return cached.get("events", [])
    return parsed


def fetch_espn_soccer_team_h2h(league_slug: str, home_id: str, away_id: str, home_name: str, away_name: str, league_title: str = "Fútbol") -> dict:
    """
    Construye últimos 5 partidos oficiales y Cara a Cara directo para fútbol desde ESPN,
    incluyendo goles reales en el Primer Tiempo (1T).
    """
    fallback = generate_match_h2h(home_name, away_name, "football", league_title)
    if not home_id or not away_id:
        return fallback

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as ex:
        f_h = ex.submit(fetch_espn_soccer_team_schedule, league_slug, str(home_id))
        f_a = ex.submit(fetch_espn_soccer_team_schedule, league_slug, str(away_id))
        home_sched = f_h.result()
        away_sched = f_a.result()

    def _to_last5(sched, tid, tname):
        out = []
        tn_key = _strip_accents_key(tname)
        for ev in sched[:5]:
            is_h = (ev["home_id"] == str(tid)) or (_strip_accents_key(ev["home_team"]) == tn_key)
            opp = ev["away_team"] if is_h else ev["home_team"]
            my_sc = ev["home_score"] if is_h else ev["away_score"]
            opp_sc = ev["away_score"] if is_h else ev["home_score"]
            res = "W" if my_sc > opp_sc else ("D" if my_sc == opp_sc else "L")
            out.append({
                "espn_event_id": ev.get("id", ""),
                "date": ev["date"],
                "date_iso": ev.get("date_iso", ""),
                "opponent": opp,
                "venue": "Local" if is_h else "Visitante",
                "match_home": ev["home_team"],
                "match_away": ev["away_team"],
                "home_id": ev.get("home_id", ""),
                "away_id": ev.get("away_id", ""),
                "home_score": ev["home_score"],
                "away_score": ev["away_score"],
                "score": f"{ev['home_score']} - {ev['away_score']}",
                "result": res,
                "home_logo": ev.get("home_logo", ""),
                "away_logo": ev.get("away_logo", ""),
                "competition": ev.get("competition") or league_title,
            })
        return out

    home_last_5 = _to_last5(home_sched, home_id, home_name)
    away_last_5 = _to_last5(away_sched, away_id, away_name)

    h_key = _strip_accents_key(home_name)
    a_key = _strip_accents_key(away_name)

    def _collect_direct(evs_pool):
        out_dir = []
        seen_d = set()
        for ev in evs_pool:
            eid = ev.get("id")
            if eid and eid in seen_d:
                continue
            ids = {ev.get("home_id"), ev.get("away_id")}
            names = {_strip_accents_key(ev.get("home_team")), _strip_accents_key(ev.get("away_team"))}
            if (str(home_id) in ids and str(away_id) in ids) or (h_key in names and a_key in names) or (
                _same_football_team(ev.get("home_team", ""), home_name) and _same_football_team(ev.get("away_team", ""), away_name)
            ) or (
                _same_football_team(ev.get("home_team", ""), away_name) and _same_football_team(ev.get("away_team", ""), home_name)
            ):
                if eid:
                    seen_d.add(eid)
                out_dir.append(ev)
        return out_dir

    all_pool = home_sched + away_sched
    direct_evs = _collect_direct(all_pool)
    if len(direct_evs) < 5:
        cur_y = datetime.now(timezone(timedelta(hours=-6))).year
        prior_ev = fetch_espn_soccer_team_schedule(league_slug, str(home_id), season=cur_y - 1)
        if prior_ev:
            direct_evs = _collect_direct(all_pool + prior_ev)
        if len(direct_evs) < 5:
            prior_ev2 = fetch_espn_soccer_team_schedule(league_slug, str(home_id), season=cur_y - 2)
            if prior_ev2:
                direct_evs = _collect_direct(all_pool + prior_ev + prior_ev2)
    direct_evs.sort(key=lambda x: x.get("raw_date", ""), reverse=True)

    direct_list = []
    for ev in direct_evs[:5]:
        direct_list.append({
            "espn_event_id": ev.get("id", ""),
            "date": ev["date"],
            "date_iso": ev.get("date_iso", ""),
            "competition": ev.get("competition") or league_title,
            "tournament": ev.get("competition") or league_title,
            "match_home": ev["home_team"],
            "match_away": ev["away_team"],
            "home_team": ev["home_team"],
            "away_team": ev["away_team"],
            "home_id": ev.get("home_id", ""),
            "away_id": ev.get("away_id", ""),
            "home_score": ev["home_score"],
            "away_score": ev["away_score"],
            "score": f"{ev['home_score']} - {ev['away_score']}",
            "winner": ev["winner"],
            "home_logo": ev.get("home_logo", ""),
            "away_logo": ev.get("away_logo", ""),
        })

    is_real_recent = bool(home_last_5 and away_last_5)
    final_home_5 = home_last_5 if home_last_5 else fallback["home_last_5"]
    final_away_5 = away_last_5 if away_last_5 else fallback["away_last_5"]
    final_direct = direct_list if direct_list else fallback["head_to_head"]

    w_h = sum(1 for m in final_direct if m.get("winner") == home_name or (home_name.lower() in str(m.get("winner", "")).lower()))
    w_d = sum(1 for m in final_direct if m.get("winner") == "Empate")
    w_a = sum(1 for m in final_direct if m.get("winner") == away_name or (away_name.lower() in str(m.get("winner", "")).lower()))
    avg_g = round(sum((m.get("home_score", 0) + m.get("away_score", 0)) for m in final_direct) / float(len(final_direct) or 1), 1)

    h2h_res = {
        "home_last_5": final_home_5,
        "away_last_5": final_away_5,
        "head_to_head": final_direct,
        "is_real": bool(is_real_recent or direct_list),
        "is_real_recent": is_real_recent,
        "summary": {
            "home_wins": w_h,
            "draws": w_d,
            "away_wins": w_a,
            "avg_goals": avg_g,
            "text": f"{home_name} {w_h}V • {w_d}E • {away_name} {w_a}V (últimos {len(final_direct)})"
        }
    }
    _populate_football_h2h_with_1t(h2h_res, home_name, away_name)
    return h2h_res


def _match_espn_event_for_item(item: dict, pool: list, default_home: str = "", default_away: str = "", single_team_sched: bool = False) -> str:
    """Empareja un partido histórico (p. ej. de FotMob) con su `espn_event_id` en el calendario ESPN."""
    if not item or not pool:
        return ""
    ih = item.get("match_home") or item.get("home_team") or default_home
    ia = item.get("match_away") or item.get("away_team") or default_away
    if (not ih or not ia) and item.get("opponent"):
        is_loc = "local" in str(item.get("venue") or "").lower()
        ih = default_home if is_loc else item["opponent"]
        ia = item["opponent"] if is_loc else default_home
    if not ih or not ia:
        return ""
    try:
        sc_h = int(item.get("home_score")) if item.get("home_score") is not None else None
        sc_a = int(item.get("away_score")) if item.get("away_score") is not None else None
    except Exception:
        sc_h, sc_a = None, None
    item_iso = item.get("date_iso") or _parse_espn_date_iso_from_str(item.get("date", ""))

    # Pasada 1: Coincidencia exacta de ambos equipos + marcador + fecha (±4d)
    best_eid = ""
    best_diff = 9999
    for ev in pool:
        if not (_same_football_team(ev.get("home_team", ""), ih) and _same_football_team(ev.get("away_team", ""), ia)):
            continue
        if sc_h is not None and sc_a is not None:
            if int(ev.get("home_score", -1)) != sc_h or int(ev.get("away_score", -1)) != sc_a:
                continue
        ev_iso = ev.get("date_iso") or ""
        if item_iso and ev_iso:
            try:
                d_diff = abs((datetime.strptime(item_iso, "%Y-%m-%d") - datetime.strptime(ev_iso, "%Y-%m-%d")).days)
            except Exception:
                d_diff = 10
            if d_diff <= 4 and d_diff < best_diff:
                best_diff = d_diff
                best_eid = str(ev.get("id") or "")
        elif not best_eid:
            best_eid = str(ev.get("id") or "")
    if best_eid:
        return best_eid

    # Pasada 2: Dentro del calendario propio de un club (`single_team_sched`), fecha (±1d) + marcador exacto son únicos
    if single_team_sched and item_iso and sc_h is not None and sc_a is not None:
        for ev in pool:
            if int(ev.get("home_score", -1)) != sc_h or int(ev.get("away_score", -1)) != sc_a:
                continue
            ev_iso = ev.get("date_iso") or ""
            if not ev_iso:
                continue
            try:
                d_diff = abs((datetime.strptime(item_iso, "%Y-%m-%d") - datetime.strptime(ev_iso, "%Y-%m-%d")).days)
            except Exception:
                continue
            if d_diff <= 1:
                return str(ev.get("id") or "")
    return ""


def enrich_football_match_with_real_h2h(match: dict) -> dict:
    """
    Enriquece bajo demanda cualquier partido de fútbol (/api/match/<id>) — tanto ESPN como FotMob —
    con historial real y goles del Primer Tiempo (1T) en los últimos 5 partidos y H2H directo.
    """
    if not match or match.get("sport") != "football":
        return match
    h2h_cur = match.get("h2h") or {}
    if h2h_cur.get("has_ht_stats") and (h2h_cur.get("has_box_checked") or not str(match.get("id", "")).startswith("espn_soc_")):
        return match

    home_name = match.get("home_team", "")
    away_name = match.get("away_team", "")
    league_title = match.get("league", "Fútbol")
    slug = match.get("espn_league_slug") or _infer_soccer_slug_from_title(league_title)
    is_espn_match = str(match.get("id", "")).startswith("espn_soc_")
    is_women = ("femenil" in league_title.lower()) or (".w." in str(slug).lower())

    home_id = str(match.get("home_id") or "") if is_espn_match else ""
    away_id = str(match.get("away_id") or "") if is_espn_match else ""

    if is_espn_match and (not slug or not home_id or not away_id):
        eid = str(match.get("match_id") or str(match.get("id", "")).replace("espn_soc_", "")).strip()
        if eid.isdigit():
            try:
                info = fetch_espn_event_real_stats(eid, allow_network=True) or {}
                if not slug and info.get("league_slug"):
                    slug = info["league_slug"]
                    match["espn_league_slug"] = slug
            except Exception:
                pass

    if not home_id or not away_id:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as ex:
            fh = ex.submit(_resolve_espn_soccer_team_id, home_name, slug, is_women) if not home_id else None
            fa = ex.submit(_resolve_espn_soccer_team_id, away_name, slug, is_women) if not away_id else None
            if fh:
                home_id = fh.result()
            if fa:
                away_id = fa.result()

    # Caso A: partido ESPN sin H2H real todavía -> construir H2H completo + 1T y recalibrar
    if is_espn_match and not h2h_cur.get("is_real") and (home_id and away_id):
        h2h_data = fetch_espn_soccer_team_h2h(slug, home_id, away_id, home_name, away_name, league_title=league_title)
        enrich_h2h_with_logos(
            h2h_data,
            home_team=home_name,
            away_team=away_name,
            home_logo=match.get("home_logo", ""),
            away_logo=match.get("away_logo", "")
        )
        match["h2h"] = h2h_data

        if h2h_data.get("is_real_recent"):
            standings = fetch_espn_soccer_standings_map()
            h_stand = match.get("home_season_stats") or _lookup_soccer_standing(standings, slug, home_name, home_id)
            a_stand = match.get("away_season_stats") or _lookup_soccer_standing(standings, slug, away_name, away_id)
            h_ratings = get_football_team_ratings(
                home_name, league_title, recent_matches=h2h_data.get("home_last_5"),
                venue_role="home", target_date=match.get("date_iso"), season_stats=h_stand
            )
            a_ratings = get_football_team_ratings(
                away_name, league_title, recent_matches=h2h_data.get("away_last_5"),
                venue_role="away", target_date=match.get("date_iso"), season_stats=a_stand
            )
            match["home_stats"] = h_ratings
            match["away_stats"] = a_ratings
            if not match.get("is_live"):
                pred = calculate_match_probabilities(h_ratings, a_ratings, home_team=home_name, away_team=away_name, referee=match.get("referee"))
                match["prediction"] = pred
                match["data_quality"] = pred.get("data_quality", "real_stats")
                if not (match.get("ai_analysis") or {}).get("is_gemini"):
                    match["ai_analysis"] = generate_ai_analysis({
                        "home_team": home_name,
                        "away_team": away_name,
                        "league": league_title,
                        "home_stats": h_ratings,
                        "away_stats": a_ratings,
                        "h2h": h2h_data
                    }, pred)
        return match

    # Caso B: partido FotMob o ESPN en caché -> vincular eventos ESPN existentes y poblar goles 1T
    if not home_id and not away_id:
        return match

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as ex:
        fh = ex.submit(fetch_espn_soccer_team_schedule, slug, home_id) if home_id else None
        fa = ex.submit(fetch_espn_soccer_team_schedule, slug, away_id) if away_id else None
        h_sched = fh.result() if fh else []
        a_sched = fa.result() if fa else []

    # Si hay partidos de últimos 5 o H2H de temporadas anteriores, descargar esas temporadas puntuales
    extra_seasons = set()
    all_sched_dates = {ev.get("date_iso") for ev in (h_sched + a_sched) if ev.get("date_iso")}
    min_cur_date = min(all_sched_dates) if all_sched_dates else ""
    for item in (h2h_cur.get("home_last_5") or []) + (h2h_cur.get("away_last_5") or []) + (h2h_cur.get("head_to_head") or []):
        iso = item.get("date_iso") or _parse_espn_date_iso_from_str(item.get("date", ""))
        if iso and (not min_cur_date or iso < min_cur_date):
            try:
                yr, mo = int(iso[:4]), int(iso[5:7])
                extra_seasons.add(yr if mo >= 7 else yr - 1)
                extra_seasons.add(yr - 1)
            except Exception:
                pass
    if extra_seasons:
        cur_y = datetime.now(timezone(timedelta(hours=-6))).year
        seasons_to_fetch = sorted([y for y in extra_seasons if (cur_y - 3) <= y <= cur_y], reverse=True)[:2]
        tid_ref = home_id or away_id
        for sy in seasons_to_fetch:
            more = fetch_espn_soccer_team_schedule(slug, tid_ref, season=sy)
            if more:
                h_sched = h_sched + more

    comb_sched = h_sched + a_sched
    for item in (h2h_cur.get("home_last_5") or []):
        if isinstance(item, dict) and not item.get("espn_event_id"):
            eid = _match_espn_event_for_item(item, h_sched, default_home=home_name, single_team_sched=bool(h_sched))
            if not eid and comb_sched:
                eid = _match_espn_event_for_item(item, comb_sched, default_home=home_name)
            if eid:
                item["espn_event_id"] = eid
    for item in (h2h_cur.get("away_last_5") or []):
        if isinstance(item, dict) and not item.get("espn_event_id"):
            eid = _match_espn_event_for_item(item, a_sched, default_home=away_name, single_team_sched=bool(a_sched))
            if not eid and comb_sched:
                eid = _match_espn_event_for_item(item, comb_sched, default_home=away_name)
            if eid:
                item["espn_event_id"] = eid
    for item in (h2h_cur.get("head_to_head") or []):
        if isinstance(item, dict) and not item.get("espn_event_id"):
            eid = _match_espn_event_for_item(item, comb_sched, single_team_sched=bool(h_sched and a_sched))
            if eid:
                item["espn_event_id"] = eid

    _populate_football_h2h_with_1t(h2h_cur, home_name, away_name)
    match["h2h"] = h2h_cur
    return match


def fetch_espn_upcoming_football(force: bool = False) -> list:
    """
    Obtiene partidos oficiales programados (pre-partido) de fútbol desde ESPN Scoreboard
    (global + ligas clave como Liga 1 Perú, Liga BetPlay Colombia, Liga Nacional Guatemala,
    Liga MX, MLS, Brasileirão, Ligas Europeas, Champions/Europa League y Libertadores),
    calibrados con tablas de posiciones reales (caché 15 min).
    """
    global _ESPN_UPCOMING_FOOTBALL_CACHE
    now = time.time()
    if not force and _ESPN_UPCOMING_FOOTBALL_CACHE["data"] and (now - _ESPN_UPCOMING_FOOTBALL_CACHE["timestamp"] < 900):
        return _ESPN_UPCOMING_FOOTBALL_CACHE["data"]

    with _ESPN_UPCOMING_FOOTBALL_LOCK:
        now = time.time()
        if not force and _ESPN_UPCOMING_FOOTBALL_CACHE["data"] and (now - _ESPN_UPCOMING_FOOTBALL_CACHE["timestamp"] < 900):
            return _ESPN_UPCOMING_FOOTBALL_CACHE["data"]

        from concurrent.futures import ThreadPoolExecutor

        gt_now = datetime.now(timezone(timedelta(hours=-6)))
        gt_today_iso = gt_now.strftime("%Y-%m-%d")
        date_strs = [(gt_now + timedelta(days=d)).strftime("%Y%m%d") for d in (0, 1, 2)]

        # Consultas ligeras: global (3 días) + ligas Latam/Copa/Centroamérica clave (+ agenda 4 días para CO/PE/GT/CR/HN/MX-W)
        queries = [(f"https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard?dates={ds}", "") for ds in date_strs]
        core_slugs = (
            "col.1", "per.1", "gua.1", "crc.1", "hon.1", "slv.1",
            "mex.w.1", "mex.1", "arg.1", "bra.1", "sui.1", "aut.1", "gre.1", "tur.1",
            "uefa.champions", "uefa.europa", "uefa.europa.conf", "conmebol.libertadores", "conmebol.sudamericana",
        )
        latam_week = {"col.1", "per.1", "gua.1", "crc.1", "hon.1", "mex.w.1"}
        week_strs = [(gt_now + timedelta(days=d)).strftime("%Y%m%d") for d in (1, 2, 3, 4)]
        for slug in core_slugs:
            queries.append((f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard", slug))
            if slug in latam_week:
                for ds_w in week_strs:
                    queries.append((f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={ds_w}", slug))

        sess = _get_espn_session()

        def _fetch_q(q):
            url, slug_hint = q
            try:
                r = sess.get(url, timeout=4.0)
                if r.status_code != 200:
                    return []
                payload = r.json() or {}
                l_arr = payload.get("leagues") or []
                # En scoreboard global ("all"), leagues[0] NO corresponde a todos los eventos; usar hint explícito
                top_slug = slug_hint
                top_lid = str(l_arr[0].get("id", "") if (slug_hint and l_arr) else "")
                if top_lid and top_slug and top_lid not in _ESPN_ID_TO_SOCCER_SLUG:
                    _ESPN_ID_TO_SOCCER_SLUG[top_lid] = top_slug
                out = []
                for ev in (payload.get("events") or []):
                    out.append((ev, top_slug, top_lid))
                return out
            except Exception:
                return []

        events_by_id = {}
        try:
            with ThreadPoolExecutor(max_workers=12) as ex:
                for batch in ex.map(_fetch_q, queries):
                    for ev, t_slug, t_lid in batch:
                        eid = str(ev.get("id") or "")
                        if not eid:
                            continue
                        prev = events_by_id.get(eid)
                        if not prev or (t_slug and not prev[1]):
                            events_by_id[eid] = (ev, t_slug, t_lid)
        except Exception as ex:
            print(f"[ESPN FOOTBALL] Error consultando scoreboards: {ex}")
            if _ESPN_UPCOMING_FOOTBALL_CACHE["data"]:
                return _ESPN_UPCOMING_FOOTBALL_CACHE["data"]

        active_slugs = set()
        for _eid, (e, hint_slug, hint_lid) in events_by_id.items():
            if hint_slug:
                active_slugs.add(hint_slug)
            elif hint_lid and str(hint_lid) in _ESPN_ID_TO_SOCCER_SLUG:
                active_slugs.add(_ESPN_ID_TO_SOCCER_SLUG[str(hint_lid)])
            uid_s = str(e.get("uid") or "")
            if "~l:" in uid_s:
                try:
                    lid_s = uid_s.split("~l:")[1].split("~")[0]
                    if lid_s in _ESPN_ID_TO_SOCCER_SLUG:
                        active_slugs.add(_ESPN_ID_TO_SOCCER_SLUG[lid_s])
                except Exception:
                    pass

        standings_map = fetch_espn_soccer_standings_map(target_slugs=sorted(active_slugs) if active_slugs else None)
        fotmob_existing = _SCRAPED_MATCHES_CACHE or []
        upcoming_list = []

        for eid, (e, hint_slug, hint_lid) in events_by_id.items():
            state = ((e.get("status") or {}).get("type") or {}).get("state")
            if state not in ("pre", "post"):
                continue

            comp = (e.get("competitions") or [{}])[0]
            competitors = comp.get("competitors") or []
            if len(competitors) < 2:
                continue

            home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
            away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
            home_t = home.get("team") or {}
            away_t = away.get("team") or {}
            home_name = str(home_t.get("displayName") or "Local").strip()
            away_name = str(away_t.get("displayName") or "Visitante").strip()
            if not home_name or not away_name or "tbd" in home_name.lower() or "tbd" in away_name.lower():
                continue

            espn_lid = hint_lid
            uid = str(e.get("uid") or "")
            if "~l:" in uid:
                try:
                    espn_lid = uid.split("~l:")[1].split("~")[0]
                except Exception:
                    pass

            resolved_slug = hint_slug or _ESPN_ID_TO_SOCCER_SLUG.get(str(espn_lid or ""), "")
            if not _is_allowed_espn_soccer_event(espn_lid, resolved_slug):
                continue

            raw_league = resolved_slug or ((e.get("season") or {}).get("slug") or "") or ((comp.get("league") or {}).get("description") or "")
            league_title, country_name, flag = get_league_and_country_info(raw_league, "football", home_name, away_name, espn_league_id=espn_lid)
            if not resolved_slug:
                resolved_slug = _infer_soccer_slug_from_title(league_title)
            if not _is_allowed_espn_soccer_event(espn_lid, resolved_slug):
                continue

            home_id = str(home_t.get("id", home.get("id", "")) or "")
            away_id = str(away_t.get("id", away.get("id", "")) or "")
            home_logo = home_t.get("logo") or get_team_logo(home_name, "football")
            away_logo = away_t.get("logo") or get_team_logo(away_name, "football")

            raw_date = str(e.get("date") or "")
            date_formatted, date_iso, time_str, timestamp = _parse_espn_nba_datetime(raw_date)
            if state == "post" and date_iso < gt_today_iso:
                continue
            if date_iso < gt_today_iso and timestamp > 0 and timestamp < (now - 1800):
                continue

            if fotmob_existing:
                probe_m = {"home_team": home_name, "away_team": away_name, "date_iso": date_iso, "timestamp": timestamp}
                if any(is_same_football_fixture(probe_m, fm) for fm in fotmob_existing):
                    continue

            h_stand = _lookup_soccer_standing(standings_map, resolved_slug, home_name, home_id)
            a_stand = _lookup_soccer_standing(standings_map, resolved_slug, away_name, away_id)

            h2h_data = generate_match_h2h(home_name, away_name, "football", league_title, country=country_name)
            enrich_h2h_with_logos(h2h_data, home_team=home_name, away_team=away_name, home_logo=home_logo, away_logo=away_logo)

            h_ratings = get_football_team_ratings(
                home_name, league_title, recent_matches=h2h_data.get("home_last_5"),
                venue_role="home", target_date=date_iso, season_stats=h_stand
            )
            a_ratings = get_football_team_ratings(
                away_name, league_title, recent_matches=h2h_data.get("away_last_5"),
                venue_role="away", target_date=date_iso, season_stats=a_stand
            )
            pred = calculate_match_probabilities(h_ratings, a_ratings, home_team=home_name, away_team=away_name, include_matrix=False)
            analysis = generate_ai_analysis({
                "home_team": home_name,
                "away_team": away_name,
                "league": league_title,
                "home_stats": h_ratings,
                "away_stats": a_ratings,
                "h2h": h2h_data,
                "home_season_stats": h_stand,
                "away_season_stats": a_stand,
            }, pred)

            c_code = _get_country_code(country_name)
            upcoming_list.append({
                "id": f"espn_soc_{eid}",
                "match_id": str(eid),
                "espn_league_slug": resolved_slug,
                "sport": "football",
                "league": league_title,
                "country": country_name,
                "country_code": c_code,
                "league_flag": flag,
                "country_flag": flag,
                "home_team": home_name,
                "away_team": away_name,
                "home_logo": home_logo,
                "away_logo": away_logo,
                "home_id": home_id,
                "away_id": away_id,
                "home_season_stats": h_stand,
                "away_season_stats": a_stand,
                "home_form": str(home.get("form") or "").strip().upper(),
                "away_form": str(away.get("form") or "").strip().upper(),
                "date": date_formatted,
                "date_iso": date_iso,
                "time": time_str,
                "timestamp": timestamp,
                "timezone": "America/Guatemala",
                "round": str((e.get("week") or {}).get("text") or ""),
                "season_phase": analyze_season_phase(resolved_slug or league_title, league_title, "", date_iso),
                "home_stats": h_ratings,
                "away_stats": a_ratings,
                "prediction": pred,
                "data_quality": pred.get("data_quality", "real_stats"),
                "h2h": h2h_data,
                "ai_analysis": analysis,
                "referee": None,
                "is_live": False,
                "is_external": True,
                "source_api": "ESPN Fútbol (Oficial)"
            })

        upcoming_list.sort(key=lambda m: (m.get("timestamp") or 0, m.get("date_iso") or "", m.get("time") or ""))
        if upcoming_list:
            _ESPN_UPCOMING_FOOTBALL_CACHE["data"] = upcoming_list
            _ESPN_UPCOMING_FOOTBALL_CACHE["timestamp"] = time.time()
            print(f"[ESPN FOOTBALL] Se sincronizaron {len(upcoming_list)} partidos oficiales programados.")
        return upcoming_list


def _evaluate_team_streak(sport: str, st_dict: dict = None, form_str: str = "", last_5: list = None) -> tuple:
    """
    Evalúa si un equipo llega en buena racha real sin peticiones HTTP extra.
    Retorna `(is_hot, short_label, detail_text)`.
    """
    if sport == "football":
        seq = []
        if last_5 and isinstance(last_5, list) and not all(isinstance(x, dict) and x.get("is_synthetic") for x in last_5):
            for g in last_5[:5]:
                if not isinstance(g, dict):
                    continue
                res_s = str(g.get("result") or "").lower()
                if res_s.startswith("vic") or res_s == "w":
                    seq.append("W")
                elif res_s.startswith("emp") or res_s == "d":
                    seq.append("D")
                elif res_s.startswith("der") or res_s == "l":
                    seq.append("L")
        if len(seq) < 4 and form_str:
            seq = [ch for ch in str(form_str).upper() if ch in ("W", "D", "L")][-5:]
        if len(seq) >= 4:
            w = seq.count("W")
            d = seq.count("D")
            l = seq.count("L")
            is_hot = (w >= 4) or (w >= 3 and l == 0 and d >= 1)
            lbl = f"🔥{w}V-{d}E" if (is_hot and d > 0) else (f"🔥{w}V" if is_hot else "")
            det = f"Últimos {len(seq)}: {w}V-{d}E-{l}D"
            return is_hot, lbl, det
        return False, "", ""

    st = st_dict or {}
    stk = str(st.get("streak") or "").strip().upper()
    l10 = str(st.get("Last Ten Games") or "").split(",")[0].strip()
    w_streak = int(stk[1:]) if (stk.startswith("W") and stk[1:].isdigit()) else 0
    l10_w = 0
    if "-" in l10:
        first_p = l10.split("-")[0].strip()
        if first_p.isdigit():
            l10_w = int(first_p)
    is_hot = (w_streak >= 3) or (l10_w >= 7)
    if not is_hot:
        return False, "", ""
    lbl = f"🔥{stk}" if w_streak >= 3 else f"🔥{l10}"
    det_parts = []
    if stk:
        det_parts.append(f"Racha {stk}")
    if l10:
        det_parts.append(f"Últ. 10: {l10}")
    return True, lbl, " • ".join(det_parts)


def _attach_league_ranks_to_matches(matches: list) -> None:
    """
    Adjunta puesto en tabla (`home_rank`, `away_rank`) e indicador de equipo Top de liga
    (`home_is_top`, `away_is_top`, `has_top_team`) usando únicamente las tablas ya cacheadas
    en memoria (cero peticiones HTTP extra).
    - Fútbol: Top 4 de liga con al menos 8 equipos en tabla y >= 5 partidos jugados.
    - NBA / NHL: Top 6 de conferencia (`playoffSeed <= 6`) con >= 5 partidos jugados.
    """
    if not matches:
        return
    soc_standings = _ESPN_SOCCER_STANDINGS_CACHE.get("data") or {}
    nba_standings = _nba_standings_cache.get("data") or {}
    nhl_standings = _nhl_standings_cache.get("data") or {}

    for m in matches:
        if not isinstance(m, dict):
            continue
        sport = m.get("sport", "football")
        h_name = m.get("home_team", "")
        a_name = m.get("away_team", "")
        h_id = str(m.get("home_id") or "")
        a_id = str(m.get("away_id") or "")
        league = str(m.get("league") or "")
        league_low = league.lower()

        h_rank, a_rank = 0, 0
        h_top, a_top = False, False
        h_hot, a_hot = False, False
        h_s_lbl, a_s_lbl = "", ""
        h_s_det, a_s_det = "", ""
        h2h_m = m.get("h2h") or {}

        if sport == "football":
            is_friendly = ("amistoso" in league_low) or ("friendl" in league_low)
            if not is_friendly:
                slug = m.get("espn_league_slug") or _infer_soccer_slug_from_title(league)
                h_ss = m.get("home_season_stats") or {}
                a_ss = m.get("away_season_stats") or {}
                if not h_ss.get("league_rank") and soc_standings and slug:
                    h_ss = _lookup_soccer_standing(soc_standings, slug, h_name, h_id) or h_ss
                if not a_ss.get("league_rank") and soc_standings and slug:
                    a_ss = _lookup_soccer_standing(soc_standings, slug, a_name, a_id) or a_ss

                h_rank = int(h_ss.get("league_rank") or 0)
                a_rank = int(a_ss.get("league_rank") or 0)
                h_gp = int(h_ss.get("season_played") or 0)
                a_gp = int(a_ss.get("season_played") or 0)
                h_sz = int(h_ss.get("league_size") or 20)
                a_sz = int(a_ss.get("league_size") or 20)
                h_top = (1 <= h_rank <= 4) and (h_gp >= 5) and (h_sz >= 8)
                a_top = (1 <= a_rank <= 4) and (a_gp >= 5) and (a_sz >= 8)

            h_hot, h_s_lbl, h_s_det = _evaluate_team_streak("football", form_str=m.get("home_form", ""), last_5=h2h_m.get("home_last_5"))
            a_hot, a_s_lbl, a_s_det = _evaluate_team_streak("football", form_str=m.get("away_form", ""), last_5=h2h_m.get("away_last_5"))

        elif sport == "nba":
            h_st = get_nba_standing_for_team(nba_standings, h_name, h_id) or {}
            a_st = get_nba_standing_for_team(nba_standings, a_name, a_id) or {}
            h_rank = int(h_st.get("playoffSeed") or 0)
            a_rank = int(a_st.get("playoffSeed") or 0)
            h_gp = int(h_st.get("wins") or 0) + int(h_st.get("losses") or 0)
            a_gp = int(a_st.get("wins") or 0) + int(a_st.get("losses") or 0)
            h_top = (1 <= h_rank <= 6) and (h_gp >= 5)
            a_top = (1 <= a_rank <= 6) and (a_gp >= 5)
            h_hot, h_s_lbl, h_s_det = _evaluate_team_streak("nba", st_dict=h_st)
            a_hot, a_s_lbl, a_s_det = _evaluate_team_streak("nba", st_dict=a_st)

        elif sport == "nhl":
            h_st = get_nhl_standing_for_team(nhl_standings, h_name, h_id) or {}
            a_st = get_nhl_standing_for_team(nhl_standings, a_name, a_id) or {}
            h_rank = int(h_st.get("playoffSeed") or h_st.get("conf_pos") or 0)
            a_rank = int(a_st.get("playoffSeed") or a_st.get("conf_pos") or 0)
            h_gp = int(h_st.get("gamesPlayed") or 0)
            a_gp = int(a_st.get("gamesPlayed") or 0)
            h_top = (1 <= h_rank <= 6) and (h_gp >= 5)
            a_top = (1 <= a_rank <= 6) and (a_gp >= 5)
            h_hot, h_s_lbl, h_s_det = _evaluate_team_streak("nhl", st_dict=h_st)
            a_hot, a_s_lbl, a_s_det = _evaluate_team_streak("nhl", st_dict=a_st)

        m["home_rank"] = h_rank if h_rank > 0 else None
        m["away_rank"] = a_rank if a_rank > 0 else None
        m["home_is_top"] = bool(h_top)
        m["away_is_top"] = bool(a_top)
        m["has_top_team"] = bool(h_top or a_top)
        m["home_is_hot"] = bool(h_hot)
        m["away_is_hot"] = bool(a_hot)
        m["has_hot_team"] = bool(h_hot or a_hot)
        m["home_streak_label"] = h_s_lbl
        m["away_streak_label"] = a_s_lbl
        m["home_streak_detail"] = h_s_det
        m["away_streak_detail"] = a_s_det


def fetch_matches_data(sport_filter="all"):
    """
    Obtiene los partidos programados (pre-match).
    - Fútbol: Partidos oficiales vigentes (FotMob + ESPN Fútbol con standings y H2H oficial bajo demanda).
    - NBA: Partidos oficiales programados vía ESPN Oficial Scoreboard + Standings.
    - NHL: Partidos oficiales programados vía ESPN NHL Scoreboard + Standings.
    """
    from concurrent.futures import ThreadPoolExecutor

    want_fb = sport_filter in ("all", "football")
    want_nba = sport_filter in ("all", "nba")
    want_nhl = sport_filter in ("all", "nhl")

    fotmob_matches = []
    espn_fb_matches = []
    nba_matches = []
    nhl_matches = []

    with ThreadPoolExecutor(max_workers=4) as ex:
        f_fm = ex.submit(load_scraped_matches) if want_fb else None
        f_ef = ex.submit(fetch_espn_upcoming_football) if want_fb else None
        f_nba = ex.submit(fetch_espn_upcoming_nba) if want_nba else None
        f_nhl = ex.submit(fetch_espn_upcoming_nhl) if want_nhl else None

        if f_fm is not None:
            fotmob_matches = f_fm.result() or []
        if f_ef is not None:
            espn_fb_matches = f_ef.result() or []
        if f_nba is not None:
            nba_matches = f_nba.result() or []
        if f_nhl is not None:
            nhl_matches = f_nhl.result() or []

    results = []
    if want_fb:
        unique_fb = []
        by_date = {}
        for fm in fotmob_matches:
            d_k = str(fm.get("date_iso") or "")[:10]
            cands = by_date.get(d_k, []) + (by_date.get("", []) if d_k else [])
            if not any(is_same_football_fixture(fm, existing) for existing in cands):
                unique_fb.append(fm)
                by_date.setdefault(d_k, []).append(fm)
        for em in espn_fb_matches:
            d_k = str(em.get("date_iso") or "")[:10]
            cands = by_date.get(d_k, []) + (by_date.get("", []) if d_k else [])
            if not cands and d_k:
                cands = unique_fb
            elif d_k:
                try:
                    dt_d = datetime.strptime(d_k, "%Y-%m-%d")
                    cands = cands + by_date.get((dt_d - timedelta(days=1)).strftime("%Y-%m-%d"), []) + by_date.get((dt_d + timedelta(days=1)).strftime("%Y-%m-%d"), [])
                except Exception:
                    pass
            if not any(is_same_football_fixture(em, existing) for existing in cands):
                unique_fb.append(em)
                by_date.setdefault(d_k, []).append(em)
        results.extend(unique_fb)

    if want_nba:
        results.extend(nba_matches)
    if want_nhl:
        results.extend(nhl_matches)

    # Ordenar cronológicamente si hay partidos combinados
    if sport_filter == "all":
        results.sort(key=lambda m: (m.get("timestamp") or 0, m.get("date_iso") or "", m.get("time") or ""))

    if results:
        _attach_league_ranks_to_matches(results)
        def _bg_snap(snap_list):
            try:
                from calibration_tracker import record_prematch_snapshots
                record_prematch_snapshots(snap_list)
            except Exception:
                pass
        threading.Thread(target=_bg_snap, args=(list(results),), daemon=True).start()

    return results



def fetch_espn_nba_team_four_factors(team_id: str) -> dict:
    """
    Calcula los Cuatro Factores reales de temporada (eFG%, TOV%, ORB%, FTR) y Pace estimado
    desde ESPN Team Statistics (caché 2h por equipo).
    """
    tid = str(team_id or "").strip()
    if not tid:
        return {}
    now = time.time()
    cached = _nba_ff_cache.get(tid)
    if cached and (now - cached.get("timestamp", 0) < 7200):
        return cached.get("data", {})

    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{tid}/statistics", timeout=6)
        if r.status_code != 200:
            return {}
        cats = (((r.json().get("results") or {}).get("stats") or {}).get("categories") or [])
        smap = {}
        for c in cats:
            for s in (c.get("stats") or []):
                if s.get("name") and s.get("value") is not None:
                    try:
                        smap[s["name"]] = float(s["value"])
                    except Exception:
                        pass

        fgm = smap.get("avgFieldGoalsMade")
        fga = smap.get("avgFieldGoalsAttempted")
        tpm = smap.get("avgThreePointFieldGoalsMade") or 0.0
        fta = smap.get("avgFreeThrowsAttempted") or 0.0
        orb = smap.get("avgOffensiveRebounds") or 0.0
        tov = smap.get("avgTurnovers") or 0.0
        drb = smap.get("avgDefensiveRebounds") or 32.5
        gp = smap.get("gamesPlayed") or 0.0

        if not (fgm and fga and fga > 20 and gp >= 3):
            return {}

        efg_pct = round(((fgm + 0.5 * tpm) / fga) * 100.0, 1)
        denom_tov = fga + 0.44 * fta + tov
        tov_pct = round((tov / denom_tov) * 100.0, 1) if denom_tov > 0 else 13.5
        orb_pct = round((orb / (orb + max(28.0, drb * 0.98))) * 100.0, 1)
        ftr = round(fta / fga, 3)
        pace_est = round(max(94.5, min(105.5, fga - orb + tov + 0.44 * fta)), 1)

        ff = {
            "efg_pct": efg_pct,
            "tov_pct": tov_pct,
            "orb_pct": orb_pct,
            "ftr": ftr,
            "pace_est": pace_est,
        }
        with _NBA_FF_LOCK:
            _nba_ff_cache[tid] = {"data": ff, "timestamp": now}
        return ff
    except Exception:
        return {}


def fetch_espn_nhl_injuries(force: bool = False) -> dict:
    """
    Obtiene el reporte oficial de lesiones de toda la NHL desde ESPN en una sola petición (caché 15 min).
    """
    now = time.time()
    if not force and _nhl_injuries_cache["data"] and (now - _nhl_injuries_cache["timestamp"] < 900):
        return _nhl_injuries_cache["data"]

    with _NHL_INJURIES_LOCK:
        now = time.time()
        if not force and _nhl_injuries_cache["data"] and (now - _nhl_injuries_cache["timestamp"] < 900):
            return _nhl_injuries_cache["data"]
        try:
            r = requests.get("https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries", timeout=7)
            if r.status_code == 200:
                mapping = {}
                for team_blk in r.json().get("injuries", []):
                    t_name = team_blk.get("displayName") or ""
                    t_id = str(team_blk.get("id") or "")
                    players = []
                    for item in team_blk.get("injuries", []):
                        ath = item.get("athlete") or {}
                        pname = ath.get("displayName") or ath.get("shortName") or ""
                        pos = ((ath.get("position") or {}).get("abbreviation") or "").strip()
                        status = str(item.get("status") or "").strip()
                        detail = str(((item.get("details") or {}).get("type") or item.get("shortComment") or "")).strip()
                        if pname and status:
                            players.append({
                                "player": pname,
                                "position": pos,
                                "status": status,
                                "detail": detail[:90]
                            })
                    if t_name:
                        mapping[_norm_team_key(t_name)] = players
                    if t_id:
                        mapping[f"id_{t_id}"] = players
                _nhl_injuries_cache["data"] = mapping
                _nhl_injuries_cache["timestamp"] = now
        except Exception as ex:
            print(f"[ESPN NHL INJURIES] Error: {ex}")
        return _nhl_injuries_cache.get("data", {}) or {}


def get_nhl_team_injuries(team_name: str, team_id=None, inj_map: dict = None) -> dict:
    data = inj_map if inj_map is not None else fetch_espn_nhl_injuries()
    players = []
    if team_id and f"id_{team_id}" in data:
        players = data[f"id_{team_id}"]
    else:
        nk = _norm_team_key(team_name)
        if nk in data:
            players = data[nk]
        else:
            for k, v in data.items():
                if not k.startswith("id_") and (nk in k or k in nk):
                    players = v
                    break

    out_list = []
    q_list = []
    goalie_out = False
    for p in players:
        st_l = (p.get("status") or "").lower()
        pos_u = (p.get("position") or "").upper()
        if "out" in st_l or "ir" in st_l or "injured reserve" in st_l or "susp" in st_l:
            out_list.append(p)
            if pos_u == "G":
                goalie_out = True
        elif "day" in st_l or "question" in st_l:
            q_list.append(p)

    skater_eff = max(0.0, len(out_list) - (1 if goalie_out else 0)) + 0.35 * len(q_list)
    gf_pen = round(min(0.24, skater_eff * 0.04), 2)
    ga_pen = round(min(0.22, skater_eff * 0.03 + (0.12 if goalie_out else 0.0)), 2)
    sv_pen = 0.8 if goalie_out else 0.0
    return {
        "out_count": len(out_list),
        "q_count": len(q_list),
        "goalie_out": goalie_out,
        "gf_penalty": gf_pen,
        "ga_penalty": ga_pen,
        "sv_penalty": sv_pen,
        "players": (out_list + q_list)[:6]
    }


def get_match_by_id(match_id):
    """
    Búsqueda ultra-rápida en memoria O(1) para detalles de partido,
    con fallback inteligente si un partido NBA/NHL cambió entre programado y en vivo.
    """
    if not match_id:
        return None
    str_id = str(match_id).strip()

    # 1. En caché de partidos en vivo
    for sp in list(_live_cache.get("data", {}).keys()):
        for m in (_live_cache["data"].get(sp) or []):
            if m.get("id") == str_id or str(m.get("match_id")) == str_id:
                return m

    # 2. En caché de partidos escrapeados
    if _SCRAPED_MATCHES_CACHE is not None:
        for m in _SCRAPED_MATCHES_CACHE:
            if m.get("id") == str_id or str(m.get("match_id")) == str_id:
                return m

    # 3. En caché de Fútbol ESPN / NBA / NHL
    if _ESPN_UPCOMING_FOOTBALL_CACHE.get("data"):
        for m in _ESPN_UPCOMING_FOOTBALL_CACHE["data"]:
            if m.get("id") == str_id or str(m.get("match_id")) == str_id:
                return m

    if _ESPN_UPCOMING_NBA_CACHE.get("data"):
        for m in _ESPN_UPCOMING_NBA_CACHE["data"]:
            if m.get("id") == str_id or str(m.get("match_id")) == str_id:
                return m

    if _ESPN_UPCOMING_NHL_CACHE.get("data"):
        for m in _ESPN_UPCOMING_NHL_CACHE["data"]:
            if m.get("id") == str_id or str(m.get("match_id")) == str_id:
                return m

    # 4. Fallback si la caché estaba vacía o en transición live <-> pre
    if str_id.startswith("espn_soc_"):
        live_fb = fetch_live_matches_data("football", force_refresh=True) or []
        found = next((m for m in live_fb if m.get("id") == str_id or str(m.get("match_id")) == str_id), None)
        if found:
            return found
        up_fb = fetch_espn_upcoming_football(force=True) or []
        found = next((m for m in up_fb if m.get("id") == str_id or str(m.get("match_id")) == str_id), None)
        if found:
            return found

    if str_id.startswith("espn_nba_"):
        live_nba = fetch_live_matches_data("nba", force_refresh=True) or []
        found = next((m for m in live_nba if m.get("id") == str_id or str(m.get("match_id")) == str_id), None)
        if found:
            return found
        up_nba = fetch_espn_upcoming_nba(force=True) or []
        found = next((m for m in up_nba if m.get("id") == str_id or str(m.get("match_id")) == str_id), None)
        if found:
            return found

    if str_id.startswith("espn_nhl_"):
        live_nhl = fetch_live_matches_data("nhl", force_refresh=True) or []
        found = next((m for m in live_nhl if m.get("id") == str_id or str(m.get("match_id")) == str_id), None)
        if found:
            return found
        up_nhl = fetch_espn_upcoming_nhl(force=True) or []
        found = next((m for m in up_nhl if m.get("id") == str_id or str(m.get("match_id")) == str_id), None)
        if found:
            return found

    all_m = (fetch_live_matches_data() or []) + (fetch_matches_data() or [])
    return next((m for m in all_m if m.get("id") == str_id or str(m.get("match_id")) == str_id), None)


def get_match_referee(match_id):
    """
    Obtiene la información oficial del árbitro en tiempo real o caché para un partido específico.
    """
    if not match_id:
        return None
    try:
        from scraper_engine import fetch_referee_from_fotmob
        return fetch_referee_from_fotmob(match_id)
    except Exception as e:
        print(f"[REFEREE ERROR]: {e}")
        return None

