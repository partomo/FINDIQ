"""Command-line controls for the active robot session on the local host."""

import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def request_control(base_url: str, method: str, path: str, body: dict | None = None) -> dict:
    payload = None if body is None else json.dumps(body).encode("utf-8")
    request = Request(
        f"{base_url.rstrip('/')}{path}",
        data=payload,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=8) as response:
            return json.load(response)
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Robot control returned HTTP {error.code}: {detail}") from error
    except (URLError, OSError, ValueError) as error:
        raise RuntimeError(f"Robot host is unavailable at {base_url}.") from error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-url", default="http://127.0.0.1:8765")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Read device capabilities and latest telemetry.")
    volume = commands.add_parser("volume", help="Set laptop playback volume for the robot session from 0 to 1.")
    volume.add_argument("level", type=float)
    commands.add_parser("restart", help="Restart the connected robot.")
    args = parser.parse_args()
    try:
        if args.command == "status":
            result = request_control(args.host_url, "GET", "/robot/status")
        elif args.command == "volume":
            result = request_control(args.host_url, "PUT", f"/robot/volume?level={args.level}")
        else:
            result = request_control(args.host_url, "POST", "/robot/restart")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except RuntimeError as error:
        parser.exit(1, f"Fındıq: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
