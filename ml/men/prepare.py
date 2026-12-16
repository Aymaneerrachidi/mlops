import hashlib
from pathlib import Path
import requests
import pandas as pd

URL = "https://data.gov.ma/data/fr/dataset/4de8f7dc-c536-44e8-93a8-3efd2aca2c52/resource/f98bdb47-19a8-4f4d-8407-ae08b56305d5/download/etablissements_publics_primaire_juillet-2026.xlsx"
SHA = "e3967f57b114c01c07e5664b01a02fab6393796af4be28fb66d59945880ab148"
root = Path(__file__).resolve().parent
raw = root / "menps_2026.xlsx"
if raw.exists():
    data = raw.read_bytes()
else:
    response = requests.get(URL, timeout=60)
    response.raise_for_status()
    data = response.content
if hashlib.sha256(data).hexdigest() != SHA:
    raise ValueError("Fichier différent de la version auditée")
if not raw.exists():
    raw.write_bytes(data)
df = pd.read_excel(raw, dtype=str)
import re
import unicodedata
from sklearn.model_selection import train_test_split

def normalize(s):
    plain = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return " ".join(re.findall("[a-z0-9]+", plain))

assert df.shape == (7963, 7)
rows = pd.DataFrame({"address": df.AdresseL.map(normalize), "region": df.LL_REG.str.strip()})
rows = rows[rows.address.str.len() >= 4]
rows = rows[rows.groupby("address").region.transform("nunique") == 1]
rows = rows.drop_duplicates("address").sort_values("address")
train, other = train_test_split(rows, stratify=rows.region, test_size=.30, random_state=42)
val, test = train_test_split(other, stratify=other.region, test_size=.5, random_state=42)
print("Source MENPS", len(df), "lignes | retenues", len(rows), "| régions", rows.region.nunique())
print(rows.region.value_counts())
for part, frame in [("train", train), ("validation", val), ("test", test)]:
    rows.loc[frame.index, "split"] = part
    print(part, len(frame))
assert rows.address.is_unique and rows.split.notna().all()
csv = rows.to_csv(index=False, lineterminator=chr(10)).encode("utf8")
target = root / "addresses.csv"
if target.exists():
    if target.read_bytes() != csv:
        raise ValueError("Partition différente de celle versionnée")
    print("CSV identique à la partition versionnée")
else:
    target.write_bytes(csv)
