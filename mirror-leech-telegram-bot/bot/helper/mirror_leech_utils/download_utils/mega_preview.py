import aiohttp
import base64
import json
import re
import struct
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

try:
    from ...ext_utils.status_utils import get_readable_file_size
except Exception:
    def get_readable_file_size(size_in_bytes: int) -> str:
        if not size_in_bytes:
            return "0 B"
        units = ["B", "KB", "MB", "GB", "TB", "PB"]
        i = 0
        size = float(size_in_bytes)
        while size >= 1024 and i < len(units) - 1:
            size /= 1024
            i += 1
        return f"{size:.2f} {units[i]}"

try:
    from .... import LOGGER
except Exception:
    import logging
    LOGGER = logging.getLogger("mega_preview")

try:
    from .file_sort import sort_files_by_video_and_size
except Exception:
    try:
        from bot.helper.mirror_leech_utils.download_utils.file_sort import sort_files_by_video_and_size
    except Exception:
        def sort_files_by_video_and_size(files, sort_mode="video"):
            return files



def base64_url_decode(data: str) -> bytes:
    data = data.replace("-", "+").replace("_", "/")
    data += "=" * ((4 - len(data) % 4) % 4)
    return base64.b64decode(data)


def base64_url_encode(data: bytes) -> str:
    return base64.b64encode(data).decode("utf-8").replace("+", "-").replace("/", "_").rstrip("=")


