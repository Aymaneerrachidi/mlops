"""Run Orange learners on the exact DVC train/validation/test partitions."""
import json
from pathlib import Path

import numpy as np
import Orange
from Orange.data import Table
from Orange.evaluation import MAE, TestOnTestData
from Orange.modelling import GBLearner
from Orange.regression import LinearRegressionLearner, MeanLearner, RandomForestRegressionLearner

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "visual" / "nyc_tlc_yellow_2024_q1"
OUTPUT = Path(__file__).resolve().parent / "comparison.json"


def main():
    train, validation, test = [Table(str(DATA / f"{name}.tab")) for name in ("train", "validation", "test")]
    learners = [MeanLearner(), LinearRegressionLearner(),
                RandomForestRegressionLearner(n_estimators=80, max_depth=18, min_samples_leaf=8,
                                              random_state=20241213, n_jobs=2),
                GBLearner(n_estimators=90, learning_rate=0.08, max_depth=3, random_state=20241213)]
    names = ["mean_reference", "linear_regression", "random_forest", "gradient_boosting"]
    validation_scores = MAE(TestOnTestData(train, validation, learners))
    selected = names[int(np.argmin(validation_scores))]
    test_scores = MAE(TestOnTestData(train, test, learners))
    result = {"tool": f"Orange {Orange.__version__}", "domain": "NYC_TLC",
              "validated_for_morocco": False,
              "note": "Orange learners use their own preprocessing; scores are not interchangeable with Python/MLflow runs. Mean baseline differs from Python median baseline.",
              "split_rows": {"train": len(train), "validation": len(validation), "test": len(test)},
              "target": str(train.domain.class_var), "selection_rule": "lowest validation MAE in minutes",
              "selected_by_validation": selected,
              "models": [{"model": name, "validation_mae_min": float(validation_scores[index]),
                          "test_mae_min": float(test_scores[index])} for index, name in enumerate(names)],
              "exploration": {name: {"rows": len(table), "target_min_minutes": float(np.nanmin(table.Y)),
                                     "target_median_minutes": float(np.nanmedian(table.Y)),
                                     "target_max_minutes": float(np.nanmax(table.Y)),
                                     "missing_target": int(np.isnan(table.Y).sum())}
                              for name, table in (("train", train), ("validation", validation), ("test", test))}}
    OUTPUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result["models"], indent=2))


if __name__ == "__main__":
    main()
