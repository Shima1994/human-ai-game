"""Loading the study export, the sample of 32 participants and the models used in all analyses.
The export contains Prolific IDs and stays in analysis/data, which is not part of the repository."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

ANALYSIS_DIR = Path(__file__).resolve().parent
DATA_FILE = ANALYSIS_DIR / "data" / "study_export.xlsx"
OUTPUT_DIR = ANALYSIS_DIR / "output"
TABLES_DIR = OUTPUT_DIR / "tables"
FIGURES_DIR = OUTPUT_DIR / "figures"

# Second attempts of three participants who restarted after a technical freeze.
# They had already seen part of the boards and are not analysed.
SECOND_ATTEMPT_SESSIONS = frozenset({
    "e1bc8139-a9a4-4d4a-a1d9-acd3471083b7",
    "da10a26a-0bd2-45b5-890b-4fa309f35261",
    "19de2445-9fa7-48ea-8827-6beb417b8bf1",
})
N_PARTICIPANTS = 32

COND = "C(condition, Treatment('baseline'))"
COLORS = {"adaptive": "#2f6f8f", "baseline": "#c08a2e"}
MARKERS = {"adaptive": "o", "baseline": "s"}
GREY, INK = "#6b6b6b", "#222222"
FIGURE_STYLE = {"font.size": 9, "axes.edgecolor": GREY, "xtick.color": GREY, "ytick.color": GREY}


# data
def load(data_file=DATA_FILE):
    """Return the export's sheets as a dict of DataFrames."""
    sheets = ["summary", "sessions", "rounds", "turns", "events", "board_cards", "assignments"]
    return {name: pd.read_excel(data_file, sheet_name=name) for name in sheets}


def restrict(data):
    """The export's sheets restricted to the 32 participants of the study."""
    ids = set(data["sessions"]["session_id"]) - SECOND_ATTEMPT_SESSIONS
    if len(ids) != N_PARTICIPANTS:
        raise ValueError(f"expected {N_PARTICIPANTS} participants, found {len(ids)}")
    return {
        name: frame[frame["session_id"].isin(ids)].copy() if "session_id" in frame else frame
        for name, frame in data.items()
    }


def ensure_output_dirs():
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)


def _list(value):
    try:
        out = json.loads(value)
        return out if isinstance(out, list) else []
    except (TypeError, ValueError):
        return []


def aligned_turns(turns):
    """Turns with a completed selection, for which Jaccard alignment is defined,
    numbered in the order in which they were played over the whole session."""
    al = turns[turns["alignment_applicability"] == "observed_completed_selection"].copy()
    al["jac"] = pd.to_numeric(al["jaccard_alignment"], errors="coerce")
    al["clue_size"] = pd.to_numeric(al["clue_number"], errors="coerce")
    al["round_number"] = pd.to_numeric(al["round_number"], errors="coerce").astype(int)
    al["turn_number"] = pd.to_numeric(al["turn_number"], errors="coerce")
    al["turn_in_round"] = pd.to_numeric(al["completed_turn_number"], errors="coerce")
    al = al.sort_values(["session_id", "round_number", "turn_number"]).reset_index(drop=True)
    al["session_turn"] = al.groupby("session_id").cumcount() + 1
    al["adaptive"] = (al["condition"] == "adaptive").astype(int)
    al["human_clue"] = (al["clue_giver"] == "human").astype(int)
    return al


# models
def model_table(model, label):
    ci = model.conf_int()
    rows = []
    for term in model.params.index:
        if "Var" in term or "Cov" in term or term == "scale":
            continue
        rows.append({"model": label, "term": term, "b": model.params[term],
                     "ci_low": ci.loc[term, 0], "ci_high": ci.loc[term, 1], "p": model.pvalues[term]})
    return rows


def fit_mixed(formula, data):
    """Linear mixed model with a random intercept per participant. A fit that does not
    converge with the default optimiser is repeated with Powell's method."""
    model = smf.mixedlm(formula, data, groups=data["session_id"])
    result, optimiser = model.fit(), "default"
    if not result.converged:
        result, optimiser = model.fit(method="powell", maxiter=20000), "powell"
    if not result.converged:
        raise RuntimeError(f"mixed model did not converge: {formula}")
    return result, optimiser


def mixed(formula, data, label):
    result, optimiser = fit_mixed(formula, data)
    return [dict(row, optimiser=optimiser) for row in model_table(result, label)]


def gee_logit(formula, data, label):
    """Logistic model estimated with GEE, clustered by participant."""
    model = smf.gee(formula, groups="session_id", data=data, family=sm.families.Binomial(),
                    cov_struct=sm.cov_struct.Exchangeable()).fit()
    if not model.converged:
        raise RuntimeError(f"GEE did not converge: {formula}")
    rows = model_table(model, label)
    for r in rows:
        r["odds_ratio"], r["or_low"], r["or_high"] = np.exp(r["b"]), np.exp(r["ci_low"]), np.exp(r["ci_high"])
    return rows


def compare_conditions(pm, col="jac"):
    """Participant means: Mann-Whitney test, bootstrapped 95% CI of the mean
    difference and Cohen's d."""
    a, b = pm.loc[pm.condition == "adaptive", col], pm.loc[pm.condition == "baseline", col]
    u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
    rng = np.random.default_rng(1)
    boots = [rng.choice(a.values, len(a)).mean() - rng.choice(b.values, len(b)).mean() for _ in range(5000)]
    sd = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    return {"adaptive_mean": a.mean(), "adaptive_sd": a.std(), "baseline_mean": b.mean(), "baseline_sd": b.std(),
            "difference": a.mean() - b.mean(), "ci_low": np.percentile(boots, 2.5), "ci_high": np.percentile(boots, 97.5),
            "cohens_d": (a.mean() - b.mean()) / sd, "mann_whitney_u": u, "p": p}


def printer(prefix):
    """Return a function that writes a table to analysis/output/tables and prints it."""
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)

    def out(name, frame, index=True):
        frame.to_csv(TABLES_DIR / f"{prefix}_{name}.csv", index=index)
        print(f"\n{name}\n{frame.round(4).to_string(index=index)}")
    return out
