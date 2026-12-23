# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError, ValidationError
from odoo.tests import HttpCase, tagged

from odoo.addons.survey.tests import common


class TestSurvey(common.SurveyCase):
    def setUp(self):
        super().setUp()
        User = self.env["res.users"].with_context(no_reset_password=True)
        (group_survey_user, group_employee) = (
            self.ref("survey.group_survey_user"),
            self.ref("base.group_user"),
        )
        self.survey_manager = User.create(
            {
                "name": "Nerea Riera",
                "login": "Riera",
                "email": "nerea.riera@example.com",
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
                    "title": "Test Star Rate",
                    "page_id": self.page1.id,
                    "question_type": "star_rate",
                    "validation_required": True,
                }
            )
        )
        self.answer_tag1 = f"{self.survey1.id}_{self.page1.id}_{self.question1.id}"
        self._type_match["star_rate"] = ("numerical_box", "value_numerical_box")

    def test_01_question_star_rate_with_error_values(self):
        error_results = [
            ("aaa", "This is not a number"),
            ("-1", "Answer is not in the right range"),
            ("6", "Answer is not in the right range"),
        ]
        for i in range(len(error_results)):
            self.assertEqual(
                self.question1.validate_star_rate(
                    {self.answer_tag1: error_results[i][0]}, self.answer_tag1
                ),
                {self.answer_tag1: error_results[i][1]},
            )

    def test_validate_question_for_star_rate(self):
        question = self.question1
        self.assertFalse(question.validate_question(""))
        for answer in ("0", " 3 ", "5"):
            with self.subTest(answer=answer):
                self.assertFalse(question.validate_question(answer))

        for answer, message in (
            ("aaa", "This is not a number"),
            ("-1", "Answer is not in the right range"),
            ("6", "Answer is not in the right range"),
        ):
            with self.subTest(answer=answer):
                self.assertEqual(
                    question.validate_question(answer), {question.id: message}
                )

        question.write(
            {"constr_mandatory": True, "constr_error_msg": "Select a rating"}
        )
        for answer in ([], "", "   ", "0"):
            with self.subTest(answer=answer):
                self.assertEqual(
                    question.validate_question(answer), {question.id: "Select a rating"}
                )
        self.assertEqual(
            question.validate_star_rate({self.answer_tag1: ""}, self.answer_tag1),
            {self.answer_tag1: "Select a rating"},
        )

    def test_02_question_star_rate_with_valid_values(self):
        for i in ("0", "3", "5"):
            self.user_input1._save_lines(question=self.question1, answer=i)
            self.assertEqual(
                self.user_input1.user_input_line_ids.filtered(
                    lambda r: r.question_id == self.question1
                ).value_numerical_box,
                float(i),
            )

    def test_03_question_star_rate_with_constr_mandatory(self):
        self.question1.constr_mandatory = True
        with self.assertRaises(ValidationError):
            self.user_input1._save_lines(question=self.question1, answer="0")

    def test_star_rate_statistics_ignore_skipped_answers(self):
        question = self.question1
        for answer in ("3", "5", "5", ""):
            user_input = self.user_input1.copy()
            user_input._save_lines(question, answer)

        lines = self.env["survey.user_input.line"].search(
            [("question_id", "=", question.id)]
        )
        self.assertEqual(len(lines.filtered("skipped")), 1)
        self.assertEqual(
            question._get_stats_summary_data(lines),
            {
                "numerical_min": 3,
                "numerical_max": 5,
                "numerical_average": 4.33,
                "common_lines": [(5, 2), (3, 1)],
                "right_inputs_count": 0,
            },
        )

    def test_star_rate_answer_constraints(self):
        self.user_input1._save_lines(self.question1, "3")
        line = self.user_input1.user_input_line_ids
        with (
            self.assertRaisesRegex(ValidationError, "must have numeric answer"),
            self.cr.savepoint(),
        ):
            line.write({"answer_type": "char_box", "value_char_box": "three"})
        with (
            self.assertRaisesRegex(ValidationError, "not in the right range"),
            self.cr.savepoint(),
        ):
            line.value_numerical_box = 6

    def test_star_rate_does_not_overwrite_when_forbidden(self):
        self.user_input1._save_lines(self.question1, "3", overwrite_existing=False)
        with self.assertRaisesRegex(UserError, "cannot be overwritten"):
            self.user_input1._save_lines(self.question1, "5", overwrite_existing=False)
        self.assertEqual(self.user_input1.user_input_line_ids.value_numerical_box, 3)

    def test_text_question_uses_standard_validation_and_storage(self):
        question = self.question1.copy(
            {"question_type": "char_box", "validation_required": False}
        )
        self.assertFalse(question.validate_question("Good experience"))
        self.user_input1._save_lines(question, "Good experience")
        line = self.user_input1.user_input_line_ids
        self.assertEqual(line.answer_type, "char_box")
        self.assertEqual(line.value_char_box, "Good experience")
        self.assertEqual(question._get_stats_summary_data(line), {})


@tagged("post_install", "-at_install")
class TestSurveySubmission(HttpCase):
    def test_star_rate_submission(self):
        survey = self.env["survey.survey"].create(
            {"title": "Rate your experience", "questions_layout": "one_page"}
        )
        question = self.env["survey.question"].create(
            {
                "survey_id": survey.id,
                "title": "How was your experience?",
                "question_type": "star_rate",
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
                const input = await waitFor('input[data-question-type="star_rate"]');
                input.value = '6';
                (await waitFor(finish)).click();
                const error = await waitFor('.o_survey_question_error.slide_in > span');
                if (error.textContent !== 'Answer is not in the right range') {
                    throw new Error('The survey must reject an out-of-range rating');
                }
                (await waitFor('.rate > label[for="star3"]')).click();
                if (input.value !== '3') {
                    throw new Error('The third star must select a rating of 3');
                }
                (await waitFor(finish)).click();
                await waitFor('.o_survey_finished');
                console.log('test successful');
            })().catch(error => console.error(error));
            """,
            timeout=30,
        )
        lines = self.env["survey.user_input.line"].search(
            [("question_id", "=", question.id)]
        )
        self.assertEqual(lines.value_numerical_box, 3)
        self.assertEqual(lines.user_input_id.state, "done")
