# field_operation_pest_ipm/models/field_operation_pest_detection.py

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .field_operation_pest_threshold import THRESHOLD_MODE_SELECTION

SEVERITY_SELECTION = [
    ("low", "Low"),
    ("medium", "Medium"),
    ("high", "High"),
]

OBSERVATION_TYPE_SELECTION = [
    ("live", "Live Pest"),
    ("dead", "Dead Pest"),
    ("droppings", "Droppings"),
    ("damage", "Damage"),
    ("track", "Tracks"),
    ("bait_consumption", "Bait Consumption"),
    ("nest", "Nest"),
    ("other", "Other"),
]


class FieldOperationPestDetection(models.Model):
    _name = "field.operation.pest.detection"
    _description = "Pest Control IPM Detection"
    _order = "detection_date desc, id desc"

    name = fields.Char(string="Summary", compute="_compute_name", store=True)
    station_id = fields.Many2one(
        "field.operation.pest.station",
        string="Station",
        required=True,
        ondelete="cascade",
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
    operation_id = fields.Many2one(
        "field.operation",
        string="Service",
        ondelete="set null",
        index=True,
        help="Field operation during which the detection was recorded.",
    )
    check_id = fields.Many2one(
        "field.operation.pest.check",
        string="Station Check",
        ondelete="restrict",
        index=True,
        help="Optional routine check during which the detection was found.",
    )
    pest_type_id = fields.Many2one(
        "field.operation.pest.type",
        string="Pest Type",
        required=True,
        index=True,
    )
    detection_date = fields.Date(
        string="Detection Date",
        required=True,
        default=fields.Date.context_today,
        index=True,
    )
    observation_type = fields.Selection(
        OBSERVATION_TYPE_SELECTION,
        string="Observation Type",
        required=True,
        default="live",
        help="What was actually observed: a live or dead pest, droppings, "
        "tracks, damage, bait consumption or a nest.",
    )
    count = fields.Integer(
        string="Count",
        required=True,
        default=1,
        aggregator="sum",
        help="Number of pests observed at the station.",
    )
    activity_threshold = fields.Integer(
        string="Threshold",
        readonly=True,
        copy=False,
        index=True,
        help="Effective activity threshold at the time the detection was recorded; "
        "later station or pest type threshold changes do not rewrite history.",
    )
    threshold_mode = fields.Selection(
        THRESHOLD_MODE_SELECTION,
        string="Threshold Mode",
        readonly=True,
        copy=False,
        required=True,
        default="limit",
        help="Effective threshold mode at the time the detection was recorded.",
    )
    is_over_threshold = fields.Boolean(
        string="Over Threshold",
        compute="_compute_is_over_threshold",
        store=True,
        index=True,
    )
    severity = fields.Selection(
        SEVERITY_SELECTION,
        string="Severity",
        default="medium",
        required=True,
    )
    action_taken = fields.Text(string="Action Taken")
    recommendation = fields.Text(string="Recommendation")
    photo = fields.Binary(string="Photo", attachment=True)
    latitude = fields.Float(string="Latitude", digits=(10, 7))
    longitude = fields.Float(string="Longitude", digits=(10, 7))
    note = fields.Text(string="Notes")
    pesticide_ids = fields.One2many(
        "field.operation.pesticide",
        related="operation_id.pesticide_ids",
        string="Pesticide Applications",
        readonly=True,
    )
    capa_ids = fields.One2many(
        "field.operation.pest.capa",
        "detection_id",
        string="CAPA Actions",
    )
    capa_count = fields.Integer(
        string="CAPA Count", compute="_compute_capa_count"
    )

    @api.depends("station_id.name", "pest_type_id.name", "detection_date")
    def _compute_name(self):
        for detection in self:
            parts = [
                detection.station_id.name,
                detection.pest_type_id.name,
                str(detection.detection_date) if detection.detection_date else False,
            ]
            detection.name = " - ".join(str(part) for part in parts if part) or _(
                "Detection"
            )

    @api.depends("count", "activity_threshold", "threshold_mode")
    def _compute_is_over_threshold(self):
        for detection in self:
            if detection.threshold_mode == "monitor":
                detection.is_over_threshold = False
            elif detection.threshold_mode == "zero":
                detection.is_over_threshold = detection.count > 0
            else:
                detection.is_over_threshold = (
                    detection.count > detection.activity_threshold
                )

    @api.depends("capa_ids")
    def _compute_capa_count(self):
        for detection in self:
            detection.capa_count = len(detection.capa_ids)

    @api.constrains("count")
    def _check_count(self):
        for detection in self:
            if detection.count <= 0:
                raise ValidationError(_("Detection count must be greater than zero."))

    @api.constrains("check_id", "station_id")
    def _check_check_consistency(self):
        for detection in self:
            check = detection.check_id
            if not check:
                continue
            if check.station_id != detection.station_id:
                raise ValidationError(
                    _("The station check must belong to the same station.")
                )
            if check.result == "clear":
                raise ValidationError(
                    _("A detection cannot be linked to a clear station check.")
                )

    @api.constrains("operation_id", "station_id")
    def _check_operation_consistency(self):
        for detection in self:
            service = detection.operation_id
            if not service:
                continue
            if service.service_type_id.type != "pest":
                raise ValidationError(
                    _("The linked service must be a pest control service.")
                )
            if service.partner_id and service.partner_id != detection.partner_id:
                raise ValidationError(
                    _(
                        "The linked service must belong to the same customer as"
                        " the detection."
                    )
                )
            if service.company_id != detection.company_id:
                raise ValidationError(
                    _(
                        "The linked service must belong to the same company as"
                        " the detection."
                    )
                )

    @api.constrains("latitude", "longitude")
    def _check_coordinates(self):
        for detection in self:
            if not -90.0 <= detection.latitude <= 90.0:
                raise ValidationError(_("Latitude must be between -90 and 90."))
            if not -180.0 <= detection.longitude <= 180.0:
                raise ValidationError(
                    _("Longitude must be between -180 and 180.")
                )

    @api.model_create_multi
    def create(self, vals_list):
        """Snapshot the effective threshold so later threshold edits keep history.

        The snapshot is server-controlled: a threshold supplied by an import,
        RPC call or copied record is replaced with the applicable station or
        pest type threshold.
        """
        station_model = self.env["field.operation.pest.station"]
        pest_type_model = self.env["field.operation.pest.type"]
        for vals in vals_list:
            vals.pop("activity_threshold", None)
            vals.pop("threshold_mode", None)
            if vals.get("station_id"):
                station = station_model.browse(vals["station_id"])
                pest_type = (
                    pest_type_model.browse(vals["pest_type_id"])
                    if vals.get("pest_type_id")
                    else False
                )
                mode, threshold = station._get_threshold_for(pest_type)
                vals["activity_threshold"] = threshold
                vals["threshold_mode"] = mode
        return super().create(vals_list)

    def write(self, vals):
        """Re-snapshot the threshold when the station or pest type changes.

        The historical snapshot protects a detection from later threshold
        edits on the same station and pest type; correcting either link must
        also correct the threshold. The snapshot cannot be overridden by the
        caller.
        """
        vals = dict(vals)
        vals.pop("activity_threshold", None)
        vals.pop("threshold_mode", None)
        if "station_id" not in vals and "pest_type_id" not in vals:
            return super().write(vals)
        station_model = self.env["field.operation.pest.station"]
        pest_type_model = self.env["field.operation.pest.type"]
        touched = self.filtered(
            lambda detection: (
                "station_id" in vals
                and detection.station_id.id != vals["station_id"]
            )
            or (
                "pest_type_id" in vals
                and detection.pest_type_id.id != vals["pest_type_id"]
            )
        )
        remaining = self - touched
        if remaining and vals:
            super(FieldOperationPestDetection, remaining).write(vals)
        if not touched:
            return True
        for detection in touched:
            new_station = (
                station_model.browse(vals["station_id"])
                if vals.get("station_id")
                else detection.station_id
            )
            new_pest_type = (
                pest_type_model.browse(vals["pest_type_id"])
                if vals.get("pest_type_id")
                else detection.pest_type_id
            )
            mode, threshold = new_station._get_threshold_for(new_pest_type)
            super(FieldOperationPestDetection, detection).write(
                dict(
                    vals,
                    activity_threshold=threshold,
                    threshold_mode=mode,
                )
            )
        return True

    def action_view_capas(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("CAPA Actions"),
            "res_model": "field.operation.pest.capa",
            "view_mode": "list,form",
            "domain": [("detection_id", "=", self.id)],
            "context": {
                "default_site_id": self.site_id.id,
                "default_station_id": self.station_id.id,
                "default_detection_id": self.id,
            },
        }

    def action_create_capa(self):
        self.ensure_one()
        existing = self.capa_ids[:1]
        if existing:
            return {
                "type": "ir.actions.act_window",
                "name": _("CAPA Actions"),
                "res_model": "field.operation.pest.capa",
                "view_mode": "form",
                "res_id": existing.id,
            }
        return {
            "type": "ir.actions.act_window",
            "name": _("Create CAPA Action"),
            "res_model": "field.operation.pest.capa",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_site_id": self.site_id.id,
                "default_station_id": self.station_id.id,
                "default_detection_id": self.id,
                "default_problem": _(
                    "Threshold exceedance on %(station)s: %(pest)s "
                    "(%(count)s)",
                    station=self.station_id.name,
                    pest=self.pest_type_id.display_name,
                    count=self.count,
                ),
            },
        }
