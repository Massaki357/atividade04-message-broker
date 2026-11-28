"""Stock Service — reserva os itens do pedido e devolve se o pagamento for recusado.

Coreografia:
  pedido.criado      -> reserva os itens       -> publica estoque.reservado
  pagamento.recusado -> devolve a reserva      -> publica estoque.liberado  (compensação)

Rodar:  python workers/stock_service.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shared.worker import ErroNegocio, Worker  # noqa: E402

# Estoque simulado em memória
ESTOQUE = {"teclado": 50, "mouse": 80, "monitor": 20, "headset": 40, "notebook": 10}
RESERVAS = {}  # pedido_id -> itens reservados


class StockService(Worker):
    def processar(self, evento):
        if evento.get("evento") == "pagamento.recusado":
            self.liberar(evento["dados"])
        else:
            self.reservar(evento["dados"])

    def reservar(self, pedido):
        itens = pedido.get("itens")
        if not pedido.get("pedido_id") or not isinstance(itens, list) or not itens:
            raise ErroNegocio("payload inválido: pedido sem itens")
        quantidades = {}
        for item in itens:
            if not isinstance(item, dict):
                raise ErroNegocio("item inválido")
            produto, qtd = item.get("produto"), item.get("quantidade")
            if not isinstance(produto, str) or produto not in ESTOQUE or type(qtd) is not int or qtd <= 0:
                raise ErroNegocio("produto ou quantidade inválida")
            quantidades[produto] = quantidades.get(produto, 0) + qtd
        for produto, qtd in quantidades.items():
            if ESTOQUE[produto] < qtd:
                self.emitir("estoque.insuficiente", {"pedido_id": pedido["pedido_id"], "cliente": pedido.get("cliente")})
                raise ErroNegocio(f"estoque insuficiente para {produto}")
        for item in itens:
            ESTOQUE[item["produto"]] -= item["quantidade"]
            self.log(f"   reservou {item['quantidade']}x {item['produto']} (restam {ESTOQUE[item['produto']]})")
        RESERVAS[pedido["pedido_id"]] = itens
        self.emitir("estoque.reservado", {"pedido_id": pedido["pedido_id"], "cliente": pedido.get("cliente")})

    def liberar(self, dados):
        itens = RESERVAS.pop(dados.get("pedido_id"), [])
        for item in itens:
            ESTOQUE[item["produto"]] += item["quantidade"]
            self.log(f"   devolveu {item['quantidade']}x {item['produto']} (agora {ESTOQUE[item['produto']]})", "aviso")
        if itens:
            self.emitir("estoque.liberado", {"pedido_id": dados["pedido_id"], "cliente": dados.get("cliente")})
        else:
            self.log("   nenhuma reserva para devolver")


if __name__ == "__main__":
    StockService("stock", "q.estoque", tempo_processamento=1.0).rodar()
