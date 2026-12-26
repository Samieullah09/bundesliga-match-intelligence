import json
from pathlib import Path


def main():
    skipped = 0
    for file in sorted(Path("data/raw").glob("bl?_20??.json")):
        for match in json.loads(file.read_text(encoding="utf-8")):
            for goal in match["goals"]:
                if goal["scoreTeam1"] is None or goal["scoreTeam2"] is None:
                    skipped += 1
    print("Goals skipped because of a missing score:", skipped)


if __name__ == "__main__":
    main()