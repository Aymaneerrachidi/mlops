"""Archive the separate low-dimensional AutoML comparison and SHAP proof."""
import hashlib
import json
from pathlib import Path
import mlflow

root = Path(__file__).resolve().parent
mlflow.set_tracking_uri("sqlite:///ml/mlflow.db")
mlflow.set_experiment("DiniMeak_MENPS_Regions")
meta = json.loads((root/"candidate.json").read_text())
with mlflow.start_run(run_id=meta["run_id"]):
    mlflow.log_artifact(str(root/"shap_report.json"), artifact_path="explanations")
for name, metric in (("flaml","macro_f1"),("h2o","logloss")):
    report = root/(name+".json")
    data = json.loads(report.read_text())
    with mlflow.start_run(run_name=name.upper()+"-160") as run:
        mlflow.log_params(dict(tfidf="160 words", seed=42, source_sha256=hashlib.sha256((root/"addresses.csv").read_bytes()).hexdigest(),
                               selection_metric=metric, model=data["model"], target="LL_REG"))
        mlflow.log_metric("val_f1_macro", data["val_f1_macro"])
        for file in (report, root/"tools.txt", root/"flow.py", root/"dvc.lock"):
            mlflow.log_artifact(str(file))
        print(name, run.info.run_id, data["val_f1_macro"])
