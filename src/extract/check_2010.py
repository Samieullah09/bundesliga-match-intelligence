import json
from pathlib import Path


def main():
    matches = json.loads(Path("data/raw/bl2_2010.json").read_text(encoding="utf-8"))
    print(matches[0]["matchIsFinished"])
    print(json.dumps(matches[0]["matchResults"], indent=2))

    table = json.loads(Path("data/raw/table_bl2_2010.json").read_text(encoding="utf-8"))
    print(json.dumps(table[0], indent=2))  # first row of the API table


if __name__ == "__main__":
    main()