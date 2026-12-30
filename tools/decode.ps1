# decode.ps1 IN OUT : any audio file Windows can play -> WAV, 16 bit, stereo, 44100 Hz
param([string]$In, [string]$Out)
$ErrorActionPreference = 'Stop'
trap { [Console]::Error.WriteLine($_.Exception.Message); exit 1 }

Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Storage.StorageFolder, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Media.Transcoding.MediaTranscoder, Windows.Media.Transcoding, ContentType = WindowsRuntime]
[void][Windows.Media.MediaProperties.MediaEncodingProfile, Windows.Media.MediaProperties, ContentType = WindowsRuntime]
[void][Windows.Media.MediaProperties.AudioEncodingProperties, Windows.Media.MediaProperties, ContentType = WindowsRuntime]

# Windows PowerShell has no "await": wait for these operations by hand
$tasks = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
$operation = $tasks | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$action = $tasks | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncActionWithProgress`1' } | Select-Object -First 1
function Wait-Operation($what, $type) {
    $task = $operation.MakeGenericMethod($type).Invoke($null, @($what))
    [void]$task.Wait(-1)
    $task.Result
}

$source = Wait-Operation ([Windows.Storage.StorageFile]::GetFileFromPathAsync((Resolve-Path -LiteralPath $In).ProviderPath)) ([Windows.Storage.StorageFile])
$full = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out)
$name = Split-Path -Leaf $full
$folder = Wait-Operation ([Windows.Storage.StorageFolder]::GetFolderFromPathAsync((Split-Path -Parent $full))) ([Windows.Storage.StorageFolder])
$target = Wait-Operation ($folder.CreateFileAsync($name, [Windows.Storage.CreationCollisionOption]::ReplaceExisting)) ([Windows.Storage.StorageFile])

$wave = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateWav([Windows.Media.MediaProperties.AudioEncodingQuality]::High)
$wave.Audio = [Windows.Media.MediaProperties.AudioEncodingProperties]::CreatePcm(44100, 2, 16)
$coder = New-Object Windows.Media.Transcoding.MediaTranscoder
$ready = Wait-Operation ($coder.PrepareFileTranscodeAsync($source, $target, $wave)) ([Windows.Media.Transcoding.PrepareTranscodeResult])
if (-not $ready.CanTranscode) { throw 'Windows cannot play this file.' }
$task = $action.MakeGenericMethod([double]).Invoke($null, @($ready.TranscodeAsync()))
[void]$task.Wait(-1)
