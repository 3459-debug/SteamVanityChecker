#!/usr/bin/env python3
"""Conservative Steam profile/group vanity URL checker.

This only calls Steam's public ResolveVanityURL endpoint. It never logs in or
attempts to assign a vanity URL.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


ENDPOINT = "https://api.steampowered.com/ISteamUser/ResolveVanityURL/v0001/"
GROUP_BASE = "https://steamcommunity.com/groups/"


@dataclass
class Result:
    vanity: str
    status: str
    steamid: str = ""
    detail: str = ""


def read_candidates(path: Path) -> list[str]:
    values: list[str] = []
    seen: set[str] = set()
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        value = raw_line.strip()
        if not value or value.startswith("#"):
            continue
        # Accept pasted URLs as a convenience, while keeping only the vanity.
        if "/id/" in value:
            value = value.split("/id/", 1)[1].split("?", 1)[0].split("/", 1)[0]
        elif "/groups/" in value:
            value = value.split("/groups/", 1)[1].split("?", 1)[0].split("/", 1)[0]
        if value not in seen:
            seen.add(value)
            values.append(value)
    return values


def resolve(api_key: str, vanity: str, timeout: float) -> Result:
    query = urlencode({"key": api_key, "vanityurl": vanity})
    request = Request(
        f"{ENDPOINT}?{query}",
        headers={"User-Agent": "steam-vanity-checker/1.0"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
    except HTTPError as exc:
        return Result(vanity, "UNKNOWN", detail=f"HTTP {exc.code}")
    except (URLError, TimeoutError, OSError) as exc:
        return Result(vanity, "UNKNOWN", detail=str(exc.reason if isinstance(exc, URLError) else exc))
    except json.JSONDecodeError:
        return Result(vanity, "UNKNOWN", detail="invalid JSON response")

    data = payload.get("response", {})
    if data.get("success") == 1 and data.get("steamid"):
        return Result(vanity, "TAKEN", steamid=str(data["steamid"]))
    if data.get("success") == 42:
        return Result(vanity, "POSSIBLY_UNUSED", detail="not resolved by Steam")
    return Result(vanity, "UNKNOWN", detail=f"Steam response: {data}")


def resolve_group(vanity: str, timeout: float) -> Result:
    request = Request(
        GROUP_BASE + quote(vanity, safe=""),
        headers={"User-Agent": "steam-vanity-checker/1.0"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
            # Steam returns HTTP 200 with a "Steam Community :: Error" page
            # for missing groups, so detect the page title instead.
            title = body[:4000]
            if "Steam Community :: Error" in title:
                return Result(vanity, "POSSIBLY_UNUSED", detail="group page not found")
            if "Steam Community :: Group" in title:
                return Result(vanity, "TAKEN", detail="group page exists")
            return Result(vanity, "UNKNOWN", detail="unrecognized group page")
    except HTTPError as exc:
        if exc.code == 404:
            return Result(vanity, "POSSIBLY_UNUSED", detail="group page not found")
        return Result(vanity, "UNKNOWN", detail=f"HTTP {exc.code}")
    except (URLError, TimeoutError, OSError) as exc:
        return Result(vanity, "UNKNOWN", detail=str(exc.reason if isinstance(exc, URLError) else exc))


def write_csv(path: Path, results: Iterable[Result]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["vanity", "status", "steamid", "detail"])
        for result in results:
            writer.writerow([result.vanity, result.status, result.steamid, result.detail])


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Steam profile or group vanity names")
    parser.add_argument("candidates", type=Path, help="text file with one candidate per line")
    parser.add_argument("--kind", choices=("profile", "group"), default="profile", help="vanity type (default: profile)")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between requests (default: 1)")
    parser.add_argument("--timeout", type=float, default=15.0, help="request timeout in seconds")
    parser.add_argument("--csv", type=Path, help="optional CSV output path")
    args = parser.parse_args()

    api_key = os.environ.get("STEAM_API_KEY")
    if args.kind == "profile" and not api_key:
        print("Set STEAM_API_KEY before running this checker.", file=sys.stderr)
        return 2
    if args.delay < 1:
        print("Refusing a delay below one second; use a conservative request rate.", file=sys.stderr)
        return 2
    if not args.candidates.is_file():
        print(f"Candidate file not found: {args.candidates}", file=sys.stderr)
        return 2

    candidates = read_candidates(args.candidates)
    if not candidates:
        print("No candidates found.", file=sys.stderr)
        return 2

    results: list[Result] = []
    for index, vanity in enumerate(candidates):
        result = resolve(api_key, vanity, args.timeout) if args.kind == "profile" else resolve_group(vanity, args.timeout)
        results.append(result)
        suffix = f" ({result.steamid})" if result.steamid else f" ({result.detail})" if result.detail else ""
        print(f"{result.status:16} {vanity}{suffix}", flush=True)
        if index + 1 < len(candidates):
            time.sleep(args.delay)

    if args.csv:
        write_csv(args.csv, results)
        print(f"Saved results to {args.csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
