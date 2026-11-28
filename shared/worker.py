"""Laço de consumo comum a todos os workers.

Regras de confiabilidade (Etapas 3 e 4):
- auto_ack=False: a mensagem só sai da fila com basic_ack, depois da regra de negócio;
- erro de negócio ou payload inválido -> basic_nack(requeue=False) -> vai para a DLQ
  pela Dead Letter Exchange, sem voltar à fila (evita loop infinito);
- prefetch_count=1: cada instância pega uma mensagem por vez, o que distribui
  a carga entre réplicas do mesmo serviço (Etapa 5).
"""
import json
import os
import sys
import time
from datetime import datetime

import pika

from shared.topologia import conectar, declarar_topologia, publicar

# Cores ANSI para separar os terminais no vídeo
CORES = {"ok": "\033[92m", "erro": "\033[91m", "info": "\033[96m", "aviso": "\033[93m", "fim": "\033[0m"}
if os.name == "nt":
    os.system("")  # ativa cores ANSI no terminal do Windows


class ErroNegocio(Exception):
    """Regra de negócio recusou a mensagem: vai para a DLQ."""


class Worker:
    def __init__(self, nome, fila, tempo_processamento=1.0):
        self.nome = nome
        self.fila = fila
        self.tempo = float(os.environ.get("TEMPO_PROCESSAMENTO", tempo_processamento))
        self.instancia = f"{nome}#{os.getpid()}"
        self.processadas = 0
        self.canal = None

    def log(self, msg, tipo="info"):
        hora = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        print(f"{CORES[tipo]}[{hora}] [{self.instancia}] {msg}{CORES['fim']}", flush=True)

    def emitir(self, routing_key, dados):
        """Publica um evento resultante (coreografia)."""
        dados = {**dados, "processado_por": self.instancia}
        publicar(self.canal, routing_key, dados)
        self.log(f"   publicou -> {routing_key}", "info")

    def processar(self, evento):
        raise NotImplementedError

    def _ao_receber(self, canal, metodo, propriedades, corpo):
        tag = metodo.delivery_tag
        try:
            evento = json.loads(corpo)
            if not isinstance(evento, dict) or not isinstance(evento.get("dados"), dict):
                raise ErroNegocio("payload inválido: falta o campo 'dados'")
            reentrega = " (REENTREGUE: tinha ficado sem ACK antes de uma queda)" if metodo.redelivered else ""
            self.log(f"recebeu {evento.get('evento', metodo.routing_key)} "
                     f"| pedido {evento['dados'].get('pedido_id', '?')}{reentrega}")
            time.sleep(self.tempo)  # simula o trabalho do serviço
            self.processar(evento)
        except (ErroNegocio, json.JSONDecodeError, UnicodeDecodeError) as erro:
            canal.basic_nack(delivery_tag=tag, requeue=False)
            self.log(f"NACK (requeue=False) -> DLQ | motivo: {erro}", "erro")
            return
        except pika.exceptions.AMQPError:
            # a conexão com o broker caiu no meio do processamento: sem ACK, a mensagem
            # continua na fila e será reentregue. Repassa o erro para o laço reconectar.
            raise
        except Exception as erro:  # falha inesperada também não volta para a fila
            canal.basic_nack(delivery_tag=tag, requeue=False)
            self.log(f"NACK (falha inesperada) -> DLQ | {type(erro).__name__}: {erro}", "erro")
            return

        canal.basic_ack(delivery_tag=tag)
        self.processadas += 1
        self.log(f"ACK ok (total processadas por esta instância: {self.processadas})", "ok")

    def rodar(self):
        while True:
            try:
                conexao = conectar()
            except pika.exceptions.AMQPConnectionError:
                self.log("broker indisponível, tentando de novo em 3 s...", "aviso")
                time.sleep(3)
                continue
            self.canal = conexao.channel()
            declarar_topologia(self.canal)
            self.canal.confirm_delivery()
            self.canal.basic_qos(prefetch_count=1)
            self.canal.basic_consume(queue=self.fila, on_message_callback=self._ao_receber, auto_ack=False)
            self.log(f"conectado, aguardando mensagens da fila '{self.fila}' (Ctrl+C para parar)", "aviso")
            try:
                # Em vez de start_consuming(), espera em fatias de 1 s: assim o Ctrl+C
                # é atendido na hora também no Windows.
                while True:
                    conexao.process_data_events(time_limit=1)
            except KeyboardInterrupt:
                self.log("encerrado pelo usuário (Ctrl+C). Mensagens novas ficam retidas na fila.", "aviso")
                try:
                    conexao.close()
                except Exception:
                    pass
                sys.exit(0)
            except pika.exceptions.AMQPError as erro:  # broker reiniciou, conexão ou canal caíram
                self.log(f"conexão perdida ({type(erro).__name__}), reconectando em 3 s...", "aviso")
                try:
                    conexao.close()
                except Exception:
                    pass
                time.sleep(3)
