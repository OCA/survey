# Copyright 2025 Tecnativa - Pilar Vargas
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import json

from odoo.tests import HttpCase, tagged


@tagged("-at_install", "post_install")
class SurveyLegalCase(HttpCase):
    def setUp(self):
        """We run the tour in the setup so we can share the tests case with other
        modules"""
        super().setUp()
        self.survey = self.env.ref("survey.survey_feedback")

    def test_survey_accept_legal_terms(self):
        self.survey.legal_terms = True
        self.start_tour(
            f"/survey/start/{self.survey.access_token}",
            "test_survey_legal",
            step_delay=1000,
        )
        survey_question = self.env["survey.question"].search(
            [("title", "=", "Where do you live?")]
        )
        self.assertTrue(
            self.env["survey.user_input.line"]
            .search(
                [
                    ("question_id", "=", survey_question.id),
                    ("value_char_box", "=", "Mordor-les-bains"),
                ]
            )
            .user_input_id.user_metadata
        )

    def test_survey_without_legal_terms_does_not_store_metadata(self):
        survey = self.env["survey.survey"].create(
            {
                "title": "Survey without legal terms",
                "questions_layout": "one_page",
                "legal_terms": False,
            }
        )
        question = self.env["survey.question"].create(
            {
                "survey_id": survey.id,
                "title": "How was your experience?",
                "question_type": "char_box",
            }
        )
        answer = survey._create_answer()
        response = self.url_open(
            f"/survey/submit/{survey.access_token}/{answer.access_token}",
            data=json.dumps(
                {"jsonrpc": "2.0", "params": {str(question.id): "Good experience"}}
            ),
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()
        result = response.json()
        self.assertNotIn("error", result)
        _, submission = result["result"]
        self.assertNotIn("error", submission)
        answer.invalidate_recordset()
        self.assertEqual(answer.state, "done")
        self.assertEqual(answer.user_input_line_ids.value_char_box, "Good experience")
        self.assertFalse(answer.user_metadata)

    def test_invalid_answer_token_does_not_store_metadata(self):
        self.survey.legal_terms = True
        answer = self.survey._create_answer()
        response = self.url_open(
            f"/survey/submit/{self.survey.access_token}/invalid-token",
            data=json.dumps({"jsonrpc": "2.0", "params": {}}),
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()
        _, submission = response.json()["result"]
        self.assertEqual(submission["error"], "token_wrong")
        self.assertFalse(answer.user_metadata)
        self.assertFalse(answer.user_input_line_ids)
