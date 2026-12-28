"""Show the latest locally recorded Codex allowance, without contacting any service."""
import argparse
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

MAX_AGE = 15 * 60
TAIL_BYTES = 512 * 1024


def latest(root):
    """Read only bounded tails of recent active sessions. Ignore partial writes."""
    recent = []
    for path in (root / "sessions").rglob("*.jsonl"):
        try:
            recent.append((path.stat().st_mtime, path))
        except OSError:
            continue
    best = None
    for _, path in sorted(recent, reverse=True)[:16]:
        try:
            with path.open("rb") as stream:
                size = stream.seek(0, os.SEEK_END)
                stream.seek(max(0, size - TAIL_BYTES))
                lines = stream.read(TAIL_BYTES).splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            if b'"rate_limits"' not in line or b'"token_count"' not in line:
                continue
            try:
                entry = json.loads(line)
                event = entry["payload"]
                limits = event["rate_limits"]
                if event["type"] != "token_count" or not limits or limits.get("limit_id") != "codex":
                    continue
                stamp = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00"))
                if stamp.tzinfo and (best is None or stamp > best[0]):
                    best = stamp, limits
            except (KeyError, AttributeError, TypeError, ValueError, OverflowError):
                continue
    return best


def window(raw, now):
    if not isinstance(raw, dict):
        return None
    try:
        percent = raw["used_percent"]
        if isinstance(percent, bool) or not 0 <= percent <= 100:
            return None
        reset = datetime.fromtimestamp(raw["resets_at"], timezone.utc)
        minutes = raw["window_minutes"]
        if reset <= now or type(minutes) is not int or minutes <= 0:
            return None
        return dict(remaining_percent=round(100 - percent, 3), minutes=minutes,
                    reset=reset.astimezone().isoformat(timespec="seconds"))
    except (TypeError, KeyError, ValueError, OverflowError, OSError):
        return None


def report(snapshot, reserve, now):
    result = dict(status="unknown", reserve_percent=reserve, observed=None, windows={})
    if not snapshot:
        return result
    stamp, limits = snapshot
    result["observed"] = stamp.astimezone().isoformat(timespec="seconds")
    if not 0 <= (now - stamp).total_seconds() <= MAX_AGE:
        result["status"] = "stale"
        return result
    for key in ("primary", "secondary"):
        data = window(limits.get(key), now)
        if data:
            result["windows"][key] = data
    values = result["windows"].values()
    if (limits.get("rate_limit_reached_type") or limits.get("spend_control_reached")
            or any(w["remaining_percent"] <= reserve for w in values)):
        result["status"] = "low"
    elif len(values) == 2:
        result["status"] = "above reserve"
    return result


def display(data):
    print("Recorded Codex usage  · ", data["observed"] or "no recent snapshot")
    for item in data["windows"].values():
        minutes = item["minutes"]
        period = f"{minutes}m"
        for scale, unit in [(1440, "d"), (60, "h")]:
            if minutes % scale == 0:
                period = f"{minutes // scale}{unit}"
                break
        print(f'{period:>4}   {item["remaining_percent"]:g}% left   resets {item["reset"]}')
    label = {"unknown": "Incomplete data", "stale": "Outdated reading",
             "low": "Pause", "above reserve": "Above reserve"}[data["status"]]
    print(f'{label}  ·  reserve {data["reserve_percent"]:g}%  ·  snapshot only')
    if data["status"] in ("unknown", "stale"):
        print("Check the current allowance in Codex before continuing.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reserve", type=float, default=20, help="Warn at or below this percentage (default 20)")
    parser.add_argument("--json", action="store_true", help="Print machine-readable output")
    args = parser.parse_args()
    if not math.isfinite(args.reserve) or not 0 <= args.reserve <= 100:
        parser.error("--reserve must be a percentage from 0 to 100")
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
    data = report(latest(home), args.reserve, datetime.now(timezone.utc))
    if args.json:
        print(json.dumps(data))
    else:
        display(data)
    return {"above reserve": 0, "low": 1}.get(data["status"], 2)


if __name__ == "__main__":
    raise SystemExit(main())
