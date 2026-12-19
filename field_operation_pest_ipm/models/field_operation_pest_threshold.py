# field_operation_pest_ipm/models/field_operation_pest_threshold.py

from odoo import fields, models

THRESHOLD_MODE_SELECTION = [
    ("limit", "Count Limit"),
    ("zero", "Zero Tolerance"),
    ("monitor", "Monitoring Only"),
]


class FieldOperationPestStationThreshold(models.Model):
    _name = "field.operation.pest.station.threshold"
    _description = "Pest Type Activity Threshold"
    _order = "station_id, pest_type_id, id"

    station_id = fields.Many2one(
        "field.operation.pest.station",
        string="Station",
        required=True,
        ondelete="cascade",
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        related="station_id.company_id",
        store=True,
        index=True,
    )
    pest_type_id = fields.Many2one(
        "field.operation.pest.type",
        string="Pest Type",
        required=True,
        ondelete="restrict",
        index=True,
    )
    threshold_mode = fields.Selection(
        THRESHOLD_MODE_SELECTION,
        string="Threshold Mode",
        required=True,
        default="limit",
        help="Count limit flags counts above the threshold, zero tolerance flags "
        "any detection, and monitoring only never raises a threshold flag.",
    )
    activity_threshold = fields.Integer(
        string="Threshold",
        default=0,
        required=True,
        help="Maximum allowed count when the threshold mode is Count Limit.",
    )

    _activity_threshold_positive = models.Constraint(
        "CHECK(activity_threshold >= 0)",
        "Activity threshold cannot be negative!",
    )
    _station_pest_type_uniq = models.Constraint(
        "unique(station_id, pest_type_id)",
        "A threshold for this pest type already exists on the station!",
    )
