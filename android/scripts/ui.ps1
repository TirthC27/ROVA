# Dot-source for adb UI driving during on-device verification:  . ./android/scripts/ui.ps1
$script:adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
$script:pkg = 'com.rova.app.demo.debug'

function Adb { & $script:adb @args }

function Get-UiNodes {
    & $script:adb shell uiautomator dump /sdcard/ui.xml | Out-Null
    $xml = [xml](& $script:adb shell cat /sdcard/ui.xml)
    $xml.SelectNodes('//node') | ForEach-Object {
        if ($_.bounds -match '\[(\d+),(\d+)\]\[(\d+),(\d+)\]') {
            [pscustomobject]@{
                text = $_.text; desc = $_.'content-desc'; id = $_.'resource-id'; click = $_.clickable
                x = [int](([int]$matches[1] + [int]$matches[3]) / 2); y = [int](([int]$matches[2] + [int]$matches[4]) / 2)
                b = $_.bounds
            }
        }
    }
}

function Show-Ui { Get-UiNodes | Where-Object { $_.text -or $_.desc } | ForEach-Object { "{0,5},{1,-5} {2} | {3}" -f $_.x, $_.y, $_.text, $_.desc } }

function Tap([int]$x, [int]$y) { & $script:adb shell input tap $x $y; Start-Sleep -Milliseconds 700 }

function Tap-Text([string]$pattern, [int]$index = 0) {
    $n = @(Get-UiNodes | Where-Object { $_.text -match $pattern -or $_.desc -match $pattern })
    if ($n.Count -le $index) { Write-Output "NOT FOUND: $pattern"; return $false }
    Tap $n[$index].x $n[$index].y
    Write-Output "tapped '$($n[$index].text)$($n[$index].desc)' at $($n[$index].x),$($n[$index].y)"
}

function Swipe([int]$x1, [int]$y1, [int]$x2, [int]$y2, [int]$ms = 400) { & $script:adb shell input swipe $x1 $y1 $x2 $y2 $ms; Start-Sleep -Milliseconds 800 }
function Scroll-Down { Swipe 540 1800 540 700 500 }
function Scroll-Up { Swipe 540 700 540 1800 500 }
function Back { & $script:adb shell input keyevent 4; Start-Sleep -Milliseconds 800 }
function Type-Text([string]$t) { & $script:adb shell input text ($t -replace ' ', '%s'); Start-Sleep -Milliseconds 500 }

function Shot([string]$name, [string]$set = 'tmp') { & "$PSScriptRoot\shot.ps1" $name $set }

function Restart-App { & $script:adb shell am force-stop $script:pkg; & $script:adb shell monkey -p $script:pkg -c android.intent.category.LAUNCHER 1 | Out-Null; Start-Sleep -Seconds 4 }

function Crash-Log { & $script:adb logcat -d -b crash | Select-Object -Last 60 }
