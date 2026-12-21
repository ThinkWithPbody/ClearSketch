# Tests the add-on in five hidden FreeCADs, side by side, with a copy of your settings and add-ons (under a minute).
# Nothing of yours is touched: everything happens in temporary folders that are deleted afterwards.
param([string]$FreeCAD = 'C:\Program Files\FreeCAD 26.3\bin\freecad.exe')
$mods = (Resolve-Path "$PSScriptRoot\..\..").Path; if ((Split-Path $mods -Leaf) -ne 'Mod') { $mods = $null }    # the add-ons installed beside this one, to see that they get along
$mine = (Get-ChildItem "$env:APPDATA\FreeCAD\*\user.cfg", "$env:APPDATA\FreeCAD\user.cfg" -EA 0 | Sort-Object LastWriteTime | Select-Object -Last 1).FullName
function Prepare($work, $name) {
    New-Item -ItemType Directory "$work\Mod", "$work\macros" | Out-Null; if ($mods) { Copy-Item -Recurse "$mods\*" "$work\Mod" } else { Copy-Item -Recurse (Resolve-Path "$PSScriptRoot\..").Path "$work\Mod\$name" }
    if ($mods -and (Test-Path "$mods\..\Photo to model")) { Copy-Item -Recurse "$mods\..\Photo to model" "$work\macros" }
    New-Item -ItemType Directory "$work\Mod\0" | Out-Null; Set-Content "$work\Mod\0\Init.py" "import FreeCAD; p = FreeCAD.ParamGet('User parameter:BaseApp/Preferences/Mod/ClearSketch'); [p.SetBool(n, True) for n in ('Click', 'Hover', 'Boxes', 'Symbols', 'Symmetry')]; p.SetInt('BoxOpacity', 100); p.SetBool('Symbols', $(if ($part -eq 'plain') { 'False' } else { 'True' }))"    # runs before the add-on starts
    if ($mine) { [IO.File]::WriteAllText("$work\user.cfg", [regex]::Replace([IO.File]::ReadAllText($mine), '(?<=<FCText Name="MacroPath">)[^<]*', $work.Replace('\', '/') + '/macros')) }
}
$env:QT_SCALE_FACTOR = '1.25'
$runs = foreach ($part in 'clicks', 'symbols', 'symmetry', 'hover', 'plain') {
    $work = "$env:TEMP\${part}_tests_$PID"; Prepare $work 'ClearSketch'; Copy-Item -LiteralPath "$PSScriptRoot\sketch_tests.py" $work; $env:FREECAD_USER_HOME = $work
    @{ part = $part; work = $work; p = Start-Process -PassThru -WorkingDirectory $work -WindowStyle Hidden $FreeCAD -ArgumentList "`"$work\sketch_tests.py`"" }
}
foreach ($r in $runs) {
    "--- $($r.part)"; if (-not $r.p.WaitForExit(120000)) { 'TIMEOUT'; $r.p.Kill(); $r.p.WaitForExit() }
    Get-Content -Encoding UTF8 "$($r.work)\log.txt"; Remove-Item -Recurse -Force -LiteralPath $r.work
}
