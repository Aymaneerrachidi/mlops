"""Local MLflow scoring app for the isolated registry only."""
from mlflow.pyfunc import load_model
from mlflow.pyfunc.scoring_server import init
from pipeline import NAME

app = init(load_model(f"models:/{NAME}@production"))
