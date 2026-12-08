# Reset the demo data (faults and incidents) without touching servers or the schema.
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

& .\.venv\Scripts\python.exe -m opsagent.db.reset --yes
