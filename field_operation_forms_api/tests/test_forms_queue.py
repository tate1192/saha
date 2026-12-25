import json
from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged

API = "/api/mobile/v1"
PASSWORD = "Test-Pass-123"


class FormsMobileCase(HttpCase):
    """Fixtures shared by the queue and the form API tests."""

    __test__ = False

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["ir.config_parameter"].sudo().set_param(
            "base.login_cooldown_after", "0"
        )
        cls.env["field.operation.mobile.login.attempt"].sudo().search([]).unlink()

        logins = ["worker@example.com", "other@example.com", "office@example.com"]
        stale = (
            cls.env["res.users"]
            .sudo()
            .with_context(active_test=False)
            .search([("login", "in", logins)])
        )
        if stale:
            cls.env["hr.employee"].sudo().with_context(active_test=False).search(
                [("user_id", "in", stale.ids)]
            ).unlink()
            stale.unlink()

        Users = cls.env["res.users"].with_context(no_reset_password=True)
        Employee = cls.env["hr.employee"]
        worker_groups = [
            cls.env.ref("base.group_user").id,
            cls.env.ref("field_operation.service_group_worker").id,
            cls.env.ref("field_operation_forms.forms_user").id,
        ]
        cls.worker = Users.create(
            {
                "name": "Saha Personeli",
                "login": "worker@example.com",
                "email": "worker@example.com",
                "password": PASSWORD,
                "group_ids": [(6, 0, worker_groups)],
            }
        )
        cls.employee = Employee.create(
            {"name": "Saha Personeli", "user_id": cls.worker.id}
        )

        cls.other = Users.create(
            {
                "name": "Diger Personel",
                "login": "other@example.com",
                "email": "other@example.com",
                "password": PASSWORD,
                "group_ids": [(6, 0, worker_groups)],
            }
        )
        cls.other_employee = Employee.create(
            {"name": "Diger Personel", "user_id": cls.other.id}
        )

        cls.office = Users.create(
            {
                "name": "Ofis",
                "login": "office@example.com",
                "email": "office@example.com",
                "password": PASSWORD,
                "group_ids": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("base.group_user").id,
                            cls.env.ref("field_operation.service_group_all").id,
                            cls.env.ref("field_operation_forms.forms_all").id,
                        ],
                    )
                ],
            }
        )

        partner = cls.env["res.partner"].create(
            {"name": "Musteri A", "city": "Istanbul", "phone": "0212 000 00 00"}
        )
        cls.partner = partner
        other_partner = cls.env["res.partner"].create({"name": "Musteri B"})

        Operation = cls.env["field.operation"]
        cls.job = Operation.create(
            {
                "subject": "Kendi isim",
                "partner_id": partner.id,
                "person_ids": [(6, 0, [cls.employee.id])],
                "status": "planned",
                "start_date": fields.Datetime.now(),
            }
        )
        cls.other_job = Operation.create(
            {
                "subject": "Baskasinin isi",
                "partner_id": other_partner.id,
                "person_ids": [(6, 0, [cls.other_employee.id])],
                "status": "planned",
                "start_date": fields.Datetime.now() + timedelta(days=1),
            }
        )

        Forms = cls.env["field.operation.forms"]
        cls.form_new = Forms.create(
            {
                "subject": "Yeni form",
                "operation_id": cls.job.id,
                "customer_id": partner.id,
                "person_ids": [(6, 0, [cls.employee.id])],
                "status": "new",
                "start_date": fields.Datetime.now(),
            }
        )
        cls.form_completed = Forms.create(
            {
                "subject": "Imzalanmis form",
                "operation_id": cls.job.id,
                "customer_id": partner.id,
                "person_ids": [(6, 0, [cls.employee.id])],
                "status": "completed",
                "start_date": fields.Datetime.now() - timedelta(days=1),
            }
        )
        cls.form_cancel = Forms.create(
            {
                "subject": "Iptal edilen form",
                "operation_id": cls.job.id,
                "customer_id": partner.id,
                "person_ids": [(6, 0, [cls.employee.id])],
                "status": "cancel",
            }
        )
        cls.form_other = Forms.create(
            {
                "subject": "Baskasinin formu",
                "operation_id": cls.other_job.id,
                "customer_id": other_partner.id,
                "person_ids": [(6, 0, [cls.other_employee.id])],
                "status": "new",
            }
        )

    def _post(self, path, payload, token):
        return self.url_open(
            API + path,
            data=json.dumps(payload),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + token,
            },
        )

    def _post_with_headers(self, path, payload, token, extra_headers=None):
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token,
        }
        if extra_headers:
            headers.update(extra_headers)
        return self.url_open(API + path, data=json.dumps(payload), headers=headers)

    # helpers -------------------------------------------------------------

    def _token(self, login):
        response = self.url_open(
            API + "/auth/login",
            data=json.dumps({"login": login, "password": PASSWORD}),
            headers={"Content-Type": "application/json"},
        )
        return response.json()["data"]["access_token"]

    def _get(self, path, token):
        return self.url_open(API + path, headers={"Authorization": "Bearer " + token})

    def _queue(self, token, query=""):
        response = self._get("/forms" + query, token)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["data"]


