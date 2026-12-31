$ErrorActionPreference = 'Stop'
$env:PROJECT06_TEST_EVENT_LOOP = 'selector'
$testRoot = Join-Path $env:TEMP 'project06_runtime_validation'
$testRun = Join-Path $testRoot ('pytest-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testRun -Force | Out-Null
python -B -m pytest -q -p no:cacheprovider -p no:huggingface_hub --basetemp $testRun
exit $LASTEXITCODE
