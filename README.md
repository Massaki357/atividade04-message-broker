# Loja Anchieta — Arquitetura Orientada a Eventos com RabbitMQ

Atividade 04 – Message Broker · Grupo Anchieta · Prof. Clayton Valdo

Loja on-line em que finalizar a compra **não chama** os serviços internos diretamente.
A API valida o pedido, publica o evento `pedido.criado` no RabbitMQ e responde na hora
(HTTP 202 "Pedido Recebido / Em Processamento"). Pagamento, estoque, expedição e
notificação são processos separados que reagem aos eventos (coreografia).

## Estrutura

```
frontend/   index.html — página da loja (carrinho, testes da apresentação, lista de pedidos)
api/        app.py — API Gateway em Flask (produtor de eventos + acompanhamento de status)
workers/    payment_service.py, stock_service.py, shipping_service.py, notification_service.py
shared/     topologia.py — exchanges, filas e bindings; worker.py — laço de consumo comum
scripts/    abrir_terminais.ps1, limpar_filas.ps1 — atalhos para a demonstração no Windows
requirements.txt   dependências Python (flask, pika)
docker-compose.yml RabbitMQ 3.13 com o painel de gerenciamento
```

## Arquitetura

```mermaid
flowchart LR
    U[Navegador] -- POST /api/pedidos --> API[API Flask]
    API -- pedido.criado --> EX{{loja.eventos<br/>topic}}
    EX -- pedido.criado --> QP[q.pagamentos] --> PAY[payment_service]
    EX -- pedido.criado<br/>pagamento.recusado --> QE[q.estoque] --> STK[stock_service]
    EX -- pedido.* pagamento.* estoque.* --> QN[q.notificacoes] --> NOT[notification_service]
    EX -- pagamento.aprovado e estoque.reservado --> QX[q.expedicao] --> SHP[shipping_service]
    EX -- "#" --> QS[q.status-api] --> API
    PAY -- pagamento.aprovado / recusado --> EX
    STK -- estoque.reservado / liberado / insuficiente --> EX
    SHP -- pedido.enviado --> EX
    QP & QE & QN & QX & QS -. nack requeue=False .-> DLX{{loja.dlx<br/>fanout}} --> DLQ[q.dlq]
```

| Fila | Routing keys (exchange `loja.eventos`) | Consumidor | Publica |
|---|---|---|---|
| `q.pagamentos` | `pedido.criado` | `payment_service.py` | `pagamento.aprovado` ou `pagamento.recusado` |
| `q.estoque` | `pedido.criado`, `pagamento.recusado` | `stock_service.py` | `estoque.reservado` / `estoque.liberado` / `estoque.insuficiente` |
| `q.notificacoes` | `pedido.*`, `pagamento.*`, `estoque.*` | `notification_service.py` | — |
| `q.expedicao` | `pagamento.aprovado`, `estoque.reservado` | `shipping_service.py` | `pedido.enviado` |
| `q.status-api` | `#` | a própria API (status na tela) | — |
| `q.dlq` | via `loja.dlx` (fanout) | nenhum — inspeção no painel | — |

Regras de confiabilidade:
- exchanges e filas **duráveis**; mensagens com `delivery_mode=2` (persistentes); a API usa *publisher confirms*;
- consumo com `auto_ack=False`: `basic_ack` só depois da regra de negócio;
- erro de negócio (pagamento acima de R$ 5.000) ou payload inválido → `basic_nack(requeue=False)` → `loja.dlx` → `q.dlq`;
- `prefetch_count=1`: várias instâncias do mesmo worker dividem a fila (competing consumers).

## Como executar (Windows)

Pré-requisitos: Python 3.10+ e Docker Desktop (ou uma instância no CloudAMQP).

**1. Subir o RabbitMQ** (na pasta do projeto):

```powershell
docker compose up -d
```

Painel: http://localhost:15672 — usuário `guest`, senha `guest`.

> **CloudAMQP em vez de Docker:** não precisa do passo 1. Copie a URL AMQP da instância e,
> em **cada** terminal antes de rodar os comandos abaixo, execute
> `$env:AMQP_URL = 'amqps://usuario:senha@host/vhost'`.

