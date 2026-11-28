# Atividade 04 – Message Broker · Plano de trabalho

**Entrega:** AVA · **Prazo:** 28/11/2026 (hoje) · **Formato:** PDF + MP4 + ZIP · **Trabalho em grupo**

## Decisões já tomadas

| Item | Escolha | Por quê |
|---|---|---|
| Domínio | Loja on-line (e-commerce) | É o exemplo do próprio enunciado; o fluxo pedido → pagamento → estoque → notificação encaixa nas 5 etapas |
| Linguagem | Python 3.13 + Flask (API) + pika (workers) | Python já está instalado; o enunciado cita `payment_service.py`, `basic_ack`, `basic_nack` (nomes do pika) |
| Broker | RabbitMQ no Docker (painel em `localhost:15672`) **ou** CloudAMQP | O código lê a URL do broker de uma variável `AMQP_URL`; troca-se um pelo outro sem mexer no código |
| Frontend | Uma página HTML simples servida pela API | O enunciado diz que o design não é avaliado |

## Arquitetura planejada

- **Exchange principal** `loja.eventos` (tipo *topic*, durável)
- **Dead Letter Exchange** `loja.dlx` (tipo *fanout*) → fila `q.dlq`
- **Filas** (todas duráveis e com `x-dead-letter-exchange = loja.dlx`):

| Fila | Routing key(s) | Serviço consumidor | Publica |
|---|---|---|---|
| `q.pagamentos` | `pedido.criado` | `payment_service.py` | `pagamento.aprovado` ou `pagamento.recusado` |
| `q.estoque` | `pedido.criado`, `pagamento.recusado` | `stock_service.py` (reserva; devolve se o pagamento for recusado) | `estoque.reservado` / `estoque.liberado` / `estoque.insuficiente` |
| `q.notificacoes` | `pedido.*`, `pagamento.*`, `estoque.*` | `notification_service.py` | — |
| `q.expedicao` | `pagamento.aprovado`, `estoque.reservado` | `shipping_service.py` | `pedido.enviado` |
| `q.status-api` | `#` (tudo) | a própria API (atualiza o status na tela) | — |
| `q.dlq` | (via `loja.dlx`) | nenhum (só inspeção no painel) | — |

Cadeia de eventos: `pedido.criado` → `estoque.reservado` + `pagamento.aprovado` → `pedido.enviado`;
ou `pedido.criado` → `pagamento.recusado` (+ mensagem na DLQ) → `estoque.liberado`.

Pagamento acima do limite ou payload inválido → `basic_nack(requeue=False)` → mensagem cai na `q.dlq`.

## Etapas

### Etapa 0 — Preparar o ambiente ✅ (28/11)
- [x] Criar as pastas `/frontend`, `/api`, `/workers`
- [x] Criar o ambiente virtual Python (`.venv`) e instalar `flask 3.1.1` e `pika 1.3.2` (`requirements.txt`)
- [x] Subir o RabbitMQ 3.13 no Docker (`docker compose up -d`, contêiner `loja-rabbitmq`)
- [x] Testar a conexão: AMQP em `localhost:5672` ok · painel em http://localhost:15672 (guest/guest) ok

### Etapa 1 — Aplicação web e publicação de eventos (produtor) ✅ (28/11)
- [x] Página da loja (`frontend/index.html`): 5 produtos, quantidade, "Finalizar compra", lista "Meus pedidos"
- [x] API Flask (`api/app.py`) `POST /api/pedidos`: valida (cliente, carrinho, produto, quantidade; preço vem do servidor), publica `pedido.criado` com publisher confirm e responde **HTTP 202** "Pedido Recebido / Em Processamento" em ~100 ms
- [x] Topologia explícita em `shared/topologia.py`, declarada quando a API sobe: exchanges `loja.eventos` (topic) e `loja.dlx` (fanout), 5 filas duráveis com DLX, 7 bindings
- [x] Testado: pedido válido cai em `q.pagamentos`, `q.estoque` e `q.notificacoes` (1 Ready em cada, `delivery_mode=2`); carrinho vazio e produto inexistente recebem HTTP 400 e não vão para o broker
- Como rodar: `.venv\Scripts\python api/app.py` e abrir http://localhost:5000
- Obs.: ficaram 2 pedidos de teste parados nas filas; os workers da Etapa 2 vão consumi-los

