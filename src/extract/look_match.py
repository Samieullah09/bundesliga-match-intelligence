import json
from pathlib import Path


def main():
    file = Path("data/raw/bl1_2024.json")
    matches = json.loads(file.read_text(encoding="utf-8"))
    print("Total matches:", len(matches))
    print(json.dumps(matches[0], indent=2))  # one full match


if __name__ == "__main__":
    main()
    