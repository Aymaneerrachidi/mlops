$ErrorActionPreference = 'Stop'
function Assert-Stage([string]$stage) { if ($LASTEXITCODE -ne 0) { throw $stage } }
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
  $cluster = 'kind-mlops-tp'
  $node = 'mlops-tp-control-plane'
  kubectl --context $cluster get node $node
  Assert-Stage 'Local kind node unavailable'
  $ns = kubectl --context $cluster get ns dini-menps --ignore-not-found -o name
  Assert-Stage 'Namespace check failed'
  if (!$ns) { kubectl --context $cluster create ns dini-menps; Assert-Stage 'Namespace creation failed' }
  docker build -f services/api/Dockerfile -t dinimeak-api:latest .
  Assert-Stage 'API build failed'
  docker build -f ml/men/Dockerfile -t dini-menps:phase3 .
  Assert-Stage 'MENPS build failed'
  python -c "import subprocess as sp; src=sp.Popen(['docker','save','dini-menps:phase3'],stdout=sp.PIPE); sp.run(['docker','exec','-i','mlops-tp-control-plane','ctr','-n','k8s.io','images','import','-'],stdin=src.stdout,check=True); raise SystemExit(src.wait())"
  Assert-Stage 'Image import failed'
  kubectl --context $cluster apply -f ml/men/deployment.yaml
  Assert-Stage 'Apply failed'
  kubectl --context $cluster -n dini-menps rollout restart deployment/menps-region
  Assert-Stage 'Restart failed'
  kubectl --context $cluster -n dini-menps rollout status deployment/menps-region --timeout=180s
  Assert-Stage 'Deployment unavailable'
  $output = kubectl --context $cluster get --raw /api/v1/namespaces/dini-menps/services/http:menps-region:http/proxy/check
  Assert-Stage 'Service proxy failed'
  $actual = $output | ConvertFrom-Json
  $expected = Get-Content ml/men/candidate.json -Raw | ConvertFrom-Json
  if ($actual.sha256 -ne $expected.sha256 -or $actual.region -ne 'Casablanca-Settat') {throw 'Model control failed'}
  $actual
} finally { Pop-Location }
