param([string]$Copy)
Get-ChildItem -Recurse -Depth 4 $Copy -Attributes ReparsePoint -ErrorAction SilentlyContinue | ForEach-Object { [System.IO.Directory]::Delete($_.FullName) ; Write-Output "unlinked $($_.FullName)" }
