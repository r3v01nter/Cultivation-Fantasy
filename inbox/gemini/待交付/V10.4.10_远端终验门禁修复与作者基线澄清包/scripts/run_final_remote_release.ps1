# V10.4.10 Post-Push Genuine Fresh-Clone Final Acceptance Wrapper (PowerShell)
param(
  [Parameter(Mandatory=$true)][string]$ExpectedHead,
  [string]$EvidenceOutDir = ".\v10410_final_evidence"
)
$ErrorActionPreference = "Stop"
python -B "$PSScriptRoot\final_remote_release_runner.py" `
  --expected-head $ExpectedHead `
  --evidence-out-dir $EvidenceOutDir
exit $LASTEXITCODE
