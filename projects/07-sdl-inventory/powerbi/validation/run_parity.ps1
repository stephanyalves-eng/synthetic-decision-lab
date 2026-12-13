# Run the parity queries against a Power BI Desktop model that is open on a local port.
#   .\run_parity.ps1 -Port 59635 -AdomdDll "<path to Microsoft.AnalysisServices.AdomdClient.dll>"
# Prints one line per query: the row count and the largest absolute difference per measure.
param([Parameter(Mandatory)][int]$Port, [Parameter(Mandatory)][string]$AdomdDll, [string]$Env = "demo")
Add-Type -Path $AdomdDll
$conn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$Port")
$conn.Open()
foreach ($g in "year", "month", "window", "warehouse", "category", "segment") {
    $file = Join-Path $PSScriptRoot "parity_${g}_$Env.dax"
    $cmd = $conn.CreateCommand(); $cmd.CommandText = Get-Content $file -Raw
    $r = $cmd.ExecuteReader(); [void]$r.Read()
    $vals = for ($i = 0; $i -lt $r.FieldCount; $i++) { "{0}={1}" -f $r.GetName($i), $r.GetValue($i) }
    $r.Close()
    "{0}: {1}" -f $g, ($vals -join "  ")
}
$conn.Close()
