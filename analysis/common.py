"""Shared loading and sample definitions for the thesis analyses.

Every analysis reads the Excel export of the completed participant sessions
(one sheet per table), never the live database. The export contains Prolific
IDs, so it lives in analysis/data/, which git ignores.
"""
from pathlib import Path

import pandas as pd

ANALYSIS_DIR = Path(__file__).resolve().parent
DATA_FILE = ANALYSIS_DIR / "data" / "study_export.xlsx"
OUTPUT_DIR = ANALYSIS_DIR / "output"
TABLES_DIR = OUTPUT_DIR / "tables"
FIGURES_DIR = OUTPUT_DIR / "figures"

# Sessions of the three participants who restarted the study after a
# technical freeze; they had already seen part of the boards, so the main
# sample excludes them. Their counterbalancing cells were refilled by three
# replacement participants.
SECOND_ATTEMPT_SESSIONS = frozenset({
    "e1bc8139-a9a4-4d4a-a1d9-acd3471083b7",
    "da10a26a-0bd2-45b5-890b-4fa309f35261",
    "19de2445-9fa7-48ea-8827-6beb417b8bf1",
})
MID_GAME_ATTENTION_ANSWER = 2

SAMPLES = {
    "main": "32 participants: all completed sessions except the 3 second attempts",
    "attention": "main sample without participants who failed the mid-game attention check",
    "all": "all completed sessions, including the 3 second attempts",
}


def load(data_file=DATA_FILE):
    """Return the export's sheets as a dict of DataFrames."""
    sheets = ["summary", "sessions", "rounds", "turns", "events", "board_cards", "assignments"]
    return {name: pd.read_excel(data_file, sheet_name=name) for name in sheets}


def sample_sessions(data, sample="main"):
    """Session ids of the requested sample (see SAMPLES)."""
    sessions = data["sessions"]
    ids = set(sessions["session_id"])
    if sample == "all":
        return ids
    ids -= SECOND_ATTEMPT_SESSIONS
    if sample == "attention":
        answer = pd.to_numeric(sessions["attention_check_mid_game_answer"], errors="coerce")
        failed = set(sessions.loc[answer != MID_GAME_ATTENTION_ANSWER, "session_id"])
        ids -= failed
    return ids


def restrict(data, sample="main"):
    """The export's sheets restricted to one sample."""
    ids = sample_sessions(data, sample)
    return {
        name: frame[frame["session_id"].isin(ids)].copy() if "session_id" in frame else frame
        for name, frame in data.items()
    }


def ensure_output_dirs():
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