def base64_to_a32(s: str) -> list[int]:
    raw = base64_url_decode(s)
    remainder = len(raw) % 4
    if remainder:
        raw += b"\x00" * (4 - remainder)
    return list(struct.unpack(">%dI" % (len(raw) // 4), raw))


def a32_to_str(a: list[int]) -> bytes:
    return struct.pack(">%dI" % len(a), *a)


def str_to_a32(b: bytes) -> list[int]:
    remainder = len(b) % 4
    if remainder:
        b += b"\x00" * (4 - remainder)
    return list(struct.unpack(">%dI" % (len(b) // 4), b))


def cbc_decrypt(data: bytes, key_bytes: bytes) -> bytes:
    cipher = Cipher(algorithms.AES(key_bytes), modes.CBC(b"\x00" * 16))
    decryptor = cipher.decryptor()
    return decryptor.update(data) + decryptor.finalize()


def get_cipher_key(key: list[int]):
    k = (key[0] ^ key[4], key[1] ^ key[5], key[2] ^ key[6], key[3] ^ key[7])
    iv = list(key[4:6]) + [0, 0]
    meta_mac = key[6:8]
    return k, iv, meta_mac


def decrypt_attr(data_b64: str, key_ints: list[int]) -> dict:
    try:
        raw = base64_url_decode(data_b64)
        k, _, _ = get_cipher_key(key_ints)
        decrypted = cbc_decrypt(raw, a32_to_str(list(k)))
        decrypted = decrypted.rstrip(b"\x00")
        if decrypted.startswith(b"MEGA{"):
            return json.loads(decrypted[4:].decode("utf-8", "replace"))
        match = re.search(rb"\{.+?\}", decrypted)
        if match:
            return json.loads(match.group(0).decode("utf-8", "replace"))
    except Exception as e:
        LOGGER.error(f"Failed to decrypt MEGA attribute: {e}")
    return {}


def decrypt_node_key(data_b64: str, folder_key_a32: list[int]) -> list[int]:
    try:
        raw = base64_url_decode(data_b64)
        res = []
        key_bytes = a32_to_str(folder_key_a32)
        for i in range(0, len(raw), 16):
            block = raw[i : i + 16]
            if len(block) == 16:
                dec = cbc_decrypt(block, key_bytes)
                res.extend(str_to_a32(dec))
        return res
    except Exception as e:
        LOGGER.error(f"Failed to decrypt MEGA node key: {e}")
        return []


def parse_mega_url(url: str):
    """
    Parses a MEGA URL and returns (kind, id, key).
    kind is 'file' or 'folder'.
    """
    # Modern file: https://mega.nz/file/{id}#{key}
    m = re.search(r"mega\.(?:co\.)?nz/file/([a-zA-Z0-9_-]+)#([a-zA-Z0-9_-]+)", url)
    if m:
        return "file", m.group(1), m.group(2)
    # Modern folder: https://mega.nz/folder/{id}#{key}
    m = re.search(r"mega\.(?:co\.)?nz/folder/([a-zA-Z0-9_-]+)#([a-zA-Z0-9_-]+)", url)
    if m:
        return "folder", m.group(1), m.group(2)
    # Legacy file: https://mega.nz/#!{id}!{key}
    m = re.search(r"mega\.(?:co\.)?nz/#!([a-zA-Z0-9_-]+)!([a-zA-Z0-9_-]+)", url)
    if m:
        return "file", m.group(1), m.group(2)
    # Legacy folder: https://mega.nz/#F!{id}!{key}
    m = re.search(r"mega\.(?:co\.)?nz/#F!([a-zA-Z0-9_-]+)!([a-zA-Z0-9_-]+)", url)
    if m:
        return "folder", m.group(1), m.group(2)
    return None, None, None


async def fetch_mega_thumbnail(
    session: aiohttp.ClientSession, fah_handle: str, key_bytes: bytes
) -> bytes | None:
    try:
        api_url = "https://g.api.mega.co.nz/cs?id=829374"
        cmd = [{"a": "ufa", "fah": fah_handle, "ssl": 2}]
        async with session.post(api_url, json=cmd, timeout=aiohttp.ClientTimeout(total=8)) as resp:
            data = await resp.json()
            if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                thumb_url = data[0].get("p")
                if thumb_url:
                    async with session.get(thumb_url, timeout=aiohttp.ClientTimeout(total=10)) as img_resp:
                        enc_bytes = await img_resp.read()
                        # Decrypt thumbnail bytes
                        dec_bytes = cbc_decrypt(enc_bytes, key_bytes)
                        # Remove trailing padding
                        dec_bytes = dec_bytes.rstrip(b"\x00")
                        if dec_bytes.startswith(b"\xff\xd8"):  # Valid JPEG
                            return dec_bytes
    except Exception as e:
        LOGGER.warning(f"Could not download MEGA thumbnail: {e}")
    return None


async def fetch_mega_metadata(url: str, search_query: str = "") -> dict:
    kind, item_id, item_key = parse_mega_url(url)
    if not kind:
        return {"error": "Invalid MEGA URL format"}

    api_url = f"https://g.api.mega.co.nz/cs?id=739201"
    headers = {"Content-Type": "application/json"}

    async with aiohttp.ClientSession(headers=headers) as session:
        if kind == "file":
            cmd = [{"a": "g", "p": item_id}]
            try:
                async with session.post(
                    api_url, json=cmd, timeout=aiohttp.ClientTimeout(total=15)
                ) as resp:
                    data = await resp.json()
            except Exception as e:
                return {"error": f"Connection error: {e}"}

            if not isinstance(data, list) or len(data) == 0:
                return {"error": "Invalid response from MEGA API"}

            item = data[0]
            if isinstance(item, int):
                err_codes = {
                    -2: "File not found or invalid URL arguments",
                    -9: "File has been removed or deleted",
                    -16: "File blocked due to Terms of Service violation",
                    -17: "Temporary bandwidth over-quota on MEGA",
                    -18: "Resource temporarily unavailable, please retry later",
                }
                return {"error": err_codes.get(item, f"MEGA Error Code: {item}")}

            size = item.get("s", 0)
            at = item.get("at", "")
            fa = item.get("fa", "")

            key_a32 = base64_to_a32(item_key)
            name = "Unknown"
            if at and len(key_a32) >= 8:
                attrs = decrypt_attr(at, key_a32)
                name = attrs.get("n", "Unknown")

            k, _, _ = get_cipher_key(key_a32)
            k_bytes = a32_to_str(list(k))

            thumb_bytes = None
            if fa:
                # fa format: "id:type*handle/..." -> type 1 is preview, type 0 is thumbnail
                # Prefer preview (type 1) if available, else thumbnail (type 0)
                preview_handle = None
                thumb_handle = None
                for part in fa.split("/"):
                    if ":1*" in part:
                        preview_handle = part.split("*")[-1]
                    elif ":0*" in part:
                        thumb_handle = part.split("*")[-1]
                target_handle = preview_handle or thumb_handle
                if target_handle:
                    thumb_bytes = await fetch_mega_thumbnail(session, target_handle, k_bytes)

            return {
                "type": "file",
                "id": item_id,
                "name": name,
                "size": size,
                "readable_size": get_readable_file_size(size),
                "has_thumb": thumb_bytes is not None,
                "thumb_bytes": thumb_bytes,
                "url": url,
            }

        elif kind == "folder":
            folder_api = f"{api_url}&n={item_id}"
            cmd = [{"a": "f", "c": 1, "r": 1, "ca": 1}]
            try:
                async with session.post(
                    folder_api, json=cmd, timeout=aiohttp.ClientTimeout(total=15)
                ) as resp:
                    data = await resp.json()
            except Exception as e:
                return {"error": f"Connection error: {e}"}

            if not isinstance(data, list) or len(data) == 0:
                return {"error": "Invalid response from MEGA API"}

            item = data[0]
            if isinstance(item, int):
                err_codes = {
                    -2: "Folder not found or invalid URL arguments",
                    -9: "Folder has been removed or deleted",
                    -16: "Folder blocked due to Terms of Service violation",
                    -17: "Temporary bandwidth over-quota on MEGA",
                    -18: "Resource temporarily unavailable, please retry later",
                }
                return {"error": err_codes.get(item, f"MEGA Error Code: {item}")}

            folder_key_a32 = base64_to_a32(item_key)
            nodes = item.get("f", [])

            node_map = {}
            folder_name = "MEGA Shared Folder"
            root_h = None

            # First pass: decrypt names and build node map
            for node in nodes:
                t = node.get("t", 0)
                h = node.get("h", "")
                p = node.get("p", "")
                k = node.get("k", "")
                a = node.get("a", "")
                s = node.get("s", 0)

                node_name = "Unknown"
                if k and a:
                    enc_k = k.split(":")[-1]
                    dec_k = decrypt_node_key(enc_k, folder_key_a32)
                    if t == 0 and len(dec_k) >= 8:  # File
                        k_ints, _, _ = get_cipher_key(dec_k)
                        raw_a = base64_url_decode(a)
                        dec_a = cbc_decrypt(raw_a, a32_to_str(list(k_ints))).rstrip(b"\x00")
                        m = re.search(rb"MEGA\{.+?\}", dec_a)
                        if m:
                            try:
                                parsed = json.loads(m.group(0)[4:].decode("utf-8", "replace"))
                                node_name = parsed.get("n", "Unknown")
                            except Exception:
                                pass
                    elif (t == 1 or t == 2) and len(dec_k) >= 4:  # Directory or Root
                        raw_a = base64_url_decode(a)
                        dec_a = cbc_decrypt(raw_a, a32_to_str(dec_k[:4])).rstrip(b"\x00")
                        m = re.search(rb"MEGA\{.+?\}", dec_a)
                        if m:
                            try:
                                parsed = json.loads(m.group(0)[4:].decode("utf-8", "replace"))
                                node_name = parsed.get("n", "Unknown")
                            except Exception:
                                pass

                if t == 2:
                    root_h = h
                    if node_name != "Unknown":
                        folder_name = node_name

                node_map[h] = {
                    "name": node_name,
                    "parent": p,
                    "type": t,
                    "size": s,
                    "handle": h,
                }

            # Helper to build folder hierarchy path
            def get_dir_path(curr_p):
                parts = []
                visited = set()
                while curr_p and curr_p in node_map and curr_p != root_h and curr_p not in visited:
                    visited.add(curr_p)
                    info = node_map[curr_p]
                    if info["name"] and info["name"] != "Unknown":
                        parts.append(info["name"])
                    curr_p = info.get("parent")
                return "/".join(reversed(parts)) if parts else ""

            files = []
            folders_count = sum(1 for n in node_map.values() if n["type"] == 1)
            total_size = 0

            for h, info in node_map.items():
                if info["type"] == 0:  # File
                    s = info["size"]
                    total_size += s
                    dir_path = get_dir_path(info["parent"])
                    display_name = f"{dir_path}/{info['name']}" if dir_path else info["name"]
                    file_url = f"https://mega.nz/folder/{item_id}#{item_key}/file/{h}"
                    files.append({
                        "name": display_name,
                        "raw_name": info["name"],
                        "path": dir_path,
                        "size": s,
                        "readable_size": get_readable_file_size(s),
                        "handle": h,
                        "url": file_url,
                    })

            # If search query is provided, filter files
            if search_query:
                sq_lower = search_query.lower()
                files = [f for f in files if sq_lower in f["name"].lower()]

            files = sort_files_by_video_and_size(files)

            return {
                "type": "folder",
                "id": item_id,
                "name": folder_name,
                "files_count": len(files),
                "folders_count": folders_count,
                "total_size": total_size,
                "readable_size": get_readable_file_size(total_size),
                "files": files[:1000],
                "url": url,
                "search_query": search_query,
            }

