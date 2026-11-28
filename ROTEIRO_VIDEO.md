# Roteiro do vídeo — Atividade 04 (Message Broker)

**Duração alvo:** 10 min 30 s a 11 min. O enunciado exige **de 10 a 15 min**; não fique abaixo de 10.
**Quem fala:** Felipe faz só a abertura (~30 s). **Gabriel** apresenta e opera a tela em todo o resto.

Em cada bloco:
- **FALA** é a ideia a dizer, em frases curtas. Não precisa ler palavra por palavra; pode falar do seu jeito.
- **TELA** é o que o Gabriel faz ou mostra enquanto fala.

> **Se o ensaio der menos de 10 min:** fale com mais calma, espere o painel atualizar com tranquilidade
> e passe um pouco mais de tempo mostrando o código no VS Code. Isso resolve sem precisar de mais texto.

---

## Antes de gravar (checklist do Gabriel)

### Se for gravar no seu computador (primeira vez)
1. Instalar o **Python 3.10+** (python.org; marcar "Add python.exe to PATH") e o **Docker Desktop**. Abrir o Docker Desktop e esperar ele ficar verde.
2. Extrair o `Atividade04_MessageBroker_projeto.zip`, abrir a pasta `loja-eda-rabbitmq` no VS Code e, no terminal do VS Code, rodar:
   ```powershell
   docker compose up -d
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

### Toda vez, uns 5 minutos antes de gravar
1. Docker Desktop aberto e o RabbitMQ ligado: `docker compose up -d`.
2. Fechar terminais de testes anteriores. Depois abrir os 5 processos, um em cada janela:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\abrir_terminais.ps1
   ```
