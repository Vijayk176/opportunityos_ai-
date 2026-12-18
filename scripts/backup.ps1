<#
.SYNOPSIS
  Back up the OpportunityOS database to database\backups\opportunityos_<date>_<time>.dump

.DESCRIPTION
  Runs pg_dump INSIDE the Docker container (so you do not need PostgreSQL installed on Windows),
  using the custom format (-Fc): compressed, and pg_restore can restore all or part of it.
  The backups folder is in .gitignore, so backups are never pushed to GitHub.
  This script only READS the database. It never changes or deletes data.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\backup.ps1
#>
$ErrorActionPreference = "Stop"
$Container = "opportunityos-db"
$Root = Split-Path -Parent $PSScriptRoot
$BackupDir = Join-Path $Root "database\backups"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null

$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Target = Join-Path $BackupDir "opportunityos_$Stamp.dump"

Write-Host "1/3 Running pg_dump inside $Container ..."
# Single quotes: $POSTGRES_USER and $POSTGRES_DB are read from the CONTAINER's environment, not from PowerShell.
docker exec $Container sh -c 'pg_dump -U $POSTGRES_USER -d $POSTGRES_DB --format=custom --file=/tmp/opportunityos_backup.dump'
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed. Is Docker running? Try: docker compose up -d" }

Write-Host "2/3 Copying the backup out of the container ..."
docker cp "${Container}:/tmp/opportunityos_backup.dump" "$Target"
if ($LASTEXITCODE -ne 0) { throw "docker cp failed" }
docker exec $Container rm -f /tmp/opportunityos_backup.dump | Out-Null

$SizeKB = [math]::Round((Get-Item $Target).Length / 1KB, 1)
Write-Host "3/3 Done: $Target ($SizeKB KB)"
Write-Host "Next: test that it restores with  powershell -ExecutionPolicy Bypass -File scripts\restore-test.ps1"
