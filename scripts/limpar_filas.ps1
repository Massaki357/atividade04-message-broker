# Esvazia todas as filas do projeto no RabbitMQ local (para começar a gravação do zero).
# Uso:  powershell -ExecutionPolicy Bypass -File scripts\limpar_filas.ps1
# Obs.: usa o usuário padrão guest/guest do RabbitMQ local em Docker.

$par = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes('guest:guest'))
$filas = 'q.pagamentos', 'q.estoque', 'q.notificacoes', 'q.expedicao', 'q.status-api', 'q.dlq'
foreach ($f in $filas) {
    try {
        Invoke-RestMethod -Method Delete -Uri "http://localhost:15672/api/queues/%2F/$f/contents" -Headers @{ Authorization = "Basic $par" } | Out-Null
        Write-Host "limpa: $f"
    } catch {
        Write-Host "não foi possível limpar $f (a fila existe? o RabbitMQ está ligado?)"
    }
}
