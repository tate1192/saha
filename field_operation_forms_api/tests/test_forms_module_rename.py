"""Tests for the field_operation_forms_mobile -> field_operation_forms_api move.

The pre_init_hook is the migration path for databases that installed the forms
API module under its old technical name. The old name has no other owner in the
addons path, so a registered old row is always ours.
"""

from odoo.tests import TransactionCase, tagged

from ..hooks import NEW_MODULE, OLD_MODULE, pre_init_hook


@tagged("post_install", "-at_install")
class TestFormsModuleRename(TransactionCase):
    def _stage_old_installation(self):
        self.env.cr.execute(
            """
            INSERT INTO ir_module_module (name, state, latest_version, author)
            VALUES (%s, 'installed', '19.0.1.1.0', 'Softteknik')
            RETURNING id
            """,
            (OLD_MODULE,),
        )
        old_id = self.env.cr.fetchone()[0]
        base_id = self.env["ir.module.module"].search([("name", "=", "base")]).id
        self.env.cr.execute(
            """
            INSERT INTO ir_module_module_dependency (module_id, name)
            VALUES (%s, %s)
            """,
            (base_id, OLD_MODULE),
        )
        self.env["ir.model.data"].create(
            {
                "module": "base",
                "name": f"module_{OLD_MODULE}",
                "model": "ir.module.module",
                "res_id": old_id,
                "noupdate": True,
            }
        )
        return old_id, base_id

    def test_old_name_moves_to_the_new_name(self):
        old_id, base_id = self._stage_old_installation()
        pre_init_hook(self.env)
        self.env.invalidate_all()

        # 1. the stale registration is gone
        self.assertFalse(
            self.env["ir.module.module"].search([("name", "=", OLD_MODULE)])
        )
        self.assertFalse(self.env["ir.module.module"].browse(old_id).exists())
        self.assertFalse(
            self.env["ir.model.data"].search_count(
                [
                    ("module", "=", "base"),
                    ("model", "=", "ir.module.module"),
                    ("name", "=", f"module_{OLD_MODULE}"),
                ]
            )
        )
        # 2. dependents' dependency rows point at the new name
        self.assertFalse(
            self.env["ir.module.module.dependency"].search_count(
                [("module_id", "=", base_id), ("name", "=", OLD_MODULE)]
            )
        )
        self.assertEqual(
            self.env["ir.module.module.dependency"].search_count(
                [("module_id", "=", base_id), ("name", "=", NEW_MODULE)]
            ),
            1,
        )

    def test_without_an_old_row_the_hook_is_a_noop(self):
        self.assertTrue(
            self.env["ir.module.module"].search([("name", "=", NEW_MODULE)])
        )
        pre_init_hook(self.env)
        self.env.invalidate_all()
        self.assertTrue(
            self.env["ir.module.module"].search([("name", "=", NEW_MODULE)])
        )
        self.assertFalse(
            self.env["ir.module.module"].search([("name", "=", OLD_MODULE)])
        )
