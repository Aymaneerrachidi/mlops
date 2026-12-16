"""Register the verified validation winner without promoting it to production."""
from pathlib import Path
import json
import hashlib
import mlflow
import joblib
import pandas as pd
from sklearn.metrics import f1_score
from mlflow import MlflowClient

root = Path(__file__).resolve().parent
mlflow.set_tracking_uri("sqlite:///ml/mlflow.db")
client = MlflowClient()
name = "DiniMeak_MENPS_Region"
best = max(json.loads((root/"results.json").read_text()), key=lambda r: r["val_f1_macro"])
run = client.get_run(best["run_id"])
assert run.info.status == "FINISHED" and run.info.run_name == "LinearSVC"
assert run.data.params["source_sha256"] == hashlib.sha256((root/"addresses.csv").read_bytes()).hexdigest()
path = root/"local/region.joblib"
download = Path(client.download_artifacts(run.info.run_id, "region.joblib"))
assert download.read_bytes() == path.read_bytes()
model = joblib.load(path)
df = pd.read_csv(root/"addresses.csv", keep_default_na=False)
val = df[df.split == "validation"]
assert abs(f1_score(val.region, model.predict(val.address), average="macro") - run.data.metrics["val_f1_macro"]) < 1e-9
with mlflow.start_run(run_id=run.info.run_id):
    info = mlflow.sklearn.log_model(model, name="region_svm", input_example=["sidi belyout"], registered_model_name=name)
version = str(info.registered_model_version)
assert client.get_model_version(name, version).status == "READY"
client.set_registered_model_alias(name, "candidate", version)
meta = dict(name=name, version=version, run_id=run.info.run_id, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
(root/"candidate.json").write_text(json.dumps(meta, indent=2))
print(name, version, "candidate", run.info.run_id)

import shutil
dst = root.parent/"serving/men"
dst.mkdir(exist_ok=True, parents=True)
shutil.copyfile(path, dst/"region.joblib")
shutil.copyfile(root/"candidate.json", dst/"candidate.json")
