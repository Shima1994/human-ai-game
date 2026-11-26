"""Comparison of the four boards (Section 5.1.3)."""
import json
import warnings

import pandas as pd
from scipy import stats

from analysis.common import TABLES_DIR, ensure_output_dirs, load, restrict

warnings.filterwarnings("ignore")
BOARDS = ["B01", "B02", "B03", "B04"]


def _count_types(value, kind):
    try:
        return sum(t == kind for t in json.loads(value))
    except (TypeError, ValueError):
        return 0


def board_composition(rounds):
    """Concrete/abstract make-up of each board's targets, neutrals and bombs."""
    first = rounds.drop_duplicates("board_template_id").set_index("board_template_id").loc[BOARDS]
    rows = []
    for board, r in first.iterrows():
        row = {"board": board}
        for group in ["target", "neutral", "bomb"]:
            for kind in ["concrete", "abstract"]:
                row[f"{group}_{kind}"] = _count_types(r[f"{group}_word_types"], kind)
        row["targets"] = ", ".join(json.loads(r["target_words"]))
        row["bombs"] = ", ".join(json.loads(r["bomb_words"]))
        rows.append(row)
    return pd.DataFrame(rows)


def board_outcomes(rounds, turns):
    """Per board: round outcomes and mean turn-level Jaccard, overall and by clue-giver."""
    r = rounds.copy()
    r["round_score"] = pd.to_numeric(r["round_score"])
    r["star"] = r["round_star_awarded_at"].notna()
    r["bomb"] = r["round_end_reason"].eq("bomb")
    r["all_found"] = r["round_end_reason"].eq("all_targets_found")
    out = r.groupby("board_template_id").agg(
        rounds=("session_id", "size"),
        score_mean=("round_score", "mean"),
        score_sd=("round_score", "std"),
        star_rate=("star", "mean"),
        all_targets_found_rate=("all_found", "mean"),
        bomb_rate=("bomb", "mean"),
    )
    al = _aligned_turns(turns)
    out["jaccard_mean"] = al.groupby("board_template_id")["jac"].mean()
    for who in ["human", "ai"]:
        out[f"jaccard_{who}_clue"] = al[al["clue_giver"] == who].groupby("board_template_id")["jac"].mean()
    return out.loc[BOARDS]


def _aligned_turns(turns):
    al = turns[turns["alignment_applicability"] == "observed_completed_selection"].copy()
    al["jac"] = pd.to_numeric(al["jaccard_alignment"], errors="coerce")
    return al


def within_participant_tests(rounds, turns):
    """Friedman tests across the four boards (each participant played all four)."""
    r = rounds.copy()
    r["round_score"] = pd.to_numeric(r["round_score"])
    results = []
    score = r.pivot_table(index="session_id", columns="board_template_id", values="round_score").dropna()
    chi, p = stats.friedmanchisquare(*[score[b] for b in BOARDS])
    w = chi / (len(score) * (len(BOARDS) - 1))
    results.append({"measure": "round score", "n": len(score), "chi2": chi, "p": p, "kendall_w": w})
    al = _aligned_turns(turns)
    jac = al.pivot_table(index="session_id", columns="board_template_id", values="jac", aggfunc="mean").dropna()
    chi, p = stats.friedmanchisquare(*[jac[b] for b in BOARDS])
    w = chi / (len(jac) * (len(BOARDS) - 1))
    results.append({"measure": "mean Jaccard", "n": len(jac), "chi2": chi, "p": p, "kendall_w": w})
    return pd.DataFrame(results)


def main():
    data = restrict(load())
    rounds, turns = data["rounds"], data["turns"]
    ensure_output_dirs()
    pd.set_option("display.width", 200)

    composition = board_composition(rounds)
    outcomes = board_outcomes(rounds, turns)
    tests = within_participant_tests(rounds, turns)

    composition.to_csv(TABLES_DIR / "board_composition.csv", index=False)
    outcomes.to_csv(TABLES_DIR / "board_outcomes.csv")
    tests.to_csv(TABLES_DIR / "board_friedman.csv", index=False)

    print(rounds["session_id"].nunique(), "participants\n")
    print("Board composition (number of concrete / abstract cards):")
    print(composition.drop(columns=["targets", "bombs"]).to_string(index=False), "\n")
    print("Outcomes per board:")
    print(outcomes.round(4).to_string(), "\n")
    print("Friedman tests across boards (within participants):")
    print(tests.round(4).to_string(index=False), "\n")


if __name__ == "__main__":
    main()
