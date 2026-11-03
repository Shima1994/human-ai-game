"""Build the shareable master datasheet of the main sample (32 participants).

One Excel workbook with the study metadata, a codebook of every column, and
one sheet per level of analysis (participants, rounds, turns, boards).
Prolific IDs, session ids, browser details, the completion code, raw model
responses and internal timestamps are removed; each participant is
identified only by a code P01-P32 (in order of participation).

    python -m analysis.make_master_datasheet

Writes analysis/output/master_datasheet.xlsx.
"""
import json

import pandas as pd

from analysis.common import OUTPUT_DIR, ensure_output_dirs, load, restrict

OUT_FILE = OUTPUT_DIR / "master_datasheet.xlsx"
REPLACEMENT_DATE = "2026-10-31"  # the 3 replacements were the only sessions that day

STUDY_INFO = [
    ("Study", "Human-AI cooperative word association game (Codenames-like): development of intersubjectivity through communicative repair"),
    ("Researcher", "Shima Ghasempour Ardestani, University of Duisburg-Essen (Master's thesis)"),
    ("Platform", "Prolific; browser-based web app (Streamlit). All participants used a desktop computer."),
    ("Data collection", "29-31 October 2026"),
    ("Sample", "32 participants (16 adaptive, 16 baseline). 3 further sessions were excluded because the participant restarted the game and had already seen part of the boards; their counterbalancing cells were refilled by 3 replacement participants (replacement_participant = True)."),
    ("Design", "2 conditions (adaptive, baseline; between participants) x 2 starting roles (participant gives the first clues or the AI does) x 4 board orders (balanced Latin square, Williams design) = 16 cells, each filled by exactly 2 participants."),
    ("Conditions", "Both conditions give the AI the game facts of earlier turns and rounds (clues, numbers, guessed cards, correct and incorrect cards, outcomes). Adaptive: the AI additionally receives the intended cards, expected guesses, skip interpretations, the participant's explanations, guess rationales and round reflections, and a summary of the teammate's communication across the game; the AI's explanations and round reflections are shown to the participant. Baseline: none of this additional information is given to the AI, and the AI's explanations and round reflections are recorded but not shown to the participant."),
    ("Game", "4 rounds; each round uses one 16-card board (5 targets, 9 neutral, 2 bombs). Roles alternate every round. Per round: up to 3 completed turns plus up to 2 skips. A round ends early when all 5 targets are found (a star), when a bomb is guessed, or when both skips are used and the final 30-second guess window runs out (timeout_loss)."),
    ("Scoring", "+2 points for a guessed card the clue-giver intended, +1 for another target card, 0 for neutral or bomb. Maximum 40 points over 4 rounds. Medals: bronze >= 10, silver >= 20, gold >= 30. Bonus: GBP 1 per star (GBP 5 for 4 stars)."),
    ("Timers", "Participant as clue-giver: 120 s (+30 s extra once per turn). Participant as guesser: 90 s."),
    ("Attention checks", "1) profile page: select 'A few times a month'; 2) among the round-2 questions: select 2. No participant failed both."),
    ("AI model", "OpenAI gpt-5.4-2026-03-05 for clues, guesses and reflections (temperature 0.55 for clues, 0.2 for guesses)."),
    ("Anonymisation", "No Prolific IDs or other direct identifiers. Free-text answers are reproduced as written."),
]

