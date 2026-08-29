import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from terabox_gateway.api import app  # noqa: E402


def main() -> None:
    host = os.getenv("GATEWAY_HOST", "127.0.0.1")
    port = int(os.getenv("GATEWAY_PORT", "5100"))
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
