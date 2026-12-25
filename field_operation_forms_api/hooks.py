"""Carry an existing installation over from the old technical module name.

The forms mobile API module was renamed from ``field_operation_forms_mobile``
to ``field_operation_forms_api``: the forms side moved out of
``field_operation_api`` (formerly ``field_operation_mobile_api``) and the
"mobile" suffix no longer describes the clients it serves.

A database that installed the module under the old name still registers it
under that name: the module row, its XMLIDs (none today, but the hook stays
generic) and the dependency rows of its dependents all point at a module that
no longer exists in the addons path. ``pre_init_hook`` moves that ownership
before the new module loads so its data (if any) updates records in place;
models and tables keep their names so no table or column moves.
"""

from odoo.tools import SQL

OLD_MODULE = "field_operation_forms_mobile"
NEW_MODULE = "field_operation_forms_api"


def migrate_old_module(env):
    """Hand the old module's registration over to the new name."""
    env.cr.execute(SQL("SELECT 1 FROM ir_module_module WHERE name = %s", OLD_MODULE))
    if not env.cr.fetchone():
        return

    # XMLIDs move first: once the new module's XML files run they find their
    # records under the new module instead of duplicating them.
    env.cr.execute(
        SQL(
            "UPDATE ir_model_data SET module = %s WHERE module = %s",
            NEW_MODULE,
            OLD_MODULE,
        )
    )
    # Dependents installed before the rename still list the old name in
    # ir_module_module_dependency; without this their dependency check fails
    # because the old module is gone from the addons path.
    env.cr.execute(
        SQL(
            "UPDATE ir_module_module_dependency SET name = %s WHERE name = %s",
            NEW_MODULE,
            OLD_MODULE,
        )
    )
    # Drop the stale registration; the foreign keys on ir_module_module
    # cascade into ir_model_constraint / ir_model_relation, which the new
    # module rebuilds from its models.
    env.cr.execute(SQL("DELETE FROM ir_module_module WHERE name = %s", OLD_MODULE))
    # update_list already registered the new module under its own
    # base.module_* xmlid; the old one would stay behind pointing at the
    # deleted row.
    env.cr.execute(
        SQL(
            """
            DELETE FROM ir_model_data
             WHERE module = 'base'
               AND model = 'ir.module.module'
               AND name = %s
            """,
            "module_" + OLD_MODULE,
        )
    )


def pre_init_hook(env):
    migrate_old_module(env)
