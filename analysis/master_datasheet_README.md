# Human-AI cooperative word association game: intersubjective alignment dataset

This dataset comes from an online experiment in which 32 participants played a cooperative word association game (similar to Codenames) with an AI teammate (OpenAI gpt-5.4). Participants and the AI took turns as clue-giver and guesser. Before each guess, the clue-giver marked the cards the clue was meant for, so the guesser's selection can be compared directly with the clue-giver's intention. Two versions of the AI teammate were compared: in the adaptive condition, the AI received the participant's intentions, explanations and reflections from earlier turns; in the baseline condition, it did not.

The study, the measures and the analyses are described in detail in the Master's thesis below.

Citation:
```
@mastersthesis{ghasempour2026intersubjective,
  title={Investigating Intersubjective Alignment in Human-AI Collaboration Through a Cooperative Word Association Game},
  author={Ghasempour Ardestani, Shima},
  school={University of Duisburg-Essen},
  type={Master's thesis},
  year={2026}
}
```


# Dataset structure

The data are in one Excel workbook, `master_datasheet.xlsx`, with six sheets:
- `study_info` gives a short description of the study (the same information as the section "Study design" below)
- `codebook` describes every column of the four data sheets
- `participants` has one row per participant (32 rows): condition, counterbalancing, profile answers, attention checks and overall results
- `rounds` has one row per round (128 rows): board, outcome, the participant's end-of-round reflection and questionnaire answers, and the AI's reflection and its own answers to the same questions
- `turns` has one row per turn (382 rows): clue, intended and guessed cards, alignment, ratings, written explanations, skips, repair and timing
- `boards` has one row per card (64 rows): the four boards with the role and word type of each card

Rows are linked through `participant_code`, `round_number` and `turn_number`. Lists of cards are stored as JSON lists.


# Study design

- Platform: Prolific; browser-based web app (Python, Streamlit), desktop computers only. Data were collected on 29–31 October 2026.
- Sample: 32 participants, 16 per condition. Three further completed sessions were excluded because the participant had to restart the game and had already seen part of the boards. Their counterbalancing cells were refilled by three new participants (`replacement_participant` = True).
- Design: 2 conditions (adaptive, baseline; between participants) × 2 starting roles (participant or AI gives the first clues) × 4 board orders (balanced Latin square, Williams design) = 16 cells, each completed by exactly 2 participants.
- Conditions: in both conditions the AI receives the game facts of earlier turns and rounds (clues, numbers, guessed cards, correct and incorrect cards, outcomes). In the adaptive condition, the AI additionally receives the intended cards, expected guesses, the participant's ratings, explanations and guess rationales, skip interpretations, replacement cards and round reflections, and a short summary of the teammate that is updated over the session; the AI's explanations and round reflections are also shown to the participant. In the baseline condition, this information is recorded but not passed on to the AI, and the AI's explanations and reflections are not shown.
- Game: 4 rounds, one fixed 16-card board per round (5 targets, 9 neutral cards, 2 bombs). Roles alternate every round. A round allows up to 3 completed turns and 2 skips and ends early when all 5 targets are found or a bomb is picked.
- Word material: all 64 words were taken from the concreteness norms of Brysbaert, Warriner and Kuperman (2014). Words with a mean rating of 2.50 or lower were classified as abstract and words with 4.00 or higher as concrete; words in between were not used. Each board has 8 abstract and 8 concrete words.
- Scoring: +2 points for a guessed card that the clue-giver intended, +1 for another target, 0 for a neutral card or a bomb (maximum 40 points). A round with all 5 targets and no bomb earns a star. Medals: bronze ≥ 10, silver ≥ 20, gold ≥ 30 points. Bonus: £1 per star, £5 for all 4 stars.
- Timers: participant as clue-giver 120 s (+30 s once per clue); participant as guesser 90 s. Time spent waiting for the AI is not counted.
- Attention checks: one on the profile page (select "A few times a month") and one among the questions after round 2 (select 2). No participant failed both.
- AI model: OpenAI gpt-5.4-2026-03-05 for all AI tasks.
- Anonymisation: Prolific IDs, session IDs, browser details, completion codes, raw model responses and internal timestamps were removed. Each participant is identified only by a code P01–P32 (in order of participation). Free-text answers are reproduced as written.


# Variables

