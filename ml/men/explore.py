from pathlib import Path
import pandas as pd
from AnyQt.QtWidgets import QApplication
from Orange.data import Domain, Table, DiscreteVariable
from Orange.widgets.visualize.owdistributions import OWDistributions

root = Path(__file__).resolve().parent
frame = pd.read_csv(root/"addresses.csv")
domain = Domain([DiscreteVariable(c, values=sorted(frame[c].unique())) for c in ["region", "split"]])
data = Table.from_list(domain, frame[["region","split"]].values.tolist())
app = QApplication([])
widget = OWDistributions()
widget.set_data(data)
widget.handleNewSignals()
widget.resize(1980, 920)
widget.ensurePolished()
for _ in range(20):
    app.processEvents()
(root/"captures").mkdir(exist_ok=True)
assert widget.grab().save(str(root/"captures/02-orange.png"))
print(len(data))
widget.close()
