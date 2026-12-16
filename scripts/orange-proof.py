"""Capture real Orange widgets. Use the Orange environment, not the API venv."""
import os
import time
from pathlib import Path

from AnyQt.QtCore import Qt
from AnyQt.QtWidgets import QApplication
from Orange.data import Table, Domain, DiscreteVariable
from Orange.regression import LinearRegressionLearner, MeanLearner, RandomForestRegressionLearner
from Orange.modelling import GBLearner
from Orange.widgets.visualize.owdistributions import OWDistributions
from Orange.widgets.evaluate.owtestandscore import OWTestAndScore, State
import pandas as pd

root = Path(__file__).resolve().parents[1]
out = root/"ml/men/local/phase3-proof"
out.mkdir(parents=True,exist_ok=True)
app = QApplication([])
def capture(widget, name):
    widget.resize(1510,835)
    widget.setAttribute(Qt.WA_DontShowOnScreen)
    widget.show()
    for _ in range(20):
        app.processEvents()
    if not widget.grab().save(str(out/name)):
        raise RuntimeError(name)

frame = pd.read_csv(root/"ml/men/addresses.csv")
domain = Domain([DiscreteVariable(c, values=sorted(frame[c].unique())) for c in ["region","split"]])
widget = OWDistributions()
widget.set_data(Table.from_list(domain, frame[["region","split"]].values.tolist()))
widget.handleNewSignals()
capture(widget,"Orange-MENPS.png")
data=root/"data/visual/nyc_tlc_yellow_2024_q1"
score=OWTestAndScore()
score.resampling=score.TestOnTest
train=Table(str(data/"train.tab"))
score.set_train_data(train)
score.set_test_data(Table(str(data/"validation.tab")))
for i,model in enumerate([MeanLearner(),LinearRegressionLearner(),
        RandomForestRegressionLearner(n_estimators=80,max_depth=18,min_samples_leaf=8,random_state=20241213,n_jobs=2),
        GBLearner(n_estimators=90,learning_rate=.08,max_depth=3,random_state=20241213)]):
    score.insert_learner(i,model)
score.handleNewSignals()
start=time.monotonic()
while score._OWTestAndScore__state!=State.Done:
    app.processEvents()
    time.sleep(.05)
    if time.monotonic()-start>160: raise TimeoutError()
capture(score,"Orange-NYC-validation.png")
print("Orange OK", len(frame),len(train),len(score.test_data))
score.onDeleteWidget()
widget.onDeleteWidget()
