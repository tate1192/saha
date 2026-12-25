import json

from odoo import fields
from odoo.tests import tagged

from .test_mobile_api import API, MobileApiCase

CORS_PARAM = "field_operation_api.cors_origins"
ORIGIN = "https://pwa.example.com"


@tagged("post_install", "-at_install")
class TestFieldOperationMobileCors(MobileApiCase):
    def _preflight(self, path, origin=ORIGIN):
        return self.url_open(
            API + path,
            method="OPTIONS",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": (
                    "authorization, content-type, x-client-request-id, "
                    "x-expected-write-date"
                ),
            },
        )

    def test_preflight_allows_whitelisted_origin_and_custom_headers(self):
        self.env["ir.config_parameter"].sudo().set_param(CORS_PARAM, ORIGIN)
        for path in (
            "/auth/login",
            "/auth/refresh",
            "/auth/logout",
            "/me",
            "/jobs",
            "/jobs/1",
            "/jobs/1/status",
            "/meta/jobs",
            "/meta/lookup",
            "/device/push",
            "/device/push/unregister",
        ):
            response = self._preflight(path)
            self.assertEqual(response.status_code, 204, path)
            self.assertEqual(response.headers["Access-Control-Allow-Origin"], ORIGIN)
            allow_headers = response.headers["Access-Control-Allow-Headers"]
            self.assertIn("Authorization", allow_headers)
            self.assertIn("X-Client-Request-Id", allow_headers)
            self.assertIn("X-Expected-Write-Date", allow_headers)
            self.assertIn("OPTIONS", response.headers["Access-Control-Allow-Methods"])
            self.assertTrue(response.headers.get("Access-Control-Max-Age"))

    def test_preflight_hides_origin_when_not_whitelisted(self):
        self.env["ir.config_parameter"].sudo().set_param(
            CORS_PARAM, "https://other.example.com"
        )
        response = self._preflight("/jobs")
        self.assertEqual(response.status_code, 204)
        self.assertNotIn("Access-Control-Allow-Origin", response.headers)

    def test_write_response_allows_custom_headers(self):
        self.env["ir.config_parameter"].sudo().set_param(CORS_PARAM, ORIGIN)
        token = self._token()
        response = self.url_open(
            API + f"/jobs/{self.job.id}/status",
            data=json.dumps({"status": "progress"}),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + token,
                "Origin": ORIGIN,
                "X-Client-Request-Id": "cors-req-1",
                "X-Expected-Write-Date": fields.Datetime.to_string(
                    self.job.write_date
                ),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Access-Control-Allow-Origin"], ORIGIN)
        self.assertIn(
            "X-Client-Request-Id", response.headers["Access-Control-Allow-Headers"]
        )
