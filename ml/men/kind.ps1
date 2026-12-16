$ErrorActionPreference = 'Stop'
function Assert-Result { if ($LASTEXITCODE -ne 0) { throw 'Échec de la commande précédente' } }
$context = 'kind-mlops-tp'
$node = 'mlops-tp-control-plane'
kubectl --context $context get node $node
Assert-Result
docker build -t dini-menps:local -f ml/men/Dockerfile .
Assert-Result
python -c "import subprocess as sp; src=sp.Popen(['docker','save','dini-menps:local'],stdout=sp.PIPE); sp.run(['docker','exec','-i','mlops-tp-control-plane','ctr','-n','k8s.io','images','import','-'],stdin=src.stdout,check=True); raise SystemExit(src.wait())"
Assert-Result
$present = kubectl --context $context get ns dini-menps --ignore-not-found -o name
Assert-Result
if (!$present) { kubectl --context $context create ns dini-menps; Assert-Result }
$job = kubectl --context $context create -f ml/men/job.yaml -o name
Assert-Result
kubectl --context $context -n dini-menps wait --for=condition=complete --timeout=180s $job
Assert-Result
kubectl --context $context -n dini-menps logs $job
Assert-Result
