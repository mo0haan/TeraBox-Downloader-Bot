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

    headers = kwargs.pop("headers", {})
    headers.setdefault(
        "User-Agent",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0 Safari/537.36",
    )
    for i in range(1, attempts + 1):
        try:
            resp = requests.request(method, url, timeout=25, headers=headers, **kwargs)

            # Accept 200 and 302 for redirect cases
            if resp.status_code in (200, 302):
                return resp

            print(f"[Retry {i}] HTTP {resp.status_code}")

        except Exception as e:
            print(f"[Retry {i}] Error:", e)

        time.sleep(delay)

    return None


# ---------------- LINK UNWRAPPING ---------------- #

import re as _re

# Ad-wrapper domains that hide a real TeraBox share code behind /v/CODE
WRAPPER_DOMAINS = (
    "teraboxlinke.com",
    "tera.cybernewhub.com",
)

# Domains to try when resolving a share code (some APIs prefer certain hosts)
CANONICAL_DOMAINS = (
    "1024terabox.com",
    "terabox.com",
    "www.terabox.app",
    "teraboxapp.com",
)


def normalize_terabox_url(url: str) -> list[str]:
    """
    Convert any supported TeraBox link (including ad-wrapper links like
    teraboxlinke.com/v/CODE) into a list of canonical share URLs to try.
    """
    code = None
    m = _re.search(r"/(?:s|v)/([A-Za-z0-9_-]+)", url)
    if m:
        code = m.group(1)
    else:
        m = _re.search(r"surl=([A-Za-z0-9_-]+)", url)
        if m:
            code = "1" + m.group(1)

    is_wrapper = any(d in url for d in WRAPPER_DOMAINS)

    if code:
        candidates = [f"https://{d}/s/{code}" for d in CANONICAL_DOMAINS]
        if not is_wrapper:
            # try the original URL first, then canonical fallbacks
            return [url] + [c for c in candidates if c != url]
        return candidates

    return [url]


# ---------------- MAIN API HANDLER ---------------- #

# Local self-hosted terabox-gateway (https://github.com/saahiyo/terabox-gateway)
import os as _os

GATEWAY_URL = _os.environ.get("GATEWAY_URL", "http://127.0.0.1:5100")


def _get_data_via_gateway(url: str):
    """
    Resolve via the local self-hosted terabox-gateway.
    Response: {status: success, files: [{filename, size, size_bytes,
               link/download_link, thumbnail, ...}]}
    """
    try:
        api_url = f"{GATEWAY_URL}/api?url={quote(url, safe='')}&resolve=true"
        print("GATEWAY REQUEST:", api_url)
        res = requests.get(api_url, timeout=60)
        data = res.json()
        if data.get("status") != "success" or not data.get("files"):
            print("Gateway: no result -", str(data)[:200])
            return None
        f = data["files"][0]
        dlink = f.get("link") or f.get("download_link") or f.get("dlink")
        if not dlink:
            print("Gateway: file entry has no download link")
            return None
        thumb = f.get("thumbnail") or None
        if isinstance(thumb, dict):
            thumb = next(iter(thumb.values()), None)
        return {
            "file_name": f.get("filename", "video.mp4"),
            "size": f.get("size") or get_formatted_size(f.get("size_bytes", 0)),
            "sizebytes": int(f.get("size_bytes", 0) or 0),
            "thumb": thumb,
            "direct_link": dlink,
            "link": dlink,
        }
    except Exception as e:
        print("Gateway error:", e)
        return None


def get_data(url: str):
    """
    Fetch Terabox file data. Resolution order:
      1. Local self-hosted terabox-gateway (most reliable, needs ndus cookie)
      2. Public API configured in config.py (TERABOX_API_TEMPLATE)
    """

    # -------- Try local gateway first -------- #
    for candidate in normalize_terabox_url(url):
        result = _get_data_via_gateway(candidate)
        if result:
            print("Resolved via local gateway")
            return result

    print("Gateway failed, falling back to public API...")

    data = None
    for candidate in normalize_terabox_url(url):
        api_url = TERABOX_API_TEMPLATE.format(url=quote(candidate, safe=""))
        print("\nREQUESTING API:", api_url)

        res = retry_request("GET", api_url, attempts=2, delay=2)
        if not res:
            print("API failed after retries for", candidate)
            continue

        print("API STATUS:", res.status_code)

        try:
            parsed = res.json()
        except Exception as e:
            print("JSON parse error:", e)
            continue

        # Consider it a hit only if the response carries usable info
        has_info = False
        if isinstance(parsed, dict):
            if parsed.get("directlink") or parsed.get("direct_link"):
                has_info = True
            else:
                for k, v in parsed.items():
                    if "Extracted Info" in str(k) and isinstance(v, list) and v:
                        has_info = True
                        break
        if has_info:
            data = parsed
            break
        print("No usable info for", candidate, "- trying next domain...")

    if data is None:
        print("All candidate URLs failed")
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

    # Thumbnail may be a dict of sizes -> pick the largest
    if isinstance(thumb, dict):
        for size_key in ("850x580", "360x270", "140x90"):
            if thumb.get(size_key):
                thumb = thumb[size_key]
                break
        else:
            thumb = next(iter(thumb.values()), None) if thumb else None
    if thumb is not None and not isinstance(thumb, str):
        thumb = None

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
