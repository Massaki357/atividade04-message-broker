"""API Gateway da loja (Flask) — produtor de eventos.

POST /api/pedidos valida o carrinho, publica `pedido.criado` no RabbitMQ e
responde na hora (HTTP 202), sem esperar pagamento, estoque ou notificação.

Executar a partir da pasta do projeto:  python api/app.py
"""
import json
import os
import queue
import sys
import threading
import time
import uuid
from datetime import datetime

from flask import Flask, jsonify, request, send_from_directory

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from shared.topologia import conectar, declarar_topologia, publicar  # noqa: E402

app = Flask(__name__)
FRONTEND = os.path.join(RAIZ, "frontend")

# Catálogo: o preço vem do servidor, nunca do navegador.
PRODUTOS = {
    "teclado": {"nome": "Teclado Mecânico", "preco": 349.90},
    "mouse": {"nome": "Mouse Sem Fio", "preco": 129.90},
    "monitor": {"nome": "Monitor 27\"", "preco": 1499.00},
    "headset": {"nome": "Headset USB", "preco": 259.00},
    "notebook": {"nome": "Notebook Gamer", "preco": 7499.00},
}

# Pedidos recebidos (memória da API, só para a tela acompanhar o status).
pedidos = {}
trava = threading.Lock()


def log(msg):
    print(f"[API {datetime.now():%H:%M:%S.%f}"[:-3] + f"] {msg}", flush=True)


# Publicador: o pika não é thread-safe e o Flask atende cada requisição numa thread.
# Por isso uma única thread é dona da conexão de publicação; as requisições entregam
# o evento numa fila interna e esperam a confirmação do broker (publisher confirm).
_pendentes = queue.Queue()


def _thread_publicadora():
    conexao = canal = None
    while True:
        try:
            tarefa = _pendentes.get(timeout=1)
        except queue.Empty:
            tarefa = None
        if tarefa is None:  # ocioso: mantém o heartbeat da conexão em dia
            if conexao is not None and conexao.is_open:
                try:
                    conexao.process_data_events(0)
                except Exception:
                    conexao = None
            continue
        routing_key, dados, resultado = tarefa
        for tentativa in (1, 2):
            try:
                if conexao is None or conexao.is_closed:
                    conexao = conectar()
                    canal = conexao.channel()
                    canal.confirm_delivery()
                resultado["evento"] = publicar(canal, routing_key, dados)
                break
            except Exception as erro:  # broker reiniciou ou conexão caiu: reabre e tenta de novo
                conexao = None
                if tentativa == 2:
                    resultado["erro"] = erro
        resultado["pronto"].set()


def publicar_evento(routing_key, dados):
    resultado = {"pronto": threading.Event()}
    _pendentes.put((routing_key, dados, resultado))
    if not resultado["pronto"].wait(timeout=10):
        raise TimeoutError("broker não confirmou a publicação")
    if "erro" in resultado:
        raise resultado["erro"]
    return resultado["evento"]


def validar(corpo):
    """Devolve (pedido, None) ou (None, mensagem de erro)."""
    if not isinstance(corpo, dict):
        return None, "Corpo da requisição deve ser um JSON."
    nome = corpo.get("cliente")
    cliente = nome.strip() if isinstance(nome, str) else ""
    if not cliente:
        return None, "Informe o nome do cliente."
    itens = corpo.get("itens")
    if not isinstance(itens, list) or not itens:
        return None, "O carrinho está vazio."

    linhas, total = [], 0.0
    for item in itens:
        if not isinstance(item, dict):
            return None, "Cada item precisa ter produto e quantidade."
        chave = item.get("produto")
        produto = PRODUTOS.get(chave) if isinstance(chave, str) else None
        qtd = item.get("quantidade")
        if isinstance(qtd, str) and qtd.isascii() and qtd.isdigit() and len(qtd) <= 16:
            qtd = int(qtd)
        if not produto or type(qtd) is not int or not 1 <= qtd <= 2**53 - 1:
            return None, "Informe um produto do catálogo e uma quantidade inteira positiva."
        subtotal = round(produto["preco"] * qtd, 2)
        linhas.append({"produto": item["produto"], "nome": produto["nome"],
                       "quantidade": qtd, "preco": produto["preco"], "subtotal": subtotal})
        total += subtotal

    return {
        "pedido_id": "PED-" + uuid.uuid4().hex[:8].upper(),
        "cliente": cliente,
        "itens": linhas,
        "total": round(total, 2),
        "criado_em": datetime.now().isoformat(timespec="seconds"),
    }, None


@app.get("/")
def index():
    return send_from_directory(FRONTEND, "index.html")


@app.get("/api/produtos")
def listar_produtos():
    return jsonify([{"id": k, **v} for k, v in PRODUTOS.items()])


