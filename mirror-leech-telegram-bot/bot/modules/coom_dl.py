import asyncio
from .. import DOWNLOAD_DIR, LOGGER, bot_loop, task_dict_lock, sudo_users
from ..core.config_manager import Config
from ..helper.ext_utils.bot_utils import (
    COMMAND_USAGE,
    arg_parser,
)
from ..helper.ext_utils.links_utils import is_coom_link, is_url
from ..helper.listeners.task_listener import TaskListener
from ..helper.mirror_leech_utils.download_utils.coom_dl_download import (
    CoomDLExtractor,
    CoomDLHelper,
)
from ..helper.mirror_leech_utils.download_utils.coom_task_manager import (
    CoomTaskManager,
    generate_task_id,
)
from ..helper.telegram_helper.button_build import ButtonMaker
from ..helper.telegram_helper.message_utils import (
    send_message,
    edit_message,
    delete_message,
)

COOM_PENDING_SESSIONS = {}


class CoomDL(TaskListener):
    def __init__(
        self,
        client,
        message,
        _=None,
        is_leech=False,
        __=None,
        ___=None,
        same_dir=None,
        bulk=None,
        multi_tag=None,
        options="",
    ):
        if same_dir is None:
            same_dir = {}
        if bulk is None:
            bulk = []
        self.message = message
        self.client = client
        self.multi_tag = multi_tag
        self.options = options
        self.same_dir = same_dir
        self.bulk = bulk
        super().__init__()
        self.is_gallerydl = False
        self.is_coom = True
        self.is_leech = is_leech
        self.filter_event = asyncio.Event()
        self.is_resume = False
        self.reset_checkpoint = False

    async def new_event(self):
        text = self.message.text.split("\n")
        input_list = text[0].split(" ")

        args = {
            "-tmp": False,
            "-doc": False,
            "-med": False,
            "-b": False,
            "-z": False,
            "-sv": False,
            "-ss": False,
            "-f": False,
            "-fd": False,
            "-fu": False,
            "-hl": False,
            "-bt": False,
            "-ut": False,
            "-i": 0,
            "-limit": 0,
            "-sp": 0,
            "link": "",
            "-m": "",
            "-opt": {},
            "-n": "",
            "-up": "",
            "-dump": "",
            "-rcf": "",
            "-t": "",
            "-ca": "",
            "-cv": "",
            "-ns": "",
            "-tl": "",
            "-ff": set(),
            "-filter": "",
            "-type": "",
            "-vid": False,
            "-video": False,
            "-videos": False,
            "-img": False,
            "-image": False,
            "-images": False,
            "-photo": False,
            "-photos": False,
            "-all": False,
        }

        arg_parser(input_list[1:], args)
        self.use_temporary_storage = args["-tmp"]

        # Support -limit or -i for post counts
        limit_val = args["-limit"] or args["-i"]
        try:
            self.multi = int(limit_val)
        except (ValueError, TypeError):
            self.multi = 0

        # Parse media filter (-filter video / image / all, or flags -vid, -img, -all)
        explicit_filter = False
        media_filter = "all"
        if args["-filter"]:
            explicit_filter = True
            raw_f = str(args["-filter"]).lower()
            if raw_f in ("video", "videos", "vid"):
                media_filter = "videos"
            elif raw_f in ("image", "images", "img", "photo", "photos"):
                media_filter = "images"
            elif raw_f in ("all", "any"):
                media_filter = "all"
        elif args["-type"]:
            explicit_filter = True
            raw_t = str(args["-type"]).lower()
            if raw_t in ("video", "videos", "vid"):
                media_filter = "videos"
            elif raw_t in ("image", "images", "img", "photo", "photos"):
                media_filter = "images"
            elif raw_t in ("all", "any"):
                media_filter = "all"
        elif args["-vid"] or args["-video"] or args["-videos"]:
            explicit_filter = True
            media_filter = "videos"
        elif args["-img"] or args["-image"] or args["-images"] or args["-photo"] or args["-photos"]:
            explicit_filter = True
            media_filter = "images"
        elif args["-all"]:
            explicit_filter = True
            media_filter = "all"

        self.media_filter = media_filter

        try:
            opt = eval(args["-opt"]) if args["-opt"] else {}
        except Exception as e:
            LOGGER.error(e)
            opt = {}

        self.ffmpeg_cmds = args["-ff"]
        self.name = args["-n"]
        # Explicit -dump or -up destination
        if args["-dump"]:
            self.up_dest = args["-dump"]
            self.is_leech = True
        elif args["-up"]:
            self.up_dest = args["-up"]

        # Default dump chat fallback for leech tasks
        if self.is_leech and not self.up_dest:
            user_dump = self.user_dict.get("LEECH_DUMP_CHAT") if hasattr(self, "user_dict") else None
            if not user_dump and hasattr(self, "user_id"):
                from .. import user_data
                user_dump = user_data.get(self.user_id, {}).get("LEECH_DUMP_CHAT")
            self.up_dest = user_dump or Config.LEECH_DUMP_CHAT or ""

        # Normalize numeric chat IDs to int for Telegram uploader
        if self.up_dest and isinstance(self.up_dest, str):
            clean_dest = self.up_dest.strip()
            if clean_dest.lstrip("-").isdigit():
                self.up_dest = int(clean_dest)

        self.rc_flags = args["-rcf"]
        self.link = args["link"]
        self.compress = args["-z"]
        self.thumb = args["-t"]
        self.split_size = args["-sp"]
        self.sample_video = args["-sv"]
        self.screen_shots = args["-ss"]
        self.force_run = args["-f"]
        self.force_download = args["-fd"]
        self.force_upload = args["-fu"]
        self.convert_audio = args["-ca"]
        self.convert_video = args["-cv"]
        self.name_sub = args["-ns"]
        self.hybrid_leech = args["-hl"]
        self.thumbnail_layout = args["-tl"]
        self.as_doc = args["-doc"]
        self.as_med = args["-med"]
        self.folder_name = f"/{args['-m']}".rstrip("/") if len(args["-m"]) > 0 else ""
        self.bot_trans = args["-bt"]
        self.user_trans = args["-ut"]

        is_bulk = args["-b"]
        bulk_start = 0
        bulk_end = 0

        if not isinstance(is_bulk, bool):
            dargs = is_bulk.split(":")
            bulk_start = dargs[0] or None
            if len(dargs) == 2:
                bulk_end = dargs[1] or None
            is_bulk = True

        if not is_bulk:
            if self.multi > 0 and self.folder_name:
                async with task_dict_lock:
                    if self.folder_name in self.same_dir:
                        self.same_dir[self.folder_name]["tasks"].add(self.mid)
                    else:
                        self.same_dir[self.folder_name] = {
                            "total": self.multi,
                            "tasks": {self.mid},
                        }
        else:
            await self.init_bulk(input_list, bulk_start, bulk_end, CoomDL)
            return

        if len(self.bulk) != 0:
            del self.bulk[0]

        path = f"{DOWNLOAD_DIR}{self.mid}{self.folder_name}"
        await self.get_tag(text)

        if not self.link and (reply_to := self.message.reply_to_message):
            self.link = reply_to.text.split("\n", 1)[0].strip()

        if not is_url(self.link):
            usage = COMMAND_USAGE.get("coom") or COMMAND_USAGE.get("gdl")
            if usage:
                await send_message(self.message, usage[0], usage[1])
            else:
                await send_message(self.message, "Send a valid Coomer / Kemono / Erome link!")
            await self.remove_from_same_dir()
            return

        if not is_coom_link(self.link):
            await send_message(
                self.message,
                f"{self.tag} This link is not recognized as a supported Coomer / Kemono / Erome URL.",
            )
            await self.remove_from_same_dir()
            return

        # Pre-Download Link Analysis
        extractor = CoomDLExtractor()
        parsed_info = extractor.parse_url(self.link)
        is_single = parsed_info.get("is_single_post", False)
        url_filter = parsed_info.get("filter_type", "")

        status_msg = await send_message(
            self.message, f"🔍 <b>Analyzing Coom-DL link...</b>\n<code>{self.link}</code>"
        )

        try:
            analysis = await extractor.analyze(self.link)
        except Exception as e:
            LOGGER.error(f"Analysis error for {self.link}: {e}")
            analysis = {
                "creator": parsed_info.get("user") or "Creator",
                "total_posts": 1 if is_single else 0,
                "total_pages": 1,
                "total_videos": 0,
                "total_images": 0,
                "total_files": 0,
            }

        creator = analysis.get("creator") or parsed_info.get("user") or "Creator"
        total_posts = analysis.get("total_posts", 0)
        total_pages = analysis.get("total_pages", 1)
        total_vids = analysis.get("total_videos", 0)
        total_imgs = analysis.get("total_images", 0)
        total_files = analysis.get("total_files", 0)

        total_vid_posts = analysis.get("total_video_posts", 0)
        total_img_posts = analysis.get("total_image_posts", 0)

        uid = getattr(self, "user_id", 0)
        prev_task = await CoomTaskManager.find_task_by_url(self.link, self.media_filter, uid)
        if not prev_task:
            prev_task = await CoomTaskManager.find_task_by_url(self.link, user_id=uid)

        comp_count = 0
        tot_count = total_files
        if prev_task:
            comp_count = prev_task.get("completed_count", len(prev_task.get("completed_filenames", [])))
            tot_count = prev_task.get("total_items", total_files or "?")

        has_checkpoint = bool(prev_task and comp_count > 0)
        should_prompt_choice = has_checkpoint or (not explicit_filter and not is_single)

        vid_detail = f"~{total_vids} files ({total_vid_posts} posts)" if total_vid_posts > 0 else f"{total_vids}"
        img_detail = f"~{total_imgs} files ({total_img_posts} posts)" if total_img_posts > 0 else f"{total_imgs}"

        if not should_prompt_choice:
            filter_display = self.media_filter.upper()
            card_text = (
                f"╭──「 📊 <b>COOM-DL LINK ANALYSIS</b> 」\n"
                f"│ 👤 <b>Creator:</b> <code>{creator}</code>\n"
                f"│ 📑 <b>Total Posts:</b> <code>{total_posts}</code> (<code>{total_pages}</code> pages)\n"
                f"│ 🎬 <b>Videos:</b> <code>{vid_detail}</code>\n"
                f"│ 🖼 <b>Photos:</b> <code>{img_detail}</code>\n"
                f"│ 📦 <b>Estimated Media:</b> <code>~{total_files} files</code>\n"
                f"│ 🎯 <b>Selected Filter:</b> <code>{filter_display}</code>\n"
                f"╰────────────────────────\n\n"
                f"🚀 <i>Starting download automatically...</i>"
            )
            await edit_message(status_msg, card_text)
        else:
            # Interactive choice buttons
            buttons = ButtonMaker()
            if prev_task and comp_count > 0:
                p_filter = (self.media_filter if explicit_filter else prev_task.get("media_filter", "all")).upper()
                buttons.data_button(f"🔁 Resume Checkpoint ({comp_count}/{tot_count})", f"cdl_flt {self.mid} resume")
                if explicit_filter:
                    buttons.data_button(f"🔄 Start from Start ({p_filter})", f"cdl_flt {self.mid} fresh_{self.media_filter}")
                else:
                    buttons.data_button("🔄 Start from Start (All)", f"cdl_flt {self.mid} fresh_all")
                    v_label = f"🎬 Videos (~{total_vids})" if total_vids > 0 else "🎬 Videos Only"
                    i_label = f"🖼 Images (~{total_imgs})" if total_imgs > 0 else "🖼 Images Only"
                    buttons.data_button(v_label, f"cdl_flt {self.mid} fresh_videos")
                    buttons.data_button(i_label, f"cdl_flt {self.mid} fresh_images")
                buttons.data_button("❌ Cancel", f"cdl_flt {self.mid} cancel")
                menu_cols = 1
                checkpoint_prompt = (
                    f"🔁 <b>Checkpoint Found:</b> <code>{comp_count}/{tot_count}</code> files ({p_filter}) already saved!\n"
                    f"💡 <i>Choose whether to resume from previous checkpoint or start from start:</i>"
                )
            else:
                v_label = f"🎬 Videos (~{total_vids})" if total_vids > 0 else "🎬 Videos Only"
                i_label = f"🖼 Images (~{total_imgs})" if total_imgs > 0 else "🖼 Images Only"
                a_label = f"📦 All Files (~{total_files})" if total_files > 0 else "📦 All Files"
                buttons.data_button(v_label, f"cdl_flt {self.mid} videos")
                buttons.data_button(i_label, f"cdl_flt {self.mid} images")
                buttons.data_button(a_label, f"cdl_flt {self.mid} all")
                buttons.data_button("❌ Cancel", f"cdl_flt {self.mid} cancel")
                menu_cols = 2
                checkpoint_prompt = "💡 <i>Select which media type you want to download:</i>"

            card_text = (
                f"╭──「 📊 <b>COOM-DL LINK ANALYSIS</b> 」\n"
                f"│ 👤 <b>Creator:</b> <code>{creator}</code>\n"
                f"│ 📑 <b>Total Posts:</b> <code>{total_posts}</code> (<code>{total_pages}</code> pages)\n"
                f"│ 🎬 <b>Videos:</b> <code>{vid_detail}</code>\n"
                f"│ 🖼 <b>Photos:</b> <code>{img_detail}</code>\n"
                f"│ 📦 <b>Estimated Media:</b> <code>~{total_files} files</code>\n"
                f"╰────────────────────────\n\n"
                f"{checkpoint_prompt}"
            )
            await edit_message(status_msg, card_text, buttons.build_menu(menu_cols))

            COOM_PENDING_SESSIONS[self.mid] = (self, status_msg, prev_task)
            try:
                await asyncio.wait_for(self.filter_event.wait(), timeout=60.0)
            except asyncio.TimeoutError:
                if prev_task and comp_count > 0:
                    self.is_resume = True
                    self.reset_checkpoint = False
                    self.media_filter = prev_task.get("media_filter", "all")
                    await edit_message(
                        status_msg,
                        f"⏱ <i>Selection timed out. Resuming from checkpoint ({comp_count}/{tot_count} files)...</i>",
                    )
                else:
                    self.media_filter = "all"
                    await edit_message(
                        status_msg,
                        f"⏱ <i>Selection timed out. Proceeding with ALL files ({total_files})...</i>",
                    )
            finally:
                COOM_PENDING_SESSIONS.pop(self.mid, None)

            if self.is_cancelled:
                await self.remove_from_same_dir()
                return

        try:
            await self.before_start()
        except Exception as e:
            await send_message(self.message, e)
            await self.remove_from_same_dir()
            return

        await self.run_multi(input_list, CoomDL)

        LOGGER.info(f"Downloading with coom-dl: {self.link} (filter: {self.media_filter})")
        cdl = CoomDLHelper(self)
        await cdl.add_download(path, opt)

    async def start_resume(self, task_data: dict):
        self.link = task_data.get("url", "")
        self.media_filter = task_data.get("media_filter", "all")
        self.name = task_data.get("folder") or task_data.get("creator") or ""
        self.up_dest = task_data.get("up_dest", "")
        self.is_leech = task_data.get("is_leech", True)
        self.is_resume = True
        self.use_temporary_storage = task_data.get("use_temporary_storage", False)

        path = f"{DOWNLOAD_DIR}{self.mid}"

        try:
            await self.before_start()
        except Exception as e:
            await send_message(self.message, e)
            return

        LOGGER.info(f"Resuming CoomDL task: {self.link} (filter: {self.media_filter})")
        cdl = CoomDLHelper(self)
        await cdl.add_download(path, {})


