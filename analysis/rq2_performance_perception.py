"""RQ2: alignment, performance and perceived understanding (Section 5.3)."""
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402
from statsmodels.stats.multitest import multipletests  # noqa: E402

from analysis.common import (COLORS, COND, FIGURE_STYLE, FIGURES_DIR, INK, MARKERS, _list, aligned_turns,  # noqa: E402
                             ensure_output_dirs, gee_logit, load, mixed, printer, restrict)

warnings.filterwarnings("ignore")
ITEMS = ["i_understood_ai_clues", "predict_ai_interpretation", "adapted_to_ai_behavior",
         "reflection_helped", "shared_understanding"]


def _num(s):
    return pd.to_numeric(s, errors="coerce")


def _status(jac):
    return np.select([jac == 1, jac == 0], ["perfect", "misaligned"], "partial")


def round_table(rounds, al):
    r = rounds.copy()
    r["round_number"] = _num(r["round_number"]).astype(int)
    r["round_score"] = _num(r["round_score"])
    r["bomb"] = r["round_end_reason"].eq("bomb").astype(int)
    for item in ITEMS:
        r[item] = _num(r[f"round_questionnaire_{item}"])
    rj = al.groupby(["session_id", "round_number"])["jac"].mean().rename("round_jac").reset_index()
    return r.merge(rj, on=["session_id", "round_number"], how="left")


# 5.3.1
def turn_performance(al, turns):
    a = al.assign(points=_num(al["turn_points"]), hit_rate=_num(al["hit_rate"]),
                  target_yield=_num(al["target_yield"]), status=_status(al["jac"]))
    by_status = a.groupby("status")[["points", "hit_rate", "target_yield"]].mean()
    by_status["turns"] = a.groupby("status").size()
    by_status_condition = a.pivot_table(index="status", columns="condition", values="points", aggfunc="mean")
    models = mixed("points ~ jac + clue_size + human_clue + session_turn", a, "turn points ~ Jaccard")

    # targets found that the clue-giver had not intended
    t = turns[turns.alignment_applicability == "observed_completed_selection"].copy()
    t["targets_found"] = t["correct_guesses"].map(lambda v: len(_list(v)))
    t["unintended_found"] = t["extra_correct_guesses"].map(lambda v: len(_list(v)))
    unintended = pd.Series({"targets_found": t["targets_found"].sum(), "unintended": t["unintended_found"].sum()})
    unintended["share"] = unintended["unintended"] / unintended["targets_found"]
    t["any_unintended"] = (t["unintended_found"] > 0).astype(int)
    t["guesser_is_participant"] = (t.clue_giver == "ai").astype(int)
    models += gee_logit(f"any_unintended ~ guesser_is_participant + {COND}", t,
                        "unintended target in turn ~ guesser + condition (GEE logit)")
    return by_status, by_status_condition, unintended.to_frame("value"), pd.DataFrame(models)


# 5.3.2
def ingame_ratings(turns, al):
    t = turns.copy()
    t["round_number"] = _num(t["round_number"]).astype(int)
    t["turn_number"] = _num(t["turn_number"])
    t["before"] = _num(t["human_expected_ai_understanding_rating"])
    t["after_giver"] = _num(t["human_rating_ai_understood_my_clue"])
    t["after_guesser"] = _num(t["human_rating_i_understood_ai_clue"])
    a = al.merge(t[["session_id", "round_number", "turn_number", "before", "after_giver", "after_guesser"]],
                 on=["session_id", "round_number", "turn_number"])
    h = a[a.clue_giver == "human"].dropna(subset=["before", "after_giver"])
    g = a[a.clue_giver == "ai"].dropna(subset=["after_guesser"])
    by_status = pd.concat([h.groupby(_status(h["jac"]))[["before", "after_giver"]].mean(),
                           g.groupby(_status(g["jac"]))["after_guesser"].mean()], axis=1)
    by_condition = pd.Series({"adaptive": g[g.condition == "adaptive"]["after_guesser"].mean(),
                              "baseline": g[g.condition == "baseline"]["after_guesser"].mean()})
    rows = []
    rows += mixed("after_giver ~ jac + before + clue_size", h, "AI understood my clue (after) ~ Jaccard")
    rows += mixed("after_guesser ~ jac + clue_size", g, "I understood the AI's clue (after) ~ Jaccard")
    rows += mixed("jac ~ before + clue_size", h, "Jaccard ~ expectation before the guess")
    rows += mixed(f"after_guesser ~ {COND}", g, "I understood the AI's clue ~ condition")
    return by_status, by_condition.to_frame("I understood the AI's clue"), pd.DataFrame(rows)


# 5.3.3
def questionnaire(rt):
    """Each statement against the alignment of the same rounds, averaged per
    participant over the rounds in which the statement was asked."""
    rows, per_participant = [], {}
    for col in ["round_score"] + ITEMS:
        g = rt.dropna(subset=[col, "round_jac"])
        pp = g.groupby("session_id").agg(jac=("round_jac", "mean"), value=(col, "sum" if col == "round_score" else "mean"),
                                         condition=("condition", "first"))
        rho, p = stats.spearmanr(pp["jac"], pp["value"])
        rows.append({"measure": "total_score" if col == "round_score" else col, "rounds": len(g),
                     "participants": len(pp), "rho": rho, "p": p})
        per_participant[col] = pp
    return pd.DataFrame(rows), per_participant


