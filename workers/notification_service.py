"""Notification Service — consome `pedido.*`, `pagamento.*` e `estoque.*` e "envia" mensagens ao cliente.

Rodar:  python workers/notification_service.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shared.worker import Worker  # noqa: E402

MENSAGENS = {
    "pedido.criado": "Recebemos seu pedido {pedido_id} (R$ {total:.2f}). Ele está em processamento.",
    "pagamento.aprovado": "Pagamento do pedido {pedido_id} aprovado!",
    "pagamento.recusado": "Pagamento do pedido {pedido_id} recusado: {motivo}.",
    "estoque.reservado": "Os itens do pedido {pedido_id} foram separados no estoque.",
    "estoque.liberado": "A reserva dos itens do pedido {pedido_id} foi cancelada.",
    "pedido.enviado": "Pedido {pedido_id} enviado! Código de rastreio: {rastreio}.",
}


class NotificationService(Worker):
    def processar(self, evento):
        dados = evento["dados"]
        modelo = MENSAGENS.get(evento.get("evento"), "Atualização do pedido {pedido_id}.")
        try:
            texto = modelo.format(**dados)
        except (KeyError, ValueError):
            texto = f"Atualização do pedido {dados.get('pedido_id', '?')} ({evento.get('evento')})."
        self.log(f"   e-mail para {dados.get('cliente', 'cliente')}: {texto}", "ok")


if __name__ == "__main__":
    NotificationService("notification", "q.notificacoes", tempo_processamento=0.3).rodar()
