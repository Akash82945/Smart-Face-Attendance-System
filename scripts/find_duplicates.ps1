param(
  [string]$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
)

$ErrorActionPreference = "Stop"

$reportPath = Join-Path $Root "duplicate_report.txt"

$extensions = @(
  ".py", ".bat", ".ps1", ".md", ".txt", ".json",
  ".yml", ".yaml", ".toml",
  ".html", ".css", ".js"
)

$files =
  Get-ChildItem -LiteralPath $Root -Recurse -File -Force |
  Where-Object {
    $_.FullName -notlike "*\\.venv\\*" -and
    $_.FullName -notlike "*\\data\\*" -and
    $_.FullName -notlike "*\\.certs\\*" -and
    $_.FullName -notlike "*\\__pycache__\\*" -and
    $extensions -contains $_.Extension.ToLowerInvariant() -and
    $_.Name -notlike "*.pyc" -and
    $_.Name -notlike "*.pyo"
  }

# Optimization: only hash files that share the same length
$lengthGroups = $files | Group-Object -Property Length | Where-Object { $_.Count -gt 1 }
$hashes = foreach ($lg in $lengthGroups) {
  foreach ($f in $lg.Group) {
    $h = Get-FileHash -Algorithm SHA256 -LiteralPath $f.FullName
    [PSCustomObject]@{
      Hash   = $h.Hash
      Length = $f.Length
      Path   = $f.FullName
    }
  }
}

$dups = $hashes | Group-Object -Property Hash, Length | Where-Object { $_.Count -gt 1 } | Sort-Object Count -Descending

$out = foreach ($g in $dups) {
  "---"
  "Count: $($g.Count)"
  "Hash: $($g.Group[0].Hash)"
  "Length: $($g.Group[0].Length)"
  foreach ($item in ($g.Group | Sort-Object Path)) { $item.Path }
}

$out | Out-File -Encoding utf8 -LiteralPath $reportPath

Write-Host ("Duplicate groups: {0}" -f $dups.Count)
Write-Host ("Report: {0}" -f $reportPath)

