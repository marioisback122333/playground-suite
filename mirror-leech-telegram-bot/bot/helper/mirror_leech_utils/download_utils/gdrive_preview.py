import re
from ...ext_utils.bot_utils import sync_to_async
from ...ext_utils.status_utils import get_readable_file_size
from ..gdrive_utils.helper import GoogleDriveHelper
from .file_sort import sort_files_by_video_and_size


def _fetch_gdrive_sync(target_id: str, search_query: str = "") -> dict:
    helper = GoogleDriveHelper()
    service = helper.authorize()
    if not service:
        return {"error": "Google Drive credentials (token.pickle) not found or invalid"}

    try:
        meta = service.files().get(
            fileId=target_id,
            fields="id, name, mimeType, size",
            supportsAllDrives=True,
        ).execute()
    except Exception as e:
        return {"error": f"Failed to access Google Drive item: {e}"}

    mime = meta.get("mimeType", "")
    name = meta.get("name", "Unknown")

    if mime != helper.G_DRIVE_DIR_MIME_TYPE:
        # Single File
        size = int(meta.get("size", 0))
        return {
            "type": "file",
            "id": target_id,
            "name": name,
            "size": size,
            "readable_size": get_readable_file_size(size),
            "url": f"https://drive.google.com/uc?id={target_id}&export=download",
        }

    # Recursive folder traversal (BFS) to gather all files across all nested subfolders
    files = []
    folders_count = 0
    total_size = 0

    queue = [(target_id, "")]
    visited_folders = {target_id}

    while queue and len(files) < 1000:
        curr_folder_id, curr_path = queue.pop(0)
        page_token = None

        while True:
            try:
                query = f"'{curr_folder_id}' in parents and trashed = false"
                result = service.files().list(
                    q=query,
                    fields="nextPageToken, files(id, name, mimeType, size, shortcutDetails)",
                    pageSize=1000,
                    pageToken=page_token,
                    supportsAllDrives=True,
                    includeItemsFromAllDrives=True,
                ).execute()
            except Exception as e:
                break

            items = result.get("files", [])
            for item in items:
                item_mime = item.get("mimeType", "")
                item_id = item.get("id")
                item_name = item.get("name", "Unknown")

                # Handle shortcut
                if item_mime == "application/vnd.google-apps.shortcut" and "shortcutDetails" in item:
                    item_mime = item["shortcutDetails"].get("targetMimeType", "")
                    item_id = item["shortcutDetails"].get("targetId", item_id)

                if item_mime == helper.G_DRIVE_DIR_MIME_TYPE:
                    folders_count += 1
                    if item_id and item_id not in visited_folders:
                        visited_folders.add(item_id)
                        queue.append((item_id, f"{curr_path}{item_name}/"))
                else:
                    sz = int(item.get("size", 0))
                    total_size += sz
                    display_name = f"{curr_path}{item_name}" if curr_path else item_name
                    files.append({
                        "name": display_name,
                        "raw_name": item_name,
                        "path": curr_path,
                        "size": sz,
                        "readable_size": get_readable_file_size(sz),
                        "id": item_id,
                        "url": f"https://drive.google.com/uc?id={item_id}&export=download",
                    })
                    if len(files) >= 1000:
                        break

            page_token = result.get("nextPageToken")
            if not page_token or len(files) >= 1000:
                break

    # If keyword search was requested, filter files
    if search_query:
        sq_lower = search_query.lower()
        files = [f for f in files if sq_lower in f["name"].lower()]

    files = sort_files_by_video_and_size(files)

    return {
        "type": "folder",
        "id": target_id,
        "name": name,
        "files_count": len(files),
        "folders_count": folders_count,
        "size": total_size,
        "readable_size": get_readable_file_size(total_size),
        "files": files,
        "search_query": search_query,
    }


def search_gdrive_files_sync(keyword: str, max_results: int = 50) -> dict:
    helper = GoogleDriveHelper()
    service = helper.authorize()
    if not service:
        return {"error": "Google Drive credentials (token.pickle) not found or invalid"}

    clean_kw = keyword.replace("'", "\\'")
    query = f"name contains '{clean_kw}' and trashed = false and mimeType != '{helper.G_DRIVE_DIR_MIME_TYPE}'"
    try:
        result = service.files().list(
            q=query,
            fields="files(id, name, mimeType, size)",
            pageSize=max_results,
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
        ).execute()
    except Exception as e:
        return {"error": f"Search failed: {e}"}

    items = result.get("files", [])
    files = []
    total_size = 0
    for item in items:
        sz = int(item.get("size", 0))
        total_size += sz
        files.append({
            "name": item.get("name", "Unknown"),
            "size": sz,
            "readable_size": get_readable_file_size(sz),
            "id": item["id"],
            "url": f"https://drive.google.com/uc?id={item['id']}&export=download",
        })

    files = sort_files_by_video_and_size(files)

    return {
        "type": "search",
        "name": f"Search: '{keyword}'",
        "files_count": len(files),
        "folders_count": 0,
        "size": total_size,
        "readable_size": get_readable_file_size(total_size),
        "files": files,
        "search_query": keyword,
    }



async def fetch_gdrive_metadata(url: str, search_query: str = "") -> dict:
    helper = GoogleDriveHelper()
    target_id = helper.get_id_from_url(url)
    if not target_id:
        return {"error": "Invalid Google Drive link or folder ID"}
    return await sync_to_async(_fetch_gdrive_sync, target_id, search_query)


async def search_gdrive_by_keyword(keyword: str, max_results: int = 50) -> dict:
    return await sync_to_async(search_gdrive_files_sync, keyword, max_results)

