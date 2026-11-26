"""Word overlap and semantic similarity of the two explanations of a turn (Section 5.2.6).
Similarity uses all-MiniLM-L6-v2 sentence embeddings; as a chance level, each participant text
is compared with the AI texts of the other turns in the same role."""
import json
import re
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS  # noqa: E402

from analysis.common import (COLORS, COND, FIGURE_STYLE, FIGURES_DIR, GREY, INK, MARKERS, _list, aligned_turns,  # noqa: E402
                             ensure_output_dirs, load, mixed, printer, restrict)

warnings.filterwarnings("ignore")
PAIRS = {
    "human": ("human_explanation_sanitized", "guess_rationale"),  # clue-giver text, guesser text
    "ai": ("ai_clue_reasoning", "guess_rationale"),
}
# Words about the game itself rather than about the link
TASK_WORDS = {"word", "clue", "card", "target", "guess", "link", "linked", "linking", "relate", "related",
              "relation", "associate", "associated", "association", "connect", "connected", "connection",
              "thing", "pick", "picked", "choose", "chose", "mean", "meant", "think", "like", "also"}


def _norm(word):
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def content_words(text, exclude=()):
    words = [w for w in re.findall(r"[a-z]+", str(text or "").lower()) if len(w) > 2 and w not in ENGLISH_STOP_WORDS]
    return {w for w in {_norm(w) for w in words} if w not in TASK_WORDS and w not in exclude}


def word_count(text):
    return len(re.findall(r"[A-Za-z']+", str(text or "")))


def explanation_pairs(turns, rounds):
    board = {(r["session_id"], str(r["round_number"])): {_norm(w.lower()) for w in _list(r["all_board_words"])}
             for _, r in rounds.iterrows()}
    rows = []
    for _, t in turns.iterrows():
        giver = t["clue_giver"]
        giver_col, guesser_col = PAIRS[giver]
        giver_text, guesser_text = str(t.get(giver_col) or "").strip(), str(t.get(guesser_col) or "").strip()
        if giver == "human" and str(t.get("human_explanation_is_valid")).lower() not in ("true", "1"):
            continue
        if not giver_text or not guesser_text or giver_text == "nan" or guesser_text == "nan":
            continue
        exclude = board.get((t["session_id"], str(t["round_number"])), set()) | {_norm(str(t["clue"]).lower())}
        g, h = content_words(giver_text, exclude), content_words(guesser_text, exclude)
        human_set = g if giver == "human" else h
        shared = g & h
        rows.append({
            "session_id": t["session_id"], "condition": t["condition"], "clue_giver": giver,
            "round_number": int(t["round_number"]), "turn_number": t["turn_number"],
            "human_words": word_count(giver_text if giver == "human" else guesser_text),
            "ai_words": word_count(guesser_text if giver == "human" else giver_text),
            "shared": len(shared),
            # share of the participant's content words that the AI also used;
            # unlike a Jaccard index it is not pulled down by the AI's longer texts
            "human_words_in_ai": len(shared) / len(human_set) if human_set else np.nan,
            "human_text": giver_text if giver == "human" else guesser_text,
            "ai_text": guesser_text if giver == "human" else giver_text,
        })
    return pd.DataFrame(rows)


# word overlap
def word_overlap(ex):
    lengths = ex.groupby(["clue_giver", "condition"])[["human_words", "ai_words"]].median()
    lengths["pairs"] = ex.groupby(["clue_giver", "condition"]).size()
    ex = ex.assign(any_shared=(ex["shared"] > 0).astype(int))
    cells = ex.groupby(["clue_giver", "condition"])[["human_words_in_ai", "any_shared"]].mean()
    ok = ex.dropna(subset=["human_words_in_ai"])
    models = mixed(f"human_words_in_ai ~ {COND} + C(clue_giver) + round_number", ok, "word overlap ~ condition")
    return lengths, cells, pd.DataFrame(models)


# semantic similarity
def _mask(text, words):
    for w in sorted(words, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(w)}(s|es)?\b", " ", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip()


