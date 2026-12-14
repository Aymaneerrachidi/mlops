"""Export the fixed chronological partitions to Orange and KNIME friendly files."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "processed" / "nyc_tlc_yellow_2024_q1"
TARGET = ROOT / "data" / "visual" / "nyc_tlc_yellow_2024_q1"
COLUMNS = ["PULocationID", "DOLocationID", "pickup_hour", "pickup_weekday", "duree_reelle_minutes"]


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    for name in ("train", "validation", "test"):
        frame = pd.read_parquet(SOURCE / f"{name}.parquet", columns=COLUMNS)
        frame.to_csv(TARGET / f"{name}.csv", index=False)
        with (TARGET / f"{name}.tab").open("w", encoding="utf-8", newline="") as output:
            output.write("\t".join(COLUMNS) + "\n")
            output.write("d\td\td\td\tc\n")
            output.write("\t\t\t\tclass\n")
            frame.to_csv(output, sep="\t", index=False, header=False)
        print(f"{name}: {len(frame)} rows exported for visual tools")


if __name__ == "__main__":
    main()
