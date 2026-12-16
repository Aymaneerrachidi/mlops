"""Recover the pinned, trusted MLflow artifact without training or publishing a new version."""
from pathlib import Path
import json
import hashlib
from mlflow import MlflowClient

root = Path(__file__).resolve().parent
meta = json.loads((root/"candidate.json").read_text())
client = MlflowClient(tracking_uri="sqlite:///ml/mlflow.db")
version = client.get_model_version(meta["name"], meta["version"])
if version.status != "READY" or version.run_id != meta["run_id"]:
    raise RuntimeError("Version MLflow inattendue")
payload = Path(client.download_artifacts(version.run_id, "region.joblib")).read_bytes()
if hashlib.sha256(payload).hexdigest() != meta["sha256"]:
    raise RuntimeError("Empreinte incorrecte")
for folder in (root/"local", root.parent/"serving/men"):
    folder.mkdir(parents=True, exist_ok=True)
    (folder/"region.joblib").write_bytes(payload)
    (folder/"candidate.json").write_bytes((root/"candidate.json").read_bytes())
print("Candidat restauré", meta["version"])