### Etapa 2 — Roteamento e coreografia ✅ (28/11)
- [x] Um `pedido.criado` aciona Pagamentos, Estoque e Notificações ao mesmo tempo (exchange topic)
- [x] Encadeamento: Pagamentos publica `pagamento.aprovado/recusado` → com a reserva confirmada e o pagamento aprovado, Expedição publica `pedido.enviado`; Estoque devolve a reserva no `pagamento.recusado` (compensação)
- [x] Base comum dos workers em `shared/worker.py` (ACK manual, NACK→DLQ, prefetch=1, logs coloridos com nome#PID da instância)
- [x] A tela mostra o status mudando sozinho: "Em processamento" → "Enviado" ou "Pagamento recusado", com a lista de eventos
- [x] Testado: pedido de R$ 1.628,90 terminou "Enviado"; pedido de R$ 7.499,00 (acima do limite de R$ 5.000) foi recusado, caiu na `q.dlq` (motivo `rejected`, origem `q.pagamentos`) e o notebook voltou ao estoque
- Como rodar: 1 terminal por serviço — `.venv\Scripts\python workers/payment_service.py` (idem `stock_`, `shipping_`, `notification_`)

### Etapa 3 — Confiabilidade ✅ (28/11)
- [x] Todas as filas com `durable=True` e exchanges duráveis (`shared/topologia.py`)
- [x] Todas as mensagens com `delivery_mode=2` (`pika.DeliveryMode.Persistent`)
- [x] Nenhum `auto_ack=True` no projeto (só `auto_ack=False`); `basic_ack` só depois da regra de negócio
- [x] Testado — reinício do broker: 3 pedidos sem nenhum worker ligado → 9 mensagens Ready → `docker restart loja-rabbitmq` → as 9 continuavam lá e foram processadas depois
- [x] Testado — ACK manual: payment derrubado no meio do processamento → a mensagem sem ACK voltou para Ready e a nova instância a recebeu marcada "REENTREGUE"

### Etapa 4 — Tolerância a falhas e DLQ ✅ (28/11)
- [x] Testado — queda: com o payment fora, 3 pedidos ficaram retidos em `q.pagamentos`; ao religar, os 4 (3 + o reentregue) foram processados e terminaram "Enviado"
- [x] DLX `loja.dlx` + DLQ `q.dlq`; `basic_nack(requeue=False)` em erro de negócio ou payload inválido
- [x] Botão "Enviar pedido corrompido (DLQ)" na página (rota `POST /api/teste/pedido-corrompido`): total "abc" e sem itens
- [x] Testado — DLQ: pedido de R$ 7.499 recusado (origem `q.pagamentos`) + pedido corrompido (rejeitado por `q.pagamentos` e `q.estoque`) = 3 mensagens na `q.dlq`, motivo `rejected`, cada uma 1 vez só (sem loop)
- Dica para o vídeo: o painel atualiza os números a cada ~5 s; esperar um pouco antes de mostrar

### Etapa 5 — Escalabilidade horizontal ✅ (28/11)
- [x] 2 terminais com `payment_service.py` na mesma fila `q.pagamentos` (`prefetch_count=1`) → painel mostra 2 consumidores
- [x] Botão "Rajada de 10 pedidos" na página (10 pedidos ao mesmo tempo) e coluna "Pago por" com a instância (`payment#PID`) que atendeu cada pedido
- [x] Testado pela página: divisão 5 × 5 entre as duas instâncias, os 10 terminaram "Enviado"; a contagem por instância comprova a distribuição da carga
- [x] Melhoria na API: uma thread publicadora única dona da conexão (pika não é thread-safe) → 10 pedidos simultâneos respondidos em 100–425 ms (antes, abrindo conexão por pedido, a rajada levava ~3 s)
- [x] Correção nos workers: se o broker cai no meio do processamento, o worker reconecta sozinho (antes travava com `ChannelWrongStateError`). Testado: broker reiniciado durante a rajada → todos reconectaram, mensagens sem ACK foram reentregues, 10/10 "Enviado"

### Etapa 6 — Testes completos e evidências ✅ (28/11)
- [x] Rodados os 4 cenários do roteiro + persistência no reinício do broker
- [x] 17 prints em `evidencias/` (painel RabbitMQ, loja e terminais) + logs reais em `evidencias/logs/`
- [x] Legenda de cada print em `evidencias/LEGENDAS.md` (base para os "prints comentados" do relatório)
- [x] Melhoria: a lista "Meus pedidos" carrega assim que a página abre
- Filas limpas e tudo desligado ao final, pronto para a gravação

### Etapa 7 — Pacote do projeto (.zip) ✅ (28/11)
- [x] `README.md`: arquitetura (diagrama + tabela de filas), regras de confiabilidade, como rodar (Docker ou CloudAMQP), variáveis, roteiro de demonstração, endpoints
- [x] `requirements.txt` (flask 3.1.1, pika 1.3.2) e `docker-compose.yml`
- [x] `entrega/Atividade04_MessageBroker_projeto.zip` (16 KB): `/frontend`, `/api`, `/workers`, `/shared` + arquivos da raiz, sem `.venv` e sem `__pycache__`
- [x] Testado do zero: ZIP extraído numa pasta vazia, ambiente novo pelo README, pedido terminou "Enviado"
- [x] Ctrl+C nos workers responde na hora (espera em fatias de 1 s); testado num terminal real
- Se mudar algum código depois, gerar o ZIP de novo

### Etapa 8 — Relatório técnico (.pdf, máx. 6 páginas) ✅ (28/11)
- [x] `entrega/Atividade04_Relatorio_Tecnico.pdf` — **6 páginas** (fonte editável: `relatorio/relatorio.html`, imagens recortadas em `relatorio/img/`)
- [x] Cabeçalho com os integrantes, domínio e tecnologias
- [x] Diagrama da arquitetura (Figura 1) e tabela de exchanges, filas, routing keys, consumidores e eventos
- [x] 15 prints comentados: fluxo normal, queda, persistência, DLQ (com `x-death`), escalabilidade
- [x] Análise comparativa síncrono × assíncrono (tabela com 8 critérios + custos observados na prática) e conclusão
- Para gerar de novo após mudar o HTML: imprimir com o Edge (`--print-to-pdf`) — ver o histórico desta conversa

### Etapa 9 — Vídeo (.mp4, 10 a 15 min)
- [x] `ROTEIRO_VIDEO.md`: checklist de preparação + 7 blocos (~13 min) com **FALA** e **TELA** — Felipe só na abertura (~45 s); Gabriel apresenta e opera a tela no resto (combinado entre os dois em 28/11)
- [x] Scripts de apoio em `scripts/`: `abrir_terminais.ps1` (5 janelas; `-SegundoPayment` para a 2ª instância) e `limpar_filas.ps1` — testados; README e ZIP atualizados (18 KB, 13 arquivos)
- [ ] Ensaio e gravação com tela (loja, VS Code, terminais, painel do RabbitMQ) — **Gabriel**
- [ ] Se passar do limite do AVA: link do Drive/YouTube não listado em um documento

### Etapa 10 — Entrega no AVA
- [ ] Enviar PDF + MP4 (ou link) + ZIP — **feito pelo grupo**

## Integrantes
- Felipe Massaki Kimura — RA 2401942
- Gabriel Carlos Alexandre de Almeida — RA 2403736
