{
    "name": "Field Operation API",
    "version": "19.0.3.1.1",
    "category": "Services/Field Service",
    "summary": "Mobile API for the field operation app",
    "author": "Softteknik Bilişim",
    "website": "https://softteknik.com",
    "license": "AGPL-3",
    "depends": [
        "field_operation",
        "hr",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/mobile_request_cron.xml",
        "data/push_cron.xml",
    ],
    "installable": True,
    "application": False,
}