def _encode(texts):
    # the embeddings are computed in a separate process (see embed_texts.py)
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "texts.json", Path(tmp) / "emb.npy"
        src.write_text(json.dumps(texts), encoding="utf-8")
        subprocess.run([sys.executable, "-m", "analysis.embed_texts", str(src), str(dst)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return np.load(dst)


def semantic_pairs(ex, turns, rounds):
    board = {(r["session_id"], int(r["round_number"])): _list(r["all_board_words"]) for _, r in rounds.iterrows()}
    clue = turns.set_index(["session_id", "round_number", "turn_number"])["clue"]
    ex = ex.copy()
    ex["human_masked"] = [_mask(r.human_text, board.get((r.session_id, r.round_number), []) +
                                [str(clue.get((r.session_id, r.round_number, r.turn_number), ""))]) for r in ex.itertuples()]
    ex["ai_masked"] = [_mask(r.ai_text, board.get((r.session_id, r.round_number), []) +
                             [str(clue.get((r.session_id, r.round_number, r.turn_number), ""))]) for r in ex.itertuples()]
    ex = ex[(ex.human_masked.str.len() > 0) & (ex.ai_masked.str.len() > 0)].reset_index(drop=True)
    eh, ea = _encode(ex.human_masked.tolist()), _encode(ex.ai_masked.tolist())
    ex["semantic"] = (eh * ea).sum(axis=1)
    sims = eh @ ea.T
    ex["semantic_chance"] = [sims[i, (ex.clue_giver == r.clue_giver).values & (np.arange(len(ex)) != i)].mean()
                             for i, r in ex.iterrows()]
    return ex


def semantic_analysis(ex, al):
    cells = ex.pivot_table(index="clue_giver", columns="condition", values=["semantic", "semantic_chance"],
                           aggfunc="mean")
    pm = ex.groupby(["session_id", "condition"])[["semantic", "semantic_chance"]].mean().reset_index()
    w = stats.wilcoxon(pm["semantic"], pm["semantic_chance"])
    above_chance = pd.Series({"participants": len(pm), "matched_mean": pm["semantic"].mean(),
                              "chance_mean": pm["semantic_chance"].mean(), "wilcoxon_p": w.pvalue})
    by_condition = pm.groupby("condition")["semantic"].agg(["mean", "std", "count"])
    models = mixed(f"semantic ~ {COND} + C(clue_giver) + round_number", ex, "semantic similarity ~ condition")
    both = ex.merge(al[["session_id", "round_number", "turn_number", "jac"]], on=["session_id", "round_number", "turn_number"])
    rho_overlap = stats.spearmanr(ex["semantic"], ex["human_words_in_ai"], nan_policy="omit")
    rho_jac = stats.spearmanr(both["semantic"], both["jac"])
    corr = pd.DataFrame({"with word overlap": {"rho": rho_overlap[0], "p": rho_overlap[1], "n": len(ex)},
                         "with card Jaccard": {"rho": rho_jac[0], "p": rho_jac[1], "n": len(both)}}).T
    return cells, above_chance, by_condition, pd.DataFrame(models), corr, pm


# figures
def figure_by_role(ex, path):
    fig, axes = plt.subplots(1, 2, figsize=(8.5, 3.2))
    groups = [("human", "Participant clue"), ("ai", "AI clue")]
    x = np.arange(len(groups))
    for k, (measure, title, ylabel) in enumerate([
            ("human_words_in_ai", "Word overlap", "Share of participant words in AI text"),
            ("semantic", "Semantic similarity", "Cosine similarity")]):
        ax = axes[k]
        for j, cond in enumerate(["adaptive", "baseline"]):
            means, errs = [], []
            for giver, _ in groups:
                p = ex[(ex.clue_giver == giver) & (ex.condition == cond)].groupby("session_id")[measure].mean()
                means.append(p.mean())
                errs.append(1.96 * p.std(ddof=1) / np.sqrt(len(p)))
            ax.bar(x + (j - 0.5) * 0.36, means, 0.36, yerr=errs, capsize=3, color=COLORS[cond], label=cond.capitalize())
        if measure == "semantic":
            for i, (giver, _) in enumerate(groups):
                c = ex[ex.clue_giver == giver]["semantic_chance"].mean()
                ax.plot([i - 0.4, i + 0.4], [c, c], color="black", lw=1, ls="dashed", label="Chance level" if i == 0 else None)
        ax.set_xticks(x)
        ax.set_xticklabels([g[1] for g in groups])
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.spines[["top", "right"]].set_visible(False)
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False, fontsize=9)
    fig.tight_layout(rect=[0, 0, 1, 0.9])
    fig.savefig(path)
    plt.close(fig)


def figure_by_condition(pm, path):
    with plt.rc_context({**FIGURE_STYLE, "axes.labelcolor": INK}):
        fig, ax = plt.subplots(figsize=(3.6, 3.4))
        ax.grid(axis="y", color="#e6e6e6", lw=0.6)
        ax.set_axisbelow(True)
        rng = np.random.default_rng(1)
        for i, cond in enumerate(["adaptive", "baseline"]):
            v = pm[pm.condition == cond].semantic.values
            ax.scatter(np.full(len(v), i) + rng.uniform(-.13, .13, len(v)), v, s=16, marker=MARKERS[cond],
                       color=COLORS[cond], alpha=.45, lw=0)
            mean, se = v.mean(), v.std(ddof=1) / np.sqrt(len(v))
            ax.errorbar(i + 0.27, mean, yerr=1.96 * se, fmt=MARKERS[cond], ms=7, color=COLORS[cond], capsize=3, lw=2,
                        mec="white", mew=0.8)
            ax.text(i + 0.36, mean, f"{mean:.2f}", va="center", fontsize=9, color=INK)
        chance = pm.semantic_chance.mean()
        ax.axhline(chance, color=GREY, lw=1, ls="dashed")
        ax.text(1.55, chance + 0.008, "chance", color=GREY, fontsize=8, ha="right")
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["Adaptive", "Baseline"])
        ax.set_xlim(-0.45, 1.6)
        ax.set_ylim(0, 0.4)
        ax.set_ylabel("Cosine similarity of explanations")
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout()
        fig.savefig(path, dpi=200)
    plt.close(fig)


def main():
    data = restrict(load())
    turns, rounds = data["turns"], data["rounds"]
    al = aligned_turns(turns)
    ensure_output_dirs()
    out = printer("explanations")
    ex = explanation_pairs(turns, rounds)
    lengths, cells, models = word_overlap(ex)
    out("word_counts", lengths)
    out("word_overlap", cells)
    out("word_overlap_model", models, index=False)
    ex = semantic_pairs(ex, turns, rounds)
    sem_cells, above, by_condition, sem_models, corr, pm = semantic_analysis(ex, al)
    out("semantic_cells", sem_cells)
    out("semantic_above_chance", above.to_frame("value"))
    out("semantic_by_condition", by_condition)
    out("semantic_model", sem_models, index=False)
    out("semantic_correlations", corr)
    figure_by_role(ex, FIGURES_DIR / "rq1_explanation_similarity.pdf")
    figure_by_condition(pm, FIGURES_DIR / "rq1_similarity_by_condition.pdf")


if __name__ == "__main__":
    main()
