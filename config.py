# ============================================================
#  Downloader — Personal TeraBox Downloader Bot Configuration
# ============================================================
#
#  All secrets are read from environment variables (or a .env
#  file next to this script). NEVER hardcode real credentials
#  here and never commit .env to git.
#
#  Copy .env.example -> .env and fill in your values.
# ============================================================

import os

# ---- Tiny .env loader (no external dependency needed) ----
def _load_dotenv(path=".env"):
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), path)
    if not os.path.exists(env_path):
        return
    with open(env_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


_load_dotenv()


def _int(key, default=0):
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


# ================== TELEGRAM API CONFIG ==================

# Get these from https://my.telegram.org/apps
API_ID = _int("API_ID", 1234567)
API_HASH = os.environ.get("API_HASH", "YOUR_API_HASH_HERE")

# Bot token from @BotFather
BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")


# ================== REDIS DATABASE CONFIG ==================

HOST = os.environ.get("REDIS_HOST", "127.0.0.1")
PORT = _int("REDIS_PORT", 6379)
PASSWORD = os.environ.get("REDIS_PASSWORD") or None


# ================== BOT SETTINGS ==================

# Private storage chat where files are uploaded
# Use your private channel / chat ID (must be integer, e.g. -1001234567890)
PRIVATE_CHAT_ID = _int("PRIVATE_CHAT_ID", -1000000000000)

# Owner / admin user IDs (comma-separated in .env, e.g. ADMINS=123,456)
ADMINS = [
    int(x) for x in os.environ.get("ADMINS", "0").split(",") if x.strip().lstrip("-").isdigit()
]

# Backwards-compat single admin id
ADMIN_ID = ADMINS[0] if ADMINS else 0


# ================== TERABOX API CONFIG ==================

TERABOX_API_BASE = os.environ.get(
    "TERABOX_API_BASE", "https://wdzone-terabox-api.vercel.app/api"
)
TERABOX_API_TOKEN = os.environ.get("TERABOX_API_TOKEN", "")

# If a token is configured, include it as ?key=; otherwise just pass the url.
if TERABOX_API_TOKEN:
    TERABOX_API_TEMPLATE = f"{TERABOX_API_BASE}?key={TERABOX_API_TOKEN}&url={{url}}"
else:
    TERABOX_API_TEMPLATE = f"{TERABOX_API_BASE}?url={{url}}"
