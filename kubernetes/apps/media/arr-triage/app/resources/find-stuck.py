"""Find finished downloads Sonarr or Radarr will not import, for Hermes to triage.

Reads one queue and writes /work/request.json with the app name and download ids. Nothing
else goes in: release names come from public indexers and end up in front of an agent.

An empty queue is only believed when the app can see its download client. While
qBittorrent restarts, both apps report zero rows, which looks exactly like a clean queue.
"""
import json
import os
import re
import sys
import time
import urllib.request

APP = os.environ["APP"]
URL = f"http://{APP}.media.svc.cluster.local"
KEY = os.environ[f"{APP.upper()}_API_KEY"]
OUT = os.environ.get("OUT", "/work/request.json")
ATTEMPTS, PAUSE = 15, 60


def get(path):
    req = urllib.request.Request(f"{URL}/api/v3/{path}", headers={"X-Api-Key": KEY})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def is_stuck(row):
    """Finished downloading, and waiting on a person rather than on the next import pass."""
    if row.get("status") != "completed":
        return False
    state = row.get("trackedDownloadState")
    if state in ("importBlocked", "importFailed"):
        return True
    return state == "importPending" and row.get("trackedDownloadStatus") in ("warning", "error")


def stuck_ids(rows):
    ids = {(r.get("downloadId") or "").upper() for r in rows if is_stuck(r)}
    return sorted(i for i in ids if re.fullmatch(r"[0-9A-F]{40}", i))


def client_error(health):
    return next((h["message"] for h in health
                 if h.get("source", "").startswith("DownloadClient") and h.get("type") == "error"), None)


def read_queue():
    """Queue rows, once the app and its download client both answer."""
    problem = "?"
    for attempt in range(ATTEMPTS):
        if attempt:
            time.sleep(PAUSE)
        try:
            rows = get("queue?page=1&pageSize=2000&includeUnknownSeriesItems=true"
                       "&includeUnknownMovieItems=true")["records"]
            problem = None if rows else client_error(get("health"))
        except (OSError, ValueError, KeyError) as exc:
            problem = f"{type(exc).__name__}: {exc}"
        if problem is None:
            return rows
        print(f"{APP}: not ready ({problem})", flush=True)
    sys.exit(f"{APP}: gave up: {problem}")


def main():
    rows = read_queue()
    ids = stuck_ids(rows)
    print(f"{APP}: {len(rows)} queue rows, {len(ids)} stuck download(s)")
    for i in ids:
        print(f"  {i}")
    if ids:
        with open(OUT, "w", encoding="utf-8") as fh:
            json.dump({"app": APP, "downloads": ids}, fh)


if __name__ == "__main__":
    main()
