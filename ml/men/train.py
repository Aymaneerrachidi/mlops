"""Offline MENPS experiment. Inputs are normalized Latin-script address strings."""
from pathlib import Path
import hashlib
import json
import re
import unicodedata
import joblib
import mlflow
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.dummy import DummyClassifier
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.metrics import f1_score, accuracy_score, classification_report
from sklearn.pipeline import make_pipeline

root = Path(__file__).resolve().parent
out = root / "local"
out.mkdir(exist_ok=True)
source = root / "addresses.csv"
df = pd.read_csv(source, keep_default_na=False)
assert df.address.is_unique and df.region.nunique() == 12
train, val, test = [df[df.split == s] for s in ("train", "validation", "test")]
assert (len(train), len(val), len(test)) == (5315, 1139, 1140)
mlflow.set_tracking_uri("sqlite:///ml/mlflow.db")
exp = "DiniMeak_MENPS_Regions"
if not mlflow.get_experiment_by_name(exp):
    mlflow.create_experiment(exp, artifact_location="s3://dini-meak-mlflow/menps-regions")
mlflow.set_experiment(exp)
models = {
    "Majority": DummyClassifier(strategy="most_frequent"),
    "NaiveBayes": MultinomialNB(alpha=.1),
    "LinearSVC": LinearSVC(C=2, random_state=42, class_weight="balanced"),
}
scores = {}
for name, clf in models.items():
    model = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(3,5), min_df=2), clf)
    model.fit(train.address, train.region)
    pred = model.predict(val.address)
    score = f1_score(val.region, pred, average="macro")
    scores[name] = (score, model)
winner = max(scores, key=lambda name: scores[name][0])
results = []
for name, (score, model) in scores.items():
    with mlflow.start_run(run_name=name) as run:
        mlflow.log_params({"seed":42, "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
                           "classifier": str(model[-1]), "tfidf":"char_wb 3-5 min_df=2", "target":"LL_REG"})
        metrics = {"val_f1_macro":score, "val_accuracy":accuracy_score(val.region, model.predict(val.address))}
        if name == winner:
            pred = model.predict(test.address)
            report = classification_report(test.region, pred, output_dict=True, zero_division=0)
            mlflow.log_dict(report, "regions.json")
            # Stress test. Remove explicit region tokens and common city names.
            cities = "rabat sale kenitra fes meknes tanger tetouan casablanca settat marrakech safi agadir oujda laayoune dakhla"
            labels = unicodedata.normalize("NFKD", " ".join(train.region.unique()).lower()).encode("ascii","ignore").decode()
            words = sorted(set(cities.split() + re.findall("[a-z]{3,}", labels)))
            masked = test.address.str.replace(r"\b(?:"+"|".join(words)+r")\b", "", regex=True)
            metrics.update(test_f1_macro=report["macro avg"]["f1-score"], test_accuracy=report["accuracy"],
                           masked_f1_macro=f1_score(test.region, model.predict(masked), average="macro"))
            joblib.dump(model, out/"region.joblib")
            mlflow.log_artifact(str(out/"region.joblib"))
            if isinstance(model[-1], LinearSVC):
                x = model[0].transform(test.address.iloc[:1])
                k = list(model.classes_).index(pred[0])
                contributions = x.toarray()[0] * model[-1].coef_[k]
                intercept = model[-1].intercept_[k]
                margin = model.decision_function(test.address.iloc[:1])[0,k]
                assert np.isclose(contributions.sum()+intercept, margin)
                top = contributions.argsort()[-8:][::-1]
                explanation = dict(address=test.address.iloc[0], observed=test.region.iloc[0],
                                  predicted=pred[0], margin=float(margin), intercept=float(intercept),
                                  top=dict(zip(model[0].get_feature_names_out()[top], contributions[top].tolist())))
                mlflow.log_dict(explanation, "explanation.json")
                (out/"explanation.json").write_text(json.dumps(explanation, ensure_ascii=False, indent=2), encoding="utf8")
        mlflow.log_metrics(metrics)
        results.append(dict(model=name, run_id=run.info.run_id, **metrics))
        print(name, {k:round(float(v),4) for k,v in metrics.items()})
(root/"results.json").write_text(json.dumps(results, indent=2), encoding="utf8")
