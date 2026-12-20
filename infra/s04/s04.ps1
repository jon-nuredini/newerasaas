param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Start', 'Stop', 'Status', 'Prepare')]
    [string]$Action
)

$ErrorActionPreference = 'Stop'
$dockerCommand = Get-Command docker -ErrorAction SilentlyContinue
if ($dockerCommand) {
    $docker = $dockerCommand.Source
} else {
    $docker = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin\docker.exe'
}
if (-not (Test-Path -LiteralPath $docker)) { throw 'Docker Desktop is required.' }
$endpoint = & $docker context inspect desktop-linux --format '{{.Endpoints.docker.Host}}'
if ($LASTEXITCODE -ne 0 -or $endpoint -ne 'npipe:////./pipe/dockerDesktopLinuxEngine') {
    throw 'The local Docker Desktop Linux context is required.'
}

$secretDirectory = Join-Path $env:LOCALAPPDATA 'NewEraSaaS\S04'
$adminFile = Join-Path $secretDirectory 'postgres-password.txt'
$migrationFile = Join-Path $secretDirectory 'migration-password.txt'
$applicationFile = Join-Path $secretDirectory 'application-password.txt'
$repositoryRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..')).TrimEnd('\') + '\'

function New-SecretDirectory {
    if (-not (Test-Path -LiteralPath $secretDirectory)) {
        New-Item -ItemType Directory -Path $secretDirectory | Out-Null
    }
    $directoryItem = Get-Item -LiteralPath $secretDirectory -Force
    if ($directoryItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
        throw 'The S04 secret directory cannot be a reparse point.'
    }
    $userSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
    & icacls $secretDirectory /reset | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Could not reset the S04 secret directory access rules.' }
    & icacls $secretDirectory /inheritance:r | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Could not disable inherited access to the S04 secret directory.' }
    & icacls $secretDirectory /grant:r "*$($userSid.Value):(OI)(CI)F" '*S-1-5-18:(OI)(CI)F' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Could not grant the current user and SYSTEM access to S04 secrets.' }

    $security = Get-Acl -LiteralPath $secretDirectory
    if (-not $security.AreAccessRulesProtected) { throw 'The S04 secret directory still inherits access rules.' }
    $allowedSids = @($userSid.Value, 'S-1-5-18')
    $observedSids = @()
    foreach ($rule in @($security.Access)) {
        $ruleSid = $rule.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value
        if ($ruleSid -notin $allowedSids -or $rule.AccessControlType -ne 'Allow') {
            throw 'The S04 secret directory has an unexpected access rule.'
        }
        $observedSids += $ruleSid
    }
    foreach ($sid in $allowedSids) {
        if ($sid -notin $observedSids) { throw 'The S04 secret directory is missing an expected access rule.' }
    }
}

function Set-SecretFileAcl([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
        throw "S04 credential files cannot be reparse points: $([IO.Path]::GetFileName($Path))"
    }
    & icacls $Path /reset | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Could not restrict an S04 credential file to its parent secret directory.' }
    $security = Get-Acl -LiteralPath $Path
    $userSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
    $systemSid = [System.Security.Principal.SecurityIdentifier]::new('S-1-5-18')
    $allowedSids = @($userSid.Value, $systemSid.Value)
    $observedSids = @()
    foreach ($rule in @($security.Access)) {
        $ruleSid = $rule.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value
        if ($ruleSid -notin $allowedSids -or $rule.AccessControlType -ne 'Allow') {
            throw 'An S04 credential file has an unexpected access rule.'
        }
        $observedSids += $ruleSid
    }
    foreach ($sid in $allowedSids) {
        if ($sid -notin $observedSids) { throw 'An S04 credential file is missing an expected access rule.' }
    }
}

function New-SecretFile([string]$Path, [string]$VolumeName) {
    $absolutePath = [System.IO.Path]::GetFullPath($Path)
    if ($absolutePath.StartsWith($repositoryRoot, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'S04 secrets must remain outside the repository.'
    }
    if (Test-Path -LiteralPath $Path) {
        Set-SecretFileAcl $Path
        return
    }
    $existingVolume = & $docker --context desktop-linux volume ls --filter "name=$VolumeName" --format '{{.Name}}'
    if ($LASTEXITCODE -ne 0) { throw 'Could not check the S04 volume.' }
    if ($existingVolume -contains $VolumeName) {
        throw "The S04 volume exists. Recover the matching credential for $([IO.Path]::GetFileName($Path)) before proceeding."
    }
    New-SecretDirectory
    $bytes = [byte[]]::new(32)
    $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $random.GetBytes($bytes) } finally { $random.Dispose() }
    $password = [BitConverter]::ToString($bytes).Replace('-', '')
    $stream = [System.IO.File]::Open($Path, 'CreateNew', 'Write', 'None')
    try {
        $writer = [System.IO.StreamWriter]::new($stream, [System.Text.UTF8Encoding]::new($false))
        try { $writer.Write($password) } finally { $writer.Dispose() }
    } finally {
        $stream.Dispose()
        $password = $null
        [Array]::Clear($bytes, 0, $bytes.Length)
    }
    Set-SecretFileAcl $Path
}

if ($Action -in @('Start', 'Prepare')) {
    New-SecretFile $adminFile 'newerasaas_s04_demo_pgdata'
    if ($Action -eq 'Prepare') {
        New-SecretFile $migrationFile 'newerasaas_s04_demo_pgdata'
        New-SecretFile $applicationFile 'newerasaas_s04_demo_pgdata'
    }
}
if ($Action -in @('Stop', 'Status') -and -not (Test-Path -LiteralPath $adminFile)) {
    throw 'The S04 administrator password file does not exist.'
}

$previousSecretPath = $env:S04_PASSWORD_FILE
$previousPath = $env:PATH
try {
    $env:PATH = "$(Split-Path -Parent $docker);$previousPath"
    $env:S04_PASSWORD_FILE = $adminFile.Replace('\', '/')
    $compose = Join-Path $PSScriptRoot 'compose.yaml'
    switch ($Action) {
        'Start'   { & $docker --context desktop-linux compose -f $compose up -d --wait --wait-timeout 120 }
        'Stop'    { & $docker --context desktop-linux compose -f $compose stop }
        'Status'  { & $docker --context desktop-linux compose -f $compose ps }
        'Prepare' { & $docker --context desktop-linux compose -f $compose up -d --wait --wait-timeout 120 }
    }
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed with exit code $LASTEXITCODE." }
} finally {
    $env:S04_PASSWORD_FILE = $previousSecretPath
    $env:PATH = $previousPath
}
