from datetime import timedelta

from odoo import api, fields, models

MAX_FAILURES = 10
WINDOW = timedelta(minutes=15)
RETENTION = timedelta(days=1)


class FieldOperationMobileLoginAttempt(models.Model):
    """Login attempt log, kept only to throttle password guessing.

    A shared password field on a customer-facing endpoint is worth protecting:
    ten failures per login/IP pair in fifteen minutes lock that pair out until
    the window slides. Rows older than a day are purged on every write.
    """

    _name = "field.operation.mobile.login.attempt"
    _description = "Field Operation Mobile Login Attempt"
    _order = "id desc"

    login = fields.Char(required=True, index=True)
    ip = fields.Char(index=True)
    success = fields.Boolean()

    @api.model
    def is_limited(self, login, ip):
        since = fields.Datetime.now() - WINDOW
        failures = self.sudo().search_count(
            [
                ("login", "=", (login or "").strip().lower()),
                ("ip", "=", ip or ""),
                ("success", "=", False),
                ("create_date", ">=", since),
            ]
        )
        return failures >= MAX_FAILURES

    @api.model
    def register(self, login, ip, success):
        login = (login or "").strip().lower()
        ip = ip or ""
        if success:
            # A valid password resets the sliding window; leftover failures
            # from earlier typos must not lock out the next attempt.
            self.sudo().search(
                [
                    ("login", "=", login),
                    ("ip", "=", ip),
                    ("success", "=", False),
                    ("create_date", ">=", fields.Datetime.now() - WINDOW),
                ]
            ).unlink()
        self.sudo().create(
            {
                "login": login,
                "ip": ip,
                "success": success,
            }
        )
        self.sudo().search(
            [("create_date", "<", fields.Datetime.now() - RETENTION)]
        ).unlink()
        return True
