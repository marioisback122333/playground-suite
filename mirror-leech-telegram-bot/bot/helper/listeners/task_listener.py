from aiofiles.os import path as aiopath, listdir, remove
from asyncio import sleep, gather
from html import escape
from requests import utils as rutils

from ... import (
    intervals,
    task_dict,
    task_dict_lock,
    LOGGER,
    non_queued_up,
    non_queued_dl,
    queued_up,
    queued_dl,
    queue_dict_lock,
    same_directory_lock,
    DOWNLOAD_DIR,
)
from ...core.config_manager import Config
from ...core.torrent_manager import TorrentManager
from ..common import TaskConfig
from ..ext_utils.bot_utils import sync_to_async
from ..ext_utils.db_handler import database
from ..ext_utils.files_utils import (
    get_path_size,
    clean_download,
    clean_target,
    join_files,
    create_recursive_symlink,
    remove_excluded_files,
    remove_non_included_files,
    move_and_merge,
)
from ..ext_utils.links_utils import is_gdrive_id
from ..ext_utils.status_utils import get_readable_file_size
from ..ext_utils.task_manager import start_from_queued, check_running_tasks
from ..ext_utils.history import record_history
from ..mirror_leech_utils.gdrive_utils.upload import GoogleDriveUpload
from ..mirror_leech_utils.rclone_utils.transfer import RcloneTransferHelper
from ..mirror_leech_utils.upload_utils.buzzheavier_uploader import BuzzHeavierUploader
from ..mirror_leech_utils.upload_utils.gofile_uploader import GoFileUploader
from ..mirror_leech_utils.status_utils.gdrive_status import GoogleDriveStatus
from ..mirror_leech_utils.status_utils.queue_status import QueueStatus
from ..mirror_leech_utils.status_utils.rclone_status import RcloneStatus
from ..mirror_leech_utils.status_utils.telegram_status import TelegramStatus
from ..mirror_leech_utils.status_utils.buzzheavier_status import BuzzHeavierStatus
from ..mirror_leech_utils.status_utils.gofile_status import GoFileStatus
from ..mirror_leech_utils.upload_utils.telegram_uploader import TelegramUploader
from ..telegram_helper.button_build import ButtonMaker
from ..telegram_helper.message_utils import (
    send_message,
    delete_status,
    update_status_message,
)
import re


def extract_task_tags(message):
    if not message:
        return ""
    texts = []
    if getattr(message, "text", None):
        texts.append(message.text)
    if getattr(message, "caption", None):
        texts.append(message.caption)

    # NEVER extract tags from bot messages (e.g. /start tips, help text, status, notifications).
    reply = getattr(message, "reply_to_message", None)
    if reply:
        sender = getattr(reply, "from_user", None)
        if sender and not getattr(sender, "is_bot", False):
            if getattr(reply, "text", None):
                texts.append(reply.text)
            if getattr(reply, "caption", None):
                texts.append(reply.caption)

    raw = " ".join(texts).lower()
    raw = re.sub(r"#\s+", "#", raw)
    # Strictly extract only our supported tags as separate hashtags
    valid_tags = re.findall(
        r"\B#(?:jellyfin|local|permanent|nodelete|onlylocal|notg)\b", raw
    )
    return " ".join(valid_tags)


def safe_hardlink_or_copy(src, dst):
    """
    Hardlinks file or directory tree to consume 0 additional disk space and run in <1ms.
    Falls back to shutil.copy2 / copytree if hardlinking fails (e.g. cross-filesystem).
    """
    import os
    import shutil
    try:
        if os.path.isdir(src):
            os.makedirs(dst, exist_ok=True)
            for root, _, files in os.walk(src):
                rel_dir = os.path.relpath(root, src)
                target_sub = os.path.join(dst, rel_dir) if rel_dir != "." else dst
                os.makedirs(target_sub, exist_ok=True)
                for f in files:
                    src_f = os.path.join(root, f)
                    dst_f = os.path.join(target_sub, f)
                    if os.path.exists(dst_f):
                        try:
                            os.remove(dst_f)
                        except OSError:
                            pass
                    try:
                        os.link(src_f, dst_f)
                    except OSError:
                        shutil.copy2(src_f, dst_f)
        else:
            parent_dir = os.path.dirname(dst)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            if os.path.exists(dst):
                try:
                    os.remove(dst)
                except OSError:
                    pass
            try:
                os.link(src, dst)
            except OSError:
                shutil.copy2(src, dst)
        return True
    except Exception as e:
        LOGGER.error(f"Error in safe_hardlink_or_copy from {src} to {dst}: {e}")
        return False


