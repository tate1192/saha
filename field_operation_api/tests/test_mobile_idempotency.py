import json
from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from .test_mobile_api import API, MobileApiCase


@tagged("post_install", "-at_install")
class TestFieldOperationMobileIdempotency(MobileApiCase):
    def _post_with_headers(self, path, payload, token, extra_headers=None):
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token,
        }
        if extra_headers:
            headers.update(extra_headers)
        return self.url_open(path, data=json.dumps(payload), headers=headers)

    def test_write_date_is_exposed_on_jobs(self):
        token = self._token()
        job = self._get(API + f"/jobs/{self.job.id}", token).json()["data"]
        self.assertTrue(job["write_date"])

    def test_replayed_status_change_is_not_executed_again(self):
        token = self._token()
        path = API + f"/jobs/{self.job.id}/status"
        key = "queue-item-status-1"

        first = self._post_with_headers(
            path,
            {"status": "progress"},
            token,
            {"X-Client-Request-Id": key},
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["data"]["status"], "progress")

        replay = self._post_with_headers(
            path,
            {"status": "done"},
            token,
            {"X-Client-Request-Id": key},
        )
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()["data"]["status"], "progress")

        detail = self._get(API + f"/jobs/{self.job.id}", token).json()["data"]
        self.assertEqual(detail["status"], "progress")

    def test_request_log_is_scoped_to_the_user(self):
        Model = self.env["field.operation.mobile.request"].sudo()
        Model.search([]).unlink()
        Model.remember(self.worker, "same-key", "/x", {"a": 1})
        Model.remember(self.office, "same-key", "/x", {"a": 2})
        self.assertEqual(Model.find_payload(self.worker, "same-key"), {"a": 1})
        self.assertEqual(Model.find_payload(self.office, "same-key"), {"a": 2})
        self.assertEqual(Model.search_count([]), 2)

    def test_request_key_is_scoped_to_the_endpoint(self):
        Model = self.env["field.operation.mobile.request"].sudo()
        Model.search([]).unlink()
        Model.remember(self.worker, "shared-key", "/jobs/1", {"a": 1})
        self.assertEqual(
            Model.find_payload(self.worker, "shared-key", "/jobs/1"), {"a": 1}
        )
        self.assertIsNone(Model.find_payload(self.worker, "shared-key", "/jobs/2"))

    def test_lock_key_can_be_taken_repeatedly(self):
        Model = self.env["field.operation.mobile.request"].sudo()
        self.assertTrue(Model.lock_key(self.worker, "queue-item-1"))
        self.assertTrue(Model.lock_key(self.worker, "queue-item-1"))

    def test_too_long_request_id_is_rejected(self):
        response = self._post_with_headers(
            API + f"/jobs/{self.job.id}/status",
            {"status": "progress"},
            self._token(),
            {"X-Client-Request-Id": "x" * 129},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "INVALID_REQUEST_ID")
        self.assertEqual(self.job.status, "planned")

    def test_purge_drops_only_old_records(self):
        Model = self.env["field.operation.mobile.request"].sudo()
        Model.search([]).unlink()
        Model.remember(self.worker, "old", "/x", {"a": 1})
        Model.remember(self.worker, "new", "/x", {"a": 2})
        old = Model.search([("request_key", "=", "old")])
        self.env.cr.execute(
            "UPDATE field_operation_mobile_request SET create_date = %s WHERE id = %s",
            (fields.Datetime.now() - timedelta(days=40), old.id),
        )
        Model.purge()
        self.assertFalse(Model.search([("request_key", "=", "old")]))
        self.assertTrue(Model.search([("request_key", "=", "new")]))
