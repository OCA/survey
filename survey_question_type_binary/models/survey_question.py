# Copyright 2023 Jose Zambudio - Aures Tic <jose@aurestic.es>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import base64

from odoo import fields, models
from odoo.tools.mimetypes import guess_mimetype


class SurveyQuestion(models.Model):
    _inherit = "survey.question"

    question_type = fields.Selection(
        selection_add=[
            ("binary", "Binary"),
            ("multi_binary", "Multiple: Binary"),
        ]
    )
    allowed_filemimetypes = fields.Char(
        help="File mime types separated by commas (E.g: image/png,image/jpeg). "
        "Leave empty to allow any value.",
    )
    max_filesize = fields.Integer(
        default="52428800",
        help="Indicate maximum file size in bytes (Default 50MB). Leave empty "
        "to allow any value.",
    )

    def _get_allowed_mimetypes(self):
        self.ensure_one()
        return {
            mimetype.strip()
            for mimetype in (self.allowed_filemimetypes or "").split(",")
            if mimetype.strip()
        }

    def _get_binary_mandatory_error(self):
        self.ensure_one()
        return self.constr_error_msg or self.env._("This question requires an answer.")

    def _has_stored_binary_answer(self):
        """Whether the attempt being submitted already holds files for this
        question, so that a page submitted again without a new upload keeps
        them instead of failing the mandatory check. The attempt is given by
        the submit route through the context."""
        self.ensure_one()
        user_input_id = self.env.context.get("survey_binary_user_input_id")
        if not user_input_id:
            return False
        return bool(
            self.env["survey.user_input.line"]
            .sudo()
            .search_count(
                [
                    ("user_input_id", "=", user_input_id),
                    ("question_id", "=", self.id),
                    ("answer_binary_ids", "!=", False),
                ],
                limit=1,
            )
        )

    def validate_question(self, answer, comment=None):
        if self.question_type in ("binary", "multi_binary"):
            return self._validate_binary(answer)
        return super().validate_question(answer, comment=comment)

    def _validate_binary(self, answers):
        self.ensure_one()
        errors = {}
        if not isinstance(answers, list | tuple):
            answers = [answers]
        answers = [answer for answer in answers if answer]
        if self.question_type == "binary" and len(answers) > 1:
            errors[self.id] = self.env._("Only one file can be uploaded per question.")
            return errors
        if not answers:
            if self.constr_mandatory and not self._has_stored_binary_answer():
                errors[self.id] = self._get_binary_mandatory_error()
            return errors
        allowed_mimetypes = self._get_allowed_mimetypes()
        for answer in answers:
            try:
                content = base64.b64decode(answer.get("data") or "", validate=True)
            except (TypeError, ValueError):
                errors[self.id] = self.env._("This is not a file")
                return errors
            if not content:
                if self.constr_mandatory and not self._has_stored_binary_answer():
                    errors[self.id] = self._get_binary_mandatory_error()
                    return errors
                continue
            filemimetype = guess_mimetype(content)
            answer.update({"size": len(content), "type": filemimetype})
            if allowed_mimetypes and filemimetype not in allowed_mimetypes:
                errors[self.id] = self.env._(
                    "Only files with %(mimetypes)s mime types are allowed.",
                    mimetypes=", ".join(sorted(allowed_mimetypes)),
                )
                return errors
            if self.max_filesize and len(content) > self.max_filesize:
                errors[self.id] = self.env._(
                    "The file cannot exceed %(max_filesize)sMB in size.",
                    max_filesize=self.max_filesize / 1024 / 1024,
                )
                return errors
        return errors