**2. Ambiente Python** (uma vez só):

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

**3. Um terminal para cada processo** (todos na pasta do projeto):

```powershell
.venv\Scripts\python api/app.py
```
```powershell
.venv\Scripts\python workers/payment_service.py
```
```powershell
.venv\Scripts\python workers/stock_service.py
```
```powershell
.venv\Scripts\python workers/shipping_service.py
```
```powershell
.venv\Scripts\python workers/notification_service.py
```

**Um clique (Windows):** depois dos passos 1 e 2 feitos uma vez, `INICIAR_APRESENTACAO.bat` liga o Docker e o RabbitMQ,
fecha janelas antigas, esvazia as filas, abre os 5 processos, a loja, o painel e o roteiro.
`INICIAR_SEGUNDO_PAYMENT.bat` abre a 2ª instância do payment. Para instalar tudo num computador novo
com o Claude Code ou o Codex, use o prompt de `PROMPT_INSTALACAO.md`.

**Atalho (Windows):** em vez de abrir os 5 terminais à mão, o script abaixo abre uma janela para cada processo.
`-SegundoPayment` abre mais uma instância do payment, e `limpar_filas.ps1` esvazia as filas:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\abrir_terminais.ps1
```
```powershell
powershell -ExecutionPolicy Bypass -File scripts\abrir_terminais.ps1 -SegundoPayment
```
```powershell
powershell -ExecutionPolicy Bypass -File scripts\limpar_filas.ps1
```

**4. Abrir a loja:** http://localhost:5000

Em Linux/macOS, troque `.venv\Scripts\python` por `.venv/bin/python`.

### Variáveis opcionais

| Variável | Padrão | Uso |
|---|---|---|
| `AMQP_URL` | `amqp://guest:guest@localhost:5672/%2F` | endereço do broker (CloudAMQP, outro host) |
| `LIMITE_CARTAO` | `5000` | acima disso o pagamento é recusado e vai para a DLQ |
| `TEMPO_PROCESSAMENTO` | 2 s (payment), 1 s (stock, shipping), 0,3 s (notification) | tempo simulado de trabalho de cada worker |
| `PORT` | `5000` | porta da API |

## Roteiro de demonstração

1. **Fluxo normal:** colocar itens no carrinho e clicar em **Finalizar compra**. A resposta aparece em ~100 ms
   e a lista "Meus pedidos" mostra o status mudando sozinho até "Enviado"; cada terminal mostra sua parte.
2. **Queda de serviço:** `Ctrl+C` no terminal do payment, fazer 2 ou 3 pedidos, ver em
   *Queues and Streams* a fila `q.pagamentos` com mensagens **Ready**; rodar o payment de novo e ver tudo processado.
   (O painel atualiza a cada 5 s.)
3. **DLQ:** comprar o **Notebook Gamer** (R$ 7.499, acima do limite) ou clicar em **Enviar pedido corrompido (DLQ)**.
   A mensagem aparece em `q.dlq`; em *Get messages* o cabeçalho `x-death` mostra a fila de origem e o motivo `rejected`.
4. **Escalabilidade:** abrir um **segundo** terminal com `workers/payment_service.py`, clicar em
   **Rajada de 10 pedidos** e ver os pedidos divididos entre os dois terminais (coluna "Pago por" na loja).

Para recomeçar com as filas vazias: em cada fila do painel, *Purge Messages*.

## Endpoints da API

| Método | Rota | Descrição |
|---|---|---|
| GET | `/` | página da loja |
| GET | `/api/produtos` | catálogo (o preço vem do servidor) |
| POST | `/api/pedidos` | `{"cliente": "...", "itens": [{"produto": "teclado", "quantidade": 1}]}` → 202 / 400 / 503 |
| GET | `/api/pedidos` | pedidos desta execução da API, com status e eventos |
| POST | `/api/teste/pedido-corrompido` | publica um `pedido.criado` inválido (só para demonstrar a DLQ) |

Observação: os pedidos e o estoque ficam em memória na API e no serviço de estoque. A expedição registra as confirmações por pedido em `expedicao.sqlite3`, criado automaticamente; o foco do trabalho é a mensageria.
