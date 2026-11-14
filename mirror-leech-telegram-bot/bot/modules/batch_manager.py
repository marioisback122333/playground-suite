try:
    from .. import LOGGER
except Exception:
    import logging
    LOGGER = logging.getLogger("batch_manager")

from ..helper.ext_utils.bot_utils import new_task
from ..helper.ext_utils.persistent_queue import PersistentQueueManager
from ..helper.telegram_helper.message_utils import send_message, edit_message
from ..helper.telegram_helper.filters import CustomFilters
from ..helper.telegram_helper.button_build import ButtonMaker


def _build_batch_status_buttons(active_batches: list[dict]) -> object:
    buttons = ButtonMaker()
    if active_batches:
        for b in active_batches[:4]:
            bid = b["batch_id"]
            name = b.get("name", "Batch")[:12]
            if b.get("status") == "paused":
                buttons.data_button(f"▶️ {name}", f"bq_resume_{bid}")
            else:
                buttons.data_button(f"⏸ {name}", f"bq_pause_{bid}")
            buttons.data_button(f"❌ {name}", f"bq_cancel_{bid}")

        for b in active_batches[:4]:
            failed_count = sum(1 for it in b.get("items", []) if it.get("status") == "failed")
            if failed_count > 0:
                short_name = b.get("name", "Batch")[:10]
                buttons.data_button(f"🔁 Retry Failed ({failed_count}) {short_name}", f"bq_retry_{b['batch_id']}")

        buttons.data_button("🛑 Cancel All Batches", "bq_cancelall")
    buttons.data_button("🔄 Refresh", "bq_refresh")
    return buttons.build_menu(2 if active_batches else 1)


@new_task
async def batch_status(_, message):
    if not await CustomFilters.authorized(_, message):
        return await send_message(message, "⛔ <b>Access Denied</b>")

    report = await PersistentQueueManager.get_status_report()
    active_batches = await PersistentQueueManager.get_active_batches(include_paused=True)
    menu = _build_batch_status_buttons(active_batches)
    await send_message(message, report, menu)


@new_task
async def cancel_batch_cmd(_, message):
    if not await CustomFilters.authorized(_, message):
        return await send_message(message, "⛔ <b>Access Denied</b>")

    parts = message.text.split()
    if len(parts) > 1:
        arg = parts[1].strip()
        if arg.lower() == "all":
            return await cancel_all_batches_cmd(_, message)

        ok = await PersistentQueueManager.cancel_batch(arg)
        if ok:
            await send_message(message, f"🛑 <b>Batch <code>{arg}</code> has been cancelled.</b>")
        else:
            await send_message(message, f"⚠️ <b>Batch <code>{arg}</code> not found or already finished.</b>")
    else:
        active = await PersistentQueueManager.get_active_batches(include_paused=True)
        if not active:
            return await send_message(message, "⚠️ <b>No active batches currently running to cancel.</b>")
        buttons = ButtonMaker()
        for b in active[:5]:
            buttons.data_button(f"Cancel {b['name'][:20]}", f"bq_cancel_{b['batch_id']}")
        buttons.data_button("🛑 Cancel All Batches", "bq_cancelall")
        await send_message(
            message,
            "<b>Select a running batch to cancel:</b>",
            buttons.build_menu(1),
        )


@new_task
async def cancel_all_batches_cmd(_, message):
    if not await CustomFilters.authorized(_, message):
        return await send_message(message, "⛔ <b>Access Denied</b>")

    is_sudo = await CustomFilters.sudo(_, message)
    user_id = message.from_user.id if message.from_user else None
    target_user = None if is_sudo else user_id

    count = await PersistentQueueManager.cancel_all_batches(target_user)
    if count > 0:
        await send_message(message, f"🛑 <b>Cancelled {count} active batch process(es).</b>")
    else:
        await send_message(message, "⚠️ <b>No active or paused batches found to cancel.</b>")


@new_task
async def pause_batch_cmd(_, message):
    if not await CustomFilters.authorized(_, message):
        return await send_message(message, "⛔ <b>Access Denied</b>")

    parts = message.text.split()
    if len(parts) > 1:
        arg = parts[1].strip()
        if arg.lower() == "all":
            return await pause_all_batches_cmd(_, message)

        ok = await PersistentQueueManager.pause_batch(arg)
        if ok:
            await send_message(
                message,
                f"⏸ <b>Batch <code>{arg}</code> has been paused.</b>\n"
                f"<i>Send <code>/resumebatch {arg}</code> to resume downloading.</i>",
            )
        else:
            await send_message(message, f"⚠️ <b>Batch <code>{arg}</code> not found or not currently running.</b>")
    else:
        active = await PersistentQueueManager.get_active_batches(include_paused=False)
        if not active:
            return await send_message(message, "⚠️ <b>No in-progress batches to pause.</b>")
        buttons = ButtonMaker()
        for b in active[:5]:
            buttons.data_button(f"Pause {b['name'][:20]}", f"bq_pause_{b['batch_id']}")
        await send_message(message, "<b>Select a batch to pause:</b>", buttons.build_menu(1))


