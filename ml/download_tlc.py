"""Download the exact three NYC TLC files used in the experimental pipeline."""
import hashlib
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "nyc_tlc_yellow_2024_q1"
URLS = {
    "2024-01": "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet",
    "2024-02": "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-02.parquet",
    "2024-03": "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-03.parquet",
}
EXPECTED_SHA256 = {
    "2024-01": "c4d59da7bbc8abaeeeb1727947ee93d9891a71acb42854bd80db1571b2030510",
    "2024-02": "c76c43c18c6c6664080dd920baab4928988d5786a6b65980792ca7cd796f9f20",
    "2024-03": "2d4cdc8fb96726cdd3803b13b02d2e61e71d45720aff0ebc693a8bdd1f249823",
}


def digest(path: Path) -> str:
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    records = []
    with httpx.Client(follow_redirects=True, timeout=120) as client:
        for month, url in URLS.items():
            target = RAW / f"yellow_tripdata_{month}.parquet"
            if not target.exists():
                temporary = target.with_suffix(".part")
                try:
                    with client.stream("GET", url) as response:
                        response.raise_for_status()
                        with temporary.open("wb") as output:
                            for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                                output.write(chunk)
                    if temporary.stat().st_size < 8 or temporary.open("rb").read(4) != b"PAR1":
                        raise ValueError(f"Invalid Parquet header: {month}")
                    temporary.replace(target)
                finally:
                    temporary.unlink(missing_ok=True)
            checksum = digest(target)
            if checksum != EXPECTED_SHA256[month]:
                raise ValueError(f"Unexpected SHA-256 for {month}; source differs from audited file")
            records.append({"month": month, "url": url, "bytes": target.stat().st_size,
                            "sha256": checksum, "status": "downloaded_and_inspected_header"})
            print(f"{month}: {target.stat().st_size} bytes, SHA-256 {records[-1]['sha256']}")
    (RAW / "source_manifest.json").write_text(json.dumps({"producer": "NYC Taxi and Limousine Commission",
        "scope": "Foreign experimental data; not validated for Morocco", "files": records}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
