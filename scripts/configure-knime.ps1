$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$knime = Join-Path $root 'ml/knime'
$pythonEnv = Join-Path $root 'ml/.venv'
if (-not (Test-Path -LiteralPath $pythonEnv)) { throw 'Exécutez uv sync --project ml.' }
$src = $knime.Replace('\', '/')
$environment = $pythonEnv.Replace('\', '/')
$target = Join-Path $knime 'config.local.yml'
@"
org.dinimeak.dini_meak_ml:
  src: "$src"
  conda_env_path: "$environment"
  debug_mode: true
"@ | Set-Content -LiteralPath $target -Encoding UTF8
Write-Host "Configuration KNIME locale créée : $target"
Write-Host 'Ajouter -Dknime.python.extension.config=<chemin absolu de config.local.yml> dans knime.ini, puis redémarrer KNIME.'
