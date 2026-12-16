"""Read-only MLOps checks using the local project artifacts. No credentials required."""
import csv
import hashlib
import json
import math
import re
import sqlite3
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

root = Path(__file__).resolve().parents[1]
ml = root / "ml"
men = ml / "men"
reports = ml / "reports"
serving = ml / "serving"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path, algorithm="sha256"):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def main():
    db = sqlite3.connect((ml/"mlflow.db").resolve().as_uri()+"?mode=ro", uri=True)
    def metric(run, key):
        result = db.execute("SELECT value FROM latest_metrics WHERE run_uuid=? AND key=?", (run,key)).fetchone()
        check(result is not None, "Métrique MLflow absente "+key)
        return result[0]

    def registry(name, version, run):
        result = db.execute("SELECT run_id FROM model_versions WHERE name=? AND version=?", (name,version)).fetchone()
        check(result == (run,), "Registre incohérent pour "+name)

    for file in ("menps_2026.xlsx","addresses.csv"):
        pointer = (men/(file+".dvc")).read_text()
        check(digest(men/file,"md5")==re.search(r"md5: (\w+)", pointer)[1], "DVC "+file)
    data = rows(men/"addresses.csv")
    counts = Counter(r["split"] for r in data)
    check(len(set(r["address"] for r in data))==len(data), "Doublon d’adresse")
    check(set(counts)=={"train","validation","test"}, "Partition MENPS")
    info = load(serving/"men/candidate.json")
    check(info == load(men/"candidate.json"), "Version MENPS")
    check(digest(serving/"men/region.joblib")==info["sha256"], "SHA-256 MENPS")
    candidate = max(load(men/"results.json"), key=lambda r:r["val_f1_macro"])
    registry(info["name"], info["version"],candidate["run_id"])
    check(candidate["run_id"]==info["run_id"],"Run MENPS")
    for key in ("val_f1_macro","test_f1_macro","masked_f1_macro","test_accuracy"):
        check(math.isclose(candidate[key],metric(info["run_id"],key)), "Mesure MENPS "+key)

    meta = load(serving/"metadata.json")
    check(meta["domain"]=="NYC_TLC" and meta["validated_for_morocco"] is False, "Périmètre du modèle")
    for name in ("model","fallback"):
        check(digest(serving/(name+".joblib"))==meta[name+"_sha256"],"SHA-256 "+name)
    models = rows(reports/"comparison.csv")
    check({m["model"] for m in models}=={"simple_reference","linear_regression","random_forest","gradient_boosting"} and len(models)==4,"Modèles")
    reference = None
    for m in models:
        preds = rows(reports/("test_predictions_"+m["model"]+".csv"))
        observed = [tuple(r[k] for k in ("pickup_local",*meta["features"],"duree_reelle_minutes")) for r in preds]
        if reference is None:
            reference = observed
        check(observed==reference,"Les observations diffèrent")
        mae = math.fsum(abs(float(r["predicted_minutes"])-float(r["duree_reelle_minutes"])) for r in preds)/len(preds)
        check(math.isclose(mae,float(m["test_mae_min"])), "Erreur MAE "+m["model"])
        for key in ("test_mae_min","validation_mae_min"):
            check(math.isclose(metric(m["run_id"],key),float(m[key])), "Mesure MLflow "+key)
    best = min(models,key=lambda m:float(m["validation_mae_min"]))
    check(best["model"]==meta["selected_model"], "Sélection sur validation")
    registry(meta["registry_name"],meta["registry_version"],best["run_id"])
    db.close()
    for flow in (men/"DiniMeak_MENPS_Audit.knwf",ml/"knime/DiniMeak_NYC_Split_Audit.knwf"):
        with zipfile.ZipFile(flow) as archive:
            check(archive.testzip() is None and any(n.endswith("workflow.knime") for n in archive.namelist()),"Archive KNIME")
    ElementTree.parse(ml/"orange/nyc_duration_validation.ows")
    report = [
        "# Dini Meak · Contrôle des preuves MLOps",
        "", "Vérification locale du "+datetime.now(timezone.utc).strftime("%d/%m/%Y à %H h %M UTC")+".",
        "", "## Maroc · région à partir d’une adresse",
        "", f"Le fichier préparé contient {len(data)} adresses distinctes. Le découpage comprend {counts['train']} adresses pour l’entraînement, {counts['validation']} pour la validation et {counts['test']} pour le test.",
        "", f"Le meilleur score de validation revient à {candidate['model']}. Sur le test, le F1 macro vaut {candidate['test_f1_macro']:.4f} et l’exactitude {candidate['test_accuracy']:.2%}. Le F1 macro du contrôle avec masquage vaut {candidate['masked_f1_macro']:.4f}. Ces scores proviennent de MLflow.",
        "", f"Registre local `{info['name']}` v{info['version']} · exécution `{info['run_id']}`.",
        "", "## New York · durée en minutes",
        "", f"Les quatre exports contiennent les mêmes {len(reference)} observations de test, dans le même ordre. Les MAE de test recalculées concordent avec les rapports et MLflow.",
        "", "| Modèle | MAE validation | MAE test |","|---|---:|---:|",
        *[f"| {m['model']} | {float(m['validation_mae_min']):.3f} | {float(m['test_mae_min']):.3f} |" for m in models],
        "",f"Choix sur la validation uniquement · {best['model']}. Registre `{meta['registry_name']}` v{meta['registry_version']} · exécution `{best['run_id']}`.",
        "", "Les durées de New York ne valident aucune estimation sur Rabat–Salé. Le modèle marocain classe des adresses. Il ne prédit ni la durée ni le prix.",
        "", "## Portée du contrôle",
        "", "Les deux empreintes DVC locales du MENPS, les trois SHA-256 des modèles, les versions du registre SQLite et les métriques ont été vérifiés. Les archives KNIME sont lisibles et le fichier Orange est analysable.",
        "", "Ce contrôle ne réentraîne aucun modèle, ne relance pas les workflows graphiques et ne vérifie pas le stockage distant RustFS.",
        "", "Depuis la racine avec Python 3.11 ou plus récent, exécuter `python scripts/verify-defense.py`."
    ]
    (root/"validation/Preuves-ML.md").write_text("\n".join(report)+"\n",encoding="utf-8")
    print("OK",len(data),"MENPS",len(reference),"NYC",best["model"])


if __name__ == "__main__":
    main()