PARTICIPANT_COLUMNS = {
    "participant_code": "Anonymous participant code (P01-P32, in order of participation).",
    "condition": "adaptive or baseline (see Study info).",
    "starting_role": "Role in round 1: human_clue = participant gives clues, ai_clue = AI gives clues. Roles alternate every round.",
    "board_order": "Order in which the four boards were played (Williams design).",
    "counterbalancing_cell": "Counterbalancing cell 0-15 (condition x starting role x board order).",
    "replacement_participant": "True for the 3 participants who refilled the cells of the excluded second attempts.",
    "study_date": "Date of participation (UTC).",
    "age_group": "18-24, 25-34, 35-44, 45-54, 55+, Prefer not to say.",
    "gender": "Female, Male, Non-binary, Prefer not to say.",
    "english_proficiency": "Beginner, Intermediate, Advanced, Native / Near-native.",
    "ai_experience": "Use of AI tools: Never, Less than once a month, A few times a month, A few times a week, Daily.",
    "codenames_experience": "Never, Once or twice, Occasionally, Frequently.",
    "neurodivergent": "Optional: Yes, No, Prefer not to say (blank = skipped).",
    "neurodivergent_characteristics": "Optional free text, asked only after 'Yes'.",
    "attention_check_1_passed": "Profile-page check answered correctly.",
    "attention_check_2_passed": "Mid-game check (after round 2) answered correctly.",
    "total_score": "Total points over the 4 rounds (0-40).",
    "final_medal": "none, bronze (>= 10), silver (>= 20), gold (>= 30).",
    "stars": "Rounds in which all 5 targets were found (0-4).",
    "bonus_gbp": "Bonus paid for the stars (GBP).",
    "turns_completed": "Turns that used up the 3-turn limit of a round, summed over the 4 rounds: normal turns, partial skips and partial timeouts, a timed-out final guess window, and a participant clue-giver's timeout from the second one in a round. Full skips and other timeouts do not count, so this can be lower than turns_logged.",
    "turns_logged": "All turn rows of this participant in the turns sheet (every turn type, including full skips and timeouts).",
    "minutes_total": "Minutes from opening the study page to the end of the debriefing.",
    "minutes_4_rounds": "Minutes from the start of round 1 to the end of round 4.",
}

ROUND_COLUMNS = {
    "participant_code": "Anonymous participant code.",
    "condition": "adaptive or baseline.",
    "round_number": "1-4.",
    "round_role": "human_clue = participant gives clues, AI guesses; ai_clue = AI gives clues, participant guesses.",
    "board": "Board played in this round (B01-B04).",
    "target_words": "The 5 target cards (JSON list).",
    "target_word_types": "concrete / abstract for each target, same order.",
    "neutral_words": "The 9 neutral cards.",
    "neutral_word_types": "concrete / abstract for each neutral card.",
    "bomb_words": "The 2 bomb cards.",
    "bomb_word_types": "concrete / abstract for each bomb.",
    "number_of_turns": "Turns played in the round (completed turns and skips).",
    "round_score": "Points earned in the round (0-10).",
    "star": "True if all 5 targets were found.",
    "ended_by_bomb": "True if the round ended because a bomb was guessed.",
    "round_end_reason": "all_targets_found, bomb, completed_turn_limit (3 completed turns used), timeout_loss (both skips used and the final guess window ran out).",
    "remaining_targets_end": "Targets not found when the round ended.",
    "round_duration_seconds": "Duration of the round.",
    "human_round_feedback": "Participant's free-text reflection at the end of the round.",
    "ai_round_reflection": "The AI's end-of-round reflection (shown to the participant only in the adaptive condition).",
    "q_i_understood_ai_clues": "1-5 agreement: 'In this round, I felt that I understood what the AI meant when it gave clues.' Asked only in ai_clue rounds.",
    "q_predict_ai_interpretation": "1-5: 'In this round, I could predict how the AI would interpret my clues.' Asked only in human_clue rounds.",
    "q_adapted_to_ai_behavior": "1-5: 'In this round, I adapted my communication based on the AI's behaviour.'",
    "q_reflection_helped": "1-5: 'In this round, the reflection steps helped me recover from misunderstandings with the AI.'",
    "q_shared_understanding": "1-5: 'In this round, I felt that the AI and I had developed a shared understanding.'",
    "ai_q_i_understood_human_clues": "AI's own 1-5 answer to the mirrored item (never shown to the participant).",
    "ai_q_predict_human_interpretation": "AI's own 1-5 answer to the mirrored item.",
    "ai_q_adapted_to_human_behavior": "AI's own 1-5 answer to the mirrored item.",
    "ai_q_reflection_helped": "AI's own 1-5 answer to the mirrored item.",
    "ai_q_shared_understanding": "AI's own 1-5 answer to the mirrored item.",
    "ai_q_reasoning": "The AI's short reasoning for its mirrored answers.",
}

