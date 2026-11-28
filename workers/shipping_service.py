"""Expede após confirmar pagamento e reserva do mesmo pedido, em qualquer ordem."""
import os
import sqlite3
from pathlib import Path
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shared.worker import ErroNegocio, Worker  # noqa: E402


class ShippingService(Worker):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        caminho = Path(__file__).resolve().parents[1] / "expedicao.sqlite3"
        self.db = sqlite3.connect(caminho)
        with self.db:
            self.db.execute("""CREATE TABLE IF NOT EXISTS pedidos (
                id TEXT PRIMARY KEY, pago INTEGER DEFAULT 0,
                reservado INTEGER DEFAULT 0, enviado INTEGER DEFAULT 0)""")

    def processar(self, evento):
        dados = evento["dados"]
        pid = dados.get("pedido_id")
        campos = {"pagamento.aprovado": "pago", "estoque.reservado": "reservado"}
        campo = campos.get(evento.get("evento"))
        if not isinstance(pid, str) or not pid or not campo:
            raise ErroNegocio("confirmação de expedição inválida")
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO pedidos (id) VALUES (?)", (pid,))
            self.db.execute(f"UPDATE pedidos SET {campo}=1 WHERE id=?", (pid,))
            pago, reservado, enviado = self.db.execute(
                "SELECT pago, reservado, enviado FROM pedidos WHERE id=?", (pid,)
            ).fetchone()
            if pago and reservado and not enviado:
                rastreio = "BR-" + pid
                self.emitir("pedido.enviado", {"pedido_id": pid, "cliente": dados.get("cliente"),
                                               "rastreio": rastreio})
                self.db.execute("UPDATE pedidos SET enviado=1 WHERE id=?", (pid,))


if __name__ == "__main__":
    ShippingService("shipping", "q.expedicao", tempo_processamento=1.0).rodar()
