"""Additional findings: the AI's own ratings, time within the turns, skips and bombs (Sections 5.5.2 and 5.5.3)."""
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

from analysis.common import COND, FIGURES_DIR, _list, aligned_turns, ensure_output_dirs, gee_logit, load, printer, restrict  # noqa: E402
from analysis.rq2_performance_perception import compare_table, round_table  # noqa: E402

warnings.filterwarnings("ignore")
# participant item and the AI's item about the same round; in the role-specific
# items, the participant's understanding is paired with the AI's prediction and vice versa
PAIRS = {
    "shared_understanding": "shared_understanding",
    "adapted_to_ai_behavior": "adapted_to_human_behavior",
    "reflection_helped": "reflection_helped",
    "i_understood_ai_clues": "predict_human_interpretation",
    "predict_ai_interpretation": "i_understood_human_clues",
}


# 5.5.2
def ai_self_assessment(rounds, al):
    rt = round_table(rounds, al)
    rows, figure_data = [], None
    for human_item, ai_item in PAIRS.items():
        g = pd.DataFrame({"session_id": rt["session_id"], "condition": rt["condition"], "round_jac": rt["round_jac"],
                          "participant": pd.to_numeric(rt[f"round_questionnaire_{human_item}"], errors="coerce"),
                          "ai": pd.to_numeric(rt[f"ai_round_questionnaire_{ai_item}"], errors="coerce")})
        g = g.dropna(subset=["participant", "ai", "round_jac"])
        pp = g.groupby("session_id").agg(jac=("round_jac", "mean"), participant=("participant", "mean"),
                                         ai=("ai", "mean"), condition=("condition", "first"))
        rows.append({"item": human_item, "rounds": len(g), "participants": len(pp),
                     "participant_mean": pp["participant"].mean(), "ai_mean": pp["ai"].mean(),
                     "rho_participant": stats.spearmanr(pp["jac"], pp["participant"])[0],
                     "rho_ai": stats.spearmanr(pp["jac"], pp["ai"])[0],
                     "ai_mean_adaptive": pp.loc[pp.condition == "adaptive", "ai"].mean(),
                     "ai_mean_baseline": pp.loc[pp.condition == "baseline", "ai"].mean()})
        if human_item == "shared_understanding":
            figure_data = pp
    return pd.DataFrame(rows), figure_data


def figure_self_assessment(pp, path):
    fig, ax = plt.subplots(figsize=(4.6, 3.5))
    ax.grid(color="#e9e9e9", lw=0.6)
    ax.set_axisbelow(True)
    raters = [("participant", "#5b5b5b", "o", 28, "Participant"), ("ai", "#a8452f", "^", 30, "AI")]
    for col, color, mk, size, label in raters:
        rho = stats.spearmanr(pp["jac"], pp[col])[0]
        ax.scatter(pp["jac"], pp[col], s=size, marker=mk, color=color, alpha=.85, edgecolor="white", lw=.6,
                   label=f"{label} (ρ = {rho:.2f})")
    for col, color, *_ in raters:
        b = np.polyfit(pp["jac"], pp[col], 1)
        x = np.array([pp["jac"].min(), pp["jac"].max()])
        ax.plot(x, np.polyval(b, x), color=color, lw=1.6)
    ax.set_xlabel("Mean Jaccard alignment")
    ax.set_ylabel("Shared understanding (1-5)")
    ax.set_ylim(1, 5.2)
    ax.set_xlim(0.25, 0.9)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# 5.5.3
def time_table(sessions, turns):
    """Time spent within the turns, per participant, compared between conditions."""
    s = sessions.set_index("session_id")
    p = pd.DataFrame(index=s.index)
    p["condition"] = s["condition"]
    t = turns
    clue = t[(t.clue_giver == "human") & t["action_type"].ne("timeout")]
    p["clue_seconds_median"] = pd.to_numeric(clue["human_clue_time_sec"], errors="coerce").groupby(clue["session_id"]).median()
    guess = t[(t.guesser == "human") & t["action_type"].isin(["interaction", "partial_skip", "full_skip"])]
    p["guess_seconds_median"] = pd.to_numeric(guess["human_guess_time_sec"], errors="coerce").groupby(guess["session_id"]).median()
    p["clue_extra_time_share"] = t[t.clue_giver == "human"].assign(
        x=t["clue_extra_time_used"].astype(str).str.lower().isin(["true", "1"]).astype(int)
    ).groupby("session_id")["x"].mean()
    return compare_table(p)


def guesser_decisions(turns):
    """What the guesser did once a clue was given. A timeout of the clue-giver
    leaves the guesser nothing to decide, so those turns are left out."""
    t = turns[~(turns["guesser"].eq("ai") & turns["action_type"].eq("timeout"))].copy()
    t["skip"] = t["action_type"].isin(["full_skip", "partial_skip"]).astype(int)
    t["timeout"] = t["action_type"].isin(["timeout", "partial_timeout"]).astype(int)
    t["picked"] = t["guessed_cards"].map(lambda v: len(_list(v)))
    t["neutral_picks"] = t["neutral_guesses"].map(lambda v: len(_list(v)))
    t["bomb_picks"] = t["bomb_guesses"].map(lambda v: len(_list(v)))
    rates = t.groupby("guesser").agg(turns=("skip", "size"), skip=("skip", "mean"), timeout=("timeout", "mean"),
                                     picked=("picked", "sum"), neutral=("neutral_picks", "sum"), bombs=("bomb_picks", "sum"))
    rates["neutral_share"] = rates["neutral"] / rates["picked"]
    rates["bomb_share"] = rates["bombs"] / rates["picked"]
    t["bomb_pick"] = (t["bomb_picks"] > 0).astype(int)
    models = gee_logit(f"skip ~ C(guesser) + {COND}", t, "skip ~ guesser + condition (GEE logit)")
    models += gee_logit(f"skip ~ {COND}", t[t.guesser == "ai"], "AI guesser: skip ~ condition (GEE logit)")
    models += gee_logit(f"bomb_pick ~ C(guesser) + {COND}", t, "bomb picked in turn ~ guesser + condition (GEE logit)")
    return rates, pd.DataFrame(models)


def main():
    data = restrict(load())
    turns, rounds, sessions = data["turns"], data["rounds"], data["sessions"]
    al = aligned_turns(turns)
    ensure_output_dirs()
    out = printer("additional")
    self_assessment, pp = ai_self_assessment(rounds, al)
    out("5_5_2_ai_self_assessment", self_assessment, index=False)
    figure_self_assessment(pp, FIGURES_DIR / "ai_self_assessment_participants.pdf")
    out("5_5_3_time_by_condition", time_table(sessions, turns), index=False)
    rates, models = guesser_decisions(turns)
    out("5_5_3_guesser_decisions", rates)
    out("5_5_3_models", models, index=False)


if __name__ == "__main__":
    main()
