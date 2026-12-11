"""Individual Streamlit tab renderers (1 file = 1 tab)."""

from ui.tabs.all_time import tab_all_time
from ui.tabs.career import tab_career
from ui.tabs.data_quality import tab_data_quality
from ui.tabs.freaks_xv import tab_freaks_xv
from ui.tabs.graph_explorer import tab_graph
from ui.tabs.leaderboard import tab_leaderboard
from ui.tabs.legends import tab_legends
from ui.tabs.ones_to_watch import tab_ones_to_watch
from ui.tabs.player_lookup import player_picker, tab_player
from ui.tabs.rankings import tab_rankings
from ui.tabs.similarity import tab_similarity
from ui.tabs.social_studio import tab_social_studio
from ui.tabs.team_hub import tab_team_hub

__all__ = [
    "player_picker",
    "tab_all_time",
    "tab_career",
    "tab_data_quality",
    "tab_freaks_xv",
    "tab_graph",
    "tab_leaderboard",
    "tab_legends",
    "tab_ones_to_watch",
    "tab_player",
    "tab_rankings",
    "tab_similarity",
    "tab_social_studio",
    "tab_team_hub",
]
