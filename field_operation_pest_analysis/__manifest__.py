{
    "name": "Field Operation Pest Analysis",
    "version": "19.0.1.0.1",
    "category": "Services/Field Service",
    "summary": "Pest control trend analysis by period, pest type and pesticide use",
    "author": "Softteknik Bilişim",
    "website": "https://softteknik.com",
    "contributors": ["Softteknik Bilişim"],
    "images": ["static/description/icon.png"],
    "license": "AGPL-3",
    "sequence": 125,
    "depends": [
        "field_operation_pest",
        "field_operation_report",
    ],
    "data": [
        "security/ir.model.access.csv",
        "report/pest_trend_reports.xml",
        "report/pest_trend_templates.xml",
        "wizard/pest_trend_wizard_views.xml",
        "views/field_operation_pest_analysis_views.xml",
    ],
    "assets": {
        # Pivot/graph views live in the lazy bundle in Odoo 19; importing
        # @web/views/pivot from the eager backend bundle leaves the modules
        # undefined and breaks the whole web client (blank page).
        "web.assets_backend_lazy": [
            "field_operation_pest_analysis/static/src/views/pesticide_pivot.js",
        ],
        "web.assets_unit_tests": [
            "field_operation_pest_analysis/static/tests/**/*",
        ],
    },
    "installable": True,
    "auto_install": False,
    "application": False,
}