TURN_COLUMNS = {
    "participant_code": "Anonymous participant code.",
    "condition": "adaptive or baseline.",
    "round_number": "1-4.",
    "turn_number": "Position of the turn within the round (all turn types).",
    "action_type": "interaction (normal turn), partial_skip, full_skip, timeout, partial_timeout.",
    "clue_giver": "human or ai.",
    "guesser": "ai or human.",
    "clue": "The one-word clue.",
    "clue_number": "Number of cards the clue points to.",
    "intended_cards": "Cards the clue-giver intended (JSON list).",
    "intended_word_types": "concrete / abstract for each intended card.",
    "expected_guess_cards": "Human clue-giver: the cards the participant expected the AI to pick. AI clue-giver: the AI's own expectation.",
    "guessed_cards": "Cards the guesser selected, in order.",
    "guessed_word_types": "concrete / abstract for each guessed card.",
    "correct_guesses": "Guessed cards that were targets.",
    "neutral_guesses": "Guessed cards that were neutral.",
    "bomb_guesses": "Guessed cards that were bombs.",
    "missed_intended_targets": "Intended cards the guesser did not select.",
    "extra_correct_guesses": "Targets guessed that the clue-giver had not intended.",
    "remaining_targets_before_turn": "Targets still on the board before the turn.",
    "remaining_targets_after_turn": "Targets still on the board after the turn.",
    "outcome": "correct, partial_correct (targets and a neutral), wrong, bomb, partial_skip, skip, timeout, partial_timeout, timeout_loss (final guess window ran out and ended the round).",
    "alignment_applicability": "observed_completed_selection (Jaccard is valid), partial_selection, interpreted_only_skip, timeout_no_behavioral_selection.",
    "jaccard_alignment": "Main measure: |intended AND guessed| / |intended OR guessed| (0-1). Use only where alignment_applicability = observed_completed_selection.",
    "alignment_status": "perfect (guessed = intended), partial (some overlap), misaligned (no overlap).",
    "error_type": "none, neutral, bomb, timeout, timeout_loss.",
    "hit_rate": "Share of guessed cards that were targets.",
    "target_yield": "New targets found in the turn.",
    "turn_points": "Points earned in the turn (+2 intended target, +1 other target).",
    "partial_skip": "True if the guesser stopped after some guesses and skipped the rest.",
    "skip_interpreted_cards": "On a skip: the cards the guesser said the clue pointed to.",
    "timed_out": "True if the participant's timer ran out.",
    "wrong_guess_replacements": "After a neutral guess: the cards the guesser would have picked instead (asked of the guesser, human or AI).",
    "rating_expected_ai_understanding": "Participant as clue-giver, before the AI guesses: 'How well do you expect the AI to understand your clue?' 1 Very low - 5 Strong.",
    "rating_ai_understood_my_clue": "Participant as clue-giver, after the turn: 'How well do you think the AI understood your clue?' 1-5.",
    "rating_i_understood_ai_clue": "Participant as guesser, after the turn: 'How well do you think you understood the AI's clue?' 1-5.",
    "human_general_link": "Participant as clue-giver: the general link between clue and intended cards, written before the AI guessed (the form asked for 3-20 words; three texts are shorter).",
    "human_guess_rationale": "Participant as guesser: why they chose the cards (the form asked for 3-30 words; three texts are shorter).",
    "ai_clue_reasoning": "AI as clue-giver: its private reasoning for the clue (never shown).",
    "ai_clue_explanation": "AI as clue-giver: the explanation of the link after the turn (shown only in the adaptive condition).",
    "ai_relationship_type": "AI's classification of its clue link: Category / shared type, Theme / shared situation, Function / use or purpose, Other.",
    "ai_guess_reasoning": "AI as guesser: its reasoning for the cards it chose.",
    "repair_required": "True if a skip left targets that the next clue should address.",
    "repair_attempt": "True if this turn's clue was a repair of an earlier skipped turn.",
    "repair_source_turn": "Turn number of the skipped turn being repaired.",
    "repair_source_targets": "Unresolved targets from that skipped turn.",
    "repair_chain_id": "Links a skipped turn to its repair attempts (participant code : round : turn).",
    "repair_same_targets_retried": "True if the repair intended exactly the unresolved targets.",
    "repair_targets_included": "How many of the unresolved targets the repair intended.",
    "repair_success": "True if all unresolved targets were found in the repair turn.",
    "clue_time_seconds": "Participant as clue-giver: seconds to submit the clue.",
    "guess_time_seconds": "Participant as guesser: seconds to submit the guesses.",
    "extra_time_used": "Participant as clue-giver: the extra 30 s was used.",
    "turn_duration_seconds": "Duration of the turn.",
    "ai_response_seconds": "Response time of the AI call in this turn.",
}

