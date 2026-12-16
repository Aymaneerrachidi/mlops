"""Internal classroom probe, only the controlled MENPS example is exposed."""
import hashlib
import json
from pathlib import Path

import joblib
from fastapi import FastAPI

base = Path(__file__).parent
meta = json.loads((base/"candidate.json").read_text())
model_path = base/"region.joblib"
if hashlib.sha256(model_path.read_bytes()).hexdigest() != meta["sha256"]:
    raise RuntimeError("Invalid MENPS artifact")
model = joblib.load(model_path)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/check")
def check():
    prediction = str(model.predict(["02 rue ait baha commune sidi belyout"])[0])
    if len(model.classes_) != 12 or prediction != "Casablanca-Settat":
        raise RuntimeError("Invalid control prediction")
    return {"name": meta["name"], "version": meta["version"], "classes": len(model.classes_),
            "region": prediction, "sha256": meta["sha256"]}
