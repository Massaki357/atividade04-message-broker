# Abre uma janela de terminal para cada processo da demonstração (API + 4 workers).
# Uso (na pasta do projeto):  powershell -ExecutionPolicy Bypass -File scripts\abrir_terminais.ps1
# Para a parte de escalabilidade, abra o 2º payment com:  ... -File scripts\abrir_terminais.ps1 -SegundoPayment

param([switch]$SegundoPayment)

$raiz = Split-Path $PSScriptRoot -Parent
$python = Join-Path $raiz '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { Write-Host "Ambiente .venv não encontrado. Rode antes: python -m venv .venv  e  .venv\Scripts\python -m pip install -r requirements.txt"; exit 1 }

if ($SegundoPayment) {
    $processos = @(, @('payment 2', 'workers\payment_service.py'))
} else {
    $processos = @(
        @('API (Flask)', 'api\app.py'),
        @('payment 1', 'workers\payment_service.py'),
        @('stock', 'workers\stock_service.py'),
        @('shipping', 'workers\shipping_service.py'),
        @('notification', 'workers\notification_service.py')
    )
}

foreach ($p in $processos) {
    $titulo, $arquivo = $p
    $comando = "`$host.UI.RawUI.WindowTitle = '$titulo'; & '$python' '$(Join-Path $raiz $arquivo)'"
    Start-Process powershell -WorkingDirectory $raiz -ArgumentList '-NoExit', '-Command', $comando
    Start-Sleep -Milliseconds 400
}
Write-Host "Abertas $($processos.Count) janela(s). Loja: http://localhost:5000  | Painel: http://localhost:15672 (guest/guest)"
