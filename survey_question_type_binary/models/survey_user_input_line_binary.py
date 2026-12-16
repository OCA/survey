# Copyright 2023 Jose Zambudio - Aures Tic <jose@aurestic.es>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import base64

from odoo import api, fields, models
from odoo.tools.mimetypes import guess_mimetype
from odoo.tools.misc import limited_field_access_token

VALID_MIMETYPES = [
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/bmp",
    "image/svg+xml",
    "image/x-icon",
]


class SurveyUserInputLineBinary(models.Model):
    _name = "survey.user_input.line_binary"
    _description = "Survey User Input Line Binary"

    input_line_id = fields.Many2one(
        comodel_name="survey.user_input.line",
        required=True,
        readonly=True,
        ondelete="cascade",
    )
    value_binary = fields.Binary(
        required=True,
        readonly=True,
    )
    filename = fields.Char(
        required=True,
        readonly=True,
    )
    value_binary_type = fields.Char(
        compute="_compute_binary_data",
        store=True,
        readonly=True,
    )
    value_binary_access_token = fields.Char(
        compute="_compute_value_binary_access_token",
        help="Token granting access to the file through /web/image, so that "
        "respondents can see their own uploads without widening the ACLs.",
    )
    value_binary_size = fields.Integer(
        compute="_compute_binary_data",
        store=True,
        readonly=True,
    )
    is_binary_image = fields.Boolean(
        compute="_compute_binary_data",
        store=True,
        readonly=True,
    )

    @api.depends("value_binary")
    def _compute_binary_data(self):
        for input_line in self:
            input_line.value_binary_type = guess_mimetype(
                base64.b64decode(input_line.value_binary)
            )
            input_line.value_binary_size = (len(input_line.value_binary) * 3) / 4 - str(
                input_line.value_binary
            ).count("=", -2)
            input_line.is_binary_image = input_line.value_binary_type in VALID_MIMETYPES

    @api.depends("value_binary")
    def _compute_value_binary_access_token(self):
        for binary in self:
            binary.value_binary_access_token = (
                limited_field_access_token(binary, "value_binary")
                if binary.value_binary
                else False
            )
