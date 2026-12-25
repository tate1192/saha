import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from odoo import SUPERUSER_ID, api, fields, sql_db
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

    def test_failed_write_is_not_cached_and_can_be_retried_with_same_key(self):
        token = self._token()
        path = API + f"/jobs/{self.job.id}/status"
        key = "retry-after-error"
        bad = self._post_with_headers(
            path, {"status": "invalid"}, token, {"X-Client-Request-Id": key}
        )
        self.assertEqual(bad.status_code, 400)
        good = self._post_with_headers(
            path, {"status": "progress"}, token, {"X-Client-Request-Id": key}
        )
        self.assertEqual(good.status_code, 200)
        replay = self._post_with_headers(
            path, {"status": "done"}, token, {"X-Client-Request-Id": key}
        )
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()["data"]["status"], "progress")

    def test_find_payload_matches_the_unique_constraint(self):
        """Lookup and UNIQUE(user_id, request_key) must agree on the key."""
        Model = self.env["field.operation.mobile.request"].sudo()
        Model.search([]).unlink()
        Model.remember(self.worker, "shared-key", "/jobs/1", {"a": 1})
        self.assertEqual(Model.find_payload(self.worker, "shared-key"), {"a": 1})

    def test_concurrent_replay_waits_for_claim_and_reads_fresh_cache(self):
        """A losing replay must see the winner's commit despite REPEATABLE READ.

        Two real (non-test) cursors reproduce two overlapping HTTP requests.
        The winner holds the unique index entry while the loser pins its
        snapshot, so the loser's own cursor cannot see the committed cache row;
        only the fresh connection read lets it replay instead of writing again.
        """
        key = "concurrent-queue-item"
        endpoint = API + f"/jobs/{self.job.id}"
        winner_claimed = threading.Event()
        loser_snapshot = threading.Event()
        errors = []

        def clean():
            with sql_db.db_connect(self.env.cr.dbname).cursor() as cr:
                cr.execute(
                    "DELETE FROM field_operation_mobile_request WHERE request_key = %s",
                    (key,),
                )

        clean()
        self.addCleanup(clean)

        def env_of(cr):
            return api.Environment(cr, SUPERUSER_ID, {})

        def winner():
            try:
                with sql_db.db_connect(self.env.cr.dbname).cursor() as cr:
                    env = env_of(cr)
                    model = env["field.operation.mobile.request"].sudo()
                    self.assertTrue(model.claim(env.user, key, endpoint))
                    model.remember(env.user, key, endpoint, {"written": 1})
                    winner_claimed.set()
                    if not loser_snapshot.wait(timeout=15):
                        errors.append(TimeoutError("loser snapshot"))
            except Exception as exc:  # noqa: BLE001 - reported below
                errors.append(("winner", repr(exc)))
                winner_claimed.set()

        def loser():
            try:
                if not winner_claimed.wait(timeout=15):
                    errors.append(TimeoutError("winner claim"))
                    return
                with sql_db.db_connect(self.env.cr.dbname).cursor() as cr:
                    env = env_of(cr)
                    model = env["field.operation.mobile.request"].sudo()
                    # Snapshot taken while the winner's INSERT is uncommitted.
                    self.assertIsNone(model.find_payload(env.user, key))
                    loser_snapshot.set()
                    self.assertFalse(model.claim(env.user, key, endpoint))
                    # The REPEATABLE READ snapshot is still stale after waiting.
                    self.assertIsNone(model.find_payload(env.user, key))
                    self.assertEqual(
                        model.find_payload_fresh(env.user, key), {"written": 1}
                    )
            except Exception as exc:  # noqa: BLE001 - reported below
                errors.append(("loser", repr(exc)))
                loser_snapshot.set()

        with ThreadPoolExecutor(max_workers=2) as pool:
            future_winner = pool.submit(winner)
            future_loser = pool.submit(loser)
            future_winner.result(timeout=30)
            future_loser.result(timeout=30)
        self.assertEqual(errors, [])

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