BOARD_COLUMNS = {
    "board": "Board id (B01-B04).",
    "card": "Card word.",
    "card_role": "target, neutral or bomb.",
    "word_type": "concrete or abstract.",
}


def _minutes(start, end):
    return round((end - start).total_seconds() / 60, 1)


def participants_sheet(data, codes):
    s = data["sessions"].copy()
    s["start"] = pd.to_datetime(s["start_time"], utc=True)
    s["end"] = pd.to_datetime(s["end_time"], utc=True)
    r = data["rounds"].copy()
    r["start"] = pd.to_datetime(r["round_start_time"], utc=True)
    r["end"] = pd.to_datetime(r["round_end_time"], utc=True)
    rounds_span = r.groupby("session_id").agg(first=("start", "min"), last=("end", "max"))
    cells = data["assignments"].set_index("session_id")["cell_index"]
    rows = []
    for _, p in s.iterrows():
        sid = p["session_id"]
        mid = pd.to_numeric(p["attention_check_mid_game_answer"], errors="coerce")
        rows.append({
            "participant_code": codes[sid],
            "condition": p["condition"],
            "starting_role": p["starting_role"],
            "board_order": p["board_order"],
            "counterbalancing_cell": int(cells[sid]),
            "replacement_participant": p["start"].strftime("%Y-%m-%d") == REPLACEMENT_DATE,
            "study_date": p["start"].strftime("%Y-%m-%d"),
            "age_group": p["age_group"],
            "gender": p["gender"],
            "english_proficiency": p["english_proficiency"],
            "ai_experience": p["ai_experience"],
            "codenames_experience": p["codenames_experience"],
            "neurodivergent": p["neurodivergent"],
            "neurodivergent_characteristics": p["neurodivergent_characteristics"],
            "attention_check_1_passed": p["attention_check_profile_answer"] == "A few times a month",
            "attention_check_2_passed": mid == 2,
            "total_score": int(p["final_total_score"]),
            "final_medal": p["final_medal"],
            "stars": int(p["final_star_count"]),
            "bonus_gbp": int(p["final_star_count"]) if int(p["final_star_count"]) < 4 else 5,
            "turns_completed": int(p["total_turns_completed"]),
            "turns_logged": int((data["turns"]["session_id"] == sid).sum()),
            "minutes_total": _minutes(p["start"], p["end"]),
            "minutes_4_rounds": _minutes(rounds_span.loc[sid, "first"], rounds_span.loc[sid, "last"]),
        })
    return pd.DataFrame(rows, columns=list(PARTICIPANT_COLUMNS)).sort_values("participant_code")


