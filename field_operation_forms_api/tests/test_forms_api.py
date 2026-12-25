import base64

from odoo.tests import tagged

from .test_forms_queue import FormsMobileCase


@tagged("post_install", "-at_install")
class FormsApiCase(FormsMobileCase):
    """Form detail, save, signature, complete and their meta endpoints."""

    def test_form_schema_matches_the_installed_extensions(self):
        payload = self._get("/meta/forms", self._token("worker@example.com")).json()[
            "data"
        ]
        names = [field["name"] for field in payload["fields"]]
        self.assertIn("customer_id", names)
        self.assertIn("solution", names)
        # No service type asked for, so no extension fields and no line block.
        self.assertIsNone(payload["lines"])

    def test_form_detail_returns_schema_and_values(self):
        token = self._token("worker@example.com")
        payload = self._get(f"/forms/{self.form_new.id}", token).json()["data"]
        self.assertEqual(payload["id"], self.form_new.id)
        self.assertEqual(payload["status"], "new")
        self.assertFalse(payload["signed"])
        self.assertIn("solution", [field["name"] for field in payload["fields"]])
        self.assertIsNone(payload["lines"])
        self.assertTrue(payload["write_date"])

    def test_job_forms_list_the_jobs_forms_with_write_date(self):
        token = self._token("worker@example.com")
        payload = self._get(f"/jobs/{self.job.id}/forms", token).json()["data"]
        ids = [row["id"] for row in payload["forms"]]
        self.assertIn(self.form_new.id, ids)
        self.assertIn(self.form_completed.id, ids)
        self.assertTrue(all(row["write_date"] for row in payload["forms"]))

    def test_worker_fills_and_completes_the_form(self):
        token = self._token("worker@example.com")
        path = f"/forms/{self.form_new.id}"

        saved = self._post(
            path,
            {
                "values": {
                    "description": "Filtre degisimi yapildi",
                    "solution": "Sorun kalmadi",
                    "customer_id": {"id": self.partner.id},
                    # Not in the whitelist: must be ignored, not written.
                    "status": "done",
                }
            },
            token,
        )
        self.assertEqual(saved.status_code, 200)
        values = saved.json()["data"]["values"]
        # Odoo's html sanitizer wraps bare text in a paragraph.
        self.assertIn("Sorun kalmadi", values["solution"])
        self.assertEqual(self.form_new.status, "new")
        self.assertIn("Sorun kalmadi", self.form_new.solution)

        image = base64.b64encode(b"fake-png-bytes").decode()
        for kind, name in (("customer", "Musteri A"), ("staff", "Saha Personeli")):
            response = self._post(
                path + "/signature",
                {"kind": kind, "name": name, "image": image},
                token,
            )
            self.assertEqual(response.status_code, 200)
        self.assertTrue(self.form_new.signed)

        completed = self._post(path + "/complete", {}, token)
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.json()["data"]["status"], "completed")
        self.assertEqual(self.form_new.status, "completed")

    def test_complete_without_signatures_is_refused(self):
        response = self._post(
            f"/forms/{self.form_new.id}/complete", {}, self._token("worker@example.com")
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "SIGNATURE_REQUIRED")

    def test_invalid_signature_payload_is_refused(self):
        response = self._post(
            f"/forms/{self.form_new.id}/signature",
            {"kind": "staff", "name": "X", "image": "not-base64!!"},
            self._token("worker@example.com"),
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "INVALID_IMAGE")

    def test_replayed_form_save_is_not_executed_again(self):
        token = self._token("worker@example.com")
        path = f"/forms/{self.form_new.id}"
        key = "queue-item-form-1"

        first = self._post_with_headers(
            path,
            {"values": {"solution": "Birinci"}},
            token,
            {"X-Client-Request-Id": key},
        )
        self.assertEqual(first.status_code, 200)
        self.assertIn("Birinci", first.json()["data"]["values"]["solution"])

        # Same key, different payload: the handler must not run a second time.
        replay = self._post_with_headers(
            path,
            {"values": {"solution": "Ikinci"}},
            token,
            {"X-Client-Request-Id": key},
        )
        self.assertEqual(replay.status_code, 200)
        self.assertIn("Birinci", replay.json()["data"]["values"]["solution"])
        self.assertNotIn("Ikinci", replay.json()["data"]["values"]["solution"])

        current = self._get(path, token).json()["data"]["values"]["solution"]
        self.assertIn("Birinci", current)
        self.assertNotIn("Ikinci", current)

    def test_different_request_ids_execute_independently(self):
        token = self._token("worker@example.com")
        path = f"/forms/{self.form_new.id}"
        self._post_with_headers(
            path,
            {"values": {"solution": "A"}},
            token,
            {"X-Client-Request-Id": "key-a"},
        )
        second = self._post_with_headers(
            path,
            {"values": {"solution": "B"}},
            token,
            {"X-Client-Request-Id": "key-b"},
        )
        self.assertEqual(second.status_code, 200)
        self.assertIn("B", second.json()["data"]["values"]["solution"])

    def test_no_request_id_keeps_legacy_behaviour(self):
        token = self._token("worker@example.com")
        path = f"/forms/{self.form_new.id}"
        self._post_with_headers(path, {"values": {"solution": "A"}}, token)
        second = self._post_with_headers(path, {"values": {"solution": "B"}}, token)
        self.assertEqual(second.status_code, 200)
        self.assertIn("B", second.json()["data"]["values"]["solution"])

    def test_stale_write_date_is_a_conflict_with_the_current_record(self):
        token = self._token("worker@example.com")
        path = f"/forms/{self.form_new.id}"
        current = self._get(path, token).json()["data"]["write_date"]

        accepted = self._post_with_headers(
            path,
            {"values": {"solution": "X"}},
            token,
            {"X-Expected-Write-Date": current},
        )
        self.assertEqual(accepted.status_code, 200)

        stale = self._post_with_headers(
            path,
            {"values": {"solution": "Y"}},
            token,
            {"X-Expected-Write-Date": "2000-01-01 00:00:00"},
        )
        self.assertEqual(stale.status_code, 409)
        error = stale.json()["error"]
        self.assertEqual(error["code"], "CONFLICT")
        self.assertTrue(error["details"]["write_date"])
        self.assertEqual(error["details"]["current"]["id"], self.form_new.id)

    def test_expected_write_date_also_works_from_the_body(self):
        token = self._token("worker@example.com")
        response = self._post_with_headers(
            f"/forms/{self.form_new.id}",
            {
                "values": {"solution": "Y"},
                "expected_write_date": "2000-01-01 00:00:00",
            },
            token,
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "CONFLICT")

    def test_a_conflict_is_not_cached_as_an_idempotent_response(self):
        token = self._token("worker@example.com")
        path = f"/forms/{self.form_new.id}"
        key = "conflict-key"

        refused = self._post_with_headers(
            path,
            {"values": {"solution": "Y"}},
            token,
            {
                "X-Client-Request-Id": key,
                "X-Expected-Write-Date": "2000-01-01 00:00:00",
            },
        )
        self.assertEqual(refused.status_code, 409)

        current = self._get(path, token).json()["data"]["write_date"]
        retry = self._post_with_headers(
            path,
            {"values": {"solution": "Z"}},
            token,
            {
                "X-Client-Request-Id": key,
                "X-Expected-Write-Date": current,
            },
        )
        self.assertEqual(retry.status_code, 200)
        self.assertIn("Z", retry.json()["data"]["values"]["solution"])