async def coom_dl(client, message):
    bot_loop.create_task(CoomDL(client, message).new_event())


async def coom_dl_leech(client, message):
    bot_loop.create_task(CoomDL(client, message, is_leech=True).new_event())


async def coom_callback(client, callback_query):
    data = callback_query.data.split(" ")
    action = data[0]

    if action == "cdl_flt":
        # Format: cdl_flt <mid> <choice>
        if len(data) < 3:
            await callback_query.answer("Invalid selection!", show_alert=True)
            return
        try:
            mid = int(data[1])
        except ValueError:
            return
        choice = data[2]

        session = COOM_PENDING_SESSIONS.get(mid)
        if not session:
            await callback_query.answer(
                "This selection session has expired or finished.", show_alert=True
            )
            return

        if len(session) == 3:
            coom_task, status_msg, prev_task = session
        else:
            coom_task, status_msg = session
            prev_task = None
        from_id = callback_query.from_user.id if callback_query.from_user else 0
        task_uid = getattr(coom_task, "user_id", 0)

        if (
            task_uid
            and from_id != task_uid
            and from_id not in sudo_users
            and from_id != Config.OWNER_ID
        ):
            await callback_query.answer(
                "You are not authorized for this task!", show_alert=True
            )
            return

        if choice == "cancel":
            coom_task.is_cancelled = True
            coom_task.filter_event.set()
            await edit_message(status_msg, "❌ <i>Download cancelled by user.</i>")
            await callback_query.answer("Cancelled")
            return

        if choice == "resume":
            coom_task.is_resume = True
            coom_task.reset_checkpoint = False
            if prev_task:
                coom_task.media_filter = prev_task.get("media_filter", "all")
            await edit_message(
                status_msg,
                f"🔁 <i>Resuming from checkpoint (filter: <b>{coom_task.media_filter.upper()}</b>)...</i>",
            )
            coom_task.filter_event.set()
            await callback_query.answer("Resuming from checkpoint...")
            return

        if choice in ("fresh_all", "all"):
            coom_task.is_resume = False
            coom_task.reset_checkpoint = True
            coom_task.media_filter = "all"
            if prev_task and prev_task.get("task_id"):
                await CoomTaskManager.reset_task(prev_task["task_id"])
            await edit_message(
                status_msg,
                "🔄 <i>Starting from start (ALL files)... Initializing download...</i>",
            )
            coom_task.filter_event.set()
            await callback_query.answer("Starting from start...")
            return

        if choice in ("fresh_videos", "videos"):
            coom_task.is_resume = False
            coom_task.reset_checkpoint = True
            coom_task.media_filter = "videos"
            if prev_task and prev_task.get("task_id"):
                await CoomTaskManager.reset_task(prev_task["task_id"])
            await edit_message(
                status_msg,
                "🎬 <i>Selected VIDEOS! Initializing download...</i>",
            )
            coom_task.filter_event.set()
            await callback_query.answer("Selected Videos")
            return

        if choice in ("fresh_images", "images"):
            coom_task.is_resume = False
            coom_task.reset_checkpoint = True
            coom_task.media_filter = "images"
            if prev_task and prev_task.get("task_id"):
                await CoomTaskManager.reset_task(prev_task["task_id"])
            await edit_message(
                status_msg,
                "🖼 <i>Selected IMAGES! Initializing download...</i>",
            )
            coom_task.filter_event.set()
            await callback_query.answer("Selected Images")
            return

    elif action == "cdl_res":
        # Format: cdl_res <task_id or 'clear'>
        if len(data) < 2:
            return
        sub = data[1]

        if sub == "clear":
            user_id = (
                callback_query.from_user.id if callback_query.from_user else 0
            )
            is_admin = user_id in sudo_users or user_id == Config.OWNER_ID
            cleared = await CoomTaskManager.clear_interrupted(
                user_id=None if is_admin else user_id
            )
            await edit_message(
                callback_query.message,
                f"🗑 <i>Cleared {cleared} interrupted Coom-DL task(s).</i>",
            )
            await callback_query.answer(f"Cleared {cleared} task(s)")
            return

        task_id = sub
        task_data = await CoomTaskManager.get_task(task_id)
        if not task_data:
            await callback_query.answer(
                "Task not found or already completed!", show_alert=True
            )
            return

        folder_name = task_data.get("folder") or task_data.get("creator") or "Task"
        comp = task_data.get(
            "completed_count", len(task_data.get("completed_filenames", []))
        )
        tot = task_data.get("total_items", "?")
        await edit_message(
            callback_query.message,
            f"▶️ <i>Resuming <b>{folder_name}</b> ({comp}/{tot} files completed)...</i>",
        )
        await callback_query.answer("Resuming download...")

        # Spawn resume task
        coom_obj = CoomDL(
            client, callback_query.message, is_leech=task_data.get("is_leech", True)
        )
        bot_loop.create_task(coom_obj.start_resume(task_data))


