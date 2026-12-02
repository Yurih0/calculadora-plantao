"""Testes automatizados para a Calculadora de Plantão e sua API HTTP."""

import io
import json
import unittest

from app import PlantaoHandler, executar_casos_teste
from calculadora_plantao import calcular_plantao, horas_para_minutos, intervalo_minutos


class TestRegrasCalculadora(unittest.TestCase):
    def test_limite_15_min_inclusivo_entrada_e_saida(self):
        r_atraso = calcular_plantao(1200, "07:00", "17:00", "07:15", "17:00")
        self.assertEqual(r_atraso.saldo, -15)
        self.assertAlmostEqual(r_atraso.ajuste, -30.0)
        self.assertIn("chegou 15 min atrasado", r_atraso.conclusao)
        self.assertIn("saiu no horário", r_atraso.conclusao)
        self.assertIn("Desconto de R$ 30,00.", r_atraso.conclusao)

        r_extra = calcular_plantao(1200, "08:00", "18:00", "08:00", "18:15")
        self.assertEqual(r_extra.saldo, 15)
        self.assertAlmostEqual(r_extra.ajuste, 30.0)
        self.assertIn("saiu 15 min mais tarde", r_extra.conclusao)
        self.assertIn("Valor adicionado de R$ 30,00.", r_extra.conclusao)

        r_cedo_ent = calcular_plantao(1200, "07:00", "17:00", "06:45", "17:00")
        self.assertEqual(r_cedo_ent.saldo, 15)

        r_cedo_sai = calcular_plantao(1200, "07:00", "17:00", "07:00", "16:45")
        self.assertEqual(r_cedo_sai.saldo, -15)

    def test_abaixo_de_15_min_nao_conta_sozinho(self):
        r = calcular_plantao(1200, "07:00", "17:00", "07:14", "17:00")
        self.assertEqual(r.saldo, 0)
        self.assertIn("abaixo de 15 min", r.conclusao)
        self.assertIn("Sem acréscimo nem desconto.", r.conclusao)

    def test_atraso_abate_hora_extra_e_zera_se_saldo_menor_que_15(self):
        # 10 min de atraso + 20 min de hora extra => saldo 10 < 15 => 0
        r_zero = calcular_plantao(1200, "07:00", "17:00", "07:10", "17:20")
        self.assertEqual(r_zero.saldo, 0)
        self.assertIn("10 min atrasado", r_zero.conclusao)
        self.assertIn("20 min mais tarde", r_zero.conclusao)
        self.assertIn("saldo de 10 min, abaixo do mínimo de 15 min", r_zero.conclusao)
        self.assertIn("Sem acréscimo nem desconto.", r_zero.conclusao)

        # 10 min de atraso + 30 min de hora extra => saldo 20 >= 15 => +20
        r_pos = calcular_plantao(1200, "07:00", "17:00", "07:10", "17:30")
        self.assertEqual(r_pos.saldo, 20)
        self.assertAlmostEqual(r_pos.ajuste, 40.0)
        self.assertIn("10 min atrasado", r_pos.conclusao)
        self.assertIn("30 min mais tarde", r_pos.conclusao)
        self.assertIn("20 min de hora extra", r_pos.conclusao)
        self.assertIn("Valor adicionado de R$ 40,00.", r_pos.conclusao)

    def test_chegou_mais_cedo_e_saiu_mais_tarde_texto_exato(self):
        # Ambos >= 15 min: deve listar os dois com seus minutos e valores
        r = calcular_plantao(1200, "07:00", "17:00", "06:40", "17:40")
        self.assertEqual(r.saldo, 60)
        self.assertAlmostEqual(r.ajuste, 120.0)
        self.assertIn("chegou 20 min mais cedo (+R$ 40,00)", r.conclusao)
        self.assertIn("saiu 40 min mais tarde (+R$ 80,00)", r.conclusao)
        self.assertIn("60 min de hora extra", r.conclusao)
        self.assertIn("Valor adicionado de R$ 120,00.", r.conclusao)

        # Entrada 10 min cedo (< 15) não soma com 20 min tarde
        r_parcial = calcular_plantao(1200, "07:00", "17:00", "06:50", "17:20")
        self.assertEqual(r_parcial.saldo, 20)
        self.assertIn("10 min mais cedo (abaixo de 15 min, não contabilizado)", r_parcial.conclusao)
        self.assertIn("saiu 20 min mais tarde", r_parcial.conclusao)
        self.assertIn("Valor adicionado de R$ 40,00.", r_parcial.conclusao)

    def test_atraso_e_saida_antecipada_texto_exato(self):
        r = calcular_plantao(1200, "07:00", "17:00", "07:20", "16:45")
        self.assertEqual(r.saldo, -35)
        self.assertAlmostEqual(r.ajuste, -70.0)
        self.assertIn("chegou 20 min atrasado (-R$ 40,00)", r.conclusao)
        self.assertIn("saiu 15 min mais cedo (-R$ 30,00)", r.conclusao)
        self.assertIn("Desconto de R$ 70,00.", r.conclusao)

    def test_plantao_noturno_e_modo_desconto(self):
        r = calcular_plantao(1200, "19:00", "07:00", "18:40", "06:45", modo="desconto")
        self.assertEqual(r.duracao, 720)
        self.assertEqual(r.saldo, -15)
        self.assertIn("não contabilizado na modalidade somente desconto", r.conclusao)
        self.assertIn("saiu 15 min mais cedo", r.conclusao)

    def test_utilitarios_tempo_e_casos_teste_app(self):
        self.assertEqual(horas_para_minutos(2, 35), 155)
        self.assertEqual(intervalo_minutos("19:00", "07:00"), 720)
        casos = executar_casos_teste()
        self.assertTrue(all(c["passou"] for c in casos))

    def test_valor_minuto_manual_e_desconto_de_1h_almoco(self):
        # 07:00-17:00 (10h) - 1h almoço = 9h trabalhadas (540 min)
        # Plantão R$ 1.200,00 + valor do minuto manual R$ 2,50; +15 min extra => +37,50 => 1.237,50
        r = calcular_plantao(
            1200, "07:00", "17:00", "07:00", "17:15",
            desconto_intervalo_min=60, valor_minuto_manual=2.50,
        )
        self.assertEqual(r.duracao, 540)
        self.assertEqual(r.desconto_intervalo_min, 60)
        self.assertAlmostEqual(r.valor_minuto, 2.50)
        self.assertAlmostEqual(r.ajuste, 37.50)
        self.assertAlmostEqual(r.valor_final, 1237.50)
        self.assertIn("Valor do minuto editado manualmente: R$ 2,50.", r.linhas)
        self.assertIn("Almoço desconsiderado: 60 min (horas trabalhadas: 9,0 h / 540 min).", r.linhas)
        self.assertIn("Valor adicionado de R$ 37,50.", r.conclusao)

        # Atraso com valor do minuto manual (R$ 3,00/min * -15 min = -R$ 45,00)
        r_desc = calcular_plantao(
            1200, "07:00", "17:00", "07:15", "17:00",
            desconto_intervalo_min=60, valor_minuto_manual=3.00,
        )
        self.assertAlmostEqual(r_desc.ajuste, -45.0)
        self.assertAlmostEqual(r_desc.valor_final, 1155.0)

        # Cumprindo exatamente o horário, o valor do plantão continua integral
        r_exato = calcular_plantao(
            1200, "07:00", "17:00", "07:00", "17:00",
            desconto_intervalo_min=60, valor_minuto_manual=2.50,
        )
        self.assertEqual(r_exato.ajuste, 0.0)
        self.assertAlmostEqual(r_exato.valor_final, 1200.0)

        # Caso 08:00-19:00 (11h) - 1h almoço = 10h trabalhadas (600 min), valor 1176, vm 1.96, saída 20:00 (+60 min)
        r_196 = calcular_plantao(
            1176, "08:00", "19:00", "08:00", "20:00",
            desconto_intervalo_min=60, valor_minuto_manual=1.96,
        )
        self.assertEqual(r_196.duracao, 600)
        self.assertAlmostEqual(r_196.valor_minuto, 1.96)
        self.assertAlmostEqual(r_196.ajuste, 117.60)
        self.assertAlmostEqual(r_196.valor_final, 1293.60)

        with self.assertRaises(ValueError):
            calcular_plantao(1200, "07:00", "17:00", "07:00", "17:00", valor_minuto_manual=-1.0)
        with self.assertRaises(ValueError):
            calcular_plantao(1200, "07:00", "08:00", "07:00", "08:00", desconto_intervalo_min=60)