# 5.3.4
def condition_table(sessions, rt, al, turns):
    s = sessions.set_index("session_id")
    p = pd.DataFrame(index=s.index)
    p["condition"] = s["condition"]
    p["total_score"] = _num(s["final_total_score"])
    p["stars"] = _num(s["final_star_count"])
    p["bomb_rounds"] = rt.groupby("session_id")["bomb"].mean()
    p["jaccard_all"] = al.groupby("session_id")["jac"].mean()
    p["jaccard_ai_clue"] = al[al.clue_giver == "ai"].groupby("session_id")["jac"].mean()
    p["jaccard_participant_clue"] = al[al.clue_giver == "human"].groupby("session_id")["jac"].mean()
    p["hit_rate"] = al.assign(h=_num(al["hit_rate"])).groupby("session_id")["h"].mean()
    t = turns
    p["rating_understood_ai_clue"] = _num(t[t.clue_giver == "ai"]["human_rating_i_understood_ai_clue"]).groupby(t["session_id"]).mean()
    p["rating_ai_understood_me"] = _num(t[t.clue_giver == "human"]["human_rating_ai_understood_my_clue"]).groupby(t["session_id"]).mean()
    for item in ITEMS:
        p[f"q_{item}"] = rt.groupby("session_id")[item].mean()
    return compare_table(p)


def compare_table(p):
    """Mann-Whitney test, bootstrapped CI of the mean difference and Cohen's d
    for every column of a participant-level table; Holm correction within the table."""
    rows = []
    rng = np.random.default_rng(1)
    for col in [c for c in p.columns if c != "condition"]:
        a = p.loc[p.condition == "adaptive", col].dropna()
        b = p.loc[p.condition == "baseline", col].dropna()
        u, pv = stats.mannwhitneyu(a, b, alternative="two-sided")
        boots = [rng.choice(a.values, len(a)).mean() - rng.choice(b.values, len(b)).mean() for _ in range(5000)]
        sd = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        rows.append({"measure": col, "adaptive_mean": a.mean(), "adaptive_sd": a.std(), "baseline_mean": b.mean(),
                     "baseline_sd": b.std(), "difference": a.mean() - b.mean(),
                     "ci_low": np.percentile(boots, 2.5), "ci_high": np.percentile(boots, 97.5),
                     "cohens_d": (a.mean() - b.mean()) / sd if sd else np.nan, "p": pv})
    out = pd.DataFrame(rows)
    out["p_holm"] = multipletests(out["p"], method="holm")[1]
    return out


def figure(per_participant, path):
    panels = [("round_score", "Total score (0-40)"),
              ("predict_ai_interpretation", "I could predict the AI's\ninterpretation (1-5)"),
              ("shared_understanding", "Shared understanding (1-5)")]
    with plt.rc_context(FIGURE_STYLE):
        fig, axes = plt.subplots(1, 3, figsize=(9.2, 3.2))
        for ax, (col, label) in zip(axes, panels):
            pp = per_participant[col]
            ax.grid(color="#e9e9e9", lw=0.6)
            ax.set_axisbelow(True)
            for cond in ["adaptive", "baseline"]:
                g = pp[pp.condition == cond]
                ax.scatter(g["jac"], g["value"], s=26, marker=MARKERS[cond], color=COLORS[cond], alpha=.85,
                           edgecolor="white", lw=.6, label=cond.capitalize())
            rho, p = stats.spearmanr(pp["jac"], pp["value"])
            ax.set_title(f"ρ = {rho:.2f}, p {'< .001' if p < .001 else '= ' + f'{p:.3f}'[1:]}", fontsize=9, color=INK)
            ax.set_ylabel(label)
            ax.set_xlabel("Mean Jaccard alignment")
            ax.spines[["top", "right"]].set_visible(False)
            ax.set_xlim(0.1, 1.03)
        axes[1].set_ylim(1, 5.2)
        axes[2].set_ylim(1, 5.2)
        axes[0].legend(frameon=False, fontsize=8, loc="lower right")
        fig.tight_layout()
        fig.savefig(path, dpi=200)
    plt.close(fig)


def main():
    data = restrict(load())
    turns, rounds, sessions = data["turns"], data["rounds"], data["sessions"]
    al = aligned_turns(turns)
    rt = round_table(rounds, al)
    ensure_output_dirs()
    out = printer("rq2")
    by_status, by_status_condition, unintended, perf_models = turn_performance(al, turns)
    out("5_3_1_outcomes_by_alignment", by_status)
    out("5_3_1_points_by_alignment_and_condition", by_status_condition)
    out("5_3_1_unintended_targets", unintended)
    out("5_3_1_models", perf_models, index=False)
    ratings, ratings_condition, rating_models = ingame_ratings(turns, al)
    out("5_3_2_ratings_by_alignment", ratings)
    out("5_3_2_rating_by_condition", ratings_condition)
    out("5_3_2_models", rating_models, index=False)
    correlations, per_participant = questionnaire(rt)
    out("5_3_3_participant_level_correlations", correlations, index=False)
    out("5_3_4_condition_comparison", condition_table(sessions, rt, al, turns), index=False)
    figure(per_participant, FIGURES_DIR / "rq2_participant_level.pdf")


if __name__ == "__main__":
    main()
