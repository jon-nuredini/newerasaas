param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Start', 'Stop', 'Status')]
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

$secretDirectory = Join-Path $env:LOCALAPPDATA 'NewEraSaaS\S02'
$secretFile = Join-Path $secretDirectory 'postgres-password.txt'
$repositoryRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..')).TrimEnd('\') + '\'
$absoluteSecretFile = [System.IO.Path]::GetFullPath($secretFile)
if ($absoluteSecretFile.StartsWith($repositoryRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The S02 password file must be outside the repository.'
}
if (-not (Test-Path -LiteralPath $secretFile)) {
    if ($Action -ne 'Start') { throw 'The S02 password file does not exist.' }
    $existingVolume = & $docker --context desktop-linux volume ls --filter 'name=newerasaas_s02_pgdata' --format '{{.Name}}'
    if ($LASTEXITCODE -ne 0) { throw 'Could not check the S02 volume.' }
    if ($existingVolume -contains 'newerasaas_s02_pgdata') {
        throw 'The S02 volume exists. Recover its matching password file before starting.'
    }
    if (-not (Test-Path -LiteralPath $secretDirectory)) {
        New-Item -ItemType Directory -Path $secretDirectory | Out-Null
        $security = [System.Security.AccessControl.DirectorySecurity]::new()
        $security.SetAccessRuleProtection($true, $false)
        $userSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
        $systemSid = [System.Security.Principal.SecurityIdentifier]::new('S-1-5-18')
        foreach ($sid in @($userSid, $systemSid)) {
            $rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
                $sid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
            $security.AddAccessRule($rule)
        }
        Set-Acl -LiteralPath $secretDirectory -AclObject $security
    }
    $bytes = [byte[]]::new(32)
    $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $random.GetBytes($bytes) } finally { $random.Dispose() }
    $password = [BitConverter]::ToString($bytes).Replace('-', '')
    $stream = [System.IO.File]::Open($secretFile, 'CreateNew', 'Write', 'None')
    try {
        $writer = [System.IO.StreamWriter]::new($stream, [System.Text.UTF8Encoding]::new($false))
        try { $writer.Write($password) } finally { $writer.Dispose() }
    } finally {
        $stream.Dispose()
        $password = $null
        [Array]::Clear($bytes, 0, $bytes.Length)
    }
}

$previousSecretPath = $env:S02_PASSWORD_FILE
$previousPath = $env:PATH
try {
    $env:PATH = "$(Split-Path -Parent $docker);$previousPath"
    $env:S02_PASSWORD_FILE = $secretFile.Replace('\', '/')
    $compose = Join-Path $PSScriptRoot 'compose.yaml'
    switch ($Action) {
        'Start'  { & $docker --context desktop-linux compose -f $compose up -d --wait --wait-timeout 120 }
        'Stop'   { & $docker --context desktop-linux compose -f $compose stop }
        'Status' { & $docker --context desktop-linux compose -f $compose ps }
    }
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed with exit code $LASTEXITCODE." }
} finally {
    $env:S02_PASSWORD_FILE = $previousSecretPath
    $env:PATH = $previousPath
}
