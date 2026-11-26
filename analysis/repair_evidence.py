"""Replacement cards after a wrong neutral pick and cards marked after a skip (Section 5.2.4)."""
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

from analysis.common import COLORS, COND, FIGURES_DIR, _list, ensure_output_dirs, gee_logit, load, printer, restrict  # noqa: E402

warnings.filterwarnings("ignore")
GUESSERS = [("ai", "AI guesses"), ("human", "Participant guesses")]


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else np.nan


def with_board_state(turns, rounds):
    """Adds the card roles of the round and the cards revealed before each turn."""
    roles = rounds.set_index(["session_id", "round_number"])
    out = []
    for (sid, rnd), g in turns.sort_values("turn_number").groupby(["session_id", "round_number"]):
        board = roles.loc[(sid, rnd)]
        targets, bombs, words = set(_list(board.target_words)), set(_list(board.bomb_words)), set(_list(board.all_board_words))
        revealed = set()
        for idx, row in g.iterrows():
            guessed = set(_list(row.guessed_cards))
            out.append({"idx": idx, "targets": targets, "bombs": bombs,
                        "hidden_after": words - revealed - guessed})
            revealed |= guessed
    return turns.join(pd.DataFrame(out).set_index("idx"))


def replacement_rows(t):
    """One row per replacement card."""
    rows = []
    for _, r in t[t.wrong_guess_replacement_count.fillna(0) > 0].iterrows():
        intended, guessed = set(_list(r.intended_cards)), set(_list(r.guessed_cards))
        missed = intended - guessed
        hidden = r.hidden_after
        for card in _list(r.wrong_guess_replacements):
            kind = ("intended" if card in missed else "other target" if card in r.targets and card in hidden
                    else "bomb" if card in r.bombs else "neutral")
            rows.append({"session_id": r.session_id, "condition": r.condition, "guesser": r.guesser,
                         "round_number": r.round_number, "turn_number": r.turn_number, "card": card, "kind": kind,
                         "hit": int(card in missed), "any_target": int(kind in ("intended", "other target")),
                         "chance": len(missed) / len(hidden) if hidden else np.nan,
                         "missed_intended": len(missed)})
    return pd.DataFrame(rows)


def repaired_turns(t):
    """Alignment of the turn before and after swapping wrong neutral picks for the replacements."""
    rows = []
    for _, r in t[(t.wrong_guess_replacement_count.fillna(0) > 0)
                  & (t.alignment_applicability == "observed_completed_selection")].iterrows():
        intended, guessed = _list(r.intended_cards), set(_list(r.guessed_cards))
        swapped = (guessed - set(_list(r.neutral_guesses))) | set(_list(r.wrong_guess_replacements))
        rows.append({"session_id": r.session_id, "condition": r.condition, "guesser": r.guesser,
                     "before": jaccard(intended, guessed), "after": jaccard(intended, swapped)})
    return pd.DataFrame(rows)


def replacement_tables(rep, fixed):
    cells = rep.groupby(["guesser", "condition"]).agg(
        replacements=("hit", "size"), intended=("hit", "mean"), any_target=("any_target", "mean"),
        chance=("chance", "mean")).reset_index()
    by_guesser = rep.groupby("guesser").agg(
        replacements=("hit", "size"), intended=("hit", "mean"), any_target=("any_target", "mean"),
        chance=("chance", "mean")).reset_index()
    kinds = pd.crosstab(rep.guesser, rep.kind)
    models = gee_logit(f"hit ~ C(guesser) + {COND} + missed_intended", rep,
                       "replacement is an intended card ~ guesser + condition (GEE logit)")
    models += gee_logit(f"hit ~ C(guesser) * {COND} + missed_intended", rep,
                        "replacement is an intended card ~ guesser x condition (GEE logit)")
    jac = fixed.groupby("guesser")[["before", "after"]].agg(["mean", "count"])
    jac_cond = fixed.groupby(["guesser", "condition"])[["before", "after"]].mean().reset_index()
    jtests = []
    for label, g in [("all", fixed)] + [(k, fixed[fixed.guesser == k]) for k, _ in GUESSERS]:
        p = g.groupby("session_id")[["before", "after"]].mean()
        jtests.append({"guesser": label, "turns": len(g), "before": g.before.mean(), "after": g.after.mean(),
                       "perfect_after": (g.after == 1).mean(), "wilcoxon_p": stats.wilcoxon(p.before, p.after).pvalue})
    return {"cells": cells, "by_guesser": by_guesser, "kinds": kinds, "models": pd.DataFrame(models),
            "jaccard": jac, "jaccard_by_condition": jac_cond, "jaccard_tests": pd.DataFrame(jtests)}


