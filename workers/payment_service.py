"""Payment Service — consome `pedido.criado` e publica o resultado do pagamento.

Coreografia: pedido.criado -> pagamento.aprovado  (aciona Expedição e Notificações)
                           -> pagamento.recusado  (aciona Notificações) + mensagem vai para a DLQ

Rodar:  python workers/payment_service.py      (pode abrir 2+ terminais: Etapa 5)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shared.worker import ErroNegocio, Worker  # noqa: E402

LIMITE_CARTAO = float(os.environ.get("LIMITE_CARTAO", 5000))


class PaymentService(Worker):
    def processar(self, evento):
        pedido = evento["dados"]
        total = pedido.get("total")
        if not pedido.get("pedido_id") or not isinstance(total, (int, float)) or total <= 0:
            raise ErroNegocio(f"payload inválido (pedido_id/total): {pedido}")

        resumo = {"pedido_id": pedido["pedido_id"], "cliente": pedido.get("cliente"), "total": total}
        if total > LIMITE_CARTAO:
            self.emitir("pagamento.recusado", {**resumo, "motivo": f"sem limite (limite R$ {LIMITE_CARTAO:.2f})"})
            raise ErroNegocio(f"pagamento recusado: R$ {total:.2f} acima do limite de R$ {LIMITE_CARTAO:.2f}")

        self.emitir("pagamento.aprovado", {**resumo, "autorizacao": "AUT-" + pedido["pedido_id"][-6:]})
        self.log(f"   pagamento de R$ {total:.2f} APROVADO", "ok")


if __name__ == "__main__":
    PaymentService("payment", "q.pagamentos", tempo_processamento=2.0).rodar()
