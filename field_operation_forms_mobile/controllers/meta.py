"""Form schema endpoints: they only make sense when forms are installed."""

from odoo import http
from odoo.http import request

from odoo.addons.field_operation_mobile_api.controllers.common import (
    API_PREFIX,
    ok_response,
    require_token,
)
from odoo.addons.field_operation_mobile_api.schema import field_schema as _field_schema

from ..schema import FORM_FIELDS, TYPE_FIELDS, TYPE_LINES


def field_schema(model, names):
    return _field_schema(request.env, model, names)


class FieldOperationFormsMobileMeta(http.Controller):
    @http.route(
        API_PREFIX + "/meta/forms",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    @require_token
    def form_meta(self, user, **kwargs):
        service_type = (kwargs.get("type") or "").strip()
        names = FORM_FIELDS + TYPE_FIELDS.get(service_type, [])
        lines = TYPE_LINES.get(service_type)
        payload = {
            "service_type": service_type,
            "fields": field_schema("field.operation.forms", names),
            "lines": None,
        }
        if lines:
            payload["lines"] = {
                "field": lines["field"],
                "fields": field_schema(lines["model"], lines["fields"]),
            }
        return ok_response(payload)

    @http.route(
        API_PREFIX + "/meta/service-types",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    @require_token
    def service_types(self, user, **kwargs):
        """Which form extensions this database actually has installed."""
        available = [
            service_type
            for service_type, spec in TYPE_LINES.items()
            if spec["model"] in request.env
        ]
        return ok_response({"service_types": available})