@app.post("/api/pedidos")
def criar_pedido():
    inicio = time.perf_counter()
    pedido, erro = validar(request.get_json(silent=True))
    if erro:
        log(f"Requisição rejeitada na validação: {erro}")
        return jsonify({"erro": erro}), 400

    # Uma conexão curta por requisição: pika não é thread-safe e o Flask
    # atende cada requisição numa thread.
    with trava:  # registra antes de publicar, para não perder eventos que voltem muito rápido
        pedidos[pedido["pedido_id"]] = {**pedido, "status": "Em processamento", "eventos": ["pedido.criado"]}
    try:
        publicar_evento("pedido.criado", pedido)
    except Exception as erro:
        with trava:
            pedidos.pop(pedido["pedido_id"], None)
        log(f"Falha ao publicar no broker: {erro}")
        return jsonify({"erro": "Broker indisponível, tente novamente."}), 503

    ms = (time.perf_counter() - inicio) * 1000
    log(f"{pedido['pedido_id']} publicado (pedido.criado) | total R$ {pedido['total']:.2f} | resposta em {ms:.0f} ms")
    return jsonify({
        "pedido_id": pedido["pedido_id"],
        "status": "Pedido Recebido / Em Processamento",
        "total": pedido["total"],
        "tempo_resposta_ms": round(ms, 1),
    }), 202


@app.post("/api/teste/pedido-corrompido")
def pedido_corrompido():
    """Só para a demonstração da DLQ (Etapa 4): simula um produtor com defeito que
    publica um pedido.criado com payload inválido (total em texto e sem itens)."""
    pid = "PED-CORROMP-" + uuid.uuid4().hex[:4].upper()
    dados = {"pedido_id": pid, "cliente": "Produtor com defeito", "total": "abc", "itens": None}
    with trava:
        pedidos[pid] = {**dados, "total": 0, "criado_em": datetime.now().isoformat(timespec="seconds"),
                        "status": "Em processamento", "eventos": ["pedido.criado"]}
    publicar_evento("pedido.criado", dados)
    log(f"{pid} publicado COM PAYLOAD INVÁLIDO (teste da DLQ)")
    return jsonify({"pedido_id": pid, "status": "Pedido corrompido enviado (teste da DLQ)"}), 202


@app.get("/api/pedidos")
def listar_pedidos():
    with trava:
        return jsonify(sorted(pedidos.values(), key=lambda p: p["criado_em"], reverse=True))


# ---- Acompanhamento de status: a API também é consumidora (fila q.status-api, binding "#") ----
STATUS_POR_EVENTO = {
    "pagamento.aprovado": "Pagamento aprovado",
    "pagamento.recusado": "Pagamento recusado",
    "pedido.enviado": "Enviado",
    "estoque.insuficiente": "Estoque insuficiente",
}


def acompanhar_status():
    while True:
        try:
            conexao = conectar()
            canal = conexao.channel()
            canal.basic_qos(prefetch_count=10)

            def ao_receber(ch, metodo, _props, corpo):
                try:
                    evento = json.loads(corpo)
                    pid = evento["dados"]["pedido_id"]
                    nome = evento["evento"]
                    if not isinstance(pid, str) or not pid.strip() or not isinstance(nome, str) or not nome.strip():
                        raise ValueError("evento ou pedido_id inválido")
                except (KeyError, TypeError, ValueError):
                    ch.basic_nack(metodo.delivery_tag, requeue=False)
                    return
                with trava:
                    p = pedidos.get(pid)
                    if p is not None:
                        if nome not in p["eventos"]:
                            p["eventos"].append(nome)
                        if nome.startswith("pagamento."):  # qual réplica do payment atendeu (Etapa 5)
                            p["pago_por"] = evento["dados"].get("processado_por")
                        # "Enviado" é o estado final; não volta para "Pagamento aprovado"
                        if nome in STATUS_POR_EVENTO and p["status"] not in ("Enviado", "Estoque insuficiente"):
                            p["status"] = STATUS_POR_EVENTO[nome]
                ch.basic_ack(metodo.delivery_tag)

            canal.basic_consume(queue="q.status-api", on_message_callback=ao_receber, auto_ack=False)
            canal.start_consuming()
        except Exception as erro:
            log(f"acompanhamento de status reconectando ({type(erro).__name__})")
            time.sleep(3)


if __name__ == "__main__":
    con = conectar()
    declarar_topologia(con.channel())
    con.close()
    threading.Thread(target=acompanhar_status, daemon=True).start()
    threading.Thread(target=_thread_publicadora, daemon=True).start()
    log("Topologia declarada no RabbitMQ. Loja em http://localhost:5000")
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), threaded=True)