class TaskListener(TaskConfig):
    def __init__(self):
        super().__init__()

    async def clean(self):
        try:
            if st := intervals["status"]:
                for intvl in list(st.values()):
                    intvl.cancel()
            intervals["status"].clear()
            await gather(TorrentManager.aria2.purgeDownloadResult(), delete_status())
        except:
            pass

    def clear(self):
        self.subname = ""
        self.subsize = 0
        self.files_to_proceed = []
        self.proceed_count = 0
        self.progress = True

    async def remove_from_same_dir(self):
        async with task_dict_lock:
            if (
                self.folder_name
                and self.same_dir
                and self.mid in self.same_dir[self.folder_name]["tasks"]
            ):
                self.same_dir[self.folder_name]["tasks"].remove(self.mid)
                self.same_dir[self.folder_name]["total"] -= 1

    async def on_download_start(self):
        if (
            self.is_super_chat
            and Config.INCOMPLETE_TASK_NOTIFIER
            and Config.DATABASE_URL
        ):
            await database.add_incomplete_task(
                self.message.chat.id, self.message.link, self.tag
            )

    async def on_download_complete(self):
        await sleep(2)
        if self.is_cancelled:
            return
        multi_links = False
        if (
            self.folder_name
            and self.same_dir
            and self.mid in self.same_dir[self.folder_name]["tasks"]
        ):
            async with same_directory_lock:
                while True:
                    async with task_dict_lock:
                        if self.mid not in self.same_dir[self.folder_name]["tasks"]:
                            return
                        if (
                            self.same_dir[self.folder_name]["total"] <= 1
                            or len(self.same_dir[self.folder_name]["tasks"]) > 1
                        ):
                            if self.same_dir[self.folder_name]["total"] > 1:
                                self.same_dir[self.folder_name]["tasks"].remove(
                                    self.mid
                                )
                                self.same_dir[self.folder_name]["total"] -= 1
                                spath = f"{self.dir}{self.folder_name}"
                                des_id = list(self.same_dir[self.folder_name]["tasks"])[
                                    0
                                ]
                                des_path = f"{DOWNLOAD_DIR}{des_id}{self.folder_name}"
                                LOGGER.info(f"Moving files from {self.mid} to {des_id}")
                                await move_and_merge(spath, des_path, self.mid)
                                multi_links = True
                            break
                    await sleep(1)
        async with task_dict_lock:
            if self.is_cancelled:
                return
            if self.mid not in task_dict:
                return
            download = task_dict[self.mid]
            self.name = download.name()
            gid = download.gid()
        LOGGER.info(f"Download completed: {self.name}")

        if not (self.is_torrent or self.is_qbit):
            self.seed = False

        msg_text = extract_task_tags(self.message)
        has_local_tag = bool(msg_text)
        if self.is_leech and not has_local_tag:
            self.seed = False

        if multi_links:
            self.seed = False
            await self.on_upload_error(
                f"{self.name} Downloaded!\n\nWaiting for other tasks to finish..."
            )
            return
        elif self.same_dir:
            self.seed = False

        if self.folder_name:
            self.name = self.folder_name.strip("/").split("/", 1)[0]

        if not await aiopath.exists(f"{self.dir}/{self.name}"):
            try:
                files = await listdir(self.dir)
                self.name = files[-1]
                if self.name == "yt-dlp-thumb":
                    self.name = files[0]
            except Exception as e:
                await self.on_upload_error(str(e))
                return

        dl_path = f"{self.dir}/{self.name}"
        self.size = await get_path_size(dl_path)
        self.is_file = await aiopath.isfile(dl_path)

        if self.seed:
            up_dir = self.up_dir = f"{self.dir}10000"
            up_path = f"{self.up_dir}/{self.name}"
            await create_recursive_symlink(self.dir, self.up_dir)
            LOGGER.info(f"Shortcut created: {dl_path} -> {up_path}")
        else:
            up_dir = self.dir
            up_path = dl_path

        if not self.included_extensions:
            await remove_excluded_files(
                self.up_dir or self.dir, self.excluded_extensions
            )
        else:
            await remove_non_included_files(
                self.up_dir or self.dir, self.included_extensions
            )

        if not await aiopath.exists(up_path):
            e = "No files to upload. In case you have filled EXCLUDED/INCLUDED EXTENSIONS, then check if all files have those extensions or not."
            await self.on_upload_error(e)
            return

        if not Config.QUEUE_ALL:
            async with queue_dict_lock:
                if self.mid in non_queued_dl:
                    non_queued_dl.remove(self.mid)
            await start_from_queued()

        if self.join and not self.is_file:
            await join_files(up_path)

        if self.extract and not self.is_nzb:
            up_path = await self.proceed_extract(up_path, gid)
            if self.is_cancelled:
                return
            self.is_file = await aiopath.isfile(up_path)
            self.name = up_path.replace(f"{up_dir}/", "").split("/", 1)[0]
            self.size = await get_path_size(up_dir)
            self.clear()
            if not self.included_extensions:
                await remove_excluded_files(up_dir, self.excluded_extensions)
            else:
                await remove_non_included_files(up_dir, self.included_extensions)

        if getattr(self, "track_manager", False):
            from ..ext_utils.track_manager import proceed_track_manager
            up_path = await proceed_track_manager(self, up_path, gid)
            if self.is_cancelled or not up_path:
                return
            self.is_file = await aiopath.isfile(up_path)
            self.name = up_path.replace(f"{up_dir}/", "").split("/", 1)[0]
            self.size = await get_path_size(up_dir)
            self.clear()

        if self.ffmpeg_cmds:
            up_path = await self.proceed_ffmpeg(
                up_path,
                gid,
            )
            if self.is_cancelled:
                return
            self.is_file = await aiopath.isfile(up_path)
            self.name = up_path.replace(f"{up_dir}/", "").split("/", 1)[0]
            self.size = await get_path_size(up_dir)
            self.clear()

        if self.name_sub:
            LOGGER.info(f"Start Name Substitution {up_path}")
            up_path = await self.substitute(up_path)
            if self.is_cancelled:
                return
            self.is_file = await aiopath.isfile(up_path)
            self.name = up_path.replace(f"{up_dir}/", "").split("/", 1)[0]

        if self.screen_shots:
            up_path = await self.generate_screenshots(up_path)
            if self.is_cancelled:
                return
            self.is_file = await aiopath.isfile(up_path)
            self.name = up_path.replace(f"{up_dir}/", "").split("/", 1)[0]
            self.size = await get_path_size(up_dir)

        if self.convert_audio or self.convert_video:
            up_path = await self.convert_media(
                up_path,
                gid,
            )
            if self.is_cancelled:
                return
            self.is_file = await aiopath.isfile(up_path)
            self.name = up_path.replace(f"{up_dir}/", "").split("/", 1)[0]
            self.size = await get_path_size(up_dir)
            self.clear()

        if self.sample_video:
            up_path = await self.generate_sample_video(up_path, gid)
            if self.is_cancelled:
                return
            self.is_file = await aiopath.isfile(up_path)
            self.name = up_path.replace(f"{up_dir}/", "").split("/", 1)[0]
            self.size = await get_path_size(up_dir)
            self.clear()

        if self.compress:
            up_path = await self.proceed_compress(
                up_path,
                gid,
            )
            self.is_file = await aiopath.isfile(up_path)
            if self.is_cancelled:
                return
            self.clear()

        self.name = up_path.replace(f"{up_dir}/", "").split("/", 1)[0]
        self.size = await get_path_size(up_dir)
        msg_text = extract_task_tags(self.message)
        has_local_tag = (
            "#local" in msg_text
            or "#jellyfin" in msg_text
            or "#nodelete" in msg_text
            or "#permanent" in msg_text
        )

        if has_local_tag:
            import os
            import aiohttp

            if os.path.exists("/storage"):
                storage_root = "/storage"
            else:
                storage_root = os.environ.get("STORAGE_DIR") or os.path.abspath(
                    os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "storage")
                )
                if not os.path.exists(storage_root):
                    storage_root = os.path.abspath(
                        os.path.join(os.path.dirname(__file__), "..", "..", "storage")
                    )

            target_base = (
                os.path.join(storage_root, "permanent")
                if ("#nodelete" in msg_text or "#permanent" in msg_text)
                else os.path.join(storage_root, "jellyfin")
            )

            os.makedirs(target_base, exist_ok=True)
            target_item = os.path.join(target_base, self.name)
            LOGGER.info(f"Local tag detected for {self.name}. Linking to {target_base}...")

            try:
                if await aiopath.isdir(up_path) or await aiopath.isfile(up_path):
                    await sync_to_async(safe_hardlink_or_copy, up_path, target_item)
                elif await aiopath.exists(self.dir):
                    await sync_to_async(safe_hardlink_or_copy, self.dir, target_base)
                LOGGER.info(f"Successfully linked/saved {self.name} to {target_base}")

                # Notify Jellyfin to scan library
                try:
                    from ...modules.services import trigger_jellyfin_refresh
                    await trigger_jellyfin_refresh()
                except Exception:
                    pass
            except Exception as e:
                LOGGER.error(f"Failed to link/save to local media directory {target_base}: {e}")

            # If user explicitly wants ONLY local copy and NO telegram upload
            if "#onlylocal" in msg_text or "#notg" in msg_text:
                from ...modules.services import get_jellyfin_url
                jf_url = await get_jellyfin_url()
                buttons = ButtonMaker()
                if jf_url and jf_url.startswith("http"):
                    buttons.url_button("🎬 Stream on Jellyfin", jf_url)
                btn = buttons.build_menu() if buttons._button else None

                clean_display_dir = "/media/permanent" if ("#nodelete" in msg_text or "#permanent" in msg_text) else "/media/jellyfin"
                await send_message(
                    self.message,
                    f"╭──「 🎬 <b>MEDIA READY ON JELLYFIN</b> 」\n"
                    f"│ 📁 <b>Name:</b> <code>{escape(self.name)}</code>\n"
                    f"│ 📂 <b>Target:</b> <code>{clean_display_dir}</code>\n"
                    f"│ 🔄 <b>Library:</b> Refreshed automatically\n"
                    f"╰────────────────────────\n\n"
                    f"🍿 <i>Tap below or use /{BotCommands.JellyfinCommand[0]} to open Jellyfin!</i>",
                    buttons=btn,
                )
                await clean_download(self.dir)
                async with task_dict_lock:
                    if self.mid in task_dict:
                        del task_dict[self.mid]
                    count = len(task_dict)
                if count == 0:
                    await self.clean()
                else:
                    await update_status_message(self.message.chat.id)
                async with queue_dict_lock:
                    if self.mid in non_queued_up:
                        non_queued_up.remove(self.mid)
                await start_from_queued()
                return

            # By default with #local or #jellyfin, forward/send files in Telegram!
            if not self.is_leech and not self.up_dest and not self.is_buzzheavier and not self.is_gofile:
                self.is_leech = True
        else:
            LOGGER.info(
                f"No local/jellyfin tags detected for {self.name}. Media will NOT be saved to local storage."
            )

        if self.is_leech and not self.compress:
            await self.proceed_split(up_path, gid)
            if self.is_cancelled:
                return
            self.clear()

        self.subproc = None

        add_to_queue, event = await check_running_tasks(self, "up")
        await start_from_queued()
        if add_to_queue:
            LOGGER.info(f"Added to Queue/Upload: {self.name}")
            async with task_dict_lock:
                task_dict[self.mid] = QueueStatus(self, gid, "Up")
            await event.wait()
            if self.is_cancelled:
                return
            LOGGER.info(f"Start from Queued/Upload: {self.name}")

        self.size = await get_path_size(up_dir)

        if self.is_leech:
            LOGGER.info(f"Leech Name: {self.name}")
            tg = TelegramUploader(self, up_dir)
            async with task_dict_lock:
                task_dict[self.mid] = TelegramStatus(self, tg, gid, "up")
            await gather(
                update_status_message(self.message.chat.id),
                tg.upload(),
            )
            del tg
        elif self.is_buzzheavier:
            LOGGER.info(f"BuzzHeavier Upload Name: {self.name}")
            bh = BuzzHeavierUploader(self, up_path)
            async with task_dict_lock:
                task_dict[self.mid] = BuzzHeavierStatus(self, bh, gid, "up")
            await gather(
                update_status_message(self.message.chat.id),
                bh.upload(),
            )
            del bh
        elif self.is_gofile:
            LOGGER.info(f"GoFile Upload Name: {self.name}")
            gf = GoFileUploader(self, up_path)
            async with task_dict_lock:
                task_dict[self.mid] = GoFileStatus(self, gf, gid, "up")
            await gather(
                update_status_message(self.message.chat.id),
                gf.upload(),
            )
            del gf
        elif is_gdrive_id(self.up_dest):
            LOGGER.info(f"Gdrive Upload Name: {self.name}")
            drive = GoogleDriveUpload(self, up_path)
            async with task_dict_lock:
                task_dict[self.mid] = GoogleDriveStatus(self, drive, gid, "up")
            await gather(
                update_status_message(self.message.chat.id),
                sync_to_async(drive.upload),
            )
            del drive
        else:
            LOGGER.info(f"Rclone Upload Name: {self.name}")
            RCTransfer = RcloneTransferHelper(self)
            async with task_dict_lock:
                task_dict[self.mid] = RcloneStatus(self, RCTransfer, gid, "up")
            await gather(
                update_status_message(self.message.chat.id),
                RCTransfer.upload(up_path),
            )
            del RCTransfer
        return

    async def on_upload_complete(
        self, link, files, folders, mime_type, rclone_path="", dir_id=""
    ):
        await record_history(self, "completed")
        if (
            self.is_super_chat
            and Config.INCOMPLETE_TASK_NOTIFIER
            and Config.DATABASE_URL
        ):
            await database.rm_complete_task(self.message.link)
        msg_text = extract_task_tags(self.message)
        is_jellyfin_task = (
            "#local" in msg_text
            or "#jellyfin" in msg_text
            or "#nodelete" in msg_text
            or "#permanent" in msg_text
        )

        msg = (
            f"╭──「 🚀 <b>TASK COMPLETED</b> 」\n"
            f"│ 📁 <b>Name:</b> <code>{escape(self.name)}</code>\n"
            f"│ 💾 <b>Size:</b> {get_readable_file_size(self.size)}"
        )
        if is_jellyfin_task:
            clean_display_dir = "/media/permanent" if ("#nodelete" in msg_text or "#permanent" in msg_text) else "/media/jellyfin"
            msg += f"\n│ 🍿 <b>Jellyfin:</b> Saved to <code>{clean_display_dir}</code>"

        LOGGER.info(f"Task Done: {self.name}")
        if self.is_leech:
            msg += f"\n│ 📦 <b>Files:</b> {folders}"
            if mime_type != 0:
                msg += f"\n│ ⚠️ <b>Corrupted:</b> {mime_type}"
            msg += f"\n│ 👤 <b>cc:</b> {self.tag}\n╰────────────────────────\n\n"

            button = None
            if is_jellyfin_task:
                try:
                    from ...modules.services import trigger_jellyfin_refresh
                    await trigger_jellyfin_refresh()
                except Exception:
                    pass
                from ...modules.services import get_jellyfin_url
                jf_url = await get_jellyfin_url()
                buttons = ButtonMaker()
                if jf_url and jf_url.startswith("http"):
                    buttons.url_button("🎬 Stream on Jellyfin", jf_url)
                button = buttons.build_menu() if buttons._button else None

            if not files:
                await send_message(self.message, msg, button)
            else:
                fmsg = ""
                sent_msgs = []
                for index, (link, name) in enumerate(files.items(), start=1):
                    fmsg += f"{index}. <a href='{link}'>{name}</a>\n"
                    if len(fmsg.encode() + msg.encode()) > 4000:
                        s_msg = await send_message(self.message, msg + fmsg, button)
                        if s_msg and not isinstance(s_msg, str):
                            sent_msgs.append(s_msg)
                        await sleep(1)
                        fmsg = ""
                if fmsg != "":
                    s_msg = await send_message(self.message, msg + fmsg, button)
                    if s_msg and not isinstance(s_msg, str):
                        sent_msgs.append(s_msg)

                if sent_msgs and len(files) > 1:
                    primary_index = sent_msgs[0]
                    try:
                        if hasattr(primary_index, "pin"):
                            await primary_index.pin(disable_notification=True, both_sides=True)
                        elif hasattr(self.client, "pin_chat_message"):
                            await self.client.pin_chat_message(
                                chat_id=self.message.chat.id,
                                message_id=primary_index.id,
                                disable_notification=True,
                                both_sides=True,
                            )
                        LOGGER.info(f"TaskListener: Pinned multi-file index message {primary_index.id}")
                    except Exception as pe:
                        LOGGER.warning(f"Could not pin task index message: {pe}")

                if self.up_dest and len(files) > 1:
                    try:
                        dest_id = int(self.up_dest) if str(self.up_dest).strip("-").isdigit() else self.up_dest
                        full_index_text = msg + "📑 <b>INDEX / DIRECTORY</b>\n\n"
                        for index, (link, name) in enumerate(files.items(), start=1):
                            full_index_text += f"{index}. <a href='{link}'>{name}</a>\n"
                        full_index_text += "\n📌 <i>Pinned for quick navigation.</i>"
                        if len(full_index_text.encode()) <= 4000:
                            dest_index_msg = await self.client.send_message(
                                chat_id=dest_id,
                                text=full_index_text,
                                disable_notification=True,
                            )
                            if hasattr(dest_index_msg, "pin"):
                                await dest_index_msg.pin(disable_notification=True, both_sides=True)
                            elif hasattr(self.client, "pin_chat_message"):
                                await self.client.pin_chat_message(
                                    chat_id=dest_id,
                                    message_id=dest_index_msg.id,
                                    disable_notification=True,
                                    both_sides=True,
                                )
                    except Exception as de:
                        LOGGER.warning(f"Could not send/pin index to up_dest {self.up_dest}: {de}")
        else:
            msg += f"\n│ 📄 <b>Type:</b> {mime_type}"
            if mime_type == "Folder":
                msg += f"\n│ 📂 <b>SubFolders:</b> {folders} ╎ <b>Files:</b> {files}"
            if not link and rclone_path:
                msg += f"\n│ 📍 <b>Path:</b> <code>{rclone_path}</code>"
            msg += f"\n│ 👤 <b>cc:</b> {self.tag}\n╰────────────────────────\n\n"
            if self.is_buzzheavier:
                buttons = ButtonMaker()
                buttons.url_button("☁️ Cloud Link", link)
                button = buttons.build_menu()
            elif (
                link
                or rclone_path
                and Config.RCLONE_SERVE_URL
                and not self.private_link
            ):
                buttons = ButtonMaker()
                if link:
                    buttons.url_button("☁️ Cloud Link", link)
                else:
                    msg += f"\n\nPath: <code>{rclone_path}</code>"
                if rclone_path and Config.RCLONE_SERVE_URL and not self.private_link:
                    remote, rpath = rclone_path.split(":", 1)
                    url_path = rutils.quote(f"{rpath}")
                    share_url = f"{Config.RCLONE_SERVE_URL}/{remote}/{url_path}"
                    if mime_type == "Folder":
                        share_url += "/"
                    buttons.url_button("🔗 Rclone Link", share_url)
                if not rclone_path and dir_id:
                    INDEX_URL = ""
                    if self.private_link:
                        INDEX_URL = self.user_dict.get("INDEX_URL", "") or ""
                    elif Config.INDEX_URL:
                        INDEX_URL = Config.INDEX_URL
                    if INDEX_URL:
                        share_url = f"{INDEX_URL}findpath?id={dir_id}"
                        buttons.url_button("⚡ Index Link", share_url)
                        if mime_type.startswith(("image", "video", "audio")):
                            share_urls = f"{INDEX_URL}findpath?id={dir_id}&view=true"
                            buttons.url_button("🌐 View Link", share_urls)
                button = buttons.build_menu(2)
            else:
                msg += f"\n\nPath: <code>{rclone_path}</code>"
                button = None
            msg += f"\n\n<b>cc: </b>{self.tag}"
            await send_message(self.message, msg, button)
        if self.seed and is_jellyfin_task:
            await clean_target(self.up_dir)
            async with queue_dict_lock:
                if self.mid in non_queued_up:
                    non_queued_up.remove(self.mid)
            await start_from_queued()
            return
        await clean_download(self.dir)
        if self.up_dir and self.up_dir != self.dir:
            await clean_download(self.up_dir)
        if not is_jellyfin_task:
            LOGGER.info(
                f"Task '{self.name}' completed without local tags: All download files successfully deleted to save space."
            )
        async with task_dict_lock:
            if self.mid in task_dict:
                del task_dict[self.mid]
            count = len(task_dict)
        if count == 0:
            await self.clean()
        else:
            await update_status_message(self.message.chat.id)

        async with queue_dict_lock:
            if self.mid in non_queued_up:
                non_queued_up.remove(self.mid)
            if self.mid in non_queued_dl:
                non_queued_dl.remove(self.mid)

        await start_from_queued()
        try:
            from ..ext_utils.persistent_queue import PersistentQueueManager
            await PersistentQueueManager.on_task_complete(self)
        except Exception as err:
            LOGGER.error(f"PersistentQueue on_task_complete error: {err}")

    async def on_download_error(self, error, button=None):
        await record_history(self, "failed", error)
        async with task_dict_lock:
            if self.mid in task_dict:
                del task_dict[self.mid]
            count = len(task_dict)
        await self.remove_from_same_dir()
        if magnet_id := getattr(self, "_alldebrid_magnet_id", 0) or 0:
            try:
                from ..mirror_leech_utils.download_utils.alldebrid_resolver import (
                    delete_magnet,
                )

                await delete_magnet(magnet_id)
            except:
                pass
            self._alldebrid_magnet_id = 0

        torbox_torrent_id = getattr(self, "_torbox_torrent_id", 0) or 0
        torbox_web_id = getattr(self, "_torbox_web_id", 0) or 0

        if torbox_torrent_id or torbox_web_id:
            try:
                from ..mirror_leech_utils.download_utils.torbox_resolver import (
                    delete_torrent,
                    delete_web_download,
                )

                if torbox_torrent_id:
                    await delete_torrent(torbox_torrent_id)

                if torbox_web_id:
                    await delete_web_download(torbox_web_id)

            except:
                pass

        self._torbox_torrent_id = 0
        self._torbox_web_id = 0
        msg = f"{self.tag} Download: {escape(str(error))}"
        await send_message(self.message, msg, button)
        if count == 0:
            await self.clean()
        else:
            await update_status_message(self.message.chat.id)

        if (
            self.is_super_chat
            and Config.INCOMPLETE_TASK_NOTIFIER
            and Config.DATABASE_URL
        ):
            await database.rm_complete_task(self.message.link)

        async with queue_dict_lock:
            if self.mid in queued_dl:
                queued_dl[self.mid].set()
                del queued_dl[self.mid]
            if self.mid in queued_up:
                queued_up[self.mid].set()
                del queued_up[self.mid]
            if self.mid in non_queued_dl:
                non_queued_dl.remove(self.mid)
            if self.mid in non_queued_up:
                non_queued_up.remove(self.mid)

        await start_from_queued()
        try:
            from ..ext_utils.persistent_queue import PersistentQueueManager
            await PersistentQueueManager.on_task_error(self, error)
        except Exception as err:
            LOGGER.error(f"PersistentQueue on_task_error error: {err}")
        await sleep(3)
        if not getattr(self, "is_coom", False):
            await clean_download(self.dir)
        else:
            LOGGER.info(
                f"CoomDL task interrupted: Preserving download directory {self.dir} for resume checkpoint."
            )

            from ..ext_utils.large_file_staging import release_staging

            release_staging(self.dir, keep_files=True)
        if self.up_dir and not getattr(self, "is_coom", False):
            await clean_download(self.up_dir)
        if self.thumb and await aiopath.exists(self.thumb):
            await remove(self.thumb)

    async def on_upload_error(self, error):
        await record_history(self, "failed", error)
        async with task_dict_lock:
            if self.mid in task_dict:
                del task_dict[self.mid]
            count = len(task_dict)
        await send_message(self.message, f"{self.tag} {escape(str(error))}")
        if count == 0:
            await self.clean()
        else:
            await update_status_message(self.message.chat.id)

        if (
            self.is_super_chat
            and Config.INCOMPLETE_TASK_NOTIFIER
            and Config.DATABASE_URL
        ):
            await database.rm_complete_task(self.message.link)

        async with queue_dict_lock:
            if self.mid in queued_dl:
                queued_dl[self.mid].set()
                del queued_dl[self.mid]
            if self.mid in queued_up:
                queued_up[self.mid].set()
                del queued_up[self.mid]
            if self.mid in non_queued_dl:
                non_queued_dl.remove(self.mid)
            if self.mid in non_queued_up:
                non_queued_up.remove(self.mid)

        await start_from_queued()
        try:
            from ..ext_utils.persistent_queue import PersistentQueueManager
            await PersistentQueueManager.on_task_error(self, error)
        except Exception as err:
            LOGGER.error(f"PersistentQueue on_task_error error: {err}")
        await sleep(3)
        await clean_download(self.dir)
        if self.up_dir:
            await clean_download(self.up_dir)
        if self.thumb and await aiopath.exists(self.thumb):
            await remove(self.thumb)
