"""The open mode (the default) shares the game without payment: no guide,
summary or AI prompt mentions money or Prolific, while earning stars stays
the team goal. The Prolific mode keeps the texts of the paid study."""

import os
import unittest
from unittest.mock import patch

from core import ai_service
from core.prolific import is_prolific_study, study_mode
from ui import game_guide, guide_walkthrough

PROMPTS = (
    "HINT_SYSTEM_PROMPT",
    "BASELINE_HINT_SYSTEM_PROMPT",
    "GUESS_SYSTEM_PROMPT",
    "BASELINE_GUESS_SYSTEM_PROMPT",
)


def _walkthrough_texts():
    texts = []
    for _role, title, parts in guide_walkthrough.GUIDE_WALKTHROUGH_SLIDES:
        texts.append(title)
        for part in parts:
            texts.append(part() if callable(part) else guide_walkthrough._for_study_mode(part))
    return texts


def _guide_texts():
    sections = [title + "\n" + body for title, body in game_guide.guide_sections()]
    return sections + [game_guide.guide_reminders()] + _walkthrough_texts()


class StudyModeSettingTests(unittest.TestCase):
    def test_open_is_the_default(self):
        with patch("core.prolific.read_setting", lambda name: ""):
            self.assertEqual(study_mode(), "open")
            self.assertFalse(is_prolific_study())

    def test_unknown_value_falls_back_to_open(self):
        with patch("core.prolific.read_setting", lambda name: "paid"):
            self.assertEqual(study_mode(), "open")

    def test_prolific_mode_is_case_insensitive(self):
        with patch.dict(os.environ, {"STUDY_MODE": "Prolific"}):
            self.assertTrue(is_prolific_study())


@patch.dict(os.environ, {"STUDY_MODE": "open"})
class OpenModeTests(unittest.TestCase):
    def test_prompts_drop_the_money_bonus_but_keep_the_star_goal(self):
        for name in PROMPTS:
            prompt = ai_service.system_prompt_for_study_mode(getattr(ai_service, name))
            self.assertNotIn("money", prompt, name)
            self.assertNotIn("£", prompt, name)
            self.assertIn("Your team's goal is to earn as many stars as possible.", prompt, name)
            self.assertIn("WHAT IS AT STAKE", prompt, name)

    def test_guides_mention_neither_money_nor_prolific(self):
        for text in _guide_texts():
            self.assertNotIn("£", text)
            self.assertNotIn("&pound;", text)
            self.assertNotIn("bonus", text.lower())
            self.assertNotIn("Prolific", text)

    def test_guides_still_explain_stars(self):
        scoring = dict(game_guide.guide_sections())["Scoring, Stars, and Medals"]
        self.assertIn("to earn a star", scoring)
        self.assertIn("decide your final medal", scoring)
        self.assertIn("to earn a star.\n", game_guide.guide_reminders())


@patch.dict(os.environ, {"STUDY_MODE": "prolific"})
class ProlificModeTests(unittest.TestCase):
    def test_prompts_are_the_ones_used_in_the_study(self):
        for name in PROMPTS:
            prompt = getattr(ai_service, name)
            self.assertEqual(ai_service.system_prompt_for_study_mode(prompt), prompt, name)
            self.assertIn(ai_service.MONEY_BONUS_LINE, prompt, name)

    def test_guides_are_the_ones_used_in_the_study(self):
        self.assertEqual(game_guide.guide_sections(), game_guide.GUIDE_SECTIONS)
        self.assertEqual(game_guide.guide_reminders(), game_guide.GUIDE_REMINDERS)
        self.assertIn(game_guide.GUIDE_STAR_BONUS, dict(game_guide.GUIDE_SECTIONS)["Scoring, Stars, and Medals"])
        self.assertIn(game_guide.REMINDER_STAR_BONUS, game_guide.GUIDE_REMINDERS)
        texts = _walkthrough_texts()
        self.assertTrue(any(guide_walkthrough.WALK_STAR_BONUS in text for text in texts))
        self.assertTrue(any(guide_walkthrough.WALK_STUDY_END in text for text in texts))
        self.assertIn("Your bonus so far", guide_walkthrough.fig_round_summary())


if __name__ == "__main__":
    unittest.main()
