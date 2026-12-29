<#
.SYNOPSIS
Deploy the SlabMeUp backend to Google Cloud Run. Re-run it to deploy each update.

.DESCRIPTION
Builds backend/Dockerfile with Cloud Build and runs it on Cloud Run, scaled to
zero when idle. The first run also enables the Google Cloud services it needs and
creates the app's API key as a Secret Manager secret (slabmeup-api-key).

With -Hybrid it also turns on hybrid grading, using an Anthropic API key stored
in the secret anthropic-api-key. If that secret doesn't exist yet, the script
asks for the key without showing it and stores it there.

Needs: the gcloud CLI, signed in (gcloud auth login), and a project with billing.

.EXAMPLE
.\deploy-cloudrun.ps1 -Project my-slabmeup-project

.EXAMPLE
.\deploy-cloudrun.ps1 -Project my-slabmeup-project -Hybrid
#>
param(
    [Parameter(Mandatory = $true)][string]$Project,
    [string]$Region = "us-central1",
    [string]$Service = "slabmeup-backend",
    [int]$MaxInstances = 3,  # caps both cost and how many scans run at once
    [switch]$Hybrid
)

$ErrorActionPreference = "Stop"
$ApiKeySecret = "slabmeup-api-key"
$AnthropicSecret = "anthropic-api-key"

$GcloudCommand = Get-Command gcloud.cmd -ErrorAction SilentlyContinue
if (-not $GcloudCommand) {
    throw "gcloud is not installed. Get it from https://cloud.google.com/sdk/docs/install, then run: gcloud auth login"
}
# gcloud.cmd, not the gcloud.ps1 wrapper: gcloud writes progress to stderr, and inside a
# script Windows PowerShell turns that into a terminating error under "Stop"
$Gcloud = $GcloudCommand.Source

function Invoke-Gcloud {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $Gcloud @args
        $code = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previous
    }
    if ($code -ne 0) { throw "gcloud $($args -join ' ') failed (exit code $code)" }
}

function Test-Secret([string]$Name) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $Gcloud secrets describe $Name --project $Project --format "value(name)" 2>&1 | Out-Null
        return ($LASTEXITCODE -eq 0)
    }
    finally {
        $ErrorActionPreference = $previous
    }
}

function New-SecretFromText([string]$Name, [string]$Value) {
    # Through a temporary file: piping text into gcloud from PowerShell adds a line break to it
    $file = [System.IO.Path]::GetTempFileName()
    try {
        [System.IO.File]::WriteAllText($file, $Value)
        Invoke-Gcloud secrets create $Name --project $Project --replication-policy automatic --data-file $file
    }
    finally {
        Remove-Item $file -Force
    }
}


Write-Host "== Project $Project, region $Region"
Invoke-Gcloud config set project $Project
Invoke-Gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com

Write-Host "== Secrets"
if (-not (Test-Secret $ApiKeySecret)) {
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $key = [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
    New-SecretFromText $ApiKeySecret $key
    Write-Host "Created a new app API key in secret $ApiKeySecret"
}
$secrets = @("SLABMEUP_API_KEY=${ApiKeySecret}:latest")
$grader = "opencv"
if ($Hybrid) {
    if (-not (Test-Secret $AnthropicSecret)) {
        $secure = Read-Host "Anthropic API key for hybrid grading (input hidden)" -AsSecureString
        $plain = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR(
            [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
        if (-not $plain) { throw "No key entered" }
        New-SecretFromText $AnthropicSecret $plain
        $plain = $null
    }
    $secrets += "ANTHROPIC_API_KEY=${AnthropicSecret}:latest"
    $grader = "hybrid"
}

# Cloud Run runs as the project's default compute service account; let it read the secrets
$number = "$(Invoke-Gcloud projects describe $Project --format "value(projectNumber)")".Trim()
$runAs = "serviceAccount:$number-compute@developer.gserviceaccount.com"
foreach ($name in @($ApiKeySecret) + $(if ($Hybrid) { @($AnthropicSecret) } else { @() })) {
    Invoke-Gcloud secrets add-iam-policy-binding $name --project $Project --member $runAs `
        --role roles/secretmanager.secretAccessor --quiet --format none
}

# Builds from source also run as that account, and new projects no longer give it the rights to build
Invoke-Gcloud projects add-iam-policy-binding $Project --member $runAs `
    --role roles/run.builder --condition None --quiet --format none

Write-Host "== Building and deploying (takes a few minutes)"
# --concurrency 1: the image analysis blocks while it runs, so one scan per instance;
#   Cloud Run starts another instance (up to -MaxInstances) for the next one.
# --allow-unauthenticated: the app calls it directly; SLABMEUP_API_KEY guards /api/.
Invoke-Gcloud run deploy $Service `
    --source $PSScriptRoot `
    --region $Region `
    --allow-unauthenticated `
    --memory 1Gi --cpu 1 `
    --concurrency 1 --min-instances 0 --max-instances $MaxInstances `
    --timeout 120 `
    --set-secrets ($secrets -join ",") `
    --set-env-vars "SLABMEUP_GRADER=$grader" `
    --quiet

$url = "$(Invoke-Gcloud run services describe $Service --region $Region --format "value(status.url)")".Trim()
Write-Host "== Checking $url/health"
$health = Invoke-RestMethod "$url/health" -TimeoutSec 60
if ($health.status -ne "healthy") { throw "Health check returned: $($health | ConvertTo-Json -Compress)" }

Write-Host ""
Write-Host "Deployed: $url (grader: $grader)"
Write-Host "Point the app at it in the repo-root .env, then restart Expo:"
Write-Host "  EXPO_PUBLIC_BACKEND_URL=$url"
Write-Host "  EXPO_PUBLIC_API_KEY=<the key; print it with: gcloud secrets versions access latest --secret $ApiKeySecret>"
