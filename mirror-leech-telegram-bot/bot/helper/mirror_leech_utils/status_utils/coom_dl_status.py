from ...ext_utils.status_utils import (
    MirrorStatus,
    get_readable_file_size,
    get_readable_time,
)


class CoomDLStatus:
    def __init__(self, listener, obj, gid):
        self._obj = obj
        self._gid = gid
        self.listener = listener
        self.tool = "coom-dl"

    def gid(self):
        return self._gid

    def processed_bytes(self):
        cnt = getattr(self._obj, "_completed_count", 0)
        tot = getattr(self._obj, "_total_items", 0)
        if tot > 0:
            return f"{get_readable_file_size(self._obj.downloaded_bytes)} ({cnt}/{tot})"
        return get_readable_file_size(self._obj.downloaded_bytes)

    def size(self):
        sz = self._obj.size
        if sz > 0:
            return get_readable_file_size(sz)
        tot = getattr(self._obj, "_total_items", 0)
        return f"{tot} items" if tot > 0 else "0 B"

    def status(self):
        if getattr(self._obj, "retry_in", 0):
            return MirrorStatus.STATUS_PAUSED
        if getattr(self._obj, "_current_action", "") == "upload":
            return MirrorStatus.STATUS_UPLOAD
        return MirrorStatus.STATUS_DOWNLOAD

    def name(self):
        return self.listener.name

    def progress(self):
        tot = getattr(self._obj, "_total_items", 0)
        cnt = getattr(self._obj, "_completed_count", 0)
        if tot > 0:
            return f"{round((cnt / tot) * 100, 1)}%"
        return f"{round(self._obj.progress, 1)}%"

    def speed(self):
        dl_spd = getattr(self._obj, "download_speed", 0)
        up_spd = getattr(self._obj, "upload_speed", 0)
        action = getattr(self._obj, "_current_action", "")
        if action == "upload" and up_spd > 0:
            if dl_spd > 0:
                return f"DL: {get_readable_file_size(dl_spd)}/s | UP: {get_readable_file_size(up_spd)}/s"
            return f"{get_readable_file_size(up_spd)}/s"
        elif dl_spd > 0:
            if up_spd > 0:
                return f"DL: {get_readable_file_size(dl_spd)}/s | UP: {get_readable_file_size(up_spd)}/s"
            return f"{get_readable_file_size(dl_spd)}/s"
        elif up_spd > 0:
            return f"{get_readable_file_size(up_spd)}/s"
        return f"{get_readable_file_size(dl_spd)}/s"

    def eta(self):
        if retry_in := getattr(self._obj, "retry_in", 0):
            return f"Retry in {get_readable_time(retry_in)}"
        try:
            sz = self._obj.size
            dl_spd = getattr(self._obj, "download_speed", 0)
            up_spd = getattr(self._obj, "upload_speed", 0)
            speed = max(dl_spd, up_spd)
            if speed <= 0:
                return "-"
            if sz > 0:
                seconds = (sz - self._obj.downloaded_bytes) / speed
                return get_readable_time(seconds)
            cnt = getattr(self._obj, "_completed_count", 0)
            tot = getattr(self._obj, "_total_items", 0)
            if cnt > 0 and tot > cnt:
                avg_sz = self._obj.downloaded_bytes / cnt
                rem_bytes = avg_sz * (tot - cnt)
                return get_readable_time(rem_bytes / speed)
            return "-"
        except (ZeroDivisionError, TypeError):
            return "-"

    def task(self):
        return self._obj
