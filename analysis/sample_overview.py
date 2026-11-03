"""Section 5.1: sample, counterbalancing, study duration and the recorded
interactions.

    python -m analysis.sample_overview [--sample main|attention|all]

Reads the study export and, for recruitment counts and age, the Prolific
export (analysis/data/prolific_export.csv). Writes CSV tables to
analysis/output/tables; prints a summary.
"""
import argparse
import warnings
from pathlib import Path

import pandas as pd
from scipy import stats

from analysis.common import ANALYSIS_DIR, TABLES_DIR, ensure_output_dirs, load, restrict

warnings.filterwarnings("ignore")
PROLIFIC_FILE = ANALYSIS_DIR / "data" / "prolific_export.csv"
PROFILE_ITEMS = {
    "age_group": ["18-24", "25-34", "35-44", "45-54", "55+", "Prefer not to say"],
    "gender": ["Female", "Male", "Non-binary", "Prefer not to say"],
    "english_proficiency": ["Beginner", "Intermediate", "Advanced", "Native / Near-native"],
    "ai_experience": ["Never", "Less than once a month", "A few times a month", "A few times a week", "Daily"],
    "codenames_experience": ["Never", "Once or twice", "Occasionally", "Frequently"],
    "neurodivergent": ["Yes", "No", "Prefer not to say"],
}


def recruitment(prolific_file=PROLIFIC_FILE):
    """Prolific submission statuses (counts only)."""
    if not Path(prolific_file).exists():
        return None
    p = pd.read_csv(prolific_file)
    return p["Status"].value_counts().rename_axis("prolific_status").reset_index(name="submissions")


def characteristics(sessions):
    """Counts per profile answer and condition (descriptive)."""
    rows = []
    for item, levels in PROFILE_ITEMS.items():
        values = sessions[item].fillna("(skipped)")
        tab = pd.crosstab(values, sessions["condition"])
        for level in levels + ["(skipped)"]:
            if level in tab.index:
                rows.append({"item": item, "level": level,
                             "adaptive": int(tab.loc[level].get("adaptive", 0)),
                             "baseline": int(tab.loc[level].get("baseline", 0))})
    table = pd.DataFrame(rows)
    table["total"] = table["adaptive"] + table["baseline"]
    return table


def prolific_age(sessions, prolific_file=PROLIFIC_FILE):
    if not Path(prolific_file).exists():
        return None
    p = pd.read_csv(prolific_file)[["Participant id", "Age", "Country of residence"]]
    m = sessions[["prolific_pid", "condition"]].merge(p, left_on="prolific_pid", right_on="Participant id", how="left")
    m["Age"] = pd.to_numeric(m["Age"], errors="coerce")
    age = m.groupby("condition")["Age"].agg(["mean", "std", "min", "max", "count"])
    age.loc["all"] = [m["Age"].mean(), m["Age"].std(), m["Age"].min(), m["Age"].max(), m["Age"].count()]
    countries = m["Country of residence"].value_counts()
    return age.round(1), countries


def durations(sessions, rounds):
    s = sessions.copy()
    s["total"] = (pd.to_datetime(s["end_time"], utc=True) - pd.to_datetime(s["start_time"], utc=True)).dt.total_seconds() / 60
    r = rounds.copy()
    r["start"] = pd.to_datetime(r["round_start_time"], utc=True)
    r["end"] = pd.to_datetime(r["round_end_time"], utc=True)
    span = r.groupby("session_id").agg(first=("start", "min"), last=("end", "max"))
    s = s.set_index("session_id")
    s["rounds"] = (span["last"] - span["first"]).dt.total_seconds() / 60
    rows = []
    for col, label in [("total", "whole study (minutes)"), ("rounds", "four rounds (minutes)")]:
        for cond, g in [("all", s), ("adaptive", s[s.condition == "adaptive"]), ("baseline", s[s.condition == "baseline"])]:
            x = g[col]
            rows.append({"measure": label, "group": cond, "median": x.median(), "q1": x.quantile(.25),
                         "q3": x.quantile(.75), "min": x.min(), "max": x.max()})
    return pd.DataFrame(rows).round(1)


def interactions(turns, rounds):
    t = turns.copy()
    overview = pd.crosstab(t["action_type"], [t["clue_giver"]], margins=True, margins_name="total")
    applicable = pd.crosstab(t["alignment_applicability"], t["condition"], margins=True, margins_name="total")
    per_round = t.groupby(["session_id", "round_number"]).size()
    ends = pd.crosstab(rounds["round_end_reason"], rounds["condition"], margins=True, margins_name="total")
    return overview, applicable, per_round.describe().round(2), ends


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sample", default="main", choices=["main", "attention", "all"])
    args = parser.parse_args()
    data = restrict(load(), args.sample)
    s, r, t = data["sessions"], data["rounds"], data["turns"]
    ensure_output_dirs()
    suffix = "" if args.sample == "main" else f"_{args.sample}"
    pd.set_option("display.width", 200)

    rec = recruitment()
    if rec is not None:
        rec.to_csv(TABLES_DIR / "recruitment_prolific.csv", index=False)
        print("Prolific submissions:\n", rec.to_string(index=False), "\n")

    print(f"Sample: {args.sample}: {len(s)} participants", s["condition"].value_counts().to_dict())
    cells = data["assignments"]["cell_index"].value_counts().sort_index()
    print("Participants per counterbalancing cell:", cells.value_counts().to_dict(), "(count of cells with n participants)")
    mid = pd.to_numeric(s["attention_check_mid_game_answer"], errors="coerce")
    print("Attention check 1 failed:", int((s["attention_check_profile_answer"] != "A few times a month").sum()),
          "| check 2 failed:", int((mid != 2).sum()), s.loc[mid != 2, "condition"].value_counts().to_dict(), "\n")

    chars = characteristics(s)
    chars.to_csv(TABLES_DIR / f"participant_characteristics{suffix}.csv", index=False)
    print("Participant characteristics:\n", chars.to_string(index=False), "\n")
    daily = pd.crosstab(s["condition"], s["ai_experience"].eq("Daily"))
    print("Daily AI use by condition:", daily.to_dict(), f"Fisher p={stats.fisher_exact(daily.values)[1]:.3f}\n")

    pa = prolific_age(s)
    if pa is not None:
        age, countries = pa
        age.to_csv(TABLES_DIR / f"prolific_age{suffix}.csv")
        countries.rename_axis("country_of_residence").reset_index(name="n").to_csv(TABLES_DIR / f"prolific_countries{suffix}.csv", index=False)
        print("Age (Prolific):\n", age.to_string(), "\n")
        print("Country of residence (Prolific):", countries.to_dict(), "\n")

    dur = durations(s, r)
    dur.to_csv(TABLES_DIR / f"durations{suffix}.csv", index=False)
    print("Durations:\n", dur.to_string(index=False), "\n")

    overview, applicable, per_round, ends = interactions(t, r)
    overview.to_csv(TABLES_DIR / f"turn_types{suffix}.csv")
    applicable.to_csv(TABLES_DIR / f"alignment_applicability{suffix}.csv")
    ends.to_csv(TABLES_DIR / f"round_end_reasons{suffix}.csv")
    print(f"Rounds: {len(r)}, turns: {len(t)}")
    print("Turn types by clue-giver:\n", overview.to_string(), "\n")
    print("Alignment applicability by condition:\n", applicable.to_string(), "\n")
    print("Turns per round:", per_round.to_dict(), "\n")
    print("Round end reasons:\n", ends.to_string())


if __name__ == "__main__":
    main()
