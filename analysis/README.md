# Analysis

Scripts that produce the tables and figures of the thesis results chapter.
They read an Excel export of the completed participant sessions, never the
live database, and are independent of the app (nothing here is imported by
`app.py`).

## Setup

```
pip install -r analysis/requirements.txt
```

Put the export at `analysis/data/study_export.xlsx` and the Prolific
demographic export at `analysis/data/prolific_export.csv`. Both contain
Prolific IDs, so `analysis/data/` is git-ignored; so is `analysis/output/`, which every
script regenerates.

## Samples

Defined in `common.py` and chosen with `--sample`:

| sample | sessions |
|---|---|
| `main` (default) | 32 participants: all completed sessions except the 3 second attempts |
| `attention` | `main` without participants who failed the mid-game attention check |
| `all` | all 35 completed sessions |

## Scripts

Run from the repository root:

| script | question |
|---|---|
| `python -m analysis.make_master_datasheet` | Shareable workbook of the 32-participant main sample: study info, codebook, participants, rounds, turns, boards; no Prolific IDs (participants coded P01-P32) |
| `python -m analysis.sample_overview` | Section 5.1: recruitment (Prolific statuses), participant characteristics, counterbalancing, durations, turn types and round endings |
| `python -m analysis.board_difficulty` | Were some boards easier or harder? Board composition, outcomes per board, Friedman tests within participants, and mixed models controlling for board |

Tables go to `analysis/output/tables/` (CSV) and figures to
`analysis/output/figures/` (PDF, ready for LaTeX).
