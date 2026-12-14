# Copyright 2023 Jose Zambudio - Aures Tic <jose@aurestic.es>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import base64

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import file_path

from odoo.addons.survey.tests import common


class TestSurvey(common.SurveyCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        User = cls.env["res.users"].with_context(no_reset_password=True)
        (group_survey_user, group_employee) = (
            cls.env.ref("survey.group_survey_user").id,
            cls.env.ref("base.group_user").id,
        )
        cls.survey_manager = User.create(
            {
                "name": "Maria Riera",
                "login": "Riera",
                "email": "maria.riera@example.com",
                "groups_id": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("survey.group_survey_manager").id,
                            group_survey_user,
                            group_employee,
                        ],
                    )
                ],
            }
        )
        cls.survey1 = (
            cls.env["survey.survey"]
            .with_user(cls.survey_manager)
            .create({"title": "S0", "page_ids": [(0, 0, {"title": "P0"})]})
        )
        cls.page1 = (
            cls.env["survey.question"]
            .with_user(cls.survey_manager)
            .create(
                {
                    "title": "First page",
                    "survey_id": cls.survey1.id,
                    "sequence": 1,
                    "is_page": True,
                }
            )
        )
        cls.user_input1 = (
            cls.env["survey.user_input"]
            .with_user(cls.survey_manager)
            .create(
                {
                    "survey_id": cls.survey1.id,
                    "partner_id": cls.survey_manager.partner_id.id,
                }
            )
        )
        cls.question_binary = (
            cls.env["survey.question"]
            .with_user(cls.survey_manager)
            .create(
                {
                    "title": "Test Binary",
                    "page_id": cls.page1.id,
                    "question_type": "binary",
                    "allowed_filemimetypes": "application/pdf",
                    "max_filesize": 1024,
                    "constr_mandatory": True,
                    "validation_required": True,
                }
            )
        )
        cls.question_multi_binary = (
            cls.env["survey.question"]
            .with_user(cls.survey_manager)
            .create(
                {
                    "title": "Test Binary",
                    "page_id": cls.page1.id,
                    "question_type": "multi_binary",
                    "allowed_filemimetypes": "image/png",
                    "max_filesize": 2097152,
                    "validation_required": True,
                }
            )
        )
        with open(
            file_path("survey_question_type_binary/static/description/icon.png"), "rb"
        ) as img:
            cls.image_base64 = base64.b64encode(img.read())
        with open(
            file_path("survey_question_type_binary/static/description/index.html"),
            "rb",
        ) as f:
            cls.html = base64.b64encode(f.read())

    def test_01_question_binary_with_error_values(self):
        self.assertEqual(
            self.question_binary.validate_question({}),
            {self.question_binary.id: "This question requires an answer."},
        )
        self.assertEqual(
            self.question_binary.validate_question({"data": b""}),
            {self.question_binary.id: "This question requires an answer."},
        )
        self.assertEqual(
            self.question_binary.validate_question({"data": "This is not a file"}),
            {self.question_binary.id: "This is not a file"},
        )
        self.assertEqual(
            self.question_binary.validate_question({"data": self.image_base64}),
            {
                self.question_binary.id: (
                    "Only files with application/pdf mime types are allowed."
                )
            },
        )
        self.question_binary.allowed_filemimetypes = "image/png"
        self.assertEqual(
            self.question_binary.validate_question({"data": self.image_base64}),
            {self.question_binary.id: f"The file cannot exceed {1 / 1024}MB in size."},
        )

    def test_02_question_binary_with_valid_values(self):
        self.question_binary.max_filesize = 2097152  # Increse to 2.0MB
        self.question_binary.allowed_filemimetypes = "image/png"
        self.assertEqual(
            self.question_binary.validate_question({"data": self.image_base64}),
            {},
        )
        self.user_input1._save_lines(
            question=self.question_binary,
            answer={
                "data": self.image_base64,
                "filename": "test image.png",
            },
        )
        self.assertTrue(
            self.user_input1.user_input_line_ids.filtered(
                lambda r: r.question_id == self.question_binary
            ).answer_binary_ids,
        )

    def test_03_question_multi_binary_with_valid_values(self):
        self.assertEqual(
            self.question_multi_binary.validate_question(
                [
                    {"data": self.image_base64},
                    {"data": self.image_base64},
                    {"data": self.image_base64},
                    {"data": self.image_base64},
                ]
            ),
            {},
        )

    def test_04_question_binary_data(self):
        self.user_input1._save_lines(
            question=self.question_multi_binary,
            answer=[
                {
                    "data": self.image_base64,
                    "filename": "test image.png",
                }
            ],
        )
        answer = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == self.question_multi_binary
        ).answer_binary_ids
        self.assertTrue(
            answer.is_binary_image,
        )
        self.assertEqual(answer.value_binary_type, "image/png")
        self.assertEqual(answer.value_binary_size, 9455)

    def test_05_validate_question_non_binary(self):
        # covers: validate_question → super() for non-binary question types (line 32)
        q_char = self.env["survey.question"].create(
            {
                "title": "Text Question",
                "survey_id": self.survey1.id,
                "question_type": "char_box",
                "constr_mandatory": False,
            }
        )
        result = q_char.validate_question("some answer")
        self.assertEqual(result, {})

    def test_06_save_lines_non_binary(self):
        # covers: _save_lines → super() for non-binary question types (line 28)
        q_char = self.env["survey.question"].create(
            {
                "title": "Text Question 2",
                "survey_id": self.survey1.id,
                "question_type": "char_box",
            }
        )
        self.user_input1._save_lines(question=q_char, answer="hello")
        line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == q_char
        )
        self.assertEqual(line.value_char_box, "hello")

    def test_07_check_answer_type_skipped_empty_binary(self):
        # covers: _check_answer_type_skipped ValidationError when answer_binary_ids
        # is empty for a binary-type line
        with self.assertRaises(ValidationError):
            self.env["survey.user_input.line"].create(
                {
                    "user_input_id": self.user_input1.id,
                    "question_id": self.question_binary.id,
                    "answer_type": "binary",
                }
            )

    def test_08_check_binary_answer_max_filesize(self):
        # covers: _check_binary_answer ValidationError when file exceeds max_filesize
        # question_binary.max_filesize=1024 bytes; image is ~9455 bytes
        with self.assertRaises(ValidationError):
            self.env["survey.user_input.line"].create(
                {
                    "user_input_id": self.user_input1.id,
                    "question_id": self.question_binary.id,
                    "answer_type": "binary",
                    "answer_binary_ids": [
                        (
                            0,
                            0,
                            {
                                "value_binary": self.image_base64,
                                "filename": "test.png",
                            },
                        )
                    ],
                }
            )

    def test_09_check_binary_answer_mimetype(self):
        # covers: _check_binary_answer ValidationError when mimetype not allowed
        # question has large max_filesize so only the mimetype check fires
        q_pdf_only = self.env["survey.question"].create(
            {
                "title": "PDF Only Question",
                "survey_id": self.survey1.id,
                "question_type": "binary",
                "allowed_filemimetypes": "application/pdf",
                "max_filesize": 10485760,
            }
        )
        with self.assertRaises(ValidationError):
            self.env["survey.user_input.line"].create(
                {
                    "user_input_id": self.user_input1.id,
                    "question_id": q_pdf_only.id,
                    "answer_type": "binary",
                    "answer_binary_ids": [
                        (
                            0,
                            0,
                            {
                                "value_binary": self.image_base64,
                                "filename": "test.png",
                            },
                        )
                    ],
                }
            )

    def test_10_compute_display_name(self):
        # covers: _compute_display_name for binary (shows filename),
        # multi_binary (shows file count), and non-binary (uses super display_name)
        q_char = self.env["survey.question"].create(
            {
                "title": "Char Question Display",
                "survey_id": self.survey1.id,
                "question_type": "char_box",
            }
        )
        self.user_input1._save_lines(question=q_char, answer="hello")
        char_line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == q_char
        )
        # Non-binary line: both ifs in _compute_display_name short-circuit to False
        self.assertTrue(char_line.display_name)

        q_bin = self.env["survey.question"].create(
            {
                "title": "Image Binary Question",
                "survey_id": self.survey1.id,
                "question_type": "binary",
                "allowed_filemimetypes": "image/png",
                "max_filesize": 10485760,
            }
        )
        self.user_input1._save_lines(
            question=q_bin,
            answer={"data": self.image_base64, "filename": "photo.png"},
        )
        binary_line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == q_bin
        )
        self.assertEqual(binary_line.display_name, "photo.png")

        self.user_input1._save_lines(
            question=self.question_multi_binary,
            answer=[
                {"data": self.image_base64, "filename": "a.png"},
                {"data": self.image_base64, "filename": "b.png"},
            ],
        )
        multi_line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == self.question_multi_binary
        )
        self.assertIn("2", multi_line.display_name)

    def test_11_save_lines_binary_empty_answer(self):
        # covers: if not answer: answer = [False] branch in _save_lines
        # and: if answer_type in (...) and answer: False in _get_line_answer_values
        q_bin = self.env["survey.question"].create(
            {
                "title": "Empty Binary Question",
                "survey_id": self.survey1.id,
                "question_type": "binary",
                "allowed_filemimetypes": "image/png",
                "max_filesize": 10485760,
            }
        )
        self.user_input1._save_lines(question=q_bin, answer=[])
        line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == q_bin
        )
        self.assertTrue(line.skipped)

    def _create_binary_question(self, **values):
        defaults = {
            "title": "Test Binary",
            "survey_id": self.survey1.id,
            "page_id": self.page1.id,
            "question_type": "binary",
            "allowed_filemimetypes": "image/png",
            "max_filesize": 2097152,
        }
        defaults.update(values)
        return (
            self.env["survey.question"].with_user(self.survey_manager).create(defaults)
        )

    def test_12_save_lines_replaces_previous_files(self):
        self.user_input1._save_lines(
            question=self.question_multi_binary,
            answer=[
                {"data": self.image_base64, "filename": "a.png"},
                {"data": self.image_base64, "filename": "b.png"},
            ],
        )
        self.user_input1._save_lines(
            question=self.question_multi_binary,
            answer=[{"data": self.image_base64, "filename": "c.png"}],
        )
        line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == self.question_multi_binary
        )
        self.assertEqual(len(line), 1)
        self.assertEqual(line.answer_binary_ids.mapped("filename"), ["c.png"])

    def test_13_save_lines_replaces_previous_single_file(self):
        question_binary = self._create_binary_question()
        self.user_input1._save_lines(
            question=question_binary,
            answer={"data": self.image_base64, "filename": "a.png"},
        )
        self.user_input1._save_lines(
            question=question_binary,
            answer={"data": self.image_base64, "filename": "b.png"},
        )
        line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == question_binary
        )
        self.assertEqual(len(line), 1)
        self.assertEqual(line.answer_binary_ids.mapped("filename"), ["b.png"])

    def test_14_save_lines_respects_overwrite_existing(self):
        question_binary = self._create_binary_question()
        self.user_input1._save_lines(
            question=question_binary,
            answer={"data": self.image_base64, "filename": "a.png"},
        )
        with self.assertRaises(UserError):
            self.user_input1._save_lines(
                question=question_binary,
                answer={"data": self.image_base64, "filename": "b.png"},
                overwrite_existing=False,
            )
        line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == question_binary
        )
        self.assertEqual(line.answer_binary_ids.mapped("filename"), ["a.png"])

    def test_15_save_lines_keeps_stored_files_without_new_upload(self):
        question_binary = self._create_binary_question()
        self.user_input1._save_lines(
            question=question_binary,
            answer={"data": self.image_base64, "filename": "a.png"},
        )
        # going back sends no file for a question that already has one
        self.user_input1._save_lines(question=question_binary, answer=[])
        line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == question_binary
        )
        self.assertEqual(len(line), 1)
        self.assertFalse(line.skipped)
        self.assertEqual(line.answer_binary_ids.mapped("filename"), ["a.png"])

    def test_16_binary_question_accepts_a_single_file(self):
        question_binary = self._create_binary_question(constr_mandatory=True)
        answers = [
            {"data": self.image_base64, "filename": "a.png"},
            {"data": self.image_base64, "filename": "b.png"},
        ]
        self.assertEqual(
            question_binary.validate_question(answers),
            {question_binary.id: "Only one file can be uploaded per question."},
        )
        with self.assertRaises(UserError):
            self.user_input1._save_lines(question=question_binary, answer=answers)
        self.assertFalse(
            self.user_input1.user_input_line_ids.filtered(
                lambda r: r.question_id == question_binary
            )
        )

    def test_17_allowed_filemimetypes_not_matched_by_substring(self):
        question_binary = self._create_binary_question(
            allowed_filemimetypes="image/pngx, image/jpegy"
        )
        self.assertEqual(
            question_binary.validate_question(
                {"data": self.image_base64, "filename": "a.png"}
            ),
            {
                question_binary.id: (
                    "Only files with image/jpegy, image/pngx mime types are allowed."
                )
            },
        )

    def test_18_allowed_filemimetypes_list_with_spaces(self):
        question_binary = self._create_binary_question(
            allowed_filemimetypes="image/png, image/jpeg"
        )
        self.assertEqual(
            question_binary.validate_question(
                {"data": self.image_base64, "filename": "a.png"}
            ),
            {},
        )

    def test_19_binary_line_mimetype_constraint_uses_the_configured_list(self):
        question_binary = self._create_binary_question(
            allowed_filemimetypes="image/pngx"
        )
        with self.assertRaises(ValidationError):
            self.user_input1._save_lines(
                question=question_binary,
                answer={"data": self.image_base64, "filename": "a.png"},
            )

    def test_20_save_lines_ignores_an_empty_upload(self):
        question_binary = self._create_binary_question()
        self.user_input1._save_lines(
            question=question_binary,
            answer={"data": "", "filename": "a.png"},
        )
        line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == question_binary
        )
        self.assertEqual(len(line), 1)
        self.assertTrue(line.skipped)
        self.assertFalse(line.answer_binary_ids)

    def test_21_mandatory_error_uses_the_configured_message(self):
        question_binary = self._create_binary_question(
            constr_mandatory=True, constr_error_msg="Please upload your photo."
        )
        self.assertEqual(
            question_binary.validate_question([]),
            {question_binary.id: "Please upload your photo."},
        )

    def test_22_mandatory_question_with_stored_file_accepts_no_new_upload(self):
        question_binary = self._create_binary_question(constr_mandatory=True)
        question = question_binary.with_context(
            survey_binary_user_input_id=self.user_input1.id
        )
        # nothing stored yet: the answer is still required
        self.assertEqual(
            question.validate_question([]),
            {question_binary.id: "This question requires an answer."},
        )
        self.user_input1._save_lines(
            question=question_binary,
            answer={"data": self.image_base64, "filename": "a.png"},
        )
        # going back to the page: the file is stored, nothing is sent again
        self.assertEqual(question.validate_question([]), {})
        self.assertEqual(question.validate_question({"data": ""}), {})
        # without the attempt, validation cannot know about the stored file
        self.assertEqual(
            question_binary.validate_question([]),
            {question_binary.id: "This question requires an answer."},
        )

    def test_23_no_new_upload_does_not_overwrite_when_overwrite_disabled(self):
        question_binary = self._create_binary_question(constr_mandatory=True)
        self.user_input1._save_lines(
            question=question_binary,
            answer={"data": self.image_base64, "filename": "a.png"},
        )
        # keeping the stored file overwrites nothing, so it must not raise
        self.user_input1._save_lines(
            question=question_binary, answer=[], overwrite_existing=False
        )
        line = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == question_binary
        )
        self.assertEqual(line.answer_binary_ids.mapped("filename"), ["a.png"])

    def test_24_binary_answer_access_rights(self):
        """Uploaded files follow the access rights of the survey answers."""
        pdf = base64.b64encode(b"%PDF-1.4\n%%EOF\n")
        self.user_input1._save_lines(
            question=self.question_binary,
            answer={"data": pdf, "filename": "test.pdf"},
        )
        binary = self.user_input1.user_input_line_ids.filtered(
            lambda r: r.question_id == self.question_binary
        ).answer_binary_ids
        User = self.env["res.users"].with_context(no_reset_password=True)
        employee = User.create(
            {
                "name": "Employee without survey rights",
                "login": "employee_no_survey",
                "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
            }
        )
        survey_user = User.create(
            {
                "name": "Survey officer",
                "login": "survey_officer",
                "groups_id": [(6, 0, [self.env.ref("survey.group_survey_user").id])],
            }
        )
        # Internal user without survey rights: no access at all, like the
        # standard survey.user_input.line records
        with self.assertRaises(AccessError):
            binary.with_user(employee).read(["value_binary"])
        with self.assertRaises(AccessError):
            binary.with_user(employee).write({"filename": "tampered.pdf"})
        with self.assertRaises(AccessError):
            self.env["survey.user_input.line_binary"].with_user(employee).create(
                {
                    "input_line_id": binary.input_line_id.id,
                    "value_binary": pdf,
                    "filename": "injected.pdf",
                }
            )
        # Survey user: read only
        self.assertEqual(
            binary.with_user(survey_user).read(["filename"])[0]["filename"],
            "test.pdf",
        )
        with self.assertRaises(AccessError):
            binary.with_user(survey_user).write({"filename": "tampered.pdf"})
        # Survey manager: full access
        binary.with_user(self.survey_manager).write({"filename": "renamed.pdf"})
        self.assertEqual(binary.filename, "renamed.pdf")

    def test_25_line_values_accept_a_single_file(self):
        question_binary = self._create_binary_question()
        vals = self.user_input1._get_line_answer_values(
            question_binary,
            {"data": self.image_base64, "filename": "a.png"},
            "binary",
        )
        self.assertFalse(vals["skipped"])
        self.assertEqual(len(vals["answer_binary_ids"]), 1)
        self.assertEqual(vals["answer_binary_ids"][0][2]["filename"], "a.png")
