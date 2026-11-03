"""Leaving st.spinner is a script checkpoint: a rerun queued while the AI call
ran (the participant timer's autorefresh) is raised there. Whatever an AI
step stores must therefore be stored before the spinner exits, or the next
run repeats the AI call -- near a timer deadline indefinitely, which froze
the game for some participants."""

import contextlib
from types import SimpleNamespace
from unittest.mock import patch

from tests.test_data_integrity import _GameAndStorageState
from ui import screens


class _QueuedRerun(Exception):
    pass


@contextlib.contextmanager
def _spinner_that_reruns_on_exit(_text):
    yield
    raise _QueuedRerun()


class SpinnerCheckpointTests(_GameAndStorageState):
    role = "ai_clue"

    def setUp(self):
        super().setUp()
        self.state.update(hint="", used_hints=[], pending_hint_meta={})
        self.patcher = patch.object(
            screens, "st",
            SimpleNamespace(session_state=self.state, spinner=_spinner_that_reruns_on_exit),
        )
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        super().tearDown()

    def test_ai_clue_is_stored_before_the_spinner_exits(self):
        result = {
            "hint": "breeze", "hint_number": 2, "intended_targets": ["Alpha", "Beta"],
            "expected_guesses": ["Alpha", "Beta"], "explanation": "", "raw_response": "",
        }
        with patch.object(screens, "_request_ai_hint", return_value=result) as request:
            with self.assertRaises(_QueuedRerun):
                screens._generate_and_store_ai_hint()
        self.assertEqual(self.state.hint, "breeze")
        self.assertEqual(self.state.hint_targets, ["Alpha", "Beta"])
        self.assertTrue(self.state.clue_timer_started_at)
        self.assertEqual(request.call_count, 1)

    def test_deferred_ai_explanation_is_marked_attempted_before_the_spinner_exits(self):
        item = {"clue_giver": "ai", "guesser": "human"}
        with patch.object(screens, "_attach_ai_explanation") as attach:
            with self.assertRaises(_QueuedRerun):
                screens._finish_deferred_ai_work(item)
            self.assertTrue(item["ai_explanation_attempted"])
            screens._finish_deferred_ai_work(item)
        self.assertEqual(attach.call_count, 1)

    def test_deferred_replacements_are_marked_attempted_before_the_spinner_exits(self):
        item = {"clue_giver": "human", "guesser": "ai", "neutral_guesses": ["Gamma"]}
        with patch.object(screens, "_attach_ai_wrong_guess_replacements") as attach:
            with self.assertRaises(_QueuedRerun):
                screens._finish_deferred_ai_work(item)
            screens._finish_deferred_ai_work(item)
        self.assertTrue(item["wrong_guess_replacements_attempted"])
        self.assertEqual(attach.call_count, 1)
