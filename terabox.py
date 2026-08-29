import time
from urllib.parse import quote

import requests

from config import TERABOX_API_TEMPLATE
from tools import (  # noqa: F401  (re-exported for backwards compatibility)
    check_url_patterns,
    extract_surl_from_url,
    get_formatted_size,
    get_urls_from_string,
)


# ---------------- RETRY WRAPPER ---------------- #

def retry_request(method, url, attempts=3, delay=2, **kwargs):
    """
    Generic retry wrapper for GET / HEAD requests
    """

    for i in range(1, attempts + 1):
        try:
            resp = requests.request(method, url, timeout=25, **kwargs)

            # Accept 200 and 302 for redirect cases
            if resp.status_code in (200, 302):
                return resp

            print(f"[Retry {i}] HTTP {resp.status_code}")

        except Exception as e:
            print(f"[Retry {i}] Error:", e)

        time.sleep(delay)

    return None


# ---------------- MAIN API HANDLER ---------------- #

def get_data(url: str):
    """
    Fetch Terabox file data via the API configured in config.py
    (TERABOX_API_BASE / TERABOX_API_TOKEN -> TERABOX_API_TEMPLATE).
    Includes retry for API call + redirect resolution.
    """

    api_url = TERABOX_API_TEMPLATE.format(url=quote(url, safe=""))

    print("\nREQUESTING API:", api_url)

    # -------- Retry API Call -------- #
    res = retry_request("GET", api_url, attempts=3, delay=2)

    if not res:
        print("API failed after retries")
        return False

    print("API STATUS:", res.status_code)

    # -------- Decode JSON -------- #
    try:
        data = res.json()
    except Exception as e:
        print("JSON parse error:", e)
        return False

    print("API RAW RESPONSE:", str(data)[:500])

    # -------- Normalize response (supports multiple API formats) -------- #
    #  Format A (classic):  {file_name, size, sizebytes, thumb, directlink}
    #  Format B (wdzone):   {"✅ Status": "Success", "📜 Extracted Info":
    #                         [{"📂 Title", "📏 Size", "🔽 Direct Download Link", ...}]}
    file_name = None
    size_str = None
    size_bytes = 0
    thumb = None
    fast_link = None

    if isinstance(data, dict):
        # ---- Format A ----
        fast_link = data.get("directlink") or data.get("direct_link")
        if fast_link:
            file_name = data.get("file_name")
            size_str = data.get("size")
            try:
                size_bytes = int(data.get("sizebytes", 0))
            except (TypeError, ValueError):
                size_bytes = 0
            thumb = data.get("thumb")

        # ---- Format B (wdzone / emoji-key style) ----
        if not fast_link:
            info_list = None
            for k, v in data.items():
                if "Extracted Info" in str(k) and isinstance(v, list) and v:
                    info_list = v
                    break
            if info_list:
                item = info_list[0]
                for k, v in item.items():
                    ks = str(k)
                    if "Title" in ks or "Name" in ks:
                        file_name = v
                    elif "Size" in ks:
                        size_str = v
                    elif "Direct Download" in ks or "Download Link" in ks:
                        fast_link = v
                    elif "Thumb" in ks:
                        thumb = v

    if not fast_link:
        print("Missing direct link in API response")
        return False

    # Parse "12.34 MB" style sizes to bytes if numeric size missing
    if not size_bytes and size_str:
        try:
            num, _, unit = str(size_str).strip().partition(" ")
            mult = {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3}.get(
                unit.strip().upper(), 1
            )
            size_bytes = int(float(num) * mult)
        except (ValueError, TypeError):
            size_bytes = 0

    print("FAST LINK:", fast_link)

    # -------- Resolve Redirect (Retry) -------- #
    head = retry_request(
        "HEAD",
        fast_link,
        attempts=3,
        delay=2,
        allow_redirects=True
    )

    if head:
        real_direct_url = head.url
    else:
        print("Redirect resolve failed — using fast link fallback")
        real_direct_url = fast_link

    print("FINAL CDN URL:", real_direct_url)

    # -------- Return structure expected by main.py -------- #
    return {
        "file_name": file_name or "video.mp4",
        "size": size_str or get_formatted_size(size_bytes),
        "sizebytes": size_bytes,
        "thumb": thumb,

        # final resolved downloadable url
        "direct_link": real_direct_url,

        # backup link
        "link": fast_link,
    }
