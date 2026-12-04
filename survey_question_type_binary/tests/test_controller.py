# Copyright 2026 STeSI Consulting
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import base64

from odoo.tests import HttpCase, tagged
from odoo.tools import file_open


@tagged("post_install", "-at_install")
class TestSurveyBinaryController(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.survey = cls.env["survey.survey"].create(
            {
                "title": "Upload survey",
                "access_mode": "public",
                "users_login_required": False,
                "questions_layout": "one_page",
            }
        )
        cls.question = cls.env["survey.question"].create(
            {
                "title": "Upload a file",
                "survey_id": cls.survey.id,
                "question_type": "multi_binary",
            }
        )
        with file_open(
            "survey_question_type_binary/static/description/icon.png", "rb"
        ) as image:
            cls.png = image.read()
        cls.pdf = b"%PDF-1.4\n%%EOF\n"
        cls.answer, cls.image, cls.document = cls._create_answer(
            cls.survey, cls.question
        )
        cls.other_answer, cls.other_image, __ = cls._create_answer(
            cls.survey, cls.question
        )

    @classmethod
    def _create_answer(cls, survey, question):
        answer = cls.env["survey.user_input"].create({"survey_id": survey.id})
        answer.save_lines(
            question,
            [
                {"data": base64.b64encode(cls.png), "filename": "image.png"},
                {"data": base64.b64encode(cls.pdf), "filename": "document.pdf"},
            ],
        )
        binaries = answer.user_input_line_ids.answer_binary_ids
        image = binaries.filtered("is_binary_image")
        return answer, image, binaries - image

    def _url(self, binary, answer=None, survey=None):
        return "/survey/get_binary_answer/{}/{}/{}".format(
            (survey or self.survey).access_token,
            (answer or self.answer).access_token,
            binary.id,
        )

    def test_01_image_displayed_inline(self):
        response = self.url_open(self._url(self.image))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.png)
        self.assertEqual(response.headers["Content-Type"], "image/png")
        self.assertNotIn("attachment", response.headers.get("Content-Disposition", ""))
        self.assertEqual(
            response.headers["Content-Security-Policy"], "default-src 'none'"
        )

    def test_02_other_files_downloaded(self):
        response = self.url_open(self._url(self.document))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.pdf)
        self.assertIn("attachment", response.headers["Content-Disposition"])
        self.assertIn("document.pdf", response.headers["Content-Disposition"])

    def test_03_file_of_another_answer_not_found(self):
        """Valid tokens of an answer do not give access to other answers' files"""
        response = self.url_open(self._url(self.other_image))
        self.assertEqual(response.status_code, 404)
        response = self.url_open(self._url(self.other_image, answer=self.other_answer))
        self.assertEqual(response.status_code, 200)

    def test_04_wrong_tokens_not_found(self):
        other_survey = self.survey.copy()
        for url in (
            "/survey/get_binary_answer/{}/{}/{}".format(
                self.survey.access_token, "wrong-token", self.image.id
            ),
            self._url(self.image, survey=other_survey),
        ):
            self.assertEqual(self.url_open(url).status_code, 404, url)

    def test_05_internal_user_without_survey_rights(self):
        """The participant sees their file even without access to the model"""
        self.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "Employee without survey rights",
                "login": "employee_no_survey",
                "password": "employee_no_survey",
                "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
            }
        )
        self.authenticate("employee_no_survey", "employee_no_survey")
        response = self.url_open(
            "/web/image?model={}&id={}&field=value_binary".format(
                self.image._name, self.image.id
            )
        )
        self.assertNotEqual(response.content, self.png)
        response = self.url_open(self._url(self.image))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.png)

    def test_06_print_page_uses_token_route(self):
        response = self.url_open(
            "/survey/print/{}?answer_token={}".format(
                self.survey.access_token, self.answer.access_token
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(self._url(self.image), response.text)
        self.assertIn(self._url(self.document) + "?download=1", response.text)
        self.assertNotIn(
            "/web/image?model=survey.user_input.line_binary", response.text
        )