3. Esvaziar as filas, para os números começarem em zero:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\limpar_filas.ps1
   ```
4. **Organizar a tela:**
   - **Navegador:** aba 1 com a loja em http://localhost:5000; aba 2 com o painel em http://localhost:15672, entrando com `guest` / `guest`.
   - **Janelas dos terminais:** as 5 lado a lado na metade de baixo da tela. Cada uma tem o nome no título.
   - **VS Code:** com o projeto aberto.
   - Aumentar a fonte dos terminais (**Ctrl + rolar o mouse**).
5. **Diagrama:** deixar aberto o `Atividade04_Relatorio_Tecnico.pdf` na página 1.
6. **Programa de gravação:**
   - **OBS Studio** (grátis), com a fonte "Captura de tela" e o microfone;
   - ou a **Ferramenta de Captura** do Windows (**Win+Shift+R**), ligando o microfone.
   - A Xbox Game Bar **não** serve, porque grava uma janela só.
7. **Fazer um ensaio completo uma vez.** Depois: fechar as janelas, rodar `abrir_terminais` e `limpar_filas` de novo. Isso também zera a lista "Meus pedidos".

**Dica:** o painel do RabbitMQ atualiza a cada **5 segundos**. Depois de cada ação, espere antes de apontar o número.

---

## Bloco 0 — Abertura (Felipe) · 0:00 – 0:30

**FALA (Felipe):**
> Olá, professor. Sou o Felipe Massaki Kimura, RA 2401942, e faço este trabalho com o Gabriel Carlos Alexandre de Almeida, RA 2403736.
> Nosso domínio é uma loja on-line. Quando o cliente compra, a API não espera os serviços: ela publica um evento no RabbitMQ e responde na hora.
> O Gabriel vai mostrar a arquitetura e os testes.

**TELA:** a loja aberta, ou o diagrama (página 1 do relatório).

---

## Bloco 1 — Arquitetura (Gabriel) · 0:30 – 2:15

**FALA:**
> A loja é uma página web. A API é em Python com Flask. São quatro serviços trabalhadores, também em Python, e o RabbitMQ roda no Docker.
> A API publica o evento `pedido.criado` na exchange `loja.eventos`, do tipo topic. A exchange olha a routing key e entrega o mesmo evento a pagamentos, estoque e notificações. Uma quarta cópia vai para a fila de acompanhamento da API. Cada fila tem o seu serviço, e um não sabe que o outro existe.
> Cada serviço publica o seu resultado de volta na exchange. O pagamento publica `pagamento.aprovado`, o estoque confirma a reserva e, com as duas confirmações do mesmo pedido, a expedição publica `pedido.enviado`. Isso é a coreografia.
> As cinco filas de trabalho têm uma Dead Letter Exchange: toda mensagem rejeitada vai para a Dead Letter Queue, a `q.dlq`, em vez de voltar para a fila.

**TELA:** o diagrama. Apontar na ordem: API → `loja.eventos` → as 3 filas → a seta azul tracejada (coreografia) → `loja.dlx` → `q.dlq`.

**FALA:**
> No código, tudo isso é declarado aqui: filas duráveis, com dead letter, e mensagens persistentes.

**TELA:** VS Code → `shared/topologia.py`. Mostrar:
- o dicionário `FILAS`;
- `durable=True` e `x-dead-letter-exchange`;
- `delivery_mode` Persistent na função `publicar`.

**FALA:**
> E no painel aparece a mesma estrutura: as exchanges, os bindings e as seis filas.

**TELA:** painel → **Exchanges** → clicar em `loja.eventos` → abrir **Bindings** → **Queues and Streams** (as seis duráveis; as cinco de trabalho com DLX).

---

## Bloco 2 — Fluxo normal e coreografia (Gabriel) · 2:15 – 4:15

**FALA:**
> Vou fazer uma compra: um monitor e um headset.

**TELA:** loja → Monitor = 1, Headset = 1 → digitar um nome → **Finalizar compra**.

**FALA:**
> A tela mostra quanto tempo levou para a API responder: "Pedido Recebido, Em Processamento". A API já recebeu a confirmação do broker e os serviços continuam trabalhando.

**TELA:** apontar a caixa verde com o tempo em ms.

**FALA:**
> Nos terminais: estoque, pagamento e notificação recebem o mesmo evento. O pagamento aprova e o estoque confirma a reserva. A expedição recebe os dois eventos e envia. E na loja o status chega em "Enviado".

**TELA:**
- terminais na ordem API → stock → payment → shipping → notification, apontando `recebeu`, `publicou ->` e `ACK ok`;
- depois a loja, com o pedido "Enviado" e a cadeia de eventos.

**FALA:**
> O serviço só confirma a mensagem, com o `basic_ack`, depois de terminar o trabalho. Não usamos `auto_ack`. Assim, se o serviço cair no meio do trabalho, a mensagem não confirmada volta para a fila e outro pode processar.

**TELA:** VS Code → `shared/worker.py`. Mostrar:
- o `basic_ack` logo depois de `self.processar(evento)`;
- o `auto_ack=False`.

---

## Bloco 3 — Teste de caos: queda de serviço (Gabriel) · 4:15 – 6:30

**FALA:**
> Agora vou derrubar o serviço de pagamento.

**TELA:** janela **payment 1** → **Ctrl+C**.

**FALA:**
> Mesmo assim a loja continua aceitando pedidos, porque a API não depende do pagamento: ela só depende do broker. Vou fazer três.

**TELA:** loja → **3 compras** seguidas.

**FALA:**
> No painel, as três mensagens estão retidas na fila de pagamentos, em Ready, com zero consumidores. Como a fila é durável e as mensagens são persistentes, elas ficam guardadas mesmo se o broker reiniciar.

**TELA:** painel → **Queues and Streams** → esperar 5 s → apontar `q.pagamentos` com **Ready = 3**.

**FALA:**
> Vou religar.

**TELA:** janela do payment → rodar `.\.venv\Scripts\python workers\payment_service.py`.

**FALA:**
> Ele consumiu as três mensagens sozinho, e os pedidos chegaram em "Enviado". Nada se perdeu.

**TELA:**
- o terminal do payment processando;
- o painel com `q.pagamentos` Ready = 0 (esperar 5 s);
- a loja com os 3 "Enviado".

---

## Bloco 4 — Isolamento de falhas com a DLQ (Gabriel) · 6:30 – 8:30

**FALA:**
> O limite do cartão é cinco mil reais. Vou comprar o notebook, de sete mil quatrocentos e noventa e nove reais.

**TELA:** loja → zerar os outros itens → Notebook Gamer = 1 → **Finalizar compra**.

**FALA:**
> O pagamento recusou e rejeitou a mensagem com `requeue=False`, para não entrar em loop. O estoque devolveu o notebook e o cliente foi avisado.

**TELA:**
- terminal **payment** (linha vermelha `NACK`);
- **stock** (`devolveu 1x notebook`);
- loja ("Pagamento recusado").

**FALA:**
> Este botão simula um pedido com dados inválidos.

**TELA:** loja → **Enviar pedido corrompido (DLQ)** → terminais do payment e do stock com NACK em vermelho.

**FALA:**
> As rejeitadas estão na `q.dlq`: o pedido recusado e o corrompido, que foi rejeitado por dois serviços. A mensagem mostra a fila de origem, o motivo "rejected" e count 1, ou seja, foi rejeitada uma vez só. O erro fica isolado e as outras filas continuam andando.

**TELA:** painel → `q.dlq` com Ready = 3 → clicar em `q.dlq` → **Get messages** → Messages = 3 → **Get Message(s)** → apontar `x-death`: `queue`, `reason: rejected`, `count: 1`.

---

## Bloco 5 — Escalabilidade horizontal (Gabriel) · 8:30 – 10:00

**FALA:**
> Agora vou subir uma segunda instância do pagamento, na mesma fila.

**TELA:** no terminal do VS Code:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\abrir_terminais.ps1 -SegundoPayment
```
Colocar **payment 1** e **payment 2** lado a lado.

