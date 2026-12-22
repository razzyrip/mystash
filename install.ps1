# myStash installer for Windows (PowerShell) – no admin rights needed.
#
#   powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/razzyrip/mystash/main/install.ps1 | iex"
#
# Installs `uv` (Python tool manager) if missing, installs myStash with it (uv brings its own Python),
# then starts the guided setup `mystash install`.
#   or from a clone:  git clone https://github.com/razzyrip/mystash; .\mystash\install.ps1
# Environment: MYSTASH_SOURCE – what to install (default: this clone when run from one, else the GitHub repo)
$ErrorActionPreference = 'Stop'
$here = if ($PSScriptRoot) { $PSScriptRoot } else { '' }
if ($env:MYSTASH_SOURCE) { $Source = $env:MYSTASH_SOURCE }
elseif ($here -and (Test-Path (Join-Path $here 'pyproject.toml')) -and
        (Select-String -Quiet -Path (Join-Path $here 'pyproject.toml') -Pattern '^name = "mystash"')) { $Source = $here }
else { $Source = 'git+https://github.com/razzyrip/mystash' }   # -> 'mystash' once published on PyPI

function Say($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    $local = Join-Path $env:USERPROFILE '.local\bin'
    if (-not (Test-Path (Join-Path $local 'uv.exe'))) {
        Say 'Installing uv (Python tool manager, https://docs.astral.sh/uv/)'
        Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
    }
    $env:Path = "$local;$env:Path"
}

Say 'Installing myStash'
uv tool install --reinstall --quiet $Source 2>$null
if ($LASTEXITCODE -ne 0) {
    # Corporate networks often inspect TLS with their own CA – retry with the Windows certificate store.
    $env:UV_SYSTEM_CERTS = '1'; $env:UV_NATIVE_TLS = '1'
    uv tool install --reinstall --quiet $Source
    if ($LASTEXITCODE -ne 0) { throw 'Installing myStash failed (see above).' }
}
uv tool update-shell *> $null
$bin = (uv tool dir --bin).Trim()
$env:Path = "$bin;$env:Path"

& (Join-Path $bin 'mystash.exe') install @args