@new_task
async def resume_batch_cmd(_, message):
    if not await CustomFilters.authorized(_, message):
        return await send_message(message, "⛔ <b>Access Denied</b>")

    client = getattr(message, "_client", None) or _
    parts = message.text.split()
    if len(parts) > 1:
        arg = parts[1].strip()
        if arg.lower() == "all":
            return await resume_all_batches_cmd(_, message)

        ok = await PersistentQueueManager.resume_batch(arg, client)
        if ok:
            await send_message(message, f"▶️ <b>Batch <code>{arg}</code> has been resumed!</b>")
        else:
            await send_message(message, f"⚠️ <b>Batch <code>{arg}</code> not found or not in paused state.</b>")
    else:
        await PersistentQueueManager.init()
        async with PersistentQueueManager._lock:
            paused = [b for b in PersistentQueueManager._batches.values() if b.get("status") == "paused"]
        if not paused:
            return await send_message(message, "⚠️ <b>No paused batches to resume.</b>")
        buttons = ButtonMaker()
        for b in paused[:5]:
            buttons.data_button(f"Resume {b['name'][:20]}", f"bq_resume_{b['batch_id']}")
        await send_message(message, "<b>Select a batch to resume:</b>", buttons.build_menu(1))


@new_task
async def pause_all_batches_cmd(_, message):
    if not await CustomFilters.authorized(_, message):
        return await send_message(message, "⛔ <b>Access Denied</b>")

    is_sudo = await CustomFilters.sudo(_, message)
    user_id = message.from_user.id if message.from_user else None
    target_user = None if is_sudo else user_id

    count = await PersistentQueueManager.pause_all_batches(target_user)
    if count > 0:
        await send_message(
            message,
            f"⏸ <b>Paused {count} running batch(es).</b>\n"
            f"<i>Send <code>/resumeallbatch</code> to resume them all.</i>",
        )
    else:
        await send_message(message, "⚠️ <b>No running batches found to pause.</b>")


@new_task
async def resume_all_batches_cmd(_, message):
    if not await CustomFilters.authorized(_, message):
        return await send_message(message, "⛔ <b>Access Denied</b>")

    client = getattr(message, "_client", None) or _
    is_sudo = await CustomFilters.sudo(_, message)
    user_id = message.from_user.id if message.from_user else None
    target_user = None if is_sudo else user_id

    count = await PersistentQueueManager.resume_all_batches(target_user, client)
    if count > 0:
        await send_message(message, f"▶️ <b>Resumed {count} paused batch(es)!</b>")
    else:
        await send_message(message, "⚠️ <b>No paused batches found to resume.</b>")


@new_task
async def retry_batch_cmd(_, message):
    if not await CustomFilters.authorized(_, message):
        return await send_message(message, "⛔ <b>Access Denied</b>")

    client = getattr(message, "_client", None) or _
    parts = message.text.split()
    if len(parts) > 1:
        batch_id = parts[1].strip()
        count = await PersistentQueueManager.retry_batch(batch_id, client)
        if count > 0:
            await send_message(message, f"🔁 <b>Retrying {count} failed items for batch <code>{batch_id}</code>!</b>")
        else:
            await send_message(message, f"⚠️ <b>No failed items found in batch <code>{batch_id}</code>.</b>")
    else:
        await PersistentQueueManager.init()
        async with PersistentQueueManager._lock:
            with_failed = [
                b for b in PersistentQueueManager._batches.values()
                if any(it.get("status") == "failed" for it in b.get("items", []))
            ]
        if not with_failed:
            return await send_message(message, "⚠️ <b>No batches with failed items found.</b>")
        buttons = ButtonMaker()
        for b in with_failed[:5]:
            cnt = sum(1 for it in b.get("items", []) if it.get("status") == "failed")
            buttons.data_button(f"Retry {cnt} failed: {b['name'][:15]}", f"bq_retry_{b['batch_id']}")
        await send_message(message, "<b>Select a batch to retry failed items:</b>", buttons.build_menu(1))


@new_task
async def batch_queue_callback(_, query):
    data = query.data.split("_")
    action = data[1]

    if not await CustomFilters.authorized(_, query):
        return await query.answer("Access Denied", show_alert=True)

    client = getattr(query.message, "_client", None) or _

    if action == "refresh":
        await query.answer("Refreshed!")
    elif action == "cancel":
        batch_id = "_".join(data[2:])
        ok = await PersistentQueueManager.cancel_batch(batch_id)
        if ok:
            await query.answer(f"Cancelled batch {batch_id}!", show_alert=True)
        else:
            await query.answer("Batch not found or already completed.", show_alert=True)
    elif action == "pause":
        batch_id = "_".join(data[2:])
        ok = await PersistentQueueManager.pause_batch(batch_id)
        if ok:
            await query.answer(f"Paused batch {batch_id}!", show_alert=True)
        else:
            await query.answer("Batch not found or not running.", show_alert=True)
    elif action == "resume":
        batch_id = "_".join(data[2:])
        ok = await PersistentQueueManager.resume_batch(batch_id, client)
        if ok:
            await query.answer(f"Resumed batch {batch_id}!", show_alert=True)
        else:
            await query.answer("Batch not found or not paused.", show_alert=True)
    elif action == "retry":
        batch_id = "_".join(data[2:])
        count = await PersistentQueueManager.retry_batch(batch_id, client)
        if count > 0:
            await query.answer(f"Retrying {count} failed items!", show_alert=True)
        else:
            await query.answer("No failed items to retry.", show_alert=True)
    elif action == "cancelall":
        user_id = query.from_user.id if query.from_user else None
        is_sudo = await CustomFilters.sudo(_, query)
        target_user = None if is_sudo else user_id
        count = await PersistentQueueManager.cancel_all_batches(target_user)
        await query.answer(f"Cancelled {count} batch(es)!", show_alert=True)

    report = await PersistentQueueManager.get_status_report()
    active_batches = await PersistentQueueManager.get_active_batches(include_paused=True)
    menu = _build_batch_status_buttons(active_batches)
    await edit_message(query.message, report, menu)
