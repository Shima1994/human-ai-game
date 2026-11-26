"""Key results with the board and daily AI use as additional controls (Section 5.5.4)."""
import warnings

import pandas as pd

from analysis.common import COND, TABLES_DIR, _list, aligned_turns, ensure_output_dirs, fit_mixed, gee_logit, load, restrict
from analysis.explanations import explanation_pairs, semantic_pairs
from analysis.rq3_abstraction import cards, with_composition

warnings.filterwarnings("ignore")


def _mixed(formula, data, term):
    return fit_mixed(formula, data)[0].pvalues[term]


def _gee(formula, data, term):
    return next(row["p"] for row in gee_logit(formula, data, "") if row["term"] == term)


def _attach(frame, data):
    """Add the board and daily AI use to a table with session_id and round_number."""
    f = frame.copy()
    s = data["sessions"].set_index("session_id")
    f["daily_ai"] = f["session_id"].map(s["ai_experience"].eq("Daily").astype(int))
    board = data["rounds"].assign(round_number=lambda r: r["round_number"].astype(int)) \
        .set_index(["session_id", "round_number"])["board_template_id"]
    f["board"] = [board.get((sid, int(rn))) for sid, rn in zip(f["session_id"], f["round_number"])]
    return f


def key_results(al, overlap, similarity, c, guess_turns, extra):
    add = f" + {extra}" if extra else ""
    ai = al[al.clue_giver == "ai"]
    return {
        "Jaccard: adaptive vs baseline": _mixed(f"jac ~ adaptive + session_turn + human_clue{add}", al, "adaptive"),
        "Jaccard: change over the session": _mixed(f"jac ~ adaptive + session_turn + human_clue{add}", al, "session_turn"),
        "Jaccard: AI clues, adaptive vs baseline": _mixed(f"jac ~ adaptive + session_turn{add}", ai, "adaptive"),
        "Jaccard: participant vs AI clues": _mixed(f"jac ~ adaptive + session_turn + human_clue{add}", al, "human_clue"),
        "Jaccard: participant vs AI clues, same clue size":
            _mixed(f"jac ~ adaptive + session_turn + human_clue + clue_size{add}", al, "human_clue"),
        "Turn points ~ Jaccard": _mixed(f"points ~ jac + clue_size + human_clue + session_turn{add}", al, "jac"),
        "Explanation overlap: adaptive vs baseline": _mixed(
            f"human_words_in_ai ~ {COND} + C(clue_giver) + round_number{add}", overlap, f"{COND}[T.adaptive]"),
        "Explanation similarity: adaptive vs baseline": _mixed(
            f"semantic ~ {COND} + C(clue_giver) + round_number{add}", similarity, f"{COND}[T.adaptive]"),
        "Word type x clue-giver (card found)": _gee(
            f"found ~ C(word_type, Treatment('concrete')) * C(clue_giver) + clue_size + {COND}{add}", c,
            "C(word_type, Treatment('concrete'))[T.abstract]:C(clue_giver)[T.human]"),
        "Bomb picked: participant vs AI guesser": _gee(f"bomb_pick ~ C(guesser) + {COND}{add}", guess_turns,
                                                       "C(guesser)[T.human]"),
    }


def main():
    data = restrict(load())
    turns = data["turns"]
    al = _attach(aligned_turns(turns).assign(points=lambda a: pd.to_numeric(a["turn_points"], errors="coerce")), data)
    pairs = explanation_pairs(turns, data["rounds"])
    overlap = _attach(pairs.dropna(subset=["human_words_in_ai"]), data)
    similarity = _attach(semantic_pairs(pairs, turns, data["rounds"]), data)
    c = _attach(cards(with_composition(al)), data)
    g = turns[~(turns["guesser"].eq("ai") & turns["action_type"].eq("timeout"))].copy()
    g["round_number"] = g["round_number"].astype(int)
    g["bomb_pick"] = g["bomb_guesses"].map(lambda v: int(len(_list(v)) > 0))
    g = _attach(g, data)
    table = {}
    for name, extra in [("Main", ""), ("+ Board", "C(board)"), ("+ Daily AI use", "daily_ai")]:
        table[name] = key_results(al, overlap, similarity, c, g, extra)
    out = pd.DataFrame(table)
    ensure_output_dirs()
    out.to_csv(TABLES_DIR / "sensitivity.csv")
    pd.set_option("display.width", 220)
    print(out.round(4).to_string())


if __name__ == "__main__":
    main()
