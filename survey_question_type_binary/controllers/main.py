# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import http
from odoo.http import request

from odoo.addons.survey.controllers.main import Survey


class SurveyBinary(Survey):
    @http.route()
    def survey_submit(self, survey_token, answer_token, **post):
        # Validation only gets the submitted values: tell it which attempt it
        # validates, so that a mandatory binary question already answered on a
        # previous pass is not reported as missing when the page is submitted
        # again without a new file (the form hides the input once uploaded).
        access_data = self._get_access_data(
            survey_token, answer_token, ensure_token=True
        )
        if access_data["validity_code"] is True:
            request.update_context(
                survey_binary_user_input_id=access_data["answer_sudo"].id
            )
        return super().survey_submit(survey_token, answer_token, **post)
