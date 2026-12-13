param([Parameter(Mandatory=$true)][string]$CandidateDirectory,
      [Parameter(Mandatory=$true)][string]$InstalledExecutable,
      [Parameter(Mandatory=$true)][string]$EvidenceDirectory)
$ErrorActionPreference = 'Stop'
# Run on the test machine AFTER using the installer normally. No install,
# elevation, policy changes, registry writes or uninstall are performed here.
$manifest = Get-Content -LiteralPath (Join-Path $CandidateDirectory 'release-manifest.json') -Raw | ConvertFrom-Json
$artifact = @($manifest.artifacts | Where-Object { $_.platform -eq 'windows' })
if ($artifact.Count -ne 1) { throw 'Expected one Windows candidate' }
$artifact = $artifact[0]
if ([IO.Path]::GetFileName($artifact.filename) -ne $artifact.filename) { throw 'Invalid artifact filename' }
$installer = Join-Path $CandidateDirectory $artifact.filename
if ((Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLower() -ne $artifact.sha256) { throw 'Installer checksum mismatch' }
if ((Get-Item -LiteralPath $installer).Length -ne $artifact.size_bytes) { throw 'Installer size mismatch' }
if (Test-Path -LiteralPath $EvidenceDirectory) { throw 'Use a NEW evidence directory' }
if (-not (Test-Path -LiteralPath $InstalledExecutable -PathType Leaf)) { throw 'Installed application missing' }
$evidence = New-Item -ItemType Directory -Path $EvidenceDirectory
@{
    version = $artifact.version; installer_sha256 = $artifact.sha256
    signature = (Get-AuthenticodeSignature -LiteralPath $installer).Status.ToString()
    os = [Environment]::OSVersion.VersionString
    machine_architecture = $env:PROCESSOR_ARCHITECTURE
    python_on_path = [bool](Get-Command python -ErrorAction SilentlyContinue)
    ffmpeg_on_path = [bool](Get-Command ffmpeg -ErrorAction SilentlyContinue)
    clean_machine_acceptance = 'NOT_TESTED'; gui_audio_acceptance = 'NOT_TESTED'
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $evidence.FullName 'environment.json') -Encoding UTF8
foreach ($check in @('runtime','media')) {
    $target = Join-Path $evidence.FullName $(if ($check -eq 'runtime') {'runtime.json'} else {'media'})
    $process = Start-Process -FilePath $InstalledExecutable -ArgumentList "--scs-$check-check", "`"$target`"" -PassThru -Wait -WindowStyle Hidden
    if ($process.ExitCode -ne 0) { throw "$check check failed: $($process.ExitCode)" }
    $result = if ($check -eq 'runtime') {$target} else {Join-Path $target 'results.json'}
    if (-not (Test-Path -LiteralPath $result -PathType Leaf)) { throw "Missing $check evidence" }
}
Write-Output 'Automated checks completed. This does NOT certify manual GUI, sound, target-MB, cancel, upgrade or clean-machine acceptance.'