@tagged("post_install", "-at_install")
class FormsQueueCase(FormsMobileCase):
    """The flat queue: only my forms, only the ones still open."""

    # tests ---------------------------------------------------------------

    def test_queue_holds_only_the_workers_open_forms(self):
        data = self._queue(self._token("worker@example.com"))
        ids = [row["id"] for row in data["forms"]]
        self.assertEqual(ids, [self.form_new.id, self.form_completed.id])
        self.assertNotIn(self.form_other.id, ids)
        self.assertNotIn(self.form_cancel.id, ids)
        self.assertEqual(data["total"], 2)
        self.assertFalse(data["has_more"])
        self.assertEqual(data["counts"]["new"], 1)
        self.assertEqual(data["counts"]["completed"], 1)

    def test_row_carries_what_the_card_shows(self):
        data = self._queue(self._token("worker@example.com"), "?status=new")
        row = data["forms"][0]
        self.assertEqual(row["reference"], self.form_new.name)
        self.assertEqual(row["customer"]["name"], "Musteri A")
        self.assertEqual(row["customer"]["phone"], "0212 000 00 00")
        self.assertEqual(row["operation"]["id"], self.job.id)
        self.assertEqual(row["operation"]["subject"], "Kendi isim")
        self.assertEqual(row["status"], "new")

    def test_status_filter_narrows_the_queue(self):
        token = self._token("worker@example.com")
        data = self._queue(token, "?status=completed")
        self.assertEqual([row["id"] for row in data["forms"]], [self.form_completed.id])
        data = self._queue(token, "?status=new,completed")
        self.assertEqual(len(data["forms"]), 2)

    def test_unknown_status_is_refused_with_the_allowed_list(self):
        response = self._get(
            "/forms?status=whatever", self._token("worker@example.com")
        )
        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "INVALID_STATUS")
        self.assertIn("new", payload["error"]["details"]["allowed"])

    def test_search_hits_reference_and_customer(self):
        token = self._token("worker@example.com")
        self.assertEqual(len(self._queue(token, "?q=Musteri A")["forms"]), 2)
        self.assertEqual(len(self._queue(token, "?q=Yeni")["forms"]), 1)
        self.assertEqual(len(self._queue(token, "?q=yokboyle")["forms"]), 0)

    def test_paging_reports_the_rest(self):
        token = self._token("worker@example.com")
        first = self._queue(token, "?limit=1")
        self.assertEqual(len(first["forms"]), 1)
        self.assertEqual(first["total"], 2)
        self.assertTrue(first["has_more"])
        second = self._queue(token, "?limit=1&offset=1")
        self.assertFalse(second["has_more"])
        self.assertNotEqual(first["forms"][0]["id"], second["forms"][0]["id"])

    def test_mine_zero_lets_the_office_read_the_whole_book(self):
        data = self._queue(self._token("office@example.com"), "?mine=0&status=new")
        ids = [row["id"] for row in data["forms"]]
        self.assertIn(self.form_new.id, ids)
        self.assertIn(self.form_other.id, ids)

    def test_user_without_forms_access_gets_a_readable_403(self):
        Users = self.env["res.users"].with_context(no_reset_password=True)
        outsider = Users.create(
            {
                "name": "Yetkisiz",
                "login": "outsider@example.com",
                "email": "outsider@example.com",
                "password": PASSWORD,
                "group_ids": [(6, 0, [self.env.ref("base.group_user").id])],
            }
        )
        self.addCleanup(outsider.unlink)
        response = self._get("/forms", self._token("outsider@example.com"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "NO_ACCESS")

    def test_meta_announces_the_queue(self):
        response = self._get("/meta/forms-queue", self._token("worker@example.com"))
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["app"], "forms")
        self.assertIn("forms_queue", data["features"])
        self.assertTrue(data["version"].startswith("19.0."))
