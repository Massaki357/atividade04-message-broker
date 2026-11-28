## Capturas da revisão

Os arquivos com prefixo `revisao_` foram capturados diretamente nas janelas dos workers e no painel RabbitMQ durante os testes do ZIP revisado. Estão comentados no relatório. O inventário abaixo documenta o ensaio original.

# Evidências — legendas dos prints (28/11/2026)

Os prints do **painel RabbitMQ Management** e da **loja** são capturas reais das páginas (Edge headless).
Os prints de **terminal** são a saída real de cada serviço, gravada em `logs/` durante os testes e desenhada em forma de janela de terminal.
Na gravação do vídeo, os terminais aparecem ao vivo.

## 1. Fluxo normal e coreografia
| Arquivo | O que mostra |
|---|---|
| `1_painel_exchanges.png` | Exchanges `loja.eventos` (topic) e `loja.dlx` (fanout), as duas duráveis (D) |
| `1_painel_bindings_loja_eventos.png` | Os 8 bindings da `loja.eventos`: `pedido.criado` → pagamentos e estoque; `pagamento.aprovado` → expedição; `pagamento.recusado` → estoque; `pedido.*`, `pagamento.*`, `estoque.*` → notificações; `#` → status da API |
| `1_painel_filas.png` | As 6 filas: todas duráveis (D) e as 5 de trabalho com Dead Letter Exchange (DLX) |
| `1_fluxo_normal_terminais.png` | Um pedido (PED-2E459796, R$ 609,70) passando pelos serviços: a API publica em 103 ms; estoque reserva; pagamento aprova e publica `pagamento.aprovado`; expedição reage e publica `pedido.enviado`; notificação manda um e-mail a cada evento. Todo processamento termina com ACK |
| `1_fluxo_normal_loja.png` | A loja com os pedidos "Enviado" e a cadeia de eventos de cada um |

## 2. Teste de caos — queda de serviço
| Arquivo | O que mostra |
|---|---|
| `2_queda_terminais_payment.png` | Esquerda: o payment recebe PED-6AFD235B e é derrubado antes do ACK (a última linha, "processo encerrado à força", foi escrita pelo script de teste no momento da queda). Direita: a instância religada recebe o mesmo pedido marcado **REENTREGUE** e depois os 3 pedidos feitos durante a queda |
| `2_queda_painel_filas_retidas.png` | Com o payment fora: `q.pagamentos` com **4 mensagens Ready** (1 sem ACK + 3 novas), enquanto as outras filas, com consumidor, ficaram em 0 |
| `2_queda_painel_filas_processadas.png` | Depois de religar: a fila esvaziou, todas as mensagens foram processadas |

## 3. Isolamento de falhas — DLQ
| Arquivo | O que mostra |
|---|---|
| `3_dlq_terminais.png` | Pedido de R$ 7.499 (acima do limite de R$ 5.000): payment publica `pagamento.recusado` e faz `NACK (requeue=False)`; o estoque devolve o notebook (`estoque.liberado`). Pedido corrompido (total "abc", sem itens): NACK no payment e no estoque |
| `3_dlq_painel_filas.png` | `q.dlq` com 3 mensagens Ready |
| `3_dlq_painel_mensagens.png` | O conteúdo da `q.dlq`: cada mensagem tem o cabeçalho `x-death` com a fila de origem (`q.pagamentos` ou `q.estoque`), o motivo `rejected` e `count: 1`, o que prova que não houve loop |

## 4. Escalabilidade horizontal (competing consumers)
| Arquivo | O que mostra |
|---|---|
| `4_escala_painel_2_consumidores.png` | `q.pagamentos` com **2 consumidores**, os dois com "Ack required" e Prefetch count = 1 |
| `4_escala_loja_logo_apos_rajada.png` | Logo depois de clicar em "Rajada de 10 pedidos": 10/10 aceitos, todas as respostas em 436 ms, pedidos ainda "Em processamento" |
| `4_escala_loja_processada.png` | Os 10 pedidos "Enviado"; a coluna "Pago por" alterna `payment#34056` / `payment#11676` |
| `4_escala_terminais_payment.png` | Os dois terminais do payment: 5 pedidos para cada um, ao mesmo tempo. O Terminal 1 começa a contar em 5 porque essa instância já tinha processado 4 pedidos no teste anterior |

## 5. Persistência (Etapa 3)
| Arquivo | O que mostra |
|---|---|
| `5_persistencia_antes_restart.png` | Workers desligados, 2 pedidos: 2 Ready em pagamentos, estoque e notificações (+ 3 na DLQ) |
| `5_persistencia_depois_restart.png` | Depois de `docker restart loja-rabbitmq`: as mesmas mensagens continuam lá (filas duráveis + `delivery_mode=2`) |
