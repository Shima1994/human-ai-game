"""Were some boards easier or harder than others?

Each participant played all four boards (B01-B04) once, in one of four
Williams-design orders, so board, round position and starting role are
balanced. This script compares the boards on round outcomes and alignment,
tests the differences within participants, and checks that the condition
effects hold when board is controlled for.

    python -m analysis.board_difficulty [--sample main|attention|all]

Writes tables to analysis/output/tables and a figure to analysis/output/figures.
"""
import argparse
import json
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402
from scipy import stats  # noqa: E402

from analysis.common import FIGURES_DIR, TABLES_DIR, ensure_output_dirs, load, restrict  # noqa: E402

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
    return out.loc[BOARDS].round(3)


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
    return pd.DataFrame(results).round(4)


def mixed_models(rounds, turns):
    """Board effects controlling for position, role and condition, and the
    condition effects controlling for board."""
    r = rounds.copy()
    r["round_score"] = pd.to_numeric(r["round_score"])
    lines = []
    m = smf.mixedlm(
        "round_score ~ C(board_template_id) + round_number + C(round_role) + C(condition, Treatment('baseline'))",
        r, groups=r["session_id"],
    ).fit()
    lines.append(("round score", m))
    al = _aligned_turns(turns)
    m2 = smf.mixedlm(
        "jac ~ C(condition, Treatment('baseline')) * C(clue_giver) + round_number + C(board_template_id)",
        al, groups=al["session_id"],
    ).fit()
    lines.append(("Jaccard (condition x clue-giver, controlling for board)", m2))
    rows = []
    for label, model in lines:
        ci = model.conf_int()
        for term in model.params.index:
            if term == "Group Var":
                continue
            rows.append({
                "model": label, "term": term, "b": model.params[term],
                "ci_low": ci.loc[term, 0], "ci_high": ci.loc[term, 1], "p": model.pvalues[term],
            })
    return pd.DataFrame(rows).round(4)


def figure(outcomes, path):
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.2))
    x = np.arange(len(BOARDS))
    axes[0].bar(x, outcomes["score_mean"], yerr=outcomes["score_sd"], capsize=4, color="#5b7fa6")
    axes[0].set_title("Round score (mean, SD)")
    axes[0].set_ylim(0, 10)
    width = 0.38
    axes[1].bar(x - width / 2, outcomes["jaccard_human_clue"], width, label="Human clue", color="#5b7fa6")
    axes[1].bar(x + width / 2, outcomes["jaccard_ai_clue"], width, label="AI clue", color="#c9a24a")
    axes[1].set_title("Mean Jaccard alignment")
    axes[1].set_ylim(0, 1)
    axes[1].legend(frameon=False, fontsize=8)
    for ax in axes:
        ax.set_xticks(x, BOARDS)
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sample", default="main", choices=["main", "attention", "all"])
    args = parser.parse_args()
    data = restrict(load(), args.sample)
    rounds, turns = data["rounds"], data["turns"]
    ensure_output_dirs()
    pd.set_option("display.width", 200)

    composition = board_composition(rounds)
    outcomes = board_outcomes(rounds, turns)
    tests = within_participant_tests(rounds, turns)
    models = mixed_models(rounds, turns)

    suffix = "" if args.sample == "main" else f"_{args.sample}"
    composition.to_csv(TABLES_DIR / f"board_composition{suffix}.csv", index=False)
    outcomes.to_csv(TABLES_DIR / f"board_outcomes{suffix}.csv")
    tests.to_csv(TABLES_DIR / f"board_friedman{suffix}.csv", index=False)
    models.to_csv(TABLES_DIR / f"board_mixed_models{suffix}.csv", index=False)
    figure(outcomes, FIGURES_DIR / f"board_difficulty{suffix}.pdf")

    print(f"sample: {args.sample} ({rounds['session_id'].nunique()} participants)\n")
    print("Board composition (number of concrete / abstract cards):")
    print(composition.drop(columns=["targets", "bombs"]).to_string(index=False), "\n")
    print("Outcomes per board:")
    print(outcomes.to_string(), "\n")
    print("Friedman tests across boards (within participants):")
    print(tests.to_string(index=False), "\n")
    print("Mixed models (random intercept per participant):")
    print(models.to_string(index=False))


if __name__ == "__main__":
    main()