## participants
- participant_code: Anonymous participant code (P01-P32, in order of participation).
- condition: adaptive or baseline (see Study info).
- starting_role: Role in round 1: human_clue = participant gives clues, ai_clue = AI gives clues. Roles alternate every round.
- board_order: Order in which the four boards were played (Williams design).
- counterbalancing_cell: Counterbalancing cell 0-15 (condition x starting role x board order).
- replacement_participant: True for the 3 participants who refilled the cells of the excluded second attempts.
- study_date: Date of participation (UTC).
- age_group: 18-24, 25-34, 35-44, 45-54, 55+, Prefer not to say.
- gender: Female, Male, Non-binary, Prefer not to say.
- english_proficiency: Beginner, Intermediate, Advanced, Native / Near-native.
- ai_experience: Use of AI tools: Never, Less than once a month, A few times a month, A few times a week, Daily.
- codenames_experience: Never, Once or twice, Occasionally, Frequently.
- attention_check_1_passed: Profile-page check answered correctly.
- attention_check_2_passed: Mid-game check (after round 2) answered correctly.
- total_score: Total points over the 4 rounds (0-40).
- final_medal: none, bronze (>= 10), silver (>= 20), gold (>= 30).
- stars: Rounds in which all 5 targets were found (0-4).
- bonus_gbp: Bonus paid for the stars (GBP).
- turns_completed: Turns that used up the 3-turn limit of a round, summed over the 4 rounds: normal turns, partial skips and partial timeouts, a timed-out final guess window, and a participant clue-giver's timeout from the second one in a round. Full skips and other timeouts do not count, so this can be lower than turns_logged.
- turns_logged: All turn rows of this participant in the turns sheet (every turn type, including full skips and timeouts).
- minutes_total: Minutes from opening the study page to the end of the debriefing.
- minutes_4_rounds: Minutes from the start of round 1 to the end of round 4.

## rounds
- participant_code: Anonymous participant code.
- condition: adaptive or baseline.
- round_number: 1-4.
- round_role: human_clue = participant gives clues, AI guesses; ai_clue = AI gives clues, participant guesses.
- board: Board played in this round (B01-B04).
- target_words: The 5 target cards (JSON list).
- target_word_types: concrete / abstract for each target, same order.
- neutral_words: The 9 neutral cards.
- neutral_word_types: concrete / abstract for each neutral card.
- bomb_words: The 2 bomb cards.
- bomb_word_types: concrete / abstract for each bomb.
- number_of_turns: Turns played in the round (completed turns and skips).
- round_score: Points earned in the round (0-10).
- star: True if all 5 targets were found.
- ended_by_bomb: True if the round ended because a bomb was guessed.
- round_end_reason: all_targets_found, bomb, completed_turn_limit (3 completed turns used), timeout_loss (both skips used and the final guess window ran out).
- remaining_targets_end: Targets not found when the round ended.
- round_duration_seconds: Duration of the round.
- human_round_feedback: Participant's free-text reflection at the end of the round.
- ai_round_reflection: The AI's end-of-round reflection (shown to the participant only in the adaptive condition).
- q_i_understood_ai_clues: 1-5 agreement: 'In this round, I felt that I understood what the AI meant when it gave clues.' Asked only in ai_clue rounds.
- q_predict_ai_interpretation: 1-5: 'In this round, I could predict how the AI would interpret my clues.' Asked only in human_clue rounds.
- q_adapted_to_ai_behavior: 1-5: 'In this round, I adapted my communication based on the AI's behaviour.'
- q_reflection_helped: 1-5: 'In this round, the reflection steps helped me recover from misunderstandings with the AI.'
- q_shared_understanding: 1-5: 'In this round, I felt that the AI and I had developed a shared understanding.'
- ai_q_i_understood_human_clues: AI's own 1-5 answer to the mirrored item (never shown to the participant).
- ai_q_predict_human_interpretation: AI's own 1-5 answer to the mirrored item.
- ai_q_adapted_to_human_behavior: AI's own 1-5 answer to the mirrored item.
- ai_q_reflection_helped: AI's own 1-5 answer to the mirrored item.
- ai_q_shared_understanding: AI's own 1-5 answer to the mirrored item.
- ai_q_reasoning: The AI's short reasoning for its mirrored answers.

