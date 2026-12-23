# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError, ValidationError
from odoo.tests import HttpCase, tagged

from odoo.addons.survey.tests import common


class TestSurvey(common.SurveyCase):
    def setUp(self):
        super().setUp()
        User = self.env["res.users"].with_context(**{"no_reset_password": True})
        (group_survey_user, group_employee) = (
            self.ref("survey.group_survey_user"),
            self.ref("base.group_user"),
        )
        self.survey_manager = User.create(
            {
                "name": "Maria Riera",
                "login": "Riera",
                "email": "maria.riera@example.com",
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            self.ref("survey.group_survey_manager"),
                            group_survey_user,
                            group_employee,
                        ],
                    )
                ],
            }
        )
        self.survey1 = (
            self.env["survey.survey"]
            .with_user(self.survey_manager)
            .create({"title": "S0", "page_ids": [(0, 0, {"title": "P0"})]})
        )
        self.page1 = (
            self.env["survey.question"]
            .with_user(self.survey_manager)
            .create(
                {
                    "title": "First page",
                    "survey_id": self.survey1.id,
                    "sequence": 1,
                    "is_page": True,
                }
            )
        )
        self.user_input1 = (
            self.env["survey.user_input"]
            .with_user(self.survey_manager)
            .create(
                {
                    "survey_id": self.survey1.id,
                    "partner_id": self.survey_manager.partner_id.id,
                }
            )
        )
        self.question1 = (
            self.env["survey.question"]
            .with_user(self.survey_manager)
            .create(
                {
                    "title": "Test NPS Rate",
                    "page_id": self.page1.id,
                    "question_type": "nps_rate",
                    "validation_required": True,
                }
            )
        )
        self.answer_tag1 = f"{self.survey1.id}_{self.page1.id}_{self.question1.id}"
        self._type_match["nps_rate"] = ("numerical_box", "value_numerical_box")

    def test_01_question_nps_rate_with_error_values(self):
        error_results = [
            ("aaa", "This is not a number"),
            ("-1", "Answer is not in the right range"),
            ("11", "Answer is not in the right range"),
        ]
        for i in range(len(error_results)):
            self.assertEqual(
                self.question1.validate_nps_rate(
                    {self.answer_tag1: error_results[i][0]}, self.answer_tag1
                ),
                {self.answer_tag1: error_results[i][1]},
            )

    def test_02_question_nps_rate_with_valid_values(self):
        for value, score in (("0", -1), ("6", -1), ("8", 0), ("10", 1)):
            with self.subTest(value=value):
                line = self.user_input1._save_lines(self.question1, value)
                self.assertEqual(line.value_numerical_box, float(value))
                self.assertEqual(line.value_nps, score)

        line = self.user_input1._save_lines(self.question1, "")
        self.assertTrue(line.skipped)
        self.assertFalse(line.value_nps)

    def test_03_question_nps_rate_with_constr_mandatory(self):
        self.question1.constr_mandatory = True
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.user_input1._save_lines(question=self.question1, answer="0")
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.user_input1._save_lines(question=self.question1, answer="11")

    def test_validate_question_for_nps_rate(self):
        question = self.question1
        for value in ([], " ", "0", " 9 ", 10):
            self.assertFalse(question.validate_question(value))
        self.assertEqual(
            question.validate_question("11"),
            {question.id: "Answer is not in the right range"},
        )
        question.write(
            {"constr_mandatory": True, "constr_error_msg": "Select a rating"}
        )
        self.assertEqual(
            question.validate_nps_rate({self.answer_tag1: " "}, self.answer_tag1),
            {self.answer_tag1: "Select a rating"},
        )
        for value in ([], " ", "0"):
            self.assertEqual(
                question.validate_question(value), {question.id: "Select a rating"}
            )
        self.assertFalse(question.validate_question("10"))

    def test_nps_statistics_ignore_skipped_answers(self):
        question = self.question1
        lines = self.env["survey.user_input.line"]
        self.assertEqual(question._get_stats_summary_data(lines)["average_nps"], 0)
        for value in ("4", "9", "9", ""):
            lines |= self.user_input1.copy()._save_lines(question, value)

        self.assertEqual(len(lines.filtered("skipped")), 1)
        self.assertEqual(
            question._get_stats_summary_data(lines),
            {
                "numerical_min": 4,
                "numerical_max": 9,
                "numerical_average": 7.33,
                "common_lines": [(9, 2), (4, 1)],
                "right_inputs_count": 0,
                "average_nps": 7.33,
            },
        )

    def test_nps_answer_constraints_and_overwrite(self):
        line = self.user_input1._save_lines(
            self.question1, "6", overwrite_existing=False
        )
        with self.assertRaisesRegex(UserError, "cannot be overwritten"):
            self.user_input1._save_lines(self.question1, "9", overwrite_existing=False)
        self.assertEqual(line.value_numerical_box, 6)
        with (
            self.assertRaisesRegex(ValidationError, "must have numeric answer"),
            self.cr.savepoint(),
        ):
            line.write({"answer_type": "char_box", "value_char_box": "six"})
        with (
            self.assertRaisesRegex(ValidationError, "not in the right range"),
            self.cr.savepoint(),
        ):
            line.value_numerical_box = 11

    def test_text_question_keeps_standard_behavior(self):
        question = self.question1.copy(
            {"question_type": "char_box", "validation_required": False}
        )
        self.assertFalse(question.validate_question("Good experience"))
        self.user_input1._save_lines(question, "Good experience")
        line = self.user_input1.user_input_line_ids
        self.assertEqual(line.value_char_box, "Good experience")
        self.assertEqual(question._get_stats_summary_data(line), {})


@tagged("post_install", "-at_install")
class TestNpsSubmission(HttpCase):
    def test_submit_nps_rating(self):
        survey = self.env["survey.survey"].create(
            {"title": "Rate your experience", "questions_layout": "one_page"}
        )
        question = self.env["survey.question"].create(
            {
                "survey_id": survey.id,
                "title": "How likely are you to recommend us?",
                "question_type": "nps_rate",
                "constr_mandatory": True,
            }
        )
        self.browser_js(
            f"/survey/start/{survey.access_token}",
            """
            async function waitFor(selector) {
                let element;
                while (!(element = document.querySelector(selector))) {
                    await new Promise(requestAnimationFrame);
                }
                return element;
            }
            (async () => {
                (await waitFor('button[value="start"]:not(.disabled)')).click();
                const finish = 'button[value="finish"]:not(.disabled)';
                const input = await waitFor('input[data-question-type="nps_rate"]');
                input.value = '11';
                (await waitFor(finish)).click();
                const error = await waitFor('.o_survey_question_error.slide_in > span');
                if (error.textContent !== 'Answer is not in the right range') {
                    throw new Error('The survey must reject an invalid NPS rating');
                }
                (await waitFor('.nps_rate > label[for="num9"]')).click();
                if (input.value !== '9') {
                    throw new Error('Clicking the ninth rating must select 9');
                }
                (await waitFor(finish)).click();
                await waitFor('.o_survey_finished');
                console.log('test successful');
            })().catch(error => console.error(error));
            """,
            timeout=30,
        )
        line = self.env["survey.user_input.line"].search(
            [("question_id", "=", question.id)]
        )
        self.assertEqual(line.value_numerical_box, 9)
        self.assertEqual(line.value_nps, 1)
        self.assertEqual(line.user_input_id.state, "done")
