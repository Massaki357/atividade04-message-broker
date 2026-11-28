# Prompt de instalação (copiar tudo abaixo da linha e colar no Claude Code ou no Codex)

---

Você vai instalar e deixar pronto para apresentar um trabalho de faculdade no meu computador Windows. Eu não entendo de programação: faça tudo sozinho, fale comigo em português simples e só me peça algo quando for impossível você mesmo fazer (por exemplo, clicar em uma tela de instalação ou reiniciar o computador). Quando precisar de mim, diga exatamente o que clicar.

**Projeto:** https://github.com/Massaki357/atividade04-message-broker (público, não precisa de login).
É uma loja on-line em Python (Flask + pika) que usa o RabbitMQ rodando no Docker.

## O que fazer, em ordem

1. **Conferir o sistema.** Rode `winver` ou `[Environment]::OSVersion` e confirme que é Windows 10 ou 11. Se não for Windows, me avise e adapte os passos (no Mac/Linux use `.venv/bin/python` e rode os comandos do README).

2. **Instalar o que faltar**, verificando antes se já existe (não reinstale o que já está instalado):
   - **Git:** `git --version`. Se faltar: `winget install -e --id Git.Git --accept-package-agreements --accept-source-agreements`
   - **Python 3.10 ou mais novo:** `py --version` ou `python --version`. Se faltar: `winget install -e --id Python.Python.3.13 --accept-package-agreements --accept-source-agreements`
   - **Docker Desktop:** `docker --version`. Se faltar: `winget install -e --id Docker.DockerDesktop --accept-package-agreements --accept-source-agreements`
   - Depois de instalar algo, abra um terminal novo (ou atualize o PATH) antes de testar de novo. Se o `winget` não existir, me peça para instalar o "Instalador de Aplicativo" pela Microsoft Store.

3. **Deixar o Docker funcionando.** Rode `docker info`. Se falhar:
   - Abra o Docker Desktop (`Start-Process "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"`).
   - Na primeira vez ele mostra uma tela de termos: me peça para clicar em **Accept** e depois em **Skip** / **Continue without signing in** (não precisa de conta).
   - Se ele pedir o WSL, rode `wsl --install` (ou `wsl --update`) e me peça para **reiniciar o computador**. Depois que eu reiniciar e colar de novo "continue a instalação", siga daqui.
   - Espere até `docker info` funcionar (pode levar 1 a 2 minutos).

4. **Baixar o projeto** para a Área de Trabalho:
   ```powershell
   cd ([Environment]::GetFolderPath('Desktop'))
   git clone https://github.com/Massaki357/atividade04-message-broker.git
   cd atividade04-message-broker
   ```
   Se a pasta já existir, entre nela e rode `git pull`.

5. **Instalar as dependências do Python** dentro da pasta do projeto:
   ```powershell
   py -m venv .venv      # se "py" não existir, use: python -m venv .venv
   .venv\Scripts\python -m pip install --upgrade pip
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

6. **Ligar o RabbitMQ:** `docker compose up -d` e espere o painel responder em http://localhost:15672 (usuário `guest`, senha `guest`). Na primeira vez ele baixa a imagem, o que pode levar alguns minutos.

7. **Testar se tudo funciona:**
   - Rode `powershell -ExecutionPolicy Bypass -File scripts\iniciar_apresentacao.ps1`. Ele abre 5 janelas (API + 4 serviços), a loja, o painel e o roteiro em PDF.
   - Faça um pedido de teste:
     ```powershell
     Invoke-RestMethod -Method Post -Uri http://localhost:5000/api/pedidos -ContentType 'application/json' -Body '{"cliente":"Teste","itens":[{"produto":"mouse","quantidade":1}]}'
     ```
   - Espere uns 6 segundos e confira com `Invoke-RestMethod http://localhost:5000/api/pedidos` que o status do pedido ficou **"Enviado"**.
   - Se algo falhar, leia o erro nas janelas abertas, corrija e teste de novo. O `README.md` do projeto explica a arquitetura e os comandos.

8. **Deixar limpo para a apresentação:** rode de novo `powershell -ExecutionPolicy Bypass -File scripts\iniciar_apresentacao.ps1`. Ele fecha as janelas antigas, esvazia as filas e zera a lista de pedidos.

9. **Criar um atalho na Área de Trabalho** chamado **"Iniciar apresentação"** que aponte para o arquivo `INICIAR_APRESENTACAO.bat` da pasta do projeto (com "Iniciar em" sendo a pasta do projeto).

10. **No final, me explique em poucas linhas:**
    - que no dia da apresentação eu só preciso dar dois cliques no atalho **"Iniciar apresentação"** (ele abre o Docker, liga tudo e abre a loja, o painel e o roteiro);
    - que, na parte de escalabilidade do roteiro, eu dou dois cliques em **`INICIAR_SEGUNDO_PAYMENT.bat`** (na pasta do projeto) para abrir o segundo serviço de pagamento;
    - que o roteiro com o que falar e mostrar está em **`ROTEIRO_VIDEO.pdf`**, na pasta do projeto;
    - onde ficou a pasta do projeto.

Não altere o código do projeto. Se precisar mudar algo para funcionar no meu computador, me diga o que e por quê antes.
