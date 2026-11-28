"""Topologia do RabbitMQ compartilhada pela API e pelos workers.

Tudo o que existe no broker (exchanges, filas e bindings) é declarado aqui,
de forma explícita, para que qualquer processo que suba primeiro crie a
mesma estrutura. As declarações são idempotentes: repetir não muda nada.
"""
import json
import os
import uuid
from datetime import datetime, timezone

import pika

# CloudAMQP: basta definir AMQP_URL=amqps://usuario:senha@host/vhost
AMQP_URL = os.environ.get("AMQP_URL", "amqp://guest:guest@localhost:5672/%2F")

EXCHANGE = "loja.eventos"   # exchange principal (topic)
DLX = "loja.dlx"            # Dead Letter Exchange (fanout)
DLQ = "q.dlq"               # Dead Letter Queue

# fila -> routing keys que ela recebe da exchange principal
FILAS = {
    "q.pagamentos": ["pedido.criado"],
    "q.estoque": ["pedido.criado", "pagamento.recusado"],  # reserva e, se recusar, devolve
    "q.notificacoes": ["pedido.*", "pagamento.*", "estoque.*"],
    "q.expedicao": ["pagamento.aprovado", "estoque.reservado"],
    "q.status-api": ["#"],  # a API acompanha todos os eventos para mostrar o status na tela
}


def conectar():
    params = pika.URLParameters(AMQP_URL)
    params.heartbeat = 60
    params.blocked_connection_timeout = 30
    return pika.BlockingConnection(params)


def declarar_topologia(canal):
    """Cria exchanges, filas duráveis e bindings."""
    canal.exchange_declare(exchange=EXCHANGE, exchange_type="topic", durable=True)
    canal.exchange_declare(exchange=DLX, exchange_type="fanout", durable=True)

    canal.queue_declare(queue=DLQ, durable=True)
    canal.queue_bind(queue=DLQ, exchange=DLX)

    for fila, chaves in FILAS.items():
        canal.queue_declare(
            queue=fila,
            durable=True,
            arguments={"x-dead-letter-exchange": DLX},
        )
        for chave in chaves:
            canal.queue_bind(queue=fila, exchange=EXCHANGE, routing_key=chave)


def publicar(canal, routing_key, dados):
    """Publica um evento JSON persistente (delivery_mode=2)."""
    evento = {
        "evento": routing_key,
        "evento_id": str(uuid.uuid4()),
        "emitido_em": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "dados": dados,
    }
    canal.basic_publish(
        exchange=EXCHANGE,
        routing_key=routing_key,
        body=json.dumps(evento, ensure_ascii=False).encode("utf-8"),
        properties=pika.BasicProperties(
            delivery_mode=pika.DeliveryMode.Persistent,  # = 2, grava em disco
            content_type="application/json",
            message_id=evento["evento_id"],
        ),
    )
    return evento
