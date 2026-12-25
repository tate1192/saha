from odoo import http
from odoo.http import request

from ..schema import JOB_FIELDS, LOOKUP_MODELS, job_field_names, job_lines
from ..schema import field_schema as _field_schema
from .common import API_PREFIX, ok_response, require_token


def field_schema(model, names):
    return _field_schema(request.env, model, names)


class FieldOperationMobileMeta(http.Controller):
    @http.route(
        API_PREFIX + "/meta/lookup",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    @require_token
    def lookup(self, user, **kwargs):
        """Name search for the whitelisted models only."""
        model = (kwargs.get("model") or "").strip()
        if model not in LOOKUP_MODELS or model not in request.env:
            # Not whitelisted, or the addon behind it is not installed here.
            return ok_response({"records": []})
        term = (kwargs.get("q") or "").strip()
        try:
            limit = min(max(int(kwargs.get("limit") or 20), 1), 50)
        except (TypeError, ValueError):
            limit = 20
        domain = [("name", "ilike", term)] if term else []
        records = request.env[model].search(domain, limit=limit)
        return ok_response(
            {
                "records": [
                    {"id": record.id, "name": record.display_name} for record in records
                ]
            }
        )

    @http.route(
        API_PREFIX + "/meta/jobs",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    @require_token
    def job_meta(self, user, **kwargs):
        """Job schema; ``?type=<service code>`` adds that addon's block."""
        service_type = (kwargs.get("type") or "").strip()
        if service_type:
            return ok_response(
                {
                    "service_type": service_type,
                    "fields": field_schema(
                        "field.operation", job_field_names(service_type)
                    ),
                    "lines": job_lines(request.env, service_type),
                }
            )
        return ok_response(
            {
                "fields": field_schema("field.operation", JOB_FIELDS),
                "lines": [],
            }
        )
