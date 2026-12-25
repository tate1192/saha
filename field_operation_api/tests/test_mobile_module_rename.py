"""Tests for the legacy-name carry-over into field_operation_api.

The pre_init_hook is the migration path for databases that installed the API
module under an older technical name: ``field_operation_mobile`` (pre-#117) or
``field_operation_mobile_api``. These tests stage the situations an old name
can appear in and pin that only an API installation is migrated.
"""

from odoo.tests import TransactionCase, tagged

from ..hooks import NEW_MODULE, pre_init_hook


@tagged("post_install", "-at_install")
class TestMobileModuleRename(TransactionCase):
    def _insert_old_module(self, old):
        self.env.cr.execute(
            """
            INSERT INTO ir_module_module (name, state, latest_version, author)
            VALUES (%s, 'installed', '19.0.1.3.0', 'Softteknik')
            RETURNING id
            """,
            (old,),
        )
        return self.env.cr.fetchone()[0]

    def _stage_installed_api(self, old):
        """Own the push cron under ``old`` and make base depend on it."""
        old_id = self._insert_old_module(old)
        # The API installation owned the cron xmlid; file the existing one
        # under the old module name to stage the pre-rename database state.
        self.env.cr.execute(
            """
            UPDATE ir_model_data
               SET module = %s
             WHERE module = %s
               AND model = 'ir.cron'
               AND name = 'ir_cron_push_send'
            """,
            (old, NEW_MODULE),
        )
        base_id = self.env["ir.module.module"].search([("name", "=", "base")]).id
        self.env.cr.execute(
            """
            INSERT INTO ir_module_module_dependency (module_id, name)
            VALUES (%s, %s)
            """,
            (base_id, old),
        )
        # update_list files every module row under base.module_<name>.
        self.env["ir.model.data"].create(
            {
                "module": "base",
                "name": f"module_{old}",
                "model": "ir.module.module",
                "res_id": old_id,
                "noupdate": True,
            }
        )
        return old_id, base_id

    def _assert_migrated(self, old, old_id, base_id):
        # 1. the stale registration is gone
        self.assertFalse(self.env["ir.module.module"].search([("name", "=", old)]))
        self.assertFalse(self.env["ir.module.module"].browse(old_id).exists())
        self.assertFalse(
            self.env["ir.model.data"].search_count(
                [
                    ("module", "=", "base"),
                    ("model", "=", "ir.module.module"),
                    ("name", "=", f"module_{old}"),
                ]
            )
        )
        # 2. its records now belong to the new module (no duplicates)
        cron = self.env.ref(f"{NEW_MODULE}.ir_cron_push_send")
        data = self.env["ir.model.data"].search(
            [("model", "=", "ir.cron"), ("res_id", "=", cron.id)]
        )
        self.assertEqual(data.mapped("module"), [NEW_MODULE])
        # 3. dependents' dependency rows point at the new name
        self.assertFalse(
            self.env["ir.module.module.dependency"].search_count(
                [("module_id", "=", base_id), ("name", "=", old)]
            )
        )
        self.assertEqual(
            self.env["ir.module.module.dependency"].search_count(
                [("module_id", "=", base_id), ("name", "=", NEW_MODULE)]
            ),
            1,
        )

    def test_01_pre_117_name_moves_to_the_new_name(self):
        old = "field_operation_mobile"
        old_id, base_id = self._stage_installed_api(old)
        pre_init_hook(self.env)
        self.env.invalidate_all()
        self._assert_migrated(old, old_id, base_id)

    def test_02_previous_name_moves_to_the_new_name(self):
        old = "field_operation_mobile_api"
        old_id, base_id = self._stage_installed_api(old)
        pre_init_hook(self.env)
        self.env.invalidate_all()
        self._assert_migrated(old, old_id, base_id)

    def test_03_pwa_installation_is_left_alone(self):
        # The /saha PWA module from the saha-mobil repo keeps the old name; a
        # database where that module owns it has none of the API xmlids.
        old = "field_operation_mobile"
        old_id = self._insert_old_module(old)
        menu = self.env.ref("base.menu_administration")
        self.env["ir.model.data"].create(
            {
                "module": old,
                "name": "pwa_menu_root",
                "model": "ir.ui.menu",
                "res_id": menu.id,
            }
        )
        self.env["ir.model.data"].create(
            {
                "module": "base",
                "name": f"module_{old}",
                "model": "ir.module.module",
                "res_id": old_id,
                "noupdate": True,
            }
        )

        pre_init_hook(self.env)
        self.env.invalidate_all()

        self.assertTrue(self.env["ir.module.module"].browse(old_id).exists())
        self.assertEqual(
            self.env["ir.model.data"].search_count(
                [("module", "=", old), ("name", "=", "pwa_menu_root")]
            ),
            1,
        )
        self.assertEqual(
            self.env["ir.model.data"].search_count(
                [
                    ("module", "=", "base"),
                    ("model", "=", "ir.module.module"),
                    ("name", "=", f"module_{old}"),
                ]
            ),
            1,
        )

    def test_04_cors_parameter_follows_the_new_name(self):
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("field_operation_mobile_api.cors_origins", "https://a.example")
        pre_init_hook(self.env)
        self.env.invalidate_all()
        self.assertEqual(
            ICP.get_param("field_operation_api.cors_origins"), "https://a.example"
        )
        self.assertFalse(ICP.get_param("field_operation_mobile_api.cors_origins"))
