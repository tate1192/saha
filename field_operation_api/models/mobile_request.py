import json
from datetime import timedelta

from psycopg2.errors import SerializationFailure as PgSerializationFailure

from odoo import api, fields, models, sql_db
from odoo.tools import SQL

#: A replay older than this is not worth keeping; the offline queue retries
#: within minutes, not weeks.
REQUEST_TTL_DAYS = 30


class FieldOperationMobileRequest(models.Model):
    """Cached successful responses for writes tagged with a client request id.

    The Flutter outbox sends ``X-Client-Request-Id`` with every replayed write.
    If the server processed the write but the response was lost, the retry
    carries the same key and must receive the original response instead of
    writing twice.
    """

    _name = "field.operation.mobile.request"
    _description = "Field Operation Mobile Idempotency Record"
    _order = "id desc"

    request_key = fields.Char(required=True, index=True)
    user_id = fields.Many2one(
        "res.users", required=True, index=True, ondelete="cascade"
    )
    endpoint = fields.Char(required=True)
    payload = fields.Text(required=True)

    # Odoo 19 replaced _sql_constraints with models.Constraint.
    _unique_user_request = models.Constraint(
        "UNIQUE(user_id, request_key)",
        "Bu istek kimliği bu kullanıcı için zaten kayıtlı.",
    )

    @api.model
    def claim(self, user, request_key, endpoint):
        """Atomically reserve ``(user, key)``; return True if this request won.

        ``INSERT ... ON CONFLICT DO NOTHING`` blocks on the unique index while
        a concurrent winner's transaction is open, then resolves as soon as it
        commits or rolls back. That gives both mutual exclusion and a clean
        visibility boundary without an advisory lock, a savepoint (which would
        flush pending writes and break Odoo's read-only test cursor) or a new
        column.
        """
        now = fields.Datetime.now()
        try:
            with self.env.cr.savepoint(flush=False):
                self.env.cr.execute(
                    SQL(
                        """
                        INSERT INTO field_operation_mobile_request
                            (request_key, user_id, endpoint, payload,
                             create_uid, create_date, write_uid, write_date)
                        VALUES (%s, %s, %s, '', %s, %s, %s, %s)
                        ON CONFLICT (user_id, request_key) DO NOTHING
                        """,
                        request_key,
                        user.id,
                        endpoint,
                        user.id,
                        now,
                        user.id,
                        now,
                    )
                )
                return bool(self.env.cr.rowcount)
        except PgSerializationFailure:
            # Under REPEATABLE READ PostgreSQL refuses to resolve a conflict
            # with a tuple committed after our snapshot; the savepoint rolled
            # back so the caller can read the committed payload through
            # find_payload_fresh().
            return False

    @api.model
    def find_payload(self, user, request_key):
        """The stored ``data`` payload for a replay, or None."""
        record = self.sudo().search(
            [("user_id", "=", user.id), ("request_key", "=", request_key)],
            limit=1,
        )
        if not record:
            return None
        try:
            return json.loads(record.payload)
        except (TypeError, ValueError):
            return None

    @api.model
    def find_payload_fresh(self, user, request_key):
        """Read a cached payload on a fresh connection, past our snapshot.

        Odoo opens HTTP cursors in REPEATABLE READ: after ``lock_key()`` has
        waited for the winning transaction to commit, an ORM search on the
        current cursor would still use the old snapshot and miss the row. A
        short separate connection sees the committed payload, so the replay
        returns the original response instead of running the write again.
        """
        with sql_db.db_connect(self.env.cr.dbname).cursor() as cr:
            cr.execute(
                SQL(
                    "SELECT payload FROM field_operation_mobile_request "
                    "WHERE user_id = %s AND request_key = %s",
                    user.id,
                    request_key,
                )
            )
            row = cr.fetchone()
        if not row or not row[0]:
            return None
        try:
            return json.loads(row[0])
        except (TypeError, ValueError):
            return None

    @api.model
    def remember(self, user, request_key, endpoint, data):
        """Write the successful response to the claimed (or a new) cache row.

        No ORM savepoint (which would flush pending writes and break Odoo's
        read-only test cursor) and no broad exception handler swallowing a
        retryable transaction error.
        """
        now = fields.Datetime.now()
        self.env.cr.execute(
            SQL(
                """
                INSERT INTO field_operation_mobile_request
                    (request_key, user_id, endpoint, payload,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (user_id, request_key)
                DO UPDATE SET payload = excluded.payload,
                              endpoint = excluded.endpoint,
                              write_date = excluded.write_date,
                              write_uid = excluded.write_uid
                """,
                request_key,
                user.id,
                endpoint,
                json.dumps(data, default=str),
                user.id,
                now,
                user.id,
                now,
            )
        )
        return data

    @api.model
    def purge(self, days=REQUEST_TTL_DAYS):
        """Drop old records so the log does not grow forever (daily cron)."""
        deadline = fields.Datetime.now() - timedelta(days=days)
        self.sudo().search([("create_date", "<", deadline)]).unlink()
        return True
