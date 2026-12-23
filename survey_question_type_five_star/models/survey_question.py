# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import collections

from odoo import _, fields, models


class SurveyQuestion(models.Model):
    _inherit = "survey.question"

    question_type = fields.Selection(
        selection_add=[("star_rate", "Five Stars Rating")],
        ondelete={"star_rate": "set null"},
    )

    def _get_stats_summary_data(self, user_input_lines):
        stats = super()._get_stats_summary_data(user_input_lines)
        if self.question_type in ["star_rate"]:
            stats.update(self._get_stats_summary_data_numerical(user_input_lines))
            stats.update(
                {
                    "common_lines": collections.Counter(
                        user_input_lines.filtered(lambda line: not line.skipped).mapped(
                            "value_numerical_box"
                        )
                    ).most_common(5),
                    "right_inputs_count": len(
                        user_input_lines.filtered(
                            lambda line: line.answer_is_correct
                        ).mapped("user_input_id")
                    ),
                }
            )
        return stats

    def validate_question(self, answer, comment=None):
        if self.question_type == "star_rate":
            if isinstance(answer, str):
                answer = answer.strip()
            if answer:
                return self.validate_star_rate({self.id: str(answer)}, self.id)
        return super().validate_question(answer, comment)

    def validate_star_rate(self, post, answer_tag):
        self.ensure_one()
        errors = {}
        answer = post[answer_tag].strip()
        # Empty answer to mandatory question
        if self.constr_mandatory and not answer:
            errors[answer_tag] = self.constr_error_msg or _(
                "This question requires an answer."
            )
        # Checks if user input is a number
        if answer:
            try:
                floatanswer = float(answer)
            except ValueError:
                errors.update({answer_tag: _("This is not a number")})
                return errors
            # Answer is not in the right range
            else:
                # 0 answer to mandatory question
                if self.constr_mandatory and floatanswer == 0:
                    errors[answer_tag] = self.constr_error_msg or _(
                        "This question requires an answer."
                    )
                if not (0 <= floatanswer <= 5):
                    errors.update({answer_tag: _("Answer is not in the right range")})
        return errors
