"""Run the service: ``python -m playback_session --port 8080``."""

import argparse
import sys

from .http import build_server


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="playback_session")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args(argv)

    server, _ = build_server(args.host, args.port)
    host, port = server.server_address[:2]
    # The startup-time check in tests/test_performance.py waits for this line.
    print(f"ready http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