def rounds_sheet(data, codes):
    r = data["rounds"].copy()
    out = pd.DataFrame({
        "participant_code": r["session_id"].map(codes),
        "condition": r["condition"],
        "round_number": r["round_number"],
        "round_role": r["round_role"],
        "board": r["board_template_id"],
        "target_words": r["target_words"],
        "target_word_types": r["target_word_types"],
        "neutral_words": r["neutral_words"],
        "neutral_word_types": r["neutral_word_types"],
        "bomb_words": r["bomb_words"],
        "bomb_word_types": r["bomb_word_types"],
        "number_of_turns": r["number_of_turns"],
        "round_score": r["round_score"],
        "star": r["round_star_awarded_at"].notna(),
        "ended_by_bomb": r["round_end_reason"].eq("bomb"),
        "round_end_reason": r["round_end_reason"],
        "remaining_targets_end": r["remaining_targets_end"],
        "round_duration_seconds": r["round_duration_seconds"],
        "human_round_feedback": r["human_round_feedback"],
        "ai_round_reflection": r["ai_round_reflection"],
    })
    for item in ["i_understood_ai_clues", "predict_ai_interpretation", "adapted_to_ai_behavior",
                 "reflection_helped", "shared_understanding"]:
        out[f"q_{item}"] = r[f"round_questionnaire_{item}"]
    for item in ["i_understood_human_clues", "predict_human_interpretation", "adapted_to_human_behavior",
                 "reflection_helped", "shared_understanding"]:
        out[f"ai_q_{item}"] = r[f"ai_round_questionnaire_{item}"]
    out["ai_q_reasoning"] = r["ai_round_questionnaire_reasoning"]
    return out[list(ROUND_COLUMNS)].sort_values(["participant_code", "round_number"])


def _ai_guess_reasoning(row):
    if row["guesser"] != "ai":
        return ""
    try:
        return json.loads(row["llm_response_parsed"]).get("reasoning", "")
    except (TypeError, ValueError, AttributeError):
        return ""


def _anonymise_chain(chain, codes):
    if not isinstance(chain, str) or ":" not in chain:
        return chain
    sid, rest = chain.split(":", 1)
    return f"{codes.get(sid, '?')}:{rest}"


def turns_sheet(data, codes):
    t = data["turns"].copy()
    human_clue = t["clue_giver"].eq("human")
    out = pd.DataFrame({
        "participant_code": t["session_id"].map(codes),
        "condition": t["condition"],
        "round_number": t["round_number"],
        "turn_number": t["turn_number"],
        "action_type": t["action_type"],
        "clue_giver": t["clue_giver"],
        "guesser": t["guesser"],
        "clue": t["clue"],
        "clue_number": t["clue_number"],
        "intended_cards": t["intended_cards"],
        "intended_word_types": t["intended_word_types"],
        "expected_guess_cards": t["expected_guess_cards"],
        "guessed_cards": t["guessed_cards"],
        "guessed_word_types": t["guessed_word_types"],
        "correct_guesses": t["correct_guesses"],
        "neutral_guesses": t["neutral_guesses"],
        "bomb_guesses": t["bomb_guesses"],
        "missed_intended_targets": t["missed_intended_targets"],
        "extra_correct_guesses": t["extra_correct_guesses"],
        "remaining_targets_before_turn": t["remaining_targets_before_turn"],
        "remaining_targets_after_turn": t["remaining_targets_after_turn"],
        "outcome": t["outcome"],
        "alignment_applicability": t["alignment_applicability"],
        "jaccard_alignment": t["jaccard_alignment"],
        "alignment_status": t["alignment_status"],
        "error_type": t["error_type"],
        "hit_rate": t["hit_rate"],
        "target_yield": t["target_yield"],
        "turn_points": t["turn_points"],
        "partial_skip": t["partial_skip"],
        "skip_interpreted_cards": t["skip_interpreted_cards"],
        "timed_out": t["timed_out"],
        "wrong_guess_replacements": t["wrong_guess_replacements"],
        "rating_expected_ai_understanding": t["human_expected_ai_understanding_rating"],
        "rating_ai_understood_my_clue": t["human_rating_ai_understood_my_clue"],
        "rating_i_understood_ai_clue": t["human_rating_i_understood_ai_clue"],
        "human_general_link": t["human_explanation_raw"].where(human_clue, ""),
        "human_guess_rationale": t["guess_rationale"].where(~human_clue, ""),
        "ai_clue_reasoning": t["ai_clue_reasoning"].where(~human_clue, ""),
        "ai_clue_explanation": t["ai_explanation_sanitized"].where(~human_clue, ""),
        "ai_relationship_type": t["ai_relationship_type"],
        "ai_guess_reasoning": t.apply(_ai_guess_reasoning, axis=1),
        "repair_required": t["repair_required"],
        "repair_attempt": t["repair_attempt"],
        "repair_source_turn": t["repair_source_turn"],
        "repair_source_targets": t["repair_source_targets"],
        "repair_chain_id": t["repair_chain_id"].map(lambda c: _anonymise_chain(c, codes)),
        "repair_same_targets_retried": t["repair_same_targets_retried"],
        "repair_targets_included": t["repair_targets_included"],
        "repair_success": t["repair_success"],
        "clue_time_seconds": t["human_clue_time_sec"],
        "guess_time_seconds": t["human_guess_time_sec"],
        "extra_time_used": t["clue_extra_time_used"],
        "turn_duration_seconds": t["turn_duration_seconds"],
        "ai_response_seconds": t["llm_latency_seconds"],
    })
    return out[list(TURN_COLUMNS)].sort_values(["participant_code", "round_number", "turn_number"])


