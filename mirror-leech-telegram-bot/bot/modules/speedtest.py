from speedtest import ConfigRetrievalError, Speedtest

from .. import LOGGER
from ..helper.ext_utils.bot_utils import new_task, sync_to_async
from ..helper.telegram_helper.message_utils import (
    delete_message,
    edit_message,
    send_message,
)
from ..helper.ext_utils.status_utils import get_readable_file_size


def format_speedtest_result(result):
    server = result.get("server") or {}
    dl_speed = get_readable_file_size(result.get("download", 0) / 8)
    ul_speed = get_readable_file_size(result.get("upload", 0) / 8)
    ping = result.get("ping", 0)
    return (
        f"╭──「 ⚡ <b>SPEEDTEST RESULTS</b> 」\n"
        f"│ 📥 <b>Download:</b> <code>{dl_speed}/s</code>\n"
        f"│ 📤 <b>Upload:</b> <code>{ul_speed}/s</code>\n"
        f"│ 🏓 <b>Ping:</b> <code>{ping:.1f} ms</code>\n"
        f"│ 🌐 <b>Server:</b> <code>{server.get('name', 'N/A')} ({server.get('country', '')})</code>\n"
        f"│ 🏢 <b>Sponsor:</b> <code>{server.get('sponsor', 'N/A')}</code>\n"
        f"╰────────────────────────"
    )


@new_task
async def speedtest_command(_, message):
    status = await send_message(message, "⚡ <i>Running Speedtest... Please wait ~15-20s.</i>")
    try:
        results = await sync_to_async(Speedtest)
        await sync_to_async(results.get_best_server)
        await sync_to_async(results.download)
        await sync_to_async(results.upload)
    except ConfigRetrievalError:
        await edit_message(
            status,
            "⚠️ <b>ERROR:</b> <i>Could not connect to Speedtest server. Try again later.</i>",
        )
        return
    except Exception as err:
        LOGGER.error(f"Speedtest error: {err}")
        await edit_message(status, f"⚠️ <b>Speedtest Error:</b> <i>{err}</i>")
        return

    try:
        results.results.share()
    except Exception:
        pass

    result = results.results.dict()
    text = format_speedtest_result(result)
    share_url = result.get("share")
    if share_url:
        try:
            await send_message(message, text, photo=share_url)
            await delete_message(status)
            return
        except Exception:
            pass
    await edit_message(status, text)
