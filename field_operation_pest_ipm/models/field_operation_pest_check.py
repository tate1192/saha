# field_operation_pest_ipm/models/field_operation_pest_check.py

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

CHECK_RESULT_SELECTION = [
    ("clear", "No Activity"),
    ("activity", "Activity Found"),
]

STATION_CONDITION_SELECTION = [
    ("ok", "OK"),
    ("damaged", "Damaged"),
    ("missing", "Missing"),
    ("needs_cleaning", "Needs Cleaning"),
]


class FieldOperationPestCheck(models.Model):
    """Routine monitoring visit to a station, including zero-activity checks."""

    _name = "field.operation.pest.check"
    _description = "Pest Control Station Check"
    _order = "check_date desc, id desc"

    name = fields.Char(
        string="Reference",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
        index=True,
    )
    station_id = fields.Many2one(
        "field.operation.pest.station",
        string="Station",
        required=True,
        ondelete="restrict",
        index=True,
    )
    site_id = fields.Many2one(
        "field.operation.pest.site",
        string="Site",
        related="station_id.site_id",
        store=True,
        index=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        related="station_id.partner_id",
        store=True,
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        related="station_id.company_id",
        store=True,
        index=True,
    )
    check_date = fields.Date(
        string="Check Date",
        required=True,
        default=fields.Date.context_today,
        index=True,
    )
    user_id = fields.Many2one(
        "res.users",
        string="Inspector",
        required=True,
        default=lambda self: self.env.user,
        index=True,
    )
    operation_id = fields.Many2one(
        "field.operation",
        string="Service",
        ondelete="set null",
        index=True,
        help="Field operation during which the station was checked.",
    )
    result = fields.Selection(
        CHECK_RESULT_SELECTION,
        string="Result",
        required=True,
        default="clear",
        index=True,
    )
    station_condition = fields.Selection(
        STATION_CONDITION_SELECTION,
        string="Station Condition",
        required=True,
        default="ok",
    )
    next_check_date = fields.Date(string="Next Check", index=True)
    photo = fields.Binary(string="Photo", attachment=True)
    note = fields.Text(string="Notes")
    detection_ids = fields.One2many(
        "field.operation.pest.detection",
        "check_id",
        string="Detections",
    )
    detection_count = fields.Integer(
        string="Detection Count", compute="_compute_detection_count"
    )

    _name_uniq = models.Constraint(
        "unique(name)",
        "A station check with this reference already exists!",
    )

    @api.depends("detection_ids")
    def _compute_detection_count(self):
        for check in self:
            check.detection_count = len(check.detection_ids)

    @api.constrains("operation_id")
    def _check_operation_consistency(self):
        for check in self:
            service = check.operation_id
            if not service:
                continue
            if service.service_type_id.type != "pest":
                raise ValidationError(
                    _("The linked service must be a pest control service.")
                )
            if service.partner_id and service.partner_id != check.partner_id:
                raise ValidationError(
                    _(
                        "The linked service must belong to the same customer as"
                        " the check."
                    )
                )
            if service.company_id != check.company_id:
                raise ValidationError(
                    _(
                        "The linked service must belong to the same company as"
                        " the check."
                    )
                )

    @api.constrains("check_date", "next_check_date")
    def _check_dates(self):
        for check in self:
            if check.next_check_date and check.next_check_date < check.check_date:
                raise ValidationError(
                    _("The next check date cannot be before the check date.")
                )

    @api.constrains("result", "detection_ids")
    def _check_clear_has_no_detections(self):
        for check in self:
            if check.result == "clear" and check.detection_ids:
                raise ValidationError(
                    _("A clear check cannot have linked detections.")
                )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "field.pest.check"
                ) or _("New")
        return super().create(vals_list)

    def action_view_detections(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Detections"),
            "res_model": "field.operation.pest.detection",
            "view_mode": "list,form",
            "domain": [("check_id", "=", self.id)],
            "context": {
                "default_check_id": self.id,
                "default_station_id": self.station_id.id,
                "default_detection_date": self.check_date,
            },
        }