def boards_sheet(data):
    r = data["rounds"].drop_duplicates("board_template_id").sort_values("board_template_id")
    rows = []
    for _, b in r.iterrows():
        for role, words, types in [("target", "target_words", "target_word_types"),
                                   ("neutral", "neutral_words", "neutral_word_types"),
                                   ("bomb", "bomb_words", "bomb_word_types")]:
            for word, kind in zip(json.loads(b[words]), json.loads(b[types])):
                rows.append({"board": b["board_template_id"], "card": word, "card_role": role, "word_type": kind})
    return pd.DataFrame(rows, columns=list(BOARD_COLUMNS))


def codebook():
    rows = []
    for sheet, columns in [("participants", PARTICIPANT_COLUMNS), ("rounds", ROUND_COLUMNS),
                           ("turns", TURN_COLUMNS), ("boards", BOARD_COLUMNS)]:
        rows += [{"sheet": sheet, "column": c, "description": d} for c, d in columns.items()]
    return pd.DataFrame(rows)


def participant_codes(data):
    s = data["sessions"].copy()
    s["start"] = pd.to_datetime(s["start_time"], utc=True)
    ordered = s.sort_values("start")["session_id"]
    return {sid: f"P{i:02d}" for i, sid in enumerate(ordered, start=1)}


def main():
    data = restrict(load(), "main")
    codes = participant_codes(data)
    assert len(codes) == 32, f"expected 32 participants, got {len(codes)}"
    sheets = {
        "study_info": pd.DataFrame(STUDY_INFO, columns=["item", "description"]),
        "codebook": codebook(),
        "participants": participants_sheet(data, codes),
        "rounds": rounds_sheet(data, codes),
        "turns": turns_sheet(data, codes),
        "boards": boards_sheet(data),
    }
    ensure_output_dirs()
    with pd.ExcelWriter(OUT_FILE, engine="openpyxl") as writer:
        props = writer.book.properties
        props.creator = props.lastModifiedBy = "Shima Ghasempour Ardestani"
        props.title = "Master datasheet (main sample, 32 participants)"
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name, index=False)
            ws = writer.sheets[name]
            ws.freeze_panes = "B2" if name not in ("study_info", "codebook") else "A2"
            for column_cells in ws.columns:
                width = max(len(str(c.value or "")) for c in column_cells[:50])
                ws.column_dimensions[column_cells[0].column_letter].width = min(max(10, width + 2), 80)
    for name, frame in sheets.items():
        print(f"{name:13} {len(frame):4} rows  {frame.shape[1]:3} columns")
    print("saved", OUT_FILE)


if __name__ == "__main__":
    main()
