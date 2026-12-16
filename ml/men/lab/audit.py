"""Read-only checks for the independent MENPS rehearsal registry."""
import json
import os
import socket
import subprocess
import sys
import time
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from pathlib import Path
from pipeline import OUT, URI, CFG, NAME, client

snapshot = json.loads((OUT / "rollback.json").read_text())
versions = snapshot["versions"]
ids = [str(v["version"]) for v in versions]
assert [str(x["version"]) for x in snapshot["history"]] == [*ids, ids[0]]
assert len(set(ids)) == 2
for alias, version in zip(["production", "staging"], ids):
    registered = client.get_model_version_by_alias(NAME, alias)
    assert str(registered.version) == version
    assert float(registered.tags["f1_macro"]) >= CFG["threshold"]
exp = client.get_experiment_by_name(NAME)
failed = client.search_runs([exp.experiment_id],
    "tags.gate = 'rejected' AND attributes.status = 'FAILED'")
assert failed, "Run pipeline.py nb before this audit"
assert failed[0].info.start_time >= client.get_run(versions[0]["run"]).info.start_time
assert failed[0].data.params["algorithm"] == "nb"
assert failed[0].data.metrics["f1_macro"] < CFG["threshold"]
assert not any(v.run_id in {r.info.run_id for r in failed}
               for v in client.search_model_versions(f"name='{NAME}'"))
for run in [failed[0].info.run_id, *(v["run"] for v in versions)]:
    children = client.search_runs([exp.experiment_id], f"tags.mlflow.parentRunId = '{run}'")
    assert sorted(r.info.run_name for r in children) == ["01-prepare", "02-train", "03-validate"]

with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
url = f"http://127.0.0.1:{port}"
env = dict(os.environ, MLFLOW_TRACKING_URI=URI, MLFLOW_DISABLE_AGENT_HINT="1")
with (OUT / "inference.log").open("w") as log:
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "serve:app", "--host", "127.0.0.1", "--port", str(port)],
                            stdout=log, stderr=log, env=env, cwd=Path(__file__).parent)
    try:
        for attempt in range(100):
            if server.poll() is not None:
                raise RuntimeError("Model server exited. See local/lab/inference.log")
            try:
                with urlopen(url + "/ping", timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(.5)
        def invoke(body):
            request = Request(url + "/invocations", json.dumps(body).encode(),
                              {"Content-Type": "application/json"})
            try:
                with urlopen(request, timeout=10) as response:
                    return response.status, json.load(response)
            except HTTPError as err:
                return err.code, None
        good, body = invoke({"inputs": ["02 rue ait baha commune sidi belyout"]})
        bad, _ = invoke({"invalid_field": []})
        assert good == 200 and body["predictions"] == ["Casablanca-Settat"], (good, body)
        assert bad in (400, 422), bad
        report = {"valid_http": good, "invalid_http": bad, "rejected_run": failed[0].info.run_id,
                  "promoted_and_restored": snapshot["history"], "runs": versions}
        (OUT / "audit.json").write_text(json.dumps(report, indent=2))
        print("HTTP", good, bad, "rollback", ids, "OK")
    finally:
        if server.poll() is None:
            server.terminate()
            server.wait(timeout=15)