**FALA:**
> O painel mostra dois consumidores. Os dois estão com prefetch 1: cada um pega uma mensagem por vez, então o RabbitMQ divide o trabalho entre eles. Isso se chama competing consumers.

**TELA:** painel → `q.pagamentos` → seção **Consumers** (2 linhas, Prefetch count = 1).

**FALA:**
> Agora uma rajada de dez pedidos.

**TELA:** loja → **Rajada de 10 pedidos**.

**FALA:**
> Na coluna “Pago por”, vamos contar quantos dos dez pedidos cada instância recebeu. Os dois identificadores mostram que as réplicas dividiram a carga.

**TELA:** os terminais payment 1 e payment 2 lado a lado → loja, coluna **Pago por**.

---

## Bloco 6 — Conclusão (Gabriel) · 10:00 – 11:00

**FALA:**
> Comparando com chamadas síncronas: se a API chamasse cada serviço diretamente, o cliente esperaria uns cinco segundos pela soma de todas as etapas, e se o pagamento estivesse fora do ar, a compra falharia.
> Com o broker, o cliente recebe a resposta assim que o broker confirma o evento. Os pedidos que fizemos durante a queda ficaram na fila, os erros ficam isolados na DLQ e escalar é só subir mais uma instância.
> O custo é a consistência eventual: o pedido fica alguns segundos "em processamento", e é preciso cuidar de reconexão e de mensagens reentregues. Obrigado, professor.

**TELA:** a loja com a lista de pedidos, ou o diagrama.

---

## Se algo der errado durante a gravação

| Problema | O que fazer |
|---|---|
| O número no painel não mudou | Esperar 5 s; o painel atualiza sozinho (ou F5) |
| A loja não abre | Ver se a janela "API (Flask)" está aberta e sem erro; rodar `abrir_terminais` de novo |
| Os pedidos ficam "Em processamento" para sempre | Algum worker está fechado: olhar as 5 janelas |
| "Broker indisponível" na loja | O Docker Desktop está fechado ou o RabbitMQ parou: `docker compose up -d` |
| O vídeo ficou com menos de 10 min | Regravar mais devagar, mostrando mais o código (ver a dica no topo) |
| O arquivo ficou grande demais para o AVA | Subir no Google Drive (link aberto) ou no YouTube como "não listado" e entregar um documento com o link |