class _FakeSocket:
    def __init__(self, raw_request: bytes):
        self._rfile = io.BytesIO(raw_request)
        self._wfile = io.BytesIO()

    def makefile(self, mode: str, *args, **kwargs):
        return self._rfile if "r" in mode else self._wfile

    def sendall(self, data: bytes) -> None:
        self._wfile.write(data)


class TestServidorHTTP(unittest.TestCase):
    def _req(self, path: str, body: dict | None = None):
        if body is None:
            raw = f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode("utf-8")
        else:
            payload = json.dumps(body).encode("utf-8")
            raw = (
                f"POST {path} HTTP/1.1\r\nHost: localhost\r\n"
                f"Content-Type: application/json\r\nContent-Length: {len(payload)}\r\n\r\n"
            ).encode("utf-8") + payload

        sock = _FakeSocket(raw)
        PlantaoHandler(sock, ("127.0.0.1", 0), None)
        response = sock._wfile.getvalue()
        head, resp_body = response.split(b"\r\n\r\n", 1)
        lines = head.decode("latin1").split("\r\n")
        status = int(lines[0].split(" ", 2)[1])
        headers = dict(line.split(": ", 1) for line in lines[1:] if ": " in line)
        return status, headers.get("Content-Type", ""), resp_body.decode("utf-8")

    def test_rotas_html_e_api(self):
        status, ctype, html = self._req("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("/api/calcular", html)

        status, _, saude_raw = self._req("/api/saude")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(saude_raw)["ok"])

        status, _, calc_raw = self._req("/api/calcular", {
            "valor": 1200,
            "esc_ent": "07:00",
            "esc_sai": "17:00",
            "real_ent": "06:40",
            "real_sai": "17:40",
            "modo": "completo",
            "minimo": 15,
            "minimo_no_saldo": True,
        })
        self.assertEqual(status, 200)
        calc = json.loads(calc_raw)
        self.assertEqual(calc["saldo"], 60)
        self.assertEqual(calc["formatado"]["valor_final"], "R$ 1.320,00")
        self.assertIn("chegou 20 min mais cedo", calc["conclusao"])

        status, _, hm_raw = self._req("/api/horas-minutos", {
            "horas": 2,
            "minutos": 35,
            "inicio": "19:00",
            "fim": "07:00",
        })
        self.assertEqual(status, 200)
        hm = json.loads(hm_raw)
        self.assertEqual(hm["total_horas_minutos"], 155)
        self.assertEqual(hm["total_intervalo"], 720)

        status, _, testes_raw = self._req("/api/testes")
        self.assertEqual(status, 200)
        self.assertTrue(all(c["passou"] for c in json.loads(testes_raw)["casos"]))

        status, _, vm_raw = self._req("/api/calcular", {
            "valor": 1200,
            "esc_ent": "07:00",
            "esc_sai": "17:00",
            "real_ent": "07:04",
            "real_sai": "17:20",
            "modo": "completo",
            "minimo": 15,
            "minimo_no_saldo": True,
            "desconto_intervalo_min": 60,
            "valor_minuto_manual": 2.50,
        })
        self.assertEqual(status, 200)
        vm_res = json.loads(vm_raw)
        self.assertEqual(vm_res["duracao"], 540)
        self.assertEqual(vm_res["saldo"], 16)
        self.assertAlmostEqual(vm_res["valor_minuto"], 2.50)
        self.assertEqual(vm_res["formatado"]["duracao_horas"], "9,0 h")
        self.assertEqual(vm_res["formatado"]["valor_minuto"], "R$ 2,50")
        self.assertEqual(vm_res["formatado"]["ajuste"], "+R$ 40,00")
        self.assertEqual(vm_res["formatado"]["valor_final"], "R$ 1.240,00")

    def test_erro_400_entrada_invalida(self):
        status, _, err_raw = self._req("/api/calcular", {
            "valor": 1200,
            "esc_ent": "99:99",
            "esc_sai": "17:00",
            "real_ent": "07:00",
            "real_sai": "17:00",
        })
        self.assertEqual(status, 400)
        self.assertIn("erro", json.loads(err_raw))


if __name__ == "__main__":
    unittest.main(verbosity=2)
