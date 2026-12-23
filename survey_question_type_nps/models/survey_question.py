# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import collections

from odoo import _, fields, models


class SurveyQuestion(models.Model):
    _inherit = "survey.question"

    question_type = fields.Selection(selection_add=[("nps_rate", "NPS Rating")])

    def _get_stats_summary_data(self, user_input_lines):
        stats = super()._get_stats_summary_data(user_input_lines)
        if self.question_type == "nps_rate":
            stats.update(self._get_stats_summary_data_numerical(user_input_lines))
            all_nps = user_input_lines.filtered(lambda line: not line.skipped).mapped(
                "value_numerical_box"
            )
            stats.update(
                {
                    "common_lines": collections.Counter(all_nps).most_common(5),
                    "right_inputs_count": len(
                        user_input_lines.filtered(
                            lambda line: line.answer_is_correct
                        ).mapped("user_input_id")
                    ),
                    "average_nps": round(sum(all_nps) / len(all_nps), 2)
                    if all_nps
                    else 0.0,
                }
            )
        return stats

    def validate_question(self, answer, comment=None):
        if self.question_type == "nps_rate":
            if isinstance(answer, str):
                answer = answer.strip()
            if answer:
                return self.validate_nps_rate({self.id: str(answer)}, self.id)
        return super().validate_question(answer, comment)

    def validate_nps_rate(self, post, answer_tag):
        self.ensure_one()
        answer = post[answer_tag].strip()
        if answer:
            try:
                value = float(answer)
            except ValueError:
                return {answer_tag: _("This is not a number")}
            if not 0 <= value <= 10:
                return {answer_tag: _("Answer is not in the right range")}
            if value:
                return {}
        if self.constr_mandatory:
            return {
                answer_tag: self.constr_error_msg
                or _("This question requires an answer.")
            }
        return {}
