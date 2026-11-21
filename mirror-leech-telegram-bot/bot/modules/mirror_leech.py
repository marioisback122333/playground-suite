from aiofiles import open as aiopen
from aiofiles.os import path as aiopath
from os import path as ospath
from base64 import b64encode
from re import match as re_match, search as re_search, sub as re_sub

from .. import LOGGER, bot_loop, task_dict_lock, DOWNLOAD_DIR
from ..core.config_manager import Config
from ..helper.ext_utils.bot_utils import (
    get_content_info,
    sync_to_async,
    arg_parser,
    COMMAND_USAGE,
)
from ..helper.ext_utils.exceptions import DirectDownloadLinkException
from ..helper.ext_utils.links_utils import (
    is_url,
    is_magnet,
    is_gdrive_link,
    is_rclone_path,
    is_telegram_link,
    is_gdrive_id,
    is_tldv_link,
    is_ytdl_link,
    is_coom_link,
    is_gdl_link,
)
from ..helper.listeners.task_listener import TaskListener
from ..helper.mirror_leech_utils.download_utils.aria2_download import (
    add_aria2_download,
)
from ..helper.mirror_leech_utils.download_utils.alldebrid_resolver import (
    alldebrid_resolve,
    alldebrid_resolve_magnet,
    alldebrid_resolve_torrent,
)
from ..helper.mirror_leech_utils.download_utils.torbox_resolver import (
    torbox_resolve,
    torbox_resolve_magnet,
    torbox_resolve_torrent,
)
from ..helper.mirror_leech_utils.download_utils.direct_downloader import (
    add_direct_download,
)
from ..helper.mirror_leech_utils.download_utils.tldv_downloader import (
    add_tldv_download,
)
from ..helper.mirror_leech_utils.download_utils.direct_link_generator import (
    direct_link_generator,
)
from ..helper.mirror_leech_utils.download_utils.gd_download import add_gd_download
from ..helper.mirror_leech_utils.download_utils.jd_download import add_jd_download
from ..helper.mirror_leech_utils.download_utils.qbit_download import add_qb_torrent
from ..helper.mirror_leech_utils.download_utils.nzb_downloader import add_nzb
from ..helper.mirror_leech_utils.download_utils.rclone_download import (
    add_rclone_download,
)
from ..helper.mirror_leech_utils.download_utils.telegram_download import (
    TelegramDownloadHelper,
)
from ..helper.mirror_leech_utils.download_utils.yt_dlp_download import YoutubeDLHelper
from ..helper.mirror_leech_utils.download_utils.mega_preview import parse_mega_url
from ..helper.telegram_helper.message_utils import send_message, get_tg_link_message


