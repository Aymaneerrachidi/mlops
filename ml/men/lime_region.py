"""Explain the raw SVC margin with LIME, never treating it as a probability."""
from pathlib import Path
import hashlib
import json
import joblib
import numpy as np
import pandas as pd
from lime.lime_base import LimeBase

root = Path(__file__).resolve().parent
meta = json.loads((root/"candidate.json").read_text())
path = root/"local/region.joblib"
if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
    raise RuntimeError("Invalid candidate")
model = joblib.load(path)
df = pd.read_csv(root/"addresses.csv",keep_default_na=False)
row = df[df.split=="test"].iloc[0]
words = row.address.split()
# All non-empty masks when short. A fixed random neighbourhood for longer addresses.
n = len(words)
if n <= 12:
    masks = (np.arange(2**n-1,0,-1)[:,None] >> np.arange(n)) & 1
else:
    masks = np.random.default_rng(42).integers(2,size=(4096,n))
    masks[0] = 1
    masks = masks[masks.sum(axis=1)>0]
texts = [" ".join(w for w,keep in zip(words,m) if keep) for m in masks]
scores = model.decision_function(texts)
k = int(scores[0].argmax())
distance = 1 - np.sqrt(masks.mean(axis=1))
lime = LimeBase(lambda d: np.exp(-0.5*(d/.25)**2), random_state=42)
intercept,weights,r2,local = lime.explain_instance_with_data(
    masks,scores,distance,k,n,feature_selection="none")
report = dict(version=meta["version"], address=row.address, region=model.classes_[k],
    perturbations=len(masks), score=float(scores[0,k]), surrogate=float(local[0]),
    r2_local=float(r2), intercept=float(intercept),
    tokens=[dict(word=words[i],index=int(i),weight=float(w)) for i,w in weights])
(root/"lime_report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")
print(report)