def skip_interpretations(t):
    rows = []
    for _, r in t[t.skip_interpreted_count.fillna(0) > 0].iterrows():
        intended, guessed = set(_list(r.intended_cards)), set(_list(r.guessed_cards))
        marked = set(_list(r.skip_interpreted_cards))
        missed = intended - guessed
        rows.append({"session_id": r.session_id, "condition": r.condition, "guesser": r.guesser, "action_type": r.action_type,
                     "marked": len(marked), "marked_intended": len(marked & missed),
                     "all_marked_intended": int(marked <= missed), "none_intended": int(not marked & missed),
                     "jaccard_with_marked": jaccard(intended, guessed | marked),
                     "chance": len(missed) / len(r.hidden_after) if r.hidden_after else np.nan})
    s = pd.DataFrame(rows)
    summary = s.groupby("guesser").agg(skips=("marked", "size"), cards_marked=("marked", "sum"),
                                       marked_intended=("marked_intended", "sum"),
                                       all_marked_intended=("all_marked_intended", "mean"),
                                       none_intended=("none_intended", "mean"),
                                       jaccard_with_marked=("jaccard_with_marked", "mean"),
                                       chance=("chance", "mean")).reset_index()
    summary["share_intended"] = summary.marked_intended / summary.cards_marked
    total = pd.DataFrame([{"guesser": "all", "skips": len(s), "cards_marked": s.marked.sum(),
                           "marked_intended": s.marked_intended.sum(), "all_marked_intended": s.all_marked_intended.mean(),
                           "none_intended": s.none_intended.mean(), "jaccard_with_marked": s.jaccard_with_marked.mean(),
                           "chance": s.chance.mean(), "share_intended": s.marked_intended.sum() / s.marked.sum()}])
    return s, pd.concat([summary, total], ignore_index=True)


def figure(rep, fixed, path):
    fig, axes = plt.subplots(1, 2, figsize=(8.5, 3.3))
    x = np.arange(len(GUESSERS))
    ax = axes[0]
    for j, cond in enumerate(["adaptive", "baseline"]):
        means, errs = [], []
        for k, _ in GUESSERS:
            p = rep[(rep.guesser == k) & (rep.condition == cond)].groupby("session_id")["hit"].mean()
            means.append(100 * p.mean())
            errs.append(100 * 1.96 * p.std(ddof=1) / np.sqrt(len(p)))
        ax.bar(x + (j - 0.5) * 0.36, means, 0.36, yerr=errs, capsize=3, color=COLORS[cond], label=cond.capitalize())
    for i, (k, _) in enumerate(GUESSERS):
        c = 100 * rep[rep.guesser == k]["chance"].mean()
        ax.plot([i - 0.4, i + 0.4], [c, c], color="black", lw=1, ls="dashed", label="Chance level" if i == 0 else None)
    ax.set_xticks(x)
    ax.set_xticklabels([g[1] for g in GUESSERS])
    ax.set_ylabel("Replacement cards that were intended (%)")
    ax.set_ylim(0, 100)
    ax.set_title("Replacement cards")
    ax.legend(frameon=False, fontsize=8)
    ax = axes[1]
    for j, (col, color, label) in enumerate([("before", "#9a9a9a", "Cards picked"), ("after", "#3b7d5c", "With replacement cards")]):
        means, errs = [], []
        for k, _ in GUESSERS:
            p = fixed[fixed.guesser == k].groupby("session_id")[col].mean()
            means.append(p.mean())
            errs.append(1.96 * p.std(ddof=1) / np.sqrt(len(p)))
        ax.bar(x + (j - 0.5) * 0.36, means, 0.36, yerr=errs, capsize=3, color=color, label=label)
    ax.set_xticks(x)
    ax.set_xticklabels([g[1] for g in GUESSERS])
    ax.set_ylabel("Mean Jaccard alignment")
    ax.set_ylim(0, 1)
    ax.set_title("Alignment of the same turns")
    ax.legend(frameon=False, fontsize=8)
    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    data = restrict(load())
    t = with_board_state(data["turns"], data["rounds"])
    rep, fixed = replacement_rows(t), repaired_turns(t)
    ensure_output_dirs()
    out = printer("repair_evidence")
    tables = replacement_tables(rep, fixed)
    _, tables["skip_interpretations"] = skip_interpretations(t)
    for name, frame in tables.items():
        out(name, frame)
    figure(rep, fixed, FIGURES_DIR / "rq1_replacement_cards.pdf")


if __name__ == "__main__":
    main()
