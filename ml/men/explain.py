"""Linear SHAP with a training-only background and an additive check."""
import hashlib
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import shap

root = Path(__file__).resolve().parent
meta = json.loads((root/"candidate.json").read_text())
path = root/"local/region.joblib"
if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
    raise ValueError("Invalid candidate")
model = joblib.load(path)
df = pd.read_csv(root/"addresses.csv", keep_default_na=False)
background = model[0].transform(df[df.split == "train"].address.sample(100, random_state=42))
row = df[df.split == "test"].iloc[0]
x = model[0].transform([row.address])
exp = shap.LinearExplainer(model[-1], background)
values = np.asarray(exp.shap_values(x))[0]
score = model[-1].decision_function(x)[0]
np.testing.assert_allclose(score, exp.expected_value + values.sum(axis=0), atol=1e-7)
k = int(score.argmax())
idx = np.argsort(-np.abs(values[:,k]))[:8]
output = dict(version=meta["version"], observed=row.region, predicted=model.classes_[k],
              score=float(score[k]), baseline=float(exp.expected_value[k]), total_shap=float(values[:,k].sum()),
              fragments=dict(zip(model[0].get_feature_names_out()[idx], values[idx,k].tolist())))
(root/"shap_report.json").write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf8")
print(output)
