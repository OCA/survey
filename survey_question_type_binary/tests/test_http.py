# Copyright 2023 Jose Zambudio - Aures Tic <jose@aurestic.es>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import base64

from odoo.tests import HttpCase, tagged
from odoo.tools.misc import file_path


@tagged("post_install", "-at_install")
class TestSurveyBinaryHttp(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.survey = cls.env["survey.survey"].create({"title": "Binary survey"})
        cls.page = cls.env["survey.question"].create(
            {
                "title": "Page",
                "survey_id": cls.survey.id,
                "sequence": 1,
                "is_page": True,
            }
        )
        cls.question = cls.env["survey.question"].create(
            {
                "title": "Upload a file",
                "survey_id": cls.survey.id,
                "page_id": cls.page.id,
                "sequence": 10,
                "question_type": "binary",
                "allowed_filemimetypes": "image/png",
                "max_filesize": 2097152,
            }
        )
        with open(
            file_path("survey_question_type_binary/static/description/icon.png"), "rb"
        ) as image:
            cls.image_base64 = base64.b64encode(image.read())
        cls.image = base64.b64decode(cls.image_base64)
        cls.user_input = cls.env["survey.user_input"].create(
            {"survey_id": cls.survey.id}
        )
        cls.user_input._mark_in_progress()
        cls.user_input._save_lines(
            cls.question,
            {"data": cls.image_base64.decode(), "filename": "photo.png"},
        )
        cls.binary = cls.user_input.user_input_line_ids.answer_binary_ids

    def test_01_public_can_read_own_upload_with_token(self):
        url = (
            "/web/image?model=survey.user_input.line_binary"
            f"&id={self.binary.id}&field=value_binary"
        )
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.content, self.image)
        response = self.url_open(
            f"{url}&access_token={self.binary.value_binary_access_token}"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.image)

    def test_02_print_page_links_the_upload_with_a_token(self):
        response = self.url_open(
            f"/survey/print/{self.survey.access_token}"
            f"?answer_token={self.user_input.access_token}"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            f"id={self.binary.id}&amp;field=value_binary&amp;access_token=",
            response.text,
        )

    def _submit_page(self, survey, user_input, page, values):
        response = self.opener.post(
            url=f"{survey.get_base_url()}/survey/submit/"
            f"{survey.access_token}/{user_input.access_token}",
            json={"params": dict(values, page_id=page.id)},
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["result"][1]

    def test_03_go_back_to_answered_mandatory_question(self):
        survey = self.env["survey.survey"].create(
            {
                "title": "Roaming binary survey",
                "questions_layout": "page_per_section",
                "users_can_go_back": True,
            }
        )
        page_1, page_2 = self.env["survey.question"].create(
            [
                {
                    "title": "Files",
                    "survey_id": survey.id,
                    "sequence": 1,
                    "is_page": True,
                },
                {
                    "title": "End",
                    "survey_id": survey.id,
                    "sequence": 3,
                    "is_page": True,
                },
            ]
        )
        question = self.env["survey.question"].create(
            {
                "title": "Your photo",
                "survey_id": survey.id,
                "sequence": 2,
                "page_id": page_1.id,
                "question_type": "binary",
                "constr_mandatory": True,
            }
        )
        self.env["survey.question"].create(
            {
                "title": "Comments",
                "survey_id": survey.id,
                "sequence": 4,
                "page_id": page_2.id,
                "question_type": "char_box",
            }
        )
        user_input = self.env["survey.user_input"].create({"survey_id": survey.id})
        user_input._mark_in_progress()

        # nothing uploaded: required, with the default message
        result = self._submit_page(survey, user_input, page_1, {})
        self.assertEqual(result.get("error"), "validation")
        self.assertEqual(
            result["fields"], {str(question.id): "This question requires an answer."}
        )

        self._submit_page(
            survey,
            user_input,
            page_1,
            {
                str(question.id): [
                    {"data": self.image_base64.decode(), "filename": "photo.png"}
                ]
            },
        )
        line = user_input.user_input_line_ids.filtered(
            lambda r: r.question_id == question
        )
        self.assertEqual(line.answer_binary_ids.mapped("filename"), ["photo.png"])

        # back on the page: the input is hidden and the file is not sent again
        result = self._submit_page(survey, user_input, page_1, {})
        self.assertNotEqual(result.get("error"), "validation")
        line = user_input.user_input_line_ids.filtered(
            lambda r: r.question_id == question
        )
        self.assertEqual(line.answer_binary_ids.mapped("filename"), ["photo.png"])

    def test_04_internal_user_without_survey_rights_reads_own_upload(self):
        """The token keeps working for respondents without access to the model"""
        self.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "Employee without survey rights",
                "login": "employee_no_survey",
                "password": "employee_no_survey",
                "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
            }
        )
        self.authenticate("employee_no_survey", "employee_no_survey")
        url = (
            "/web/image?model=survey.user_input.line_binary"
            f"&id={self.binary.id}&field=value_binary"
        )
        self.assertNotEqual(self.url_open(url).content, self.image)
        response = self.url_open(
            f"{url}&access_token={self.binary.value_binary_access_token}"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.image)

    def test_05_print_page_links_other_files_for_download(self):
        question = self.env["survey.question"].create(
            {
                "title": "Upload a PDF",
                "survey_id": self.survey.id,
                "page_id": self.page.id,
                "sequence": 20,
                "question_type": "binary",
                "allowed_filemimetypes": "application/pdf",
            }
        )
        user_input = self.env["survey.user_input"].create({"survey_id": self.survey.id})
        user_input._mark_in_progress()
        pdf = b"%PDF-1.4\n%%EOF\n"
        user_input._save_lines(
            question,
            {"data": base64.b64encode(pdf).decode(), "filename": "document.pdf"},
        )
        binary = user_input.user_input_line_ids.answer_binary_ids
        response = self.url_open(
            f"/survey/print/{self.survey.access_token}"
            f"?answer_token={user_input.access_token}"
        )
        self.assertEqual(response.status_code, 200)
        url = (
            "/web/content?model=survey.user_input.line_binary"
            f"&id={binary.id}&field=value_binary&filename_field=filename"
            f"&download=true&access_token={binary.value_binary_access_token}"
        )
        self.assertIn(url.replace("&", "&amp;"), response.text)
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, pdf)
        self.assertIn("attachment", response.headers["Content-Disposition"])
        self.assertIn("document.pdf", response.headers["Content-Disposition"])

    def test_06_submit_with_a_wrong_answer_token(self):
        response = self.opener.post(
            url=f"{self.survey.get_base_url()}/survey/submit/"
            f"{self.survey.access_token}/wrong-token",
            json={"params": {"page_id": self.page.id}},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result"][1], {"error": "token_wrong"})