class Mirror(TaskListener):
    def __init__(
        self,
        client,
        message,
        is_qbit=False,
        is_leech=False,
        is_jd=False,
        is_nzb=False,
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
        self.is_qbit = is_qbit
        self.is_leech = is_leech
        self.is_jd = is_jd
        self.is_nzb = is_nzb

    async def new_event(self):
        text = (self.message.text or self.message.caption or "").split("\n")
        input_list = text[0].split(" ")

        args = {
            "-tmp": False,
            "-doc": False,
            "-med": False,
            "-d": False,
            "-j": False,
            "-s": False,
            "-b": False,
            "-e": False,
            "-z": False,
            "-sv": False,
            "-ss": False,
            "-f": False,
            "-fd": False,
            "-fu": False,
            "-hl": False,
            "-bt": False,
            "-ut": False,
            "-ad": False,
            "-tb": False,
            "-i": 0,
            "-sp": 0,
            "link": "",
            "-n": "",
            "-m": "",
            "-up": "",
            "-dump": "",
            "-rcf": "",
            "-au": "",
            "-ap": "",
            "-h": [],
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
            "-tm": False,
            "-hevc": False,
            "-720p": False,
            "-compress": False,
        }

        arg_parser(input_list[1:], args)
        self.use_temporary_storage = args["-tmp"]

        # Parse media filter
        media_filter = "all"
        if args["-filter"]:
            raw_f = str(args["-filter"]).lower()
            if raw_f in ("video", "videos", "vid"):
                media_filter = "videos"
            elif raw_f in ("image", "images", "img", "photo", "photos"):
                media_filter = "images"
            elif raw_f in ("all", "any"):
                media_filter = "all"
        elif args["-type"]:
            raw_t = str(args["-type"]).lower()
            if raw_t in ("video", "videos", "vid"):
                media_filter = "videos"
            elif raw_t in ("image", "images", "img", "photo", "photos"):
                media_filter = "images"
            elif raw_t in ("all", "any"):
                media_filter = "all"
        elif args["-vid"] or args["-video"] or args["-videos"]:
            media_filter = "videos"
        elif args["-img"] or args["-image"] or args["-images"] or args["-photo"] or args["-photos"]:
            media_filter = "images"
        elif args["-all"]:
            media_filter = "all"

        self.media_filter = media_filter

        self.select = args["-s"]
        self.seed = args["-d"]
        self.name = args["-n"]

        if args["-dump"]:
            self.up_dest = args["-dump"]
            self.is_leech = True
        elif args["-up"]:
            self.up_dest = args["-up"]

        if self.is_leech and not self.up_dest:
            user_dump = self.user_dict.get("LEECH_DUMP_CHAT") if hasattr(self, "user_dict") else None
            if not user_dump and hasattr(self, "user_id"):
                from .. import user_data
                user_dump = user_data.get(self.user_id, {}).get("LEECH_DUMP_CHAT")
            self.up_dest = user_dump or Config.LEECH_DUMP_CHAT or ""

        if self.up_dest and isinstance(self.up_dest, str):
            clean_dest = self.up_dest.strip()
            if clean_dest.lstrip("-").isdigit():
                self.up_dest = int(clean_dest)

        self.rc_flags = args["-rcf"]
        self.link = args["link"]
        self.compress = args["-z"]
        self.extract = args["-e"]
        self.join = args["-j"]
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
        self.folder_name = f"/{args["-m"]}".rstrip("/") if len(args["-m"]) > 0 else ""
        self.bot_trans = args["-bt"]
        self.user_trans = args["-ut"]
        self.is_alldebrid = args["-ad"]
        self.is_torbox = args["-tb"]
        self.ffmpeg_cmds = args["-ff"]
        self.track_manager = bool(args["-tm"])
        if args["-hevc"]:
            if not self.ffmpeg_cmds:
                self.ffmpeg_cmds = []
            elif isinstance(self.ffmpeg_cmds, set):
                self.ffmpeg_cmds = list(self.ffmpeg_cmds)
            self.ffmpeg_cmds.append("-c:v libx265 -crf 28 -preset medium -c:a aac -b:a 128k")
        elif args["-720p"]:
            if not self.ffmpeg_cmds:
                self.ffmpeg_cmds = []
            elif isinstance(self.ffmpeg_cmds, set):
                self.ffmpeg_cmds = list(self.ffmpeg_cmds)
            self.ffmpeg_cmds.append("-vf scale=-2:720 -c:v libx265 -crf 28 -preset medium -c:a aac -b:a 128k")
        elif args["-compress"]:
            if not self.ffmpeg_cmds:
                self.ffmpeg_cmds = []
            elif isinstance(self.ffmpeg_cmds, set):
                self.ffmpeg_cmds = list(self.ffmpeg_cmds)
            self.ffmpeg_cmds.append("-c:v libx264 -crf 28 -preset medium -c:a aac -b:a 128k")

        headers = args["-h"]
        if headers:
            headers = headers.split("|")
        is_bulk = args["-b"]

        bulk_start = 0
        bulk_end = 0
        ratio = None
        seed_time = None
        reply_to = None
        file_ = None
        session = ""

        try:
            self.multi = int(args["-i"])
        except:
            self.multi = 0

        if not isinstance(self.seed, bool):
            dargs = self.seed.split(":")
            ratio = dargs[0] or None
            if len(dargs) == 2:
                seed_time = dargs[1] or None
            self.seed = True

        if not isinstance(is_bulk, bool):
            dargs = is_bulk.split(":")
            bulk_start = dargs[0] or "0"
            if len(dargs) == 2:
                bulk_end = dargs[1] or "0"
            is_bulk = True

        if not is_bulk:
            if self.multi > 0:
                if self.folder_name:
                    async with task_dict_lock:
                        if self.folder_name in self.same_dir:
                            self.same_dir[self.folder_name]["tasks"].add(self.mid)
                            for fd_name in self.same_dir:
                                if fd_name != self.folder_name:
                                    self.same_dir[fd_name]["total"] -= 1
                        elif self.same_dir:
                            self.same_dir[self.folder_name] = {
                                "total": self.multi,
                                "tasks": {self.mid},
                            }
                            for fd_name in self.same_dir:
                                if fd_name != self.folder_name:
                                    self.same_dir[fd_name]["total"] -= 1
                        else:
                            self.same_dir = {
                                self.folder_name: {
                                    "total": self.multi,
                                    "tasks": {self.mid},
                                }
                            }
                elif self.same_dir:
                    async with task_dict_lock:
                        for fd_name in self.same_dir:
                            self.same_dir[fd_name]["total"] -= 1
        else:
            await self.init_bulk(input_list, bulk_start, bulk_end, Mirror)
            return

        if len(self.bulk) != 0:
            del self.bulk[0]

        await self.run_multi(input_list, Mirror)

        await self.get_tag(text)

        path = f"{DOWNLOAD_DIR}{self.mid}{self.folder_name}"

        reply_to = self.message.reply_to_message
        if not self.link and reply_to:
            file_ = (
                reply_to.document
                or reply_to.photo
                or reply_to.video
                or reply_to.audio
                or reply_to.voice
                or reply_to.video_note
                or reply_to.sticker
                or reply_to.animation
                or None
            )

            if file_ is None:
                reply_text = reply_to.text or reply_to.caption or ""
                url_match = re_search(r"(https?://[^\s]+|magnet:\?[^\s]+)", reply_text)
                if url_match:
                    self.link = url_match.group(0).strip()
                elif reply_text:
                    self.link = reply_text.split("\n", 1)[0].strip()
                else:
                    reply_to = None
            elif reply_to.document and (
                file_.mime_type == "application/x-bittorrent"
                or (getattr(file_, "file_name", None) and file_.file_name.endswith((".torrent", ".dlc", ".nzb")))
            ):
                self.link = await reply_to.download()
                file_ = None

        if self.link:
            for tag in ["#jellyfin", "#local", "#permanent", "#nodelete", "#onlylocal", "#notg"]:
                if tag in self.link.lower():
                    self.link = re_sub(rf"\s*{tag}\b.*", "", self.link, flags=2).strip()

        if is_telegram_link(self.link):
            try:
                reply_to, session = await get_tg_link_message(self.link)
            except Exception as e:
                await send_message(self.message, f"ERROR: {e}")
                await self.remove_from_same_dir()
                return

        if isinstance(reply_to, list):
            self.bulk = reply_to
            b_msg = input_list[:1]
            self.options = " ".join(input_list[1:])
            b_msg.append(f"{self.bulk[0]} -i {len(self.bulk)} {self.options}")
            nextmsg = await send_message(self.message, " ".join(b_msg))
            if self.message.from_user:
                nextmsg.from_user = self.user
            else:
                nextmsg.sender_chat = self.user
            await Mirror(
                self.client,
                nextmsg,
                self.is_qbit,
                self.is_leech,
                self.is_jd,
                self.is_nzb,
                self.same_dir,
                self.bulk,
                self.multi_tag,
                self.options,
            ).new_event()
            return

        if reply_to and not isinstance(reply_to, list) and file_ is None:
            file_ = (
                reply_to.document
                or reply_to.photo
                or reply_to.video
                or reply_to.audio
                or reply_to.voice
                or reply_to.video_note
                or reply_to.sticker
                or reply_to.animation
                or None
            )

            if file_ is None:
                if reply_text := (reply_to.text or reply_to.caption):
                    url_match = re_search(r"(https?://[^\s]+|magnet:\?[^\s]+)", reply_text)
                    if url_match:
                        self.link = url_match.group(0).strip()
                    else:
                        self.link = reply_text.split("\n", 1)[0].strip()
                else:
                    reply_to = None
            elif reply_to.document and (
                file_.mime_type == "application/x-bittorrent"
                or (getattr(file_, "file_name", None) and file_.file_name.endswith((".torrent", ".dlc", ".nzb")))
            ):
                self.link = await reply_to.download()
                file_ = None

        if (
            not self.link
            and file_ is None
            or is_telegram_link(self.link)
            and reply_to is None
            or file_ is None
            and not is_url(self.link)
            and not is_magnet(self.link)
            and not await aiopath.exists(self.link)
            and not is_rclone_path(self.link)
            and not is_gdrive_id(self.link)
            and not is_gdrive_link(self.link)
        ):
            await send_message(
                self.message, COMMAND_USAGE["mirror"][0], COMMAND_USAGE["mirror"][1]
            )
            await self.remove_from_same_dir()
            return

        if self.select and isinstance(self.link, str):
            kind, _, _ = parse_mega_url(self.link)
            if kind or is_gdrive_link(self.link) or is_gdrive_id(self.link):
                from .mega_preview import mega_preview_handler
                await mega_preview_handler(self.client, self.message)
                await self.remove_from_same_dir()
                return

        if len(self.link) > 0:
            LOGGER.info(self.link)

        try:
            await self.before_start()
        except Exception as e:
            await send_message(self.message, e)
            await self.remove_from_same_dir()
            return

        if self.is_torbox:
            try:
                if is_magnet(self.link):
                    resolved = await torbox_resolve_magnet(
                        self.link,
                        is_cancelled=lambda: self.is_cancelled,
                    )
                    self._torbox_torrent_id = resolved.get("torbox_torrent_id", 0)
                    self.link = resolved

                elif (
                    isinstance(self.link, str)
                    and self.link.endswith(".torrent")
                    and await aiopath.exists(self.link)
                ):
                    async with aiopen(self.link, "rb") as f:
                        torrent_bytes = await f.read()

                    resolved = await torbox_resolve_torrent(
                        torrent_bytes,
                        ospath.basename(self.link),
                        is_cancelled=lambda: self.is_cancelled,
                    )
                    self._torbox_torrent_id = resolved.get("torbox_torrent_id", 0)
                    self.link = resolved

            except DirectDownloadLinkException as e:
                msg = str(e)
                LOGGER.info(msg)
                if msg.startswith("ERROR:"):
                    await send_message(self.message, msg)
                await self.remove_from_same_dir()
                return
            except Exception as e:
                await send_message(self.message, e)
                await self.remove_from_same_dir()
                return

        if self.is_alldebrid and (
            is_magnet(self.link) or self.link.endswith(".torrent")
        ):
            try:
                if is_magnet(self.link):
                    LOGGER.info("AllDebrid magnet route")
                    resolved = await alldebrid_resolve_magnet(
                        self.link,
                        is_cancelled=lambda: self.is_cancelled,
                    )
                else:
                    LOGGER.info(f"AllDebrid torrent file route: {self.link}")
                    async with aiopen(self.link, "rb") as fh:
                        torrent_bytes = await fh.read()
                    resolved = await alldebrid_resolve_torrent(
                        torrent_bytes,
                        ospath.basename(self.link),
                        is_cancelled=lambda: self.is_cancelled,
                    )
            except DirectDownloadLinkException as e:
                msg = str(e)
                LOGGER.info(msg)
                if msg.startswith("ERROR:"):
                    await send_message(self.message, msg)
                    await self.remove_from_same_dir()
                    return
                resolved = None
            except Exception as e:
                await send_message(self.message, e)
                await self.remove_from_same_dir()
                return
            if isinstance(resolved, dict):
                self._alldebrid_magnet_id = resolved.get("magnet_id", 0)
                self.link = resolved
                self.is_jd = False
                self.is_qbit = False

        if (
            self.link
            and isinstance(self.link, str)
            and not self.is_jd
            and not self.is_nzb
            and not self.is_qbit
            and not is_magnet(self.link)
            and not is_rclone_path(self.link)
            and not is_gdrive_link(self.link)
            and not self.link.endswith(".torrent")
            and file_ is None
            and not is_gdrive_id(self.link)
        ):
            if self.is_torbox:
                try:
                    resolved = await torbox_resolve(
                        self.link,
                        is_cancelled=lambda: self.is_cancelled,
                    )
                    self._torbox_web_id = resolved.get("torbox_web_id", 0)
                    self.link = resolved
                except DirectDownloadLinkException as e:
                    msg = str(e)
                    LOGGER.info(msg)
                    if msg.startswith("ERROR:"):
                        await send_message(self.message, msg)
                    await self.remove_from_same_dir()
                    return
                except Exception as e:
                    await send_message(self.message, e)
                    await self.remove_from_same_dir()
                    return

            if self.is_alldebrid:
                try:
                    resolved = await alldebrid_resolve(self.link)
                    if isinstance(resolved, str):
                        self.link = resolved
                        LOGGER.info(f"AllDebrid link: {self.link}")
                    else:
                        self.link = resolved
                except DirectDownloadLinkException as e:
                    msg = str(e)
                    LOGGER.info(msg)
                    if msg.startswith("ERROR:"):
                        await send_message(self.message, msg)
                        await self.remove_from_same_dir()
                        return
                except Exception as e:
                    await send_message(self.message, e)
                    await self.remove_from_same_dir()
                    return

            if isinstance(self.link, str) and not is_ytdl_link(self.link):
                content_type, size = await get_content_info(self.link)
                if content_type is None or re_match(
                    r"text/html|text/plain", content_type
                ):
                    try:
                        self.link = await sync_to_async(
                            direct_link_generator, self.link
                        )
                        if isinstance(self.link, tuple):
                            self.link, headers = self.link
                        elif isinstance(self.link, str):
                            LOGGER.info(f"Generated link: {self.link}")
                    except DirectDownloadLinkException as e:
                        e = str(e)
                        if "This link requires a password!" not in e:
                            LOGGER.info(e)
                        if e.startswith("ERROR:"):
                            await send_message(self.message, e)
                            await self.remove_from_same_dir()
                            return
                    except Exception as e:
                        await send_message(self.message, e)
                        await self.remove_from_same_dir()
                        return
                else:
                    self.size = size

        if file_ is not None:
            await TelegramDownloadHelper(self).add_download(
                reply_to, f"{path}/", session
            )
        elif isinstance(self.link, dict):
            await add_direct_download(self, path)
        elif self.is_jd:
            await add_jd_download(self, path)
        elif self.is_qbit:
            await add_qb_torrent(self, path, ratio, seed_time)
        elif self.is_nzb:
            await add_nzb(self, path)
        elif is_rclone_path(self.link):
            await add_rclone_download(self, f"{path}/")
        elif is_gdrive_link(self.link) or is_gdrive_id(self.link):
            await add_gd_download(self, path)
        elif is_tldv_link(self.link):
            await add_tldv_download(self, path, headers)
        elif isinstance(self.link, str) and is_ytdl_link(self.link):
            # Auto-route YouTube/streaming URLs to yt-dlp instead of aria2
            LOGGER.info(f"Auto-routing to yt-dlp: {self.link}")
            opt = self.user_dict.get("YT_DLP_OPTIONS") or Config.YT_DLP_OPTIONS or {}
            if not isinstance(opt, dict):
                opt = {}
            qual = "bv*+ba/b"  # best video+audio by default
            is_playlist = "playlist" in self.link or "list=" in self.link
            await YoutubeDLHelper(self).add_download(path, qual, is_playlist, opt)
        elif isinstance(self.link, str) and (parse_mega_url(self.link)[0] is not None or "mega.nz" in self.link):
            LOGGER.info(f"Auto-routing MEGA link to JDownloader: {self.link}")
            self.is_jd = True
            await add_jd_download(self, path)
        elif isinstance(self.link, str) and is_coom_link(self.link):
            LOGGER.info(f"Auto-routing Coomer/Kemono link to CoomDL: {self.link}")
            from ..helper.mirror_leech_utils.download_utils.coom_dl_download import CoomDLHelper
            self.is_coom = True
            await CoomDLHelper(self).add_download(path)
        elif isinstance(self.link, str) and is_gdl_link(self.link):
            LOGGER.info(f"Auto-routing Gallery/Bunkr/Cyberdrop link to GalleryDL: {self.link}")
            from ..helper.mirror_leech_utils.download_utils.gallery_dl_download import GalleryDLHelper
            self.is_gallerydl = True
            opt = self.user_dict.get("GALLERY_DL_OPTIONS") or Config.GALLERY_DL_OPTIONS or {}
            if not isinstance(opt, dict):
                opt = {}
            await GalleryDLHelper(self).add_download(path, opt)
        else:
            ussr = args["-au"]
            pssw = args["-ap"]
            if ussr or pssw:
                auth = f"{ussr}:{pssw}"
                headers.extend(
                    [f"authorization: Basic {b64encode(auth.encode()).decode('ascii')}"]
                )
            await add_aria2_download(self, path, headers, ratio, seed_time)


async def mirror(client, message):
    bot_loop.create_task(Mirror(client, message).new_event())


async def qb_mirror(client, message):
    bot_loop.create_task(Mirror(client, message, is_qbit=True).new_event())


async def jd_mirror(client, message):
    bot_loop.create_task(Mirror(client, message, is_jd=True).new_event())


async def nzb_mirror(client, message):
    bot_loop.create_task(Mirror(client, message, is_nzb=True).new_event())


async def leech(client, message):
    bot_loop.create_task(Mirror(client, message, is_leech=True).new_event())


async def qb_leech(client, message):
    bot_loop.create_task(
        Mirror(client, message, is_qbit=True, is_leech=True).new_event()
    )


async def jd_leech(client, message):
    bot_loop.create_task(Mirror(client, message, is_leech=True, is_jd=True).new_event())


async def nzb_leech(client, message):
    bot_loop.create_task(
        Mirror(client, message, is_leech=True, is_nzb=True).new_event()
    )


async def jf_leech(client, message):
    if message.text:
        if "#jellyfin" not in message.text.lower():
            message.text = f"{message.text} #jellyfin"
    elif message.caption:
        if "#jellyfin" not in message.caption.lower():
            message.caption = f"{message.caption} #jellyfin"
    bot_loop.create_task(Mirror(client, message, is_leech=True).new_event())


async def jf_mirror(client, message):
    if message.text:
        if "#jellyfin" not in message.text.lower():
            message.text = f"{message.text} #jellyfin"
    elif message.caption:
        if "#jellyfin" not in message.caption.lower():
            message.caption = f"{message.caption} #jellyfin"
    bot_loop.create_task(Mirror(client, message).new_event())
