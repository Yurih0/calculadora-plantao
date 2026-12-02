"""Servidor web local em Python puro para a Calculadora de Plantão."""

import importlib
import json
import os
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import calculadora_plantao

BASE_DIR = Path(__file__).resolve().parent
HTML_PATH = BASE_DIR / "calculadora_plantao.html"
MOTOR_PATH = BASE_DIR / "calculadora_plantao.py"
_MOTOR_LOCK = threading.Lock()
_MOTOR_MTIME = MOTOR_PATH.stat().st_mtime if MOTOR_PATH.exists() else 0.0


def _obter_motor():
    """Recarrega calculadora_plantao.py automaticamente se o arquivo for alterado."""
    global _MOTOR_MTIME
    if MOTOR_PATH.exists():
        mtime = MOTOR_PATH.stat().st_mtime
        if mtime != _MOTOR_MTIME:
            with _MOTOR_LOCK:
                if MOTOR_PATH.stat().st_mtime != _MOTOR_MTIME:
                    importlib.reload(calculadora_plantao)
                    _MOTOR_MTIME = MOTOR_PATH.stat().st_mtime
    return calculadora_plantao


CASOS_TESTE = [
    ("15 min de atraso na entrada (ex.: 07:15 em 07:00)", {"atraso_entrada": 15}, -15),
    ("15 min de extra na saída (ex.: 18:15 em 18:00)", {"extra_saida": 15}, 15),
    ("14 min de atraso na entrada (abaixo de 15 min)", {"atraso_entrada": 14}, 0),
    ("20 min de extra e 4 min de atraso", {"atraso_entrada": 4, "extra_saida": 20}, 16),
    ("10 min antes e 16 min depois (10 não soma)", {"cedo_entrada": 10, "extra_saida": 16}, 16),
    ("20 min de atraso e 4 min de extra", {"atraso_entrada": 20, "extra_saida": 4}, -16),
    ("20 min de extra e 10 min de atraso (saldo 10 < 15)", {"atraso_entrada": 10, "extra_saida": 20}, 0),
    ("30 min de extra e 10 min de atraso (saldo 20)", {"atraso_entrada": 10, "extra_saida": 30}, 20),
    ("20 min mais cedo e 40 min mais tarde", {"cedo_entrada": 20, "extra_saida": 40}, 60),
    ("Só 10 min de atraso", {"atraso_entrada": 10}, 0),
    ("Só 20 min de atraso", {"atraso_entrada": 20}, -20),
]


def executar_casos_teste(minimo: int | None = None, minimo_no_saldo: bool = True) -> list[dict]:
    """Executa os casos de teste das regras usando o motor Python."""
    motor = _obter_motor()
    minimo_efetivo = motor.MINIMO_PADRAO if minimo is None else minimo
    resultados = []
    for nome, kwargs, esperado in CASOS_TESTE:
        ev = motor.Eventos(duracao=600, **kwargs)
        obtido = motor.calcular_saldo(
            ev, modo="completo", minimo=minimo_efetivo, minimo_no_saldo=minimo_no_saldo
        ).minutos
        resultados.append({
            "caso": nome,
            "esperado": esperado,
            "obtido": obtido,
            "passou": obtido == esperado,
        })
    return resultados


class PlantaoHandler(BaseHTTPRequestHandler):
    """Manipulador HTTP para servir a interface e os endpoints da calculadora."""

    def log_message(self, format: str, *args) -> None:
        return  # Mantém o terminal limpo durante uso interativo

    def _send_json(self, payload: dict, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html", "/calculadora_plantao.html"):
            if not HTML_PATH.exists():
                self._send_json({"erro": "Arquivo HTML não encontrado."}, HTTPStatus.NOT_FOUND)
                return
            html = HTML_PATH.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(html)
            return

        if path == "/api/saude":
            self._send_json({"ok": True, "motor": f"Python {sys.version.split()[0]}"})
            return

        if path == "/api/testes":
            self._send_json({"casos": executar_casos_teste()})
            return

        self._send_json({"erro": "Rota não encontrada."}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            dados = self._read_json()
        except (ValueError, UnicodeDecodeError):
            self._send_json({"erro": "JSON inválido na requisição."}, HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/calcular":
            motor = _obter_motor()
            try:
                valor = float(dados.get("valor", 0))
                esc_ent = str(dados["esc_ent"])
                esc_sai = str(dados["esc_sai"])
                real_ent = str(dados["real_ent"])
                real_sai = str(dados["real_sai"])
                modo = str(dados.get("modo", "completo"))
                minimo = int(dados.get("minimo", motor.MINIMO_PADRAO))
                minimo_no_saldo = bool(dados.get("minimo_no_saldo", True))
                desconto_intervalo_min = int(dados.get("desconto_intervalo_min", 0))
                raw_vm = dados.get("valor_minuto_manual")
                valor_minuto_manual = None if raw_vm is None else float(raw_vm)
                res = motor.calcular_plantao(
                    valor=valor,
                    esc_ent=esc_ent,
                    esc_sai=esc_sai,
                    real_ent=real_ent,
                    real_sai=real_sai,
                    modo=modo,
                    minimo=minimo,
                    minimo_no_saldo=minimo_no_saldo,
                    desconto_intervalo_min=desconto_intervalo_min,
                    valor_minuto_manual=valor_minuto_manual,
                )
            except (KeyError, TypeError, ValueError) as exc:
                self._send_json({"erro": str(exc)}, HTTPStatus.BAD_REQUEST)
                return

            payload = res.to_dict()
            payload["formatado"] = {
                "duracao_horas": f"{res.duracao / 60:.1f}".replace(".", ",") + " h",
                "valor_minuto": motor.brl(res.valor_minuto),
                "ajuste": ("+" if res.ajuste > 0 else "") + motor.brl(res.ajuste),
                "valor_final": motor.brl(res.valor_final),
            }
            self._send_json(payload)
            return

        if path == "/api/horas-minutos":
            motor = _obter_motor()
            try:
                horas = int(dados.get("horas", 0))
                minutos = int(dados.get("minutos", 0))
                total_hm = motor.horas_para_minutos(horas, minutos)
                inicio = str(dados.get("inicio", "")).strip()
                fim = str(dados.get("fim", "")).strip()
                total_intervalo = motor.intervalo_minutos(inicio, fim) if (inicio and fim) else None
            except (TypeError, ValueError) as exc:
                self._send_json({"erro": str(exc)}, HTTPStatus.BAD_REQUEST)
                return

            self._send_json({
                "total_horas_minutos": total_hm,
                "total_intervalo": total_intervalo,
            })
            return

        self._send_json({"erro": "Rota não encontrada."}, HTTPStatus.NOT_FOUND)


def criar_servidor(host: str = "127.0.0.1", porta: int = 8765) -> ThreadingHTTPServer:
    """Cria o servidor HTTP na porta solicitada ou em uma porta livre."""
    try:
        return ThreadingHTTPServer((host, porta), PlantaoHandler)
    except OSError:
        return ThreadingHTTPServer((host, 0), PlantaoHandler)


def main() -> None:
    porta = int(os.environ.get("PLANTAO_PORTA", "8765"))
    servidor = criar_servidor(porta=porta)
    _, porta_ativa = servidor.server_address
    url = f"http://127.0.0.1:{porta_ativa}/"
    print(f"Calculadora de Plantão (motor Python {sys.version.split()[0]})")
    print(f"Acesse no navegador: {url}")
    print("Pressione Ctrl+C para encerrar o servidor.")

    if os.environ.get("PLANTAO_NO_BROWSER") != "1":
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
