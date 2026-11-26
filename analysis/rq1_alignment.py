"""RQ1: how alignment developed over the session, by direction of communication and condition (Sections 5.2.1 to 5.2.5)."""
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from analysis.common import (COLORS, COND, FIGURE_STYLE, FIGURES_DIR, INK, MARKERS, _list, aligned_turns,  # noqa: E402
                             compare_conditions, ensure_output_dirs, fit_mixed, gee_logit, load, mixed, printer, restrict)

warnings.filterwarnings("ignore")


def _summary(j):
    return pd.Series({"turns": len(j), "mean": j.mean(), "sd": j.std(), "median": j.median(),
                      "perfect": (j == 1).mean(), "partial": ((j > 0) & (j < 1)).mean(), "none": (j == 0).mean()})


# 5.2.1
def distribution(al):
    by_condition = pd.concat({"all": _summary(al.jac)} | {c: _summary(g.jac) for c, g in al.groupby("condition")}, axis=1).T
    size = al.assign(intended_cards=al.clue_size.clip(upper=3).map({1: "1", 2: "2", 3: "3-4"}))
    by_size = size.groupby("intended_cards")["jac"].apply(_summary).unstack()
    return by_condition, by_size


# 5.2.2
def session_trajectory(al):
    by_turn = al.pivot_table(index="session_turn", columns="condition", values="jac", aggfunc=["mean", "count"])
    per_participant = al.groupby("session_id").size().describe()
    a = al.assign(st_c=al.session_turn - al.session_turn.mean())
    rows = []
    rows += mixed("jac ~ adaptive + session_turn + human_clue", a, "alignment over the session")
    rows += mixed("jac ~ adaptive * st_c + human_clue", a, "condition x position in the session (centred)")
    rows += mixed("jac ~ adaptive + session_turn + human_clue + clue_size", a, "alignment over the session + clue size")
    return by_turn, per_participant, pd.DataFrame(rows)


# 5.2.3
def role_direction(al, turns):
    cells = al.groupby(["clue_giver", "condition"])["jac"].agg(["mean", "std", "count"])
    pm = {who: compare_conditions(al[al.clue_giver == who].groupby(["session_id", "condition"])["jac"].mean().reset_index())
          for who in ["ai", "human"]}
    pm["overall"] = compare_conditions(al.groupby(["session_id", "condition"])["jac"].mean().reset_index())
    comparisons = pd.DataFrame(pm).T
    by_size_giver = al.pivot_table(index="clue_size", columns="clue_giver", values="jac", aggfunc=["mean", "count"])
    ai = al[al.clue_giver == "ai"]
    ai_by_size = ai.pivot_table(index="clue_size", columns="condition", values="jac", aggfunc=["mean", "count"])
    rows = []
    rows += mixed("jac ~ adaptive * human_clue + session_turn", al, "condition x direction of communication")
    rows += mixed("jac ~ adaptive + session_turn + human_clue + clue_size", al, "participant vs AI clues, same clue size")
    rows += mixed("jac ~ adaptive + session_turn", ai, "AI clues: condition")
    rows += mixed("jac ~ adaptive + session_turn + clue_size", ai, "AI clues: condition + clue size")

    # did the AI give more single-card clues in the adaptive condition?
    # (a participant clue-giver timeout has no submitted clue)
    no_clue = turns["clue_giver"].eq("human") & turns["action_type"].eq("timeout")
    clues = turns[turns["clue_number"].notna() & ~no_clue].copy()
    clues["round_number"] = pd.to_numeric(clues["round_number"]).astype(int)
    clues["turn_number"] = pd.to_numeric(clues["turn_number"])
    clues = clues.sort_values(["session_id", "round_number", "turn_number"])
    clues["clue_order"] = clues.groupby("session_id").cumcount() + 1
    clues["single"] = (pd.to_numeric(clues["clue_number"]) == 1).astype(int)
    clues["turn_in_round"] = clues["turn_number"]
    size = clues.groupby(["clue_giver", "condition"]).agg(clues=("single", "size"), single_card_share=("single", "mean"))
    ai_clues = clues[clues.clue_giver == "ai"]
    single_by_turn = ai_clues.pivot_table(index="turn_in_round", columns="condition", values="single",
                                          aggfunc=["mean", "count"])
    rows += gee_logit(f"single ~ {COND}", ai_clues, "AI single-card clue (GEE logit)")
    rows += gee_logit(f"single ~ {COND} + clue_order", ai_clues, "AI single-card clue, order of clues controlled (GEE logit)")
    return cells, comparisons, by_size_giver, ai_by_size, size, single_by_turn, pd.DataFrame(rows)


# 5.2.4
def repair(turns):
    t = turns.copy()
    for c in ["repair_required", "repair_attempt", "repair_success", "repair_same_targets_retried"]:
        t[c] = t[c].astype(str).str.lower().eq("true")
    t["jac"] = pd.to_numeric(t["jaccard_alignment"], errors="coerce")
    t["applicable"] = t["alignment_applicability"] == "observed_completed_selection"
    summary = t.groupby(["clue_giver", "condition"]).agg(
        turns=("repair_required", "size"), skips_needing_repair=("repair_required", "sum"),
        repair_attempts=("repair_attempt", "sum"), repairs_successful=("repair_success", "sum"),
        same_targets_retried=("repair_same_targets_retried", "sum")).reset_index()
    jac = pd.DataFrame({
        "repair attempts": t[t.repair_attempt & t.applicable].groupby("condition")["jac"].agg(["mean", "count"]).stack(),
        "other turns": t[~t.repair_attempt & t.applicable].groupby("condition")["jac"].agg(["mean", "count"]).stack(),
    })
    return summary, jac


