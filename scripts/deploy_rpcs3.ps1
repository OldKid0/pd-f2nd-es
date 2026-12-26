<#
.SYNOPSIS
    Despliega data.psarc traducido en la instalación de Project DIVA F 2nd
    (BLES02029) para RPCS3.

.DESCRIPTION
    Copia un data.psarc parcheado a la carpeta del juego y mantiene respaldos:
        - data.psarc.bak   : original (se crea solo la primera vez)
        - data.psarc.prev  : versión anterior (si se pasa -BackupPrev)
    Verifica tamaños y SHA-256 al copiar, salvo -SkipHash.
    Se niega a correr si rpcs3.exe está abierto.

    Las rutas sensibles (carpeta del juego y rpcs3.exe) NO están hardcodeadas;
    se pasan por parámetro o variables de entorno:
        -GameDir   / $env:DIVA_GAME_DIR
        -Rpcs3Exe  / $env:DIVA_RPCS3_EXE

.PARAMETER Patch
    Ruta al data.psarc nuevo (default: .\data_v4.psarc).

.PARAMETER GameDir
    Carpeta USRDIR del juego. Ej:
    'F:\R ps3\...\PS3_GAME\USRDIR'.

.PARAMETER Rpcs3Exe
    Ruta a rpcs3.exe. Solo necesario si se pasa -Launch.

.PARAMETER Restore
    Restaura data.psarc desde data.psarc.bak en vez de instalar.

.PARAMETER BackupPrev
    Antes de instalar, copia el data.psarc actual a data.psarc.prev.

.PARAMETER Launch
    Lanza RPCS3 con EBOOT.BIN al terminar.

.PARAMETER SkipHash
    Omite SHA-256 al copiar (más rápido, menos seguro).

.PARAMETER ExpectedOrigSize
    Tamaño esperado del data.psarc original (BLES02029 = 2929729920).
    Solo se usa para avisar si data.psarc.bak no parece original.

.EXAMPLE
    .\deploy_rpcs3.ps1 -Patch .\data_v4.psarc -BackupPrev -Launch

.EXAMPLE
    .\deploy_rpcs3.ps1 -Restore
#>
param(
    [string]$Patch = ".\data_v4.psarc",
    [string]$GameDir = $env:DIVA_GAME_DIR,
    [string]$Rpcs3Exe = $env:DIVA_RPCS3_EXE,
    [switch]$Restore,
    [switch]$BackupPrev,
    [switch]$Launch,
    [switch]$SkipHash,
    [long]$ExpectedOrigSize = 2929729920
)

$ErrorActionPreference = "Stop"

if (-not $GameDir) {
    throw "Falta -GameDir o la variable de entorno DIVA_GAME_DIR. Ejemplo: -GameDir 'D:\ruta\PS3_GAME\USRDIR'"
}
if (-not (Test-Path -LiteralPath $GameDir)) {
    throw "No existe GameDir: $GameDir"
}

$Target = Join-Path $GameDir "rom\data.psarc"
$BackupOrig = Join-Path $GameDir "rom\data.psarc.bak"
$BackupPrevPath = Join-Path $GameDir "rom\data.psarc.prev"
$Eboot = Join-Path $GameDir "EBOOT.BIN"

function Assert-Rpcs3Closed {
    # RPCS3 tiene data.psarc mapeado mientras corre; copiar encima corrompe
    # la sesión o deja el archivo en un estado inconsistente.
    $proc = Get-Process -Name "rpcs3" -ErrorAction SilentlyContinue
    if ($proc) {
        throw "RPCS3 esta abierto (PID: $($proc.Id -join ', ')). Cierralo antes de tocar data.psarc."
    }
}