## turns
- participant_code: Anonymous participant code.
- condition: adaptive or baseline.
- round_number: 1-4.
- turn_number: Position of the turn within the round (all turn types).
- action_type: interaction (normal turn), partial_skip, full_skip, timeout, partial_timeout.
- clue_giver: human or ai.
- guesser: ai or human.
- clue: The one-word clue.
- clue_number: Number of cards the clue points to.
- intended_cards: Cards the clue-giver intended (JSON list).
- intended_word_types: concrete / abstract for each intended card.
- expected_guess_cards: Human clue-giver: the cards the participant expected the AI to pick. AI clue-giver: the AI's own expectation.
- guessed_cards: Cards the guesser selected, in order.
- guessed_word_types: concrete / abstract for each guessed card.
- correct_guesses: Guessed cards that were targets.
- neutral_guesses: Guessed cards that were neutral.
- bomb_guesses: Guessed cards that were bombs.
- missed_intended_targets: Intended cards the guesser did not select.
- extra_correct_guesses: Targets guessed that the clue-giver had not intended.
- remaining_targets_before_turn: Targets still on the board before the turn.
- remaining_targets_after_turn: Targets still on the board after the turn.
- outcome: correct, partial_correct (targets and a neutral), wrong, bomb, partial_skip, skip, timeout, partial_timeout, timeout_loss (final guess window ran out and ended the round).
- alignment_applicability: observed_completed_selection (Jaccard is valid), partial_selection, interpreted_only_skip, timeout_no_behavioral_selection.
- jaccard_alignment: Main measure: |intended AND guessed| / |intended OR guessed| (0-1). Use only where alignment_applicability = observed_completed_selection.
- alignment_status: perfect (guessed = intended), partial (some overlap), misaligned (no overlap).
- error_type: none, neutral, bomb, timeout, timeout_loss.
- hit_rate: Share of guessed cards that were targets.
- target_yield: New targets found in the turn.
- turn_points: Points earned in the turn (+2 intended target, +1 other target).
- partial_skip: True if the guesser stopped after some guesses and skipped the rest.
- skip_interpreted_cards: On a skip: the cards the guesser said the clue pointed to.
- timed_out: True if the participant's timer ran out.
- wrong_guess_replacements: After a neutral guess: the cards the guesser would have picked instead (asked of the guesser, human or AI).
- rating_expected_ai_understanding: Participant as clue-giver, before the AI guesses: 'How well do you expect the AI to understand your clue?' 1 Very low - 5 Strong.
- rating_ai_understood_my_clue: Participant as clue-giver, after the turn: 'How well do you think the AI understood your clue?' 1-5.
- rating_i_understood_ai_clue: Participant as guesser, after the turn: 'How well do you think you understood the AI's clue?' 1-5.
- human_general_link: Participant as clue-giver: the general link between clue and intended cards, written before the AI guessed (the form asked for 3-20 words).
- human_guess_rationale: Participant as guesser: why they chose the cards (the form asked for 3-30 words).
- ai_clue_reasoning: AI as clue-giver: its private reasoning for the clue (never shown).
- ai_clue_explanation: AI as clue-giver: the explanation of the link after the turn (shown only in the adaptive condition).
- ai_relationship_type: AI's classification of its clue link: Category / shared type, Theme / shared situation, Function / use or purpose, Other.
- ai_guess_reasoning: AI as guesser: its reasoning for the cards it chose.
- repair_required: True if a skip left targets that the next clue should address.
- repair_attempt: True if this turn's clue was a repair of an earlier skipped turn.
- repair_source_turn: Turn number of the skipped turn being repaired.
- repair_source_targets: Unresolved targets from that skipped turn.
- repair_chain_id: Links a skipped turn to its repair attempts (participant code : round : turn).
- repair_same_targets_retried: True if the repair intended exactly the unresolved targets.
- repair_targets_included: How many of the unresolved targets the repair intended.
- repair_success: True if all unresolved targets were found in the repair turn.
- clue_time_seconds: Participant as clue-giver: seconds to submit the clue.
- guess_time_seconds: Participant as guesser: seconds to submit the guesses.
- extra_time_used: Participant as clue-giver: the extra 30 s was used.
- turn_duration_seconds: Duration of the turn.
- ai_response_seconds: Response time of the AI call in this turn.

## boards
- board: Board id (B01-B04).
- card: Card word.
- card_role: target, neutral or bomb.
- word_type: concrete or abstract.


# Notes for analysis

- The first two end-of-round questions depend on the participant's role in that round, so each round has four answered statements and one empty column.
- The participants' attention-check results are kept so that analyses can be repeated without the five participants who failed the second check.


# License

The data are shared under the Creative Commons Attribution 4.0 International license (CC BY 4.0).


# Contact

Shima Ghasempour Ardestani (shima.ghasempour-ardestani@stud.uni-due.de)
Supervisor: Prof. Dr. Irene-Angelica Chounta; second reviewer: Dr. Bibeg Limbu
Computational Methods in Modeling and Analysis of Learning Processes (colaps), Department of Human-centered Computing and Cognitive Science, University of Duisburg-Essen
