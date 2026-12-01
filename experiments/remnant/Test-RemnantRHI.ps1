# Prepare a separate Remnant dump for a one-variable RHI-thread comparison.
[CmdletBinding()]
param(
    [string]$Original = 'D:\tai san\TOOL SW\Remnant-Peanut-work\merged',
    [string]$Trial = 'D:\tai san\TOOL SW\Remnant-Peanut-work\Remnant-RHI-test'
)
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $Original).Path
$dest = [IO.Path]::GetFullPath($Trial)
if ((Test-Path -LiteralPath $dest) -or $dest.StartsWith($source.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a new output folder outside the original dump.'
}
$stream = [IO.File]::OpenRead((Join-Path $source 'exefs\main'))
try {
    $reader = [IO.BinaryReader]::new($stream)
    if ([Text.Encoding]::ASCII.GetString($reader.ReadBytes(4)) -ne 'NSO0') { throw 'Expected NSO0 main.' }
    $stream.Position = 64
    $id = [BitConverter]::ToString($reader.ReadBytes(16)).Replace('-', '')
    if ($id -ne '49CF6B0B0A62F9E205980FDDFAB33924') { throw "Unexpected main Build ID $id" }
} finally { $stream.Dispose() }
$relative = 'romfs\UE4CommandLine.txt'
$inputFile = Join-Path $source $relative
$bytes = [IO.File]::ReadAllBytes($inputFile)
if (!$bytes.Length -or ($bytes | Where-Object { $_ -gt 126 -or ($_ -lt 32 -and $_ -notin 9,10,13) })) {
    throw 'Expected a plain ASCII UE4CommandLine.txt. Original preserved.'
}
$command = [Text.Encoding]::ASCII.GetString($bytes)
if ($command -match '(?i)(?:^|\s)-(?:no)?rhithread\b') { throw 'RHI mode already set.' }
$expected = $command.TrimEnd() + ' -norhithread' + $command.Substring($command.TrimEnd().Length)
$stage = $dest + '.partial-' + [Guid]::NewGuid().ToString('N')
New-Item -ItemType Directory -Path $stage | Out-Null
foreach ($folder in 'exefs','romfs') {
    Copy-Item -LiteralPath (Join-Path $source $folder) -Destination $stage -Recurse
}
$outputFile = Join-Path $stage $relative
[IO.File]::WriteAllBytes($outputFile, [Text.Encoding]::ASCII.GetBytes($expected))
if ([IO.File]::ReadAllText($outputFile) -cne $expected) { throw 'Command line verification failed.' }
[IO.Directory]::Move($stage,$dest)
Write-Output "Trial dump ready: $dest"
