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
