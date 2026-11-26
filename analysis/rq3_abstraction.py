"""RQ3: abstract and concrete cards (Section 5.4)."""
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from analysis.common import COND, FIGURES_DIR, _list, aligned_turns, ensure_output_dirs, gee_logit, load, printer, restrict  # noqa: E402

warnings.filterwarnings("ignore")


def composition(types):
    if not types:
        return None
    if all(t == "concrete" for t in types):
        return "concrete"
    if all(t == "abstract" for t in types):
        return "abstract"
    return "mixed"


def with_composition(al):
    al = al.copy()
    al["types"] = al["intended_word_types"].map(_list)
    al["composition"] = al["types"].map(composition)
    return al[al["composition"].notna()]


# 5.4.1
def composition_tables(al):
    by_giver = pd.crosstab(al["composition"], al["clue_giver"], margins=True, margins_name="total")
    by_condition = pd.crosstab(al["composition"], al["condition"], margins=True, margins_name="total")
    by_size = pd.crosstab(al["clue_size"], al["composition"], margins=True, margins_name="total")
    return by_giver, by_condition, by_size


# 5.4.2
def alignment_by_composition(al):
    size = al.assign(clue_size=al.clue_size.clip(upper=3))
    by_size = size.pivot_table(index="clue_size", columns="composition", values="jac", aggfunc=["mean", "count"])
    overall = al.groupby("composition")["jac"].agg(["mean", "count"])
    return overall, by_size


# 5.4.3
def cards(al):
    rows = []
    for _, r in al.iterrows():
        guessed = set(_list(r["guessed_cards"]))
        for card, kind in zip(_list(r["intended_cards"]), r["types"]):
            rows.append({"session_id": r["session_id"], "condition": r["condition"], "clue_giver": r["clue_giver"],
                         "clue_size": r["clue_size"], "round_number": r["round_number"], "word_type": kind,
                         "found": int(card in guessed)})
    return pd.DataFrame(rows)


def card_level(c):
    rate = c.pivot_table(index="word_type", columns="clue_giver", values="found", aggfunc=["mean", "count"])
    models = pd.DataFrame(
        gee_logit(f"found ~ C(word_type, Treatment('concrete')) * C(clue_giver) + clue_size + {COND}", c,
                  "intended card found: word type x clue-giver (GEE logit)")
        + gee_logit("found ~ C(word_type, Treatment('concrete')) + clue_size + C(clue_giver) + round_number", c,
                    "intended card found: word type without the interaction (GEE logit)"))
    return rate, models


# 5.4.4
def difficulty(al, turns):
    t = turns.copy()
    t["types"] = t["intended_word_types"].map(_list)
    t["composition"] = t["types"].map(composition)
    t["clue_size"] = pd.to_numeric(t["clue_number"], errors="coerce")
    t["skip_or_timeout"] = t["action_type"].isin(["partial_skip", "full_skip", "timeout", "partial_timeout"]).astype(int)
    # a participant clue-giver timeout has no submitted clue
    no_clue = t["clue_giver"].eq("human") & t["action_type"].eq("timeout")
    t = t[t["composition"].notna() & ~no_clue]
    skip = t.pivot_table(index="clue_size", columns="composition", values="skip_or_timeout", aggfunc=["mean", "count"])
    pts = al.assign(points=pd.to_numeric(al["turn_points"], errors="coerce")).pivot_table(
        index="clue_size", columns="composition", values="points", aggfunc="mean")
    wrong = []
    for col, label in [("neutral_guess_word_types", "neutral"), ("bomb_guess_word_types", "bomb")]:
        for kind in ["concrete", "abstract"]:
            wrong.append({"wrong card": label, "word_type": kind,
                          "selected": int(turns[col].map(lambda v: sum(x == kind for x in _list(v))).sum())})
    return skip, pts, pd.DataFrame(wrong)


def bombs_picked(turns):
    rows = [{"guesser": r["guesser"], "card": card, "word_type": kind}
            for _, r in turns.iterrows()
            for card, kind in zip(_list(r["bomb_guesses"]), _list(r["bomb_guess_word_types"]))]
    b = pd.DataFrame(rows)
    by_guesser = pd.crosstab(b["guesser"], b["word_type"], margins=True, margins_name="total")
    by_card = b.groupby(["card", "word_type"]).size().rename("picked").sort_values(ascending=False).reset_index()
    return by_guesser, by_card


def figure_cards(c, path):
    c = c.assign(guesser=c.clue_giver.map({"human": "AI guessing", "ai": "Participant guessing"}))
    share = c.groupby(["guesser", "word_type"])["found"].mean()
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    for wt, color, mk in [("concrete", "#2f6f8f", "o"), ("abstract", "#c08a2e", "s")]:
        ax.plot([0, 1], [share[(g, wt)] * 100 for g in ["AI guessing", "Participant guessing"]],
                marker=mk, color=color, label=wt.capitalize())
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["AI guesses a\nparticipant clue", "Participant guesses\nan AI clue"])
    ax.set_xlim(-0.3, 1.3)
    ax.set_ylim(40, 90)
    ax.set_ylabel("Intended cards found (%)")
    ax.legend(frameon=False, title="Intended card")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    data = restrict(load())
    turns = data["turns"]
    al = with_composition(aligned_turns(turns))
    ensure_output_dirs()
    out = printer("rq3")
    by_giver, by_condition, by_size = composition_tables(al)
    out("5_4_1_composition_by_clue_giver", by_giver)
    out("5_4_1_composition_by_condition", by_condition)
    out("5_4_1_composition_by_size", by_size)
    overall, by_size = alignment_by_composition(al)
    out("5_4_2_alignment_by_composition", overall)
    out("5_4_2_alignment_by_composition_and_size", by_size)
    c = cards(al)
    rate, models = card_level(c)
    out("5_4_3_cards_found", rate)
    out("5_4_3_models", models, index=False)
    skip, pts, wrong = difficulty(al, turns)
    out("5_4_4_skip_or_timeout_by_composition", skip)
    out("5_4_4_points_by_composition", pts)
    out("5_4_4_wrong_selections", wrong, index=False)
    bombs_by_guesser, bombs_by_card = bombs_picked(turns)
    out("5_4_4_bombs_by_guesser", bombs_by_guesser)
    out("5_4_4_bombs_by_card", bombs_by_card, index=False)
    figure_cards(c, FIGURES_DIR / "rq3_cards_found.pdf")


if __name__ == "__main__":
    main()