async def coom_resume_cmd(client, message):
    text = (message.text or message.caption or "").strip()
    parts = text.split(" ", 1)
    user_id = (
        message.from_user.id
        if message.from_user
        else (message.sender_chat.id if message.sender_chat else 0)
    )
    is_admin = user_id in sudo_users or user_id == Config.OWNER_ID

    if len(parts) > 1 and parts[1].strip():
        arg = parts[1].strip()
        # Check by task_id first
        task_data = await CoomTaskManager.get_task(arg)
        if not task_data:
            task_data = await CoomTaskManager.find_task_by_url(
                arg, user_id=None if is_admin else user_id
            )

        if task_data:
            folder = task_data.get("folder") or task_data.get("creator") or "Task"
            comp = task_data.get(
                "completed_count", len(task_data.get("completed_filenames", []))
            )
            tot = task_data.get("total_items", "?")
            await send_message(
                message,
                f"▶️ <b>Resuming Coom-DL Task:</b> <code>{folder}</code>\n"
                f"📊 <b>Progress:</b> <code>{comp}/{tot}</code> files\n"
                f"🎯 <b>Filter:</b> <code>{task_data.get('media_filter', 'all')}</code>\n\n"
                f"<i>Skipping already downloaded files...</i>",
            )
            coom_obj = CoomDL(client, message, is_leech=task_data.get("is_leech", True))
            bot_loop.create_task(coom_obj.start_resume(task_data))
            return

        if is_coom_link(arg):
            # Start fresh download with resume tracking
            await send_message(
                message, f"🚀 <i>Starting Coom-DL session for:</i> <code>{arg}</code>"
            )
            coom_obj = CoomDL(client, message, is_leech=True)
            bot_loop.create_task(coom_obj.new_event())
            return

        await send_message(
            message,
            f"❌ <i>No interrupted task found matching:</i> <code>{arg}</code>\n"
            f"Use <code>/coomresume</code> without arguments to see available tasks.",
        )
        return

    # List interrupted tasks
    tasks = await CoomTaskManager.get_interrupted_tasks(
        user_id=None if is_admin else user_id
    )
    if not tasks:
        await send_message(
            message,
            "✅ <b>No interrupted Coom-DL downloads found.</b>\n"
            "<i>All downloads have completed cleanly or no tasks are currently pending.</i>",
        )
        return

    buttons = ButtonMaker()
    msg_lines = [
        "╭──「 🔄 <b>INTERRUPTED COOM-DL SESSIONS</b> 」",
        f"│ Found <b>{len(tasks)}</b> resumable download(s):",
        "├────────────────────────",
    ]

    for idx, t in enumerate(tasks[:5], 1):
        c_name = t.get("creator") or t.get("folder") or "Creator"
        tid = t.get("task_id", "")
        f_type = t.get("media_filter", "all").capitalize()
        comp = t.get("completed_count", len(t.get("completed_filenames", [])))
        tot = t.get("total_items", "?")
        msg_lines.append(f"│ <b>{idx}.</b> <code>{c_name[:25]}</code>")
        msg_lines.append(
            f"│    Filter: <code>{f_type}</code> | Progress: <code>{comp}/{tot}</code>"
        )
        msg_lines.append(f"│    ID: <code>{tid}</code>")
        buttons.data_button(f"▶️ Resume #{idx}: {c_name[:15]}", f"cdl_res {tid}")

    msg_lines.append("╰────────────────────────")
    msg_lines.append(
        "\n💡 <i>Click a button below or use:</i> <code>/coomresume &lt;task_id&gt;</code>"
    )
    buttons.data_button("🗑 Clear All", "cdl_res clear")

    await send_message(message, "\n".join(msg_lines), buttons.build_menu(1))


