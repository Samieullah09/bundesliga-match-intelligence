import json
import time
from pathlib import Path

import requests

BASE_URL = "https://api.openligadb.de"
RAW_DIR = Path("data/raw")
LATEST_SEASON = 2025


def get_data(path):
    """Call one API endpoint and return JSON, or None on failure."""
    try:
        response = requests.get(f"{BASE_URL}/{path}", timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as error:
        print(f"Failed: {path} -> {error}")
        return None
    finally:
        time.sleep(1)  # be polite to the free API


def save_data(path, file_name, overwrite=False):
    """Download and save; skip if the file exists, unless overwrite is True."""
    target = RAW_DIR / file_name
    if target.exists() and not overwrite:
        return
    data = get_data(path)
    if data:
        target.write_text(json.dumps(data), encoding="utf-8")
        print(file_name, len(data), "rows")


def needs_refresh(league, season):
    """True for the latest season or any season that is not complete yet."""
    file = RAW_DIR / f"{league}_{season}.json"
    if not file.exists() or season >= LATEST_SEASON:
        return True
    matches = json.loads(file.read_text(encoding="utf-8"))
    return len(matches) != 306 or not all(m["matchIsFinished"] for m in matches)


def main(mode="full"):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for league in ["bl1", "bl2"]:
        for season in range(2010, 2026):
            refresh = mode == "incremental" and needs_refresh(league, season)
            save_data(f"getmatchdata/{league}/{season}", f"{league}_{season}.json", refresh)
            save_data(f"getbltable/{league}/{season}", f"table_{league}_{season}.json", refresh)


if __name__ == "__main__":
    main()