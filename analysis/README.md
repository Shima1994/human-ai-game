# Analysis

Scripts for the tables and figures in Chapter 5 of the thesis. They read an
Excel export of the completed sessions, not the live database. The app does not
use anything from this folder.

## Data

`master_datasheet.xlsx` contains the anonymised data of the 32 participants
(coded P01 to P32, without Prolific IDs). It has a sheet with information about
the study, a codebook for all columns, and one sheet each for participants,
rounds, turns and boards. `master_datasheet_README.md` describes the study
design, every variable and the license (CC BY 4.0).

## Setup

```
pip install -r analysis/requirements.txt
```

The scripts need the full export at `analysis/data/study_export.xlsx` and the
Prolific demographic export at `analysis/data/prolific_export.csv`. These two
files contain Prolific IDs and are not in the repository. The `analysis/output/`
folder is not in the repository either, because the scripts create it.

## Sample

All analyses use the 32 participants of the study (16 adaptive, 16 baseline):
all completed sessions except the second attempts of three participants who
restarted after a technical freeze (`common.py`). Alignment is analysed on the
328 turns with a completed selection.

## Scripts

Run from the repository root, for example `python -m analysis.rq1_alignment`.

| script | thesis section |
|---|---|
| `sample_overview` | 5.1: recruitment, participant characteristics, counterbalancing, durations, turn types and round endings |
| `board_difficulty` | 5.1.3: composition and outcomes of the four boards, Friedman tests within participants |
| `rq1_alignment` | 5.2.1-5.2.5: distribution of Jaccard alignment and by clue size, alignment over the session, direction of communication and condition, the AI's single-card clues, repair, predictability of the AI |
| `repair_evidence` | 5.2.4: replacement cards after a wrong neutral pick, cards marked after a skip |
| `explanations` | 5.2.6: word overlap and semantic similarity of the two partners' explanations |
| `rq2_performance_perception` | 5.3: alignment and turn performance, in-game ratings, end-of-round statements across participants, condition comparison |
| `rq3_abstraction` | 5.4: composition of the intended sets, alignment by composition, card-level model of word type and clue-giver |
| `additional_findings` | 5.5.2-5.5.3: the AI's own ratings compared with the participants', time within the turns, skips and bombs |
| `sensitivity` | 5.5.4: key results with the board and daily AI use as additional controls |
`embed_texts.py` computes the sentence embeddings for `explanations`
(all-MiniLM-L6-v2 via fastembed) in a separate process.

## Models

Linear mixed models have a random intercept per participant. If a model does
not converge with the default optimiser, it is fitted again with Powell's
method, and the model table shows which optimiser was used. Binary outcomes are
analysed with logistic GEE models clustered by participant. The conditions are
compared with Mann-Whitney tests (Holm correction), and associations at the
participant level with Spearman correlations.

Tables are saved to `analysis/output/tables/` as unrounded CSV files and
figures to `analysis/output/figures/` as PDF. On the first run, fastembed
downloads the sentence-embedding model.
