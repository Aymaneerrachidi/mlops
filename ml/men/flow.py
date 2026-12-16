"""Prefect orchestration on training and validation only. No passenger records."""
import os
from pathlib import Path
import json
import subprocess
import sys
os.environ["PREFECT_SERVER_ANALYTICS_ENABLED"] = "false"
os.environ.pop("PREFECT_API_URL", None)
os.environ["PREFECT_SERVER_EPHEMERAL_STARTUP_TIMEOUT_SECONDS"] = "120"
os.environ["PREFECT_HOME"] = str(Path(__file__).resolve().parent/"local/prefect")
os.environ["OPENBLAS_NUM_THREADS"] = "2"
from prefect import flow, task
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import f1_score

root = Path(__file__).resolve().parent

@task
def check_data():
    df = pd.read_csv(root/"addresses.csv", keep_default_na=False)
    assert df.address.is_unique and df.region.nunique() == 12
    train, val = [df[df.split == s] for s in ("train","validation")]
    assert len(train) == 5315 and len(val) == 1139
    v = TfidfVectorizer(max_features=160, sublinear_tf=True)
    return v.fit_transform(train.address).toarray(), train.region.to_numpy(), v.transform(val.address).toarray(), val.region.to_numpy()

@task
def flaml_search(data):
    from flaml import AutoML
    X, y, V, w = data
    auto = AutoML()
    auto.fit(X_train=X, y_train=y, X_val=V, y_val=w, task="classification",
             metric="macro_f1", estimator_list=["rf","extra_tree"], max_iter=8,
             eval_method="holdout", retrain_full=False, seed=42, n_jobs=2, verbose=0)
    result = dict(model=auto.best_estimator, config=auto.best_config,
                  val_f1_macro=float(f1_score(w,auto.predict(V),average="macro")))
    (root/"flaml.json").write_text(json.dumps(result,indent=2,default=str))
    return result

@task
def h2o_search(data):
    import h2o
    from h2o.automl import H2OAutoML
    from h2o.backend.server import H2OLocalServer
    server = H2OLocalServer.start(port="54341+", nthreads=2, max_mem_size=2*1024**3,
                                  bind_to_localhost=True, verbose=False)
    try:
        h2o.connect(server=server, verbose=False)
        h2o.no_progress()
        X,y,V,w = data
        def frame(a,b):
            table = pd.DataFrame(a, columns=["x"+str(i) for i in range(a.shape[1])])
            table["region"] = b
            h = h2o.H2OFrame(table)
            h["region"] = h["region"].asfactor()
            return h
        tr,va = frame(X,y), frame(V,w)
        auto = H2OAutoML(max_models=3, nfolds=0, seed=42, include_algos=["DRF","GBM"],
                         sort_metric="logloss", max_runtime_secs_per_model=60)
        auto.train(y="region", training_frame=tr, validation_frame=va, leaderboard_frame=va)
        pred = auto.leader.predict(va).as_data_frame()["predict"]
        result = dict(model=auto.leader.model_id, val_f1_macro=float(f1_score(w,pred,average="macro")),
                      leaderboard=auto.leaderboard.as_data_frame().to_dict("records"))
        (root/"h2o.json").write_text(json.dumps(result,indent=2,default=str))
        return result
    finally:
        server.shutdown()

@flow(name="DiniMeak-MENPS-AutoML")
def pipeline():
    data = check_data()
    for search in (flaml_search, h2o_search):
        result = search(data)
        print(result["model"], "validation F1 macro", result["val_f1_macro"])

if __name__ == "__main__":
    pipeline()
