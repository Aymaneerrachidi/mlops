$ErrorActionPreference = 'Stop'
$engine = Get-Command xelatex.exe -ErrorAction SilentlyContinue
$bin = Join-Path $env:LOCALAPPDATA 'Programs\MiKTeX\miktex\bin\x64'
if ($engine) { $bin = Split-Path $engine.Source }
$exe = Join-Path $bin 'xelatex.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw 'Installer XeLaTeX (MiKTeX ou TeX Live).' }
$oldPath = $env:Path
Push-Location $PSScriptRoot
try {
  $env:Path = "$bin;$env:SystemRoot\System32;$env:SystemRoot"
  foreach ($document in 'Soutenance') {
    foreach ($pass in 1,2) {
      & $exe -halt-on-error -interaction=nonstopmode "$document.tex"
      if ($LASTEXITCODE -ne 0) { throw "Echec de compilation de $document. Fermer le PDF et voir $document.log." }
    }
  }
} finally {
  $env:Path = $oldPath
  Pop-Location
}

python -X utf8 (Join-Path $PSScriptRoot 'finaliser.py')
if ($LASTEXITCODE) {throw 'Finalisation PDF impossible. Verifier PyMuPDF.'}