async def coom_check_cmd(client, message):
    text = (message.text or message.caption or "").strip()
    parts = text.split(" ", 1)
    link = ""

    if len(parts) > 1 and parts[1].strip():
        link = parts[1].strip()
    elif (reply := message.reply_to_message) and reply.text:
        link = reply.text.split("\n", 1)[0].strip()

    if not link or not is_url(link) or not is_coom_link(link):
        await send_message(
            message,
            "ℹ️ <b>Usage:</b> <code>/coomcheck &lt;coom_link&gt;</code>\n"
            "<i>Analyzes a Coomer, Kemono, or Erome link and reports post, video, and image counts without downloading.</i>",
        )
        return

    status_msg = await send_message(
        message, f"🔍 <b>Inspecting link metadata...</b>\n<code>{link}</code>"
    )

    extractor = CoomDLExtractor()
    try:
        data = await extractor.analyze(link)
    except Exception as e:
        await edit_message(status_msg, f"❌ <i>Analysis failed:</i> {e}")
        return

    creator = data.get("creator") or "Unknown"
    total_posts = data.get("total_posts", 0)
    total_pages = data.get("total_pages", 1)
    v_count = data.get("total_videos", 0)
    i_count = data.get("total_images", 0)
    t_count = data.get("total_files", 0)
    title = data.get("title", "")
    title_line = f"│ 📌 <b>Title:</b> <code>{title}</code>\n" if title else ""

    card = (
        f"╭──「 📊 <b>COOM-DL LINK BREAKDOWN</b> 」\n"
        f"│ 👤 <b>Creator:</b> <code>{creator}</code>\n"
        f"{title_line}"
        f"│ 📑 <b>Total Posts:</b> <code>{total_posts}</code> (<code>{total_pages}</code> pages)\n"
        f"│ 🎬 <b>Videos:</b> <code>{v_count}</code>\n"
        f"│ 🖼 <b>Photos:</b> <code>{i_count}</code>\n"
        f"│ 📦 <b>Total Media Files:</b> <code>{t_count}</code>\n"
        f"╰────────────────────────\n\n"
        f"⚡ <b>Ready to Download?</b>\n"
        f"• Videos only: <code>/coomleech {link} -vid</code>\n"
        f"• Photos only: <code>/coomleech {link} -img</code>\n"
        f"• All files: <code>/coomleech {link} -all</code>"
    )
    await edit_message(status_msg, card)