function Copy-Verified {
    # Copia y verifica tamaño + SHA-256 (salvo -SkipHash). Si algo no cuadra,
    # lanza excepción sin dejar el destino a medias.
    param([string]$Src, [string]$Dst)
    $srcItem = Get-Item -LiteralPath $Src
    if (-not $SkipHash) {
        Write-Host "Calculando SHA-256 origen..."
        $srcHash = (Get-FileHash -LiteralPath $Src -Algorithm SHA256).Hash
    }
    Write-Host "Copiando $($srcItem.Length) bytes -> $Dst"
    Copy-Item -LiteralPath $Src -Destination $Dst -Force
    $dstItem = Get-Item -LiteralPath $Dst
    if ($dstItem.Length -ne $srcItem.Length) {
        throw "Tamano no coincide tras copiar: origen=$($srcItem.Length), destino=$($dstItem.Length)"
    }
    if (-not $SkipHash) {
        Write-Host "Verificando SHA-256 destino..."
        $dstHash = (Get-FileHash -LiteralPath $Dst -Algorithm SHA256).Hash
        if ($srcHash -ne $dstHash) {
            throw "SHA-256 no coincide tras copiar! origen=$srcHash destino=$dstHash"
        }
        Write-Host "OK SHA-256: $dstHash"
    } else {
        Write-Host "OK tamano: $($dstItem.Length) bytes (hash omitido)"
    }
}

if (-not (Test-Path -LiteralPath $Target)) {
    throw "No se encontro data.psarc destino en: $Target"
}

Assert-Rpcs3Closed

if ($Restore) {
    # Modo restore: solo vuelve al .bak. No toca .prev.
    if (-not (Test-Path -LiteralPath $BackupOrig)) {
        throw "No existe backup original en: $BackupOrig"
    }
    $bakSize = (Get-Item -LiteralPath $BackupOrig).Length
    if ($bakSize -ne $ExpectedOrigSize) {
        Write-Warning "Ojo: data.psarc.bak mide $bakSize bytes (esperado original: $ExpectedOrigSize)."
    }
    Copy-Verified -Src $BackupOrig -Dst $Target
    Write-Host "Restaurado data.psarc original."
} else {
    # Modo deploy: instala $Patch, crea .bak si no existe, y opcionalmente .prev.
    if (-not (Test-Path -LiteralPath $Patch)) {
        throw "No se encontro el parche: $Patch"
    }
    $patchFull = (Resolve-Path -LiteralPath $Patch).Path

    if (-not (Test-Path -LiteralPath $BackupOrig)) {
        Write-Host "No existia data.psarc.bak; creando respaldo del data.psarc actual..."
        Copy-Verified -Src $Target -Dst $BackupOrig
    } else {
        $bakSize = (Get-Item -LiteralPath $BackupOrig).Length
        if ($bakSize -ne $ExpectedOrigSize) {
            Write-Warning "data.psarc.bak ya existe pero mide $bakSize bytes (esperado: $ExpectedOrigSize). No se sobreescribio."
        } else {
            Write-Host "Backup original intacto: $BackupOrig ($bakSize bytes)"
        }
    }

    if ($BackupPrev) {
        Write-Host "Guardando copia del data.psarc activo en data.psarc.prev..."
        Copy-Verified -Src $Target -Dst $BackupPrevPath
    }

    Copy-Verified -Src $patchFull -Dst $Target
    Write-Host "Instalado parche: $patchFull"
}

if ($Launch) {
    if (-not $Rpcs3Exe) {
        throw "Falta -Rpcs3Exe o la variable de entorno DIVA_RPCS3_EXE para -Launch."
    }
    if (-not (Test-Path -LiteralPath $Rpcs3Exe)) {
        throw "No se encontro rpcs3.exe en: $Rpcs3Exe"
    }
    if (-not (Test-Path -LiteralPath $Eboot)) {
        throw "No se encontro EBOOT.BIN en: $Eboot"
    }
    Write-Host "Lanzando BLES02029 en RPCS3..."
    Start-Process -FilePath $Rpcs3Exe -ArgumentList ('"' + $Eboot + '"') -WorkingDirectory (Split-Path -Parent $Rpcs3Exe)
}