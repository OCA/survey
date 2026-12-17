# Copyright 2026 STeSI Consulting
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import http
from odoo.http import request

from odoo.addons.survey.controllers.main import Survey


class SurveyBinary(Survey):
    def _get_binary_answer_sudo(self, survey_token, answer_token, binary_id):
        """Return the uploaded file ``binary_id`` when it belongs to the answer
        identified by the tokens, with the access rules of the printable view
        of that answer (``/survey/print``): the answer token is the credential.
        """
        access_data = self._get_access_data(
            survey_token, answer_token, ensure_token=True, check_partner=False
        )
        validity_code = access_data["validity_code"]
        if validity_code is not True and (
            access_data["has_survey_access"]
            or validity_code not in ("survey_closed", "survey_void", "answer_deadline")
        ):
            return request.env["survey.user_input.line_binary"]
        answer_sudo = access_data["answer_sudo"]
        return answer_sudo.user_input_line_ids.answer_binary_ids.filtered(
            lambda binary: binary.id == binary_id
        )

    @http.route(
        "/survey/get_binary_answer/<string:survey_token>/<string:answer_token>"
        "/<int:binary_id>",
        type="http",
        auth="public",
        website=True,
        sitemap=False,
    )
    def survey_get_binary_answer(
        self, survey_token, answer_token, binary_id, download=False, **kwargs
    ):
        binary_sudo = self._get_binary_answer_sudo(
            survey_token, answer_token, binary_id
        )
        if not binary_sudo:
            return request.not_found()
        stream = request.env["ir.binary"]._get_stream_from(
            binary_sudo, "value_binary", filename=binary_sudo.filename
        )
        # Only images are displayed inline, any other file is downloaded
        return stream.get_response(
            as_attachment=bool(download) or not binary_sudo.is_binary_image
        )
