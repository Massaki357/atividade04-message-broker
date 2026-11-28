# Deixa tudo pronto para apresentar/gravar, com um clique:
#   liga o RabbitMQ (Docker), fecha janelas antigas, esvazia as filas,
#   abre a API + 4 workers, abre a loja e o painel no navegador e o roteiro em PDF.
# Uso: dar dois cliques em INICIAR_APRESENTACAO.bat (na pasta do projeto)
#   ou: powershell -ExecutionPolicy Bypass -File scripts\iniciar_apresentacao.ps1

$ErrorActionPreference = 'Stop'
$raiz = Split-Path $PSScriptRoot -Parent
Set-Location $raiz

function Passo($texto) { Write-Host "`n>> $texto" -ForegroundColor Cyan }
function Esperar-Url($url, $segundos, $cabecalhos = @{}) {
    $fim = (Get-Date).AddSeconds($segundos)
    while ((Get-Date) -lt $fim) {
        try { Invoke-WebRequest -Uri $url -Headers $cabecalhos -UseBasicParsing -TimeoutSec 3 | Out-Null; return $true } catch { Start-Sleep -Seconds 2 }
    }
    return $false
}

if (-not (Test-Path (Join-Path $raiz '.venv\Scripts\python.exe'))) {
    Write-Host "O ambiente Python (.venv) ainda não foi instalado. Peça ao Claude Code/Codex para rodar a instalação primeiro." -ForegroundColor Red
    Read-Host "Enter para sair"; exit 1
}

Passo "Verificando o Docker Desktop"
$dockerOk = $false
try { docker info *> $null; $dockerOk = ($LASTEXITCODE -eq 0) } catch { }
if (-not $dockerOk) {
    $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    if (Test-Path $exe) { Write-Host "Abrindo o Docker Desktop (pode levar 1 ou 2 minutos)..."; Start-Process $exe }
    $fim = (Get-Date).AddMinutes(3)
    while (-not $dockerOk -and (Get-Date) -lt $fim) {
        Start-Sleep -Seconds 3
        try { docker info *> $null; $dockerOk = ($LASTEXITCODE -eq 0) } catch { }
    }
}
if (-not $dockerOk) {
    Write-Host "O Docker não respondeu. Abra o Docker Desktop, espere ficar verde ('Engine running') e rode este arquivo de novo." -ForegroundColor Red
    Read-Host "Enter para sair"; exit 1
}

Passo "Ligando o RabbitMQ"
docker compose up -d
$auth = @{ Authorization = 'Basic ' + [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes('guest:guest')) }
if (-not (Esperar-Url 'http://localhost:15672/api/overview' 90 $auth)) {
    Write-Host "O RabbitMQ não respondeu em 90 s. Veja o contêiner 'loja-rabbitmq' no Docker Desktop." -ForegroundColor Red
    Read-Host "Enter para sair"; exit 1
}

Passo "Fechando janelas antigas da demonstração (se houver)"
$antigos = Get-CimInstance Win32_Process | Where-Object {
    $_.ProcessId -ne $PID -and $_.CommandLine -and $_.CommandLine -like "*$raiz*" -and (
        ($_.Name -eq 'python.exe') -or ($_.Name -eq 'powershell.exe' -and $_.CommandLine -like '*-NoExit*'))
}
foreach ($p in $antigos) { try { Stop-Process -Id $p.ProcessId -Force } catch { } }
if ($antigos) { Start-Sleep -Seconds 2 }

Passo "Esvaziando as filas"
& (Join-Path $PSScriptRoot 'limpar_filas.ps1')

Passo "Abrindo a API e os 4 serviços (5 janelas)"
& (Join-Path $PSScriptRoot 'abrir_terminais.ps1')
if (-not (Esperar-Url 'http://localhost:5000/api/produtos' 40)) {
    Write-Host "A loja não respondeu. Veja se a janela 'API (Flask)' mostra algum erro." -ForegroundColor Red
    Read-Host "Enter para sair"; exit 1
}

Passo "Abrindo a loja, o painel e o roteiro"
Start-Process 'http://localhost:5000'
Start-Process 'http://localhost:15672'
$roteiro = Join-Path $raiz 'ROTEIRO_VIDEO.pdf'
if (Test-Path $roteiro) { Start-Process $roteiro }

Write-Host "`nTudo pronto!" -ForegroundColor Green
Write-Host "  Loja:   http://localhost:5000"
Write-Host "  Painel: http://localhost:15672  (usuário guest, senha guest)"
Write-Host "  Na parte de escalabilidade, abra o 2º payment com: INICIAR_SEGUNDO_PAYMENT.bat"
Read-Host "`nPode fechar esta janela (Enter)"
