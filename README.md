# Codex Usage Audit

Check your last recorded Codex allowance from a terminal. See both windows, local reset times and whether you have enough headroom for another task. The checker works offline with Python 3.9+ and the standard library.

![Example report with synthetic allowances](docs/demo.gif)

## Run

Clone or download this repository. On macOS, double-click **Check usage.command**. From the project directory on any platform, run

```sh
python3 status.py
python3 status.py --reserve 30
python3 status.py --json
python3 -B -m unittest test_status
```

| Exit | Meaning |
|---|---|
| 0 | Both windows are above the reserve, which defaults to 20%. |
| 1 | At least one window is low or the account reports a reached limit. |
| 2 | Data is missing, outdated or invalid, or the command arguments are invalid. |

## How it works

```mermaid
flowchart LR
  A[Local session logs] --> B[Read bounded tails]
  B --> C[Latest Codex limit event]
  C --> D[Validate age and reset times]
  D --> E[Reserve check]
  E --> F[Text or JSON and exit status]
```

The checker reads up to 512 KiB from each of the 16 most recently modified uncompressed JSONL logs in `$CODEX_HOME/sessions` (default `~/.codex/sessions`). It prints only allowance information. It never writes to the logs or contacts a server.

Readings older than 15 minutes, future timestamps and elapsed reset windows cannot confirm headroom. Local log formats may change. The most recent event can belong to a different account if several accounts share the same directory. Check Codex itself for live data. The checker cannot enforce a spending limit.

The animation uses invented readings. Keep real session logs private.
