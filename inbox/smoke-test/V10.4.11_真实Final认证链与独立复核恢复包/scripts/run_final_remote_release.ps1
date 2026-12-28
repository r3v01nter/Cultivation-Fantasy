param(
    [Parameter(Mandatory=$true)][string]$ExpectedHead,
    [Parameter(Mandatory=$true)][string]$EvidenceOutDir
)
$ErrorActionPreference = "Stop"
$env:GIT_TERMINAL_PROMPT = "0"
$env:PYTHONDONTWRITEBYTECODE = "1"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
python -B "$ScriptDir\final_remote_release_runner.py" --expected-head $ExpectedHead --evidence-out-dir $EvidenceOutDir
exit $LASTEXITCODE
