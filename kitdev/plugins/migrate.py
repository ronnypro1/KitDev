# kitdev/plugins/migrate.py

import asyncio

from kitdev.core import cmdprefix, dbmigrate, inline, updater
from kitdev.core.decorators import cmd
from kitdev.core.i18n import t
from kitdev.core.logs import log

_tasks = set()


def _prefix(message):
    return getattr(message, "prefix", cmdprefix.current())


async def _restart_soon(client):
    await asyncio.sleep(2)  # deja que se muestre el último aviso
    await updater.restart_process(client, "migrar la base de datos")


def _err(e):
    return t(f"migrate.err_{e.code}", **e.fmt)


@cmd("migrate", "Pasa tus datos a otra base (SQLite, MongoDB o PostgreSQL) sin tocar la consola", keep=True)
async def migrate_cmd(client, message):
    args = message.command[1:]
    force = "-f" in args
    skip_confirm = "-y" in args
    rest = [a for a in args if a not in ("-f", "-y")]
    if not rest:
        await message.edit_text(t("migrate.usage", prefix=_prefix(message), db=dbmigrate.current_label()))
        return
    spec = rest[0]
    secret = not dbmigrate.is_sqlite(spec)
    me = client.me or await client.get_me()
    if secret and message.chat.id != me.id:
        # La URI lleva tu clave: no debe quedar en otro chat. Se borra y el aviso va a Mensajes guardados.
        try:
            await message.delete()
        except Exception:
            pass
        await client.send_message("me", t("migrate.only_saved", prefix=_prefix(message)))
        return
    await message.edit_text(t("migrate.checking"))  # también tapa la URI que escribiste
    try:
        plan = await dbmigrate.prepare(spec, force)
    except dbmigrate.MigrateError as e:
        await message.edit_text(_err(e).replace("{prefix}", _prefix(message)))
        return

    async def go(update=None):
        if update:
            await update(t("migrate.working", rows=plan.rows, dest=plan.dest))
        try:
            how, rows = await dbmigrate.execute(plan)
        except dbmigrate.MigrateError as e:
            log.error("No pude migrar la base de datos: %s", e.code)
            return _err(e)
        except Exception as e:
            log.error("No pude migrar la base de datos: %s", e)
            return t("migrate.err_write", error=type(e).__name__)
        log.info("Datos migrados a %s (%s filas)", plan.dest, rows)
        if how == "env":
            task = asyncio.create_task(_restart_soon(client))
            _tasks.add(task)
            task.add_done_callback(_tasks.discard)
            return t("migrate.done_env", rows=rows, settings=plan.n_settings, dest=plan.dest)
        key = "migrate.done_manual_sqlite" if dbmigrate.is_sqlite(plan.spec) else "migrate.done_manual"
        return t(key, rows=rows, settings=plan.n_settings, dest=plan.dest)

    if skip_confirm:
        await message.edit_text(t("migrate.working", rows=plan.rows, dest=plan.dest))
        await message.edit_text(await go())
        return
    text = t(
        "migrate.confirm",
        dest=plan.dest,
        src=dbmigrate.current_label(),
        rows=plan.rows,
        tables=sum(1 for rows in plan.tables.values() if rows),
        settings=plan.n_settings,
        merge=t("migrate.merge") if plan.found else "",
        after=t("migrate.after_env" if plan.env_editable else "migrate.after_manual"),
    )
    asked = await inline.ask_confirm(
        client,
        message,
        text,
        go,
        yes_label=t("migrate.yes_btn"),
        no_label=t("migrate.no_btn"),
        cancelled_text=t("migrate.cancelled"),
        working_text=t("migrate.working", rows=plan.rows, dest=plan.dest),
    )
    if not asked:
        await message.edit_text(t("migrate.need_yes", prefix=_prefix(message), cmd=message.command[0]))
