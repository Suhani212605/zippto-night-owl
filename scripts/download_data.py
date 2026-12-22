"""Download the dataset archive and unpack the files the project needs into data/raw."""
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
WANTED = {"orders.csv", "customers.csv", "stores.csv", "riders.csv", "experiment_assignment.csv",
          "cost_sheet.json", "cost_rider_by_hour.csv", "questions.md"}


def main(source=None):
    """Pass the path of an already downloaded zip to skip the download."""
    if source:
        payload = Path(source).read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=120) as response:
            payload = response.read()
    RAW.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        found = {Path(n).name: n for n in archive.namelist() if Path(n).name in WANTED}
        missing = WANTED - set(found)
        if missing:
            sys.exit(f"Archive is missing: {', '.join(sorted(missing))}")
        for name, member in found.items():
            (RAW / name).write_bytes(archive.read(member))
    print(f"Saved {len(found)} files to {RAW}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