# 5.2.5
def predictability(al):
    h = al[al.clue_giver == "human"].copy()
    rows = []
    for _, r in h.iterrows():
        exp, guess, intended = set(_list(r.expected_guess_cards)), set(_list(r.guessed_cards)), set(_list(r.intended_cards))
        union = exp | guess
        rows.append({"session_id": r.session_id, "condition": r.condition, "adaptive": r.adaptive,
                     "session_turn": r.session_turn,
                     "prediction_jaccard": len(exp & guess) / len(union) if union else np.nan,
                     "prediction_exact": exp == guess, "expected_equals_intended": exp == intended})
    p = pd.DataFrame(rows)
    summary = p.groupby("condition").agg(turns=("prediction_jaccard", "size"),
                                         prediction_jaccard=("prediction_jaccard", "mean"),
                                         exact_prediction=("prediction_exact", "mean"),
                                         expected_equals_intended=("expected_equals_intended", "mean"))
    pm = p.groupby(["session_id", "condition"])["prediction_jaccard"].mean().reset_index()
    comp = pd.Series(compare_conditions(pm, "prediction_jaccard")).to_frame("value")
    models = mixed("prediction_jaccard ~ adaptive + session_turn", p, "prediction over the session")
    models += mixed("prediction_jaccard ~ adaptive * session_turn", p, "prediction: condition x position in the session")
    return summary, comp, pd.DataFrame(models)


# figures
def figure_session(al, path):
    m, _ = fit_mixed("jac ~ adaptive * session_turn + human_clue", al)
    share_h = al.human_clue.mean()
    x = np.arange(1, 11)
    with plt.rc_context({**FIGURE_STYLE, "axes.labelcolor": INK}):
        fig, ax = plt.subplots(figsize=(6.2, 3.4))
        ax.grid(axis="y", color="#e6e6e6", lw=0.6)
        ax.set_axisbelow(True)
        for cond, off in [("adaptive", -0.09), ("baseline", 0.09)]:
            g = al[(al.condition == cond) & (al.session_turn <= 10)].groupby("session_turn")["jac"].mean()
            ax.plot(g.index + off, g.values, MARKERS[cond], ms=5, color=COLORS[cond], alpha=0.55, mec="white", mew=0.6)
            k = 1 if cond == "adaptive" else 0
            p = m.params
            fit = p["Intercept"] + p["adaptive"] * k + (p["session_turn"] + p["adaptive:session_turn"] * k) * x + p["human_clue"] * share_h
            ax.plot(x, fit, color=COLORS[cond], lw=2)
            ax.plot([], [], marker=MARKERS[cond], color=COLORS[cond], lw=2, label=cond.capitalize())
        ax.set_xlim(0.5, 10.5)
        ax.set_xticks(x)
        ax.set_ylim(0, 1)
        ax.set_xlabel("Turn in the session (completed selections, round 1 to round 4)")
        ax.set_ylabel("Jaccard alignment")
        ax.legend(frameon=False, loc="lower left", fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout()
        fig.savefig(path, dpi=200)
    plt.close(fig)


def figure_single_clues(single_by_turn, path):
    mean = single_by_turn["mean"]
    fig, ax = plt.subplots(figsize=(4.2, 3))
    for cond in ["adaptive", "baseline"]:
        s = mean[cond].loc[[i for i in mean.index if i <= 3]]
        ax.plot(s.index, s.values * 100, marker="o", color=COLORS[cond], label=cond.capitalize())
    ax.set_xlabel("Turn in round")
    ax.set_ylabel("AI single-card clues (%)")
    ax.set_xticks([1, 2, 3])
    ax.set_ylim(0, 100)
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    data = restrict(load())
    turns = data["turns"]
    al = aligned_turns(turns)
    ensure_output_dirs()
    out = printer("rq1")
    print(f"participants {al.session_id.nunique()}, turns with a completed selection {len(al)}")
    by_condition, by_size = distribution(al)
    out("5_2_1_distribution", by_condition)
    out("5_2_1_by_clue_size", by_size)
    by_turn, per_participant, trajectory = session_trajectory(al)
    out("5_2_2_by_session_turn", by_turn)
    out("5_2_2_turns_per_participant", per_participant.to_frame("value"))
    out("5_2_2_models", trajectory, index=False)
    cells, comparisons, by_size_giver, ai_by_size, size, single_by_turn, models = role_direction(al, turns)
    out("5_2_3_cells", cells)
    out("5_2_3_participant_level", comparisons)
    out("5_2_3_by_clue_size_and_clue_giver", by_size_giver)
    out("5_2_3_ai_clues_by_size", ai_by_size)
    out("5_2_3_clue_size", size)
    out("5_2_3_ai_single_clues_by_turn", single_by_turn)
    out("5_2_3_models", models, index=False)
    rep_summary, rep_jac = repair(turns)
    out("5_2_4_repair", rep_summary, index=False)
    out("5_2_4_repair_jaccard", rep_jac)
    pred, pred_comp, pred_models = predictability(al)
    out("5_2_5_prediction", pred)
    out("5_2_5_prediction_comparison", pred_comp)
    out("5_2_5_prediction_models", pred_models, index=False)
    figure_session(al, FIGURES_DIR / "rq1_session_trajectory.pdf")
    figure_single_clues(single_by_turn, FIGURES_DIR / "rq1_ai_single_card_clues.pdf")


if __name__ == "__main__":
    main()
