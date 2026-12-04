param([ValidateRange(3,10)][int]$Rounds=5)
$ErrorActionPreference='Stop'
$base=$PSScriptRoot
$apps=@{Electron=(Join-Path $base 'Electron\electron.exe');Tauri=(Join-Path $base 'Tauri\lisbook-tauri-poc.exe')}
foreach($exe in $apps.Values){if(-not(Test-Path $exe)){throw "Missing executable: $exe"}}
$results=@()
function Tree([int]$rootId){
  $all=Get-CimInstance Win32_Process
  $ids=[System.Collections.Generic.HashSet[int]]::new()
  [void]$ids.Add($rootId)
  do{$before=$ids.Count;foreach($p in $all){if($ids.Contains([int]$p.ParentProcessId)){[void]$ids.Add([int]$p.ProcessId)}}}while($ids.Count -gt $before)
  return @(Get-Process -Id @($ids) -ErrorAction SilentlyContinue)
}
for($i=0;$i -lt $Rounds;$i++){
  $order=if($i%2 -eq 0){@('Electron','Tauri')}else{@('Tauri','Electron')}
  foreach($name in $order){
    $sw=[Diagnostics.Stopwatch]::StartNew()
    $p=Start-Process -FilePath $apps[$name] -PassThru
    try{
      do{Start-Sleep -Milliseconds 100;$p.Refresh();if($p.HasExited){throw "$name exited before window"}}while($p.MainWindowHandle -eq 0 -and $sw.Elapsed.TotalSeconds -lt 30)
      if($p.MainWindowHandle -eq 0){throw "$name did not show a window"}
      $windowMs=$sw.ElapsedMilliseconds
      Start-Sleep -Seconds 5
      $tree=Tree $p.Id
      $private=($tree|Measure-Object -Property PrivateMemorySize64 -Sum).Sum
      $working=($tree|Measure-Object -Property WorkingSet64 -Sum).Sum
      $results += [pscustomobject]@{app=$name;round=$i+1;window_ms=$windowMs;private_bytes=$private;working_set_bytes=$working;processes=$tree.Count}
    }finally{
      if(-not $p.HasExited){[void]$p.CloseMainWindow();if(-not $p.WaitForExit(5000)){Stop-Process -Id $p.Id -Force}}
    }
    Start-Sleep -Seconds 2
  }
}
$report=[ordered]@{machine=(Get-CimInstance Win32_ComputerSystem|Select-Object Manufacturer,Model,TotalPhysicalMemory);os=(Get-CimInstance Win32_OperatingSystem|Select-Object Caption,Version,BuildNumber);scope='window handle proxy, not render readiness; process-tree snapshot may omit shared WebView processes; idle only';samples=$results}
$report|ConvertTo-Json -Depth 5|Set-Content -Encoding utf8 (Join-Path $base 'device-benchmark.json')
$results|Format-Table
