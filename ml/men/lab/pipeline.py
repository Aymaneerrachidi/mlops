import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import mlflow
import mlflow.sklearn
import pandas as pd
import yaml
from mlflow.models import infer_signature
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import classification_report, f1_score, precision_score, recall_score
from sklearn.naive_bayes import MultinomialNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "local" / "lab"
OUT.mkdir(parents=True, exist_ok=True)
CFG = yaml.safe_load((ROOT / "params.yaml").read_text("utf8"))
NAME = "DiniMeak_Region_Lab"
URI = "sqlite:///" + (OUT / "tracking.db").as_posix()
mlflow.set_tracking_uri(URI)
client = mlflow.MlflowClient()


def prepare():
    path = ROOT.parent / "addresses.csv"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != CFG["sha256"]:
        raise ValueError("Partition MENPS différente de la version auditée")
    df = pd.read_csv(path, keep_default_na=False)
    parts = [df[df.split == key] for key in ("train", "validation", "test")]
    if not df.address.is_unique or list(map(len, parts)) != [5315, 1139, 1140]:
        raise ValueError("Doublon ou effectif incorrect")
    mlflow.log_params({"sha256": digest, "train": len(parts[0]), "validation": len(parts[1]),
                       "test_reserved": len(parts[2])})
    return parts[:2]


def fit(train, valid, algorithm):
    options = CFG["models"][algorithm]
    cls = {"svc": LinearSVC, "svc_simple": LinearSVC, "sgd": SGDClassifier,
           "nb": MultinomialNB, "knn": KNeighborsClassifier}[algorithm]
    model = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2),
                          cls(**options))
    mlflow.log_params({**options, "vectorizer": "char_wb 3-5 min_df=2"})
    start = time.perf_counter()
    model.fit(train.address, train.region)
    pred = model.predict(valid.address)
    metrics = {"seconds": time.perf_counter()-start}
    for name, fn in [("f1_macro", f1_score), ("precision_macro", precision_score),
                     ("recall_macro", recall_score)]:
        metrics[name] = float(fn(valid.region, pred, average="macro", zero_division=0))
    mlflow.log_metrics(metrics)
    mlflow.log_dict(classification_report(valid.region, pred, output_dict=True, zero_division=0),
                    "validation.json")
    return model, metrics


class Rejected(Exception):
    pass


def run(algorithm, register):
    with mlflow.start_run(run_name=algorithm, nested=mlflow.active_run() is not None) as parent:
        mlflow.log_params({"algorithm": algorithm, "threshold": CFG["threshold"],
                           "sha256": CFG["sha256"]})
        with mlflow.start_run(run_name="01-prepare", nested=True):
            train, valid = prepare()
        with mlflow.start_run(run_name="02-train", nested=True):
            model, metrics = fit(train, valid, algorithm)
        mlflow.log_metrics(metrics)
        result = dict(algorithm=algorithm, **metrics, run=parent.info.run_id)
        accepted = metrics["f1_macro"] >= CFG["threshold"]
        with mlflow.start_run(run_name="03-validate", nested=True):
            mlflow.log_metrics(metrics)
            mlflow.set_tag("gate", "accepted" if accepted else "rejected")
            if accepted and register:
                example = valid.address.iloc[:2].to_numpy(dtype=str)
                info = mlflow.sklearn.log_model(model, name="region",
                    signature=infer_signature(example, model.predict(example).astype(str)),
                    pip_requirements=[f"scikit-learn=={__import__('sklearn').__version__}"])
                version = mlflow.register_model(info.model_uri, NAME)
                result["version"] = version.version
                client.set_model_version_tag(NAME, version.version, "f1_macro", str(metrics["f1_macro"]))
        mlflow.set_tag("gate", "accepted" if accepted else "rejected")
        result["accepted"] = accepted
        print(json.dumps(result), flush=True)
        if register and not accepted:
            raise Rejected(algorithm)
        return result


def compare():
    results = [run(a, False) for a in CFG["models"]]
    (OUT / "comparison.json").write_text(json.dumps(results, indent=2))
    return results


def predict():
    model = mlflow.pyfunc.load_model(f"models:/{NAME}@production")
    import numpy as np
    value = str(model.predict(np.array(["02 rue ait baha commune sidi belyout"]))[0])
    if value != "Casablanca-Settat":
        raise ValueError("Prédiction de contrôle inattendue")
    return value


def rehearse():
    records = compare()
    ranked = sorted([x for x in records if x["accepted"]], key=lambda x: -x["f1_macro"])
    if len(ranked) < 2:
        raise ValueError("Deux candidats au-dessus du seuil sont requis")
    versions = [run(x["algorithm"], True) for x in ranked[:2]]
    best, candidate = [x["version"] for x in versions]
    client.update_model_version(NAME, best, description="MENPS, meilleur F1 macro de validation du laboratoire")
    client.set_registered_model_alias(NAME, "staging", candidate)
    history = []
    def switch(v):
        client.set_registered_model_alias(NAME, "production", v)
        current = client.get_model_version_by_alias(NAME, "production")
        if str(current.version) != str(v):
            raise RuntimeError("Alias inattendu")
        history.append({"version": current.version, "prediction": predict()})
    switch(best)
    try:
        switch(candidate)
    finally:
        switch(best)
    outcome = {"threshold": CFG["threshold"], "versions": versions, "history": history}
    mlflow.log_dict(outcome, "rollback.json")
    (OUT / "rollback.json").write_text(json.dumps(outcome, indent=2))
    print(json.dumps(history))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["rehearse", "compare", *CFG["models"]])
    action = parser.parse_args().action
    if not os.getenv("MLFLOW_RUN_ID"):
        if not mlflow.get_experiment_by_name(NAME):
            mlflow.create_experiment(NAME, artifact_location=(OUT / "artifacts").as_uri())
        mlflow.set_experiment(NAME)
    try:
        if action == "rehearse":
            with mlflow.start_run(run_name="promotion-rollback"):
                rehearse()
        elif action == "compare":
            compare()
        else:
            run(action, True)
    except Rejected:
        raise SystemExit(2)
