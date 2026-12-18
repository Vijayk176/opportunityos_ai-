<#
.SYNOPSIS
  Prove a backup works: restore it into a SEPARATE test database and compare row counts.

.DESCRIPTION
  Your real database (opportunityos) is NOT touched. The backup is restored into a database
  called opportunityos_restore_test. If that test database already exists from an earlier run,
  it is dropped and created again (it only ever contains restored test copies).
  At the end the test database is dropped, unless you pass -Keep.

.PARAMETER BackupFile
  Path of the .dump file. Default: the newest file in database\backups.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\restore-test.ps1
  powershell -ExecutionPolicy Bypass -File scripts\restore-test.ps1 -Keep
#>
param(
    [string]$BackupFile,
    [switch]$Keep
)
$ErrorActionPreference = "Stop"
$Container = "opportunityos-db"
$TestDb = "opportunityos_restore_test"
$Root = Split-Path -Parent $PSScriptRoot

if (-not $BackupFile) {
    $Latest = Get-ChildItem (Join-Path $Root "database\backups") -Filter *.dump -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $Latest) { throw "No backup found. Run scripts\backup.ps1 first." }
    $BackupFile = $Latest.FullName
}
Write-Host "Backup file: $BackupFile"

Write-Host "1/4 Copying the backup and the row-count query into the container ..."
docker cp "$BackupFile" "${Container}:/tmp/restore.dump"
if ($LASTEXITCODE -ne 0) { throw "docker cp failed. Is Docker running?" }
docker cp (Join-Path $PSScriptRoot "sql\row_counts.sql") "${Container}:/tmp/row_counts.sql"

Write-Host "2/4 Creating an empty test database: $TestDb"
docker exec $Container sh -c "dropdb -U `$POSTGRES_USER --if-exists $TestDb && createdb -U `$POSTGRES_USER $TestDb"
if ($LASTEXITCODE -ne 0) { throw "could not create $TestDb" }

Write-Host "3/4 Restoring with pg_restore ..."
docker exec $Container sh -c "pg_restore -U `$POSTGRES_USER -d $TestDb --no-owner --exit-on-error /tmp/restore.dump"
if ($LASTEXITCODE -ne 0) { throw "pg_restore failed" }

Write-Host "4/4 Comparing row counts (original vs restored) ..."
$Original = docker exec $Container sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB -At -f /tmp/row_counts.sql'
$Restored = docker exec $Container sh -c "psql -U `$POSTGRES_USER -d $TestDb -At -f /tmp/row_counts.sql"

$Mismatch = 0
"{0,-32} {1,10} {2,10}" -f "table", "original", "restored" | Write-Host
for ($i = 0; $i -lt $Original.Count; $i++) {
    $o = $Original[$i].Split("|")
    $r = $Restored[$i].Split("|")
    $flag = if ($o[1] -eq $r[1]) { "" } else { $Mismatch++; "  <-- DIFFERENT" }
    "{0,-32} {1,10} {2,10}{3}" -f $o[0], $o[1], $r[1], $flag | Write-Host
}

docker exec $Container rm -f /tmp/restore.dump /tmp/row_counts.sql | Out-Null
if (-not $Keep) {
    docker exec $Container sh -c "dropdb -U `$POSTGRES_USER $TestDb" | Out-Null
    Write-Host "Dropped the test database $TestDb (use -Keep to inspect it)."
}

if ($Mismatch -eq 0) {
    Write-Host "RESTORE TEST PASSED: every table has the same number of rows." -ForegroundColor Green
} else {
    Write-Host "RESTORE TEST FAILED: $Mismatch table(s) differ. Note: if the app was writing data while" -ForegroundColor Red
    Write-Host "you took the backup, run backup.ps1 again and retest." -ForegroundColor Red
    exit 1
}
