# Run from PowerShell in an isolated process. Only the local lab registry is used.
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
$keys = @('PATH','MLFLOW_TRACKING_URI','MLFLOW_DISABLE_AGENT_HINT','MLFLOW_RUN_ID','MLFLOW_EXPERIMENT_ID')
$previous = @{}
foreach ($key in $keys) { $previous[$key] = [Environment]::GetEnvironmentVariable($key) }
try {
  uv sync --project ml --frozen --inexact
  if ($LASTEXITCODE) { throw 'uv sync failed' }
  $env:PATH = "$(Resolve-Path ml/.venv/Scripts);$env:PATH"
  $env:MLFLOW_RUN_ID = $null
  $env:MLFLOW_EXPERIMENT_ID = $null
  $env:MLFLOW_DISABLE_AGENT_HINT = '1'
  python ml/men/prepare.py
  if ($LASTEXITCODE) { throw 'Dataset check failed' }
  python ml/men/lab/pipeline.py rehearse
  if ($LASTEXITCODE) { throw 'Rehearsal failed' }
  $env:MLFLOW_TRACKING_URI = 'sqlite:///' + (Resolve-Path ml/men/local/lab/tracking.db).Path.Replace('\','/')
  mlflow run ml/men/lab --env-manager local --experiment-name DiniMeak_Region_Lab -P algorithm=nb
  if ($LASTEXITCODE -eq 0) { throw 'Expected a rejected model' }
  python ml/men/lab/audit.py
  if ($LASTEXITCODE) { throw 'Lab validation failed' }
} finally {
  foreach ($key in $keys) { [Environment]::SetEnvironmentVariable($key,$previous[$key]) }
  Pop-Location
}
