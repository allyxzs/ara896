import io
import json
import os
import sys
import threading
import unittest
import urllib.request
import wave
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from artesonora import core
from artesonora.cli import main
from artesonora.server import fazer_handler

RAIZ = os.path.join(os.path.dirname(__file__), "..")


class TestQuantizacaoEPosicao(unittest.TestCase):
    def test_quantizar_pentatonica(self):
        escala = {"nome": "p", "raiz_hz": 220.0, "intervalos": [0, 2, 4, 7, 9]}
        self.assertEqual(core.quantizar(0, escala), (0, 220.0))
        self.assertEqual(core.quantizar(5, escala)[0], 12)
        self.assertAlmostEqual(core.quantizar(5, escala)[1], 440.0)
        self.assertEqual(core.quantizar(-1, escala)[0], -3)

    def test_posicao_interpola_e_clampa(self):
        v = {"nome": "X", "trajeto": [[0, 0, 0], [10, 10, 4]]}
        self.assertEqual(core.posicao_visitante(v, -5), (0, 0))
        self.assertEqual(core.posicao_visitante(v, 5), (5.0, 2.0))
        self.assertEqual(core.posicao_visitante(v, 99), (10, 4))


class TestSimulacao(unittest.TestCase):
    def test_demo_deterministica_e_completa(self):
        a, b = core.demo(), core.demo()
        self.assertEqual(a, b)
        self.assertEqual(a["resumo"]["total_eventos"], 37)
        self.assertEqual(set(a["resumo"]["por_tipo"]),
                         {"presenca", "distancia", "luz", "toque"})
        self.assertLessEqual(a["resumo"]["nivel_max_db"], 80)

    def test_eventos_na_escala(self):
        intervalos = {0, 2, 4, 7, 9}
        for e in core.demo()["eventos"]:
            self.assertIn(e["semitom"] % 12, intervalos)
            self.assertGreater(e["ganho"], 0)
            self.assertTrue(-1 <= e["pan"] <= 1)

    def test_pan_segue_alto_falante(self):
        for e in core.demo()["eventos"]:
            if e["alto_falante"] in ("F1", "F3"):
                self.assertLess(e["pan"], 0)
            else:
                self.assertGreater(e["pan"], 0)

    def test_sensibilidade_aumenta_eventos(self):
        poucos = core.simular(core.config_ajustada(3, 0.0, 80))
        muitos = core.simular(core.config_ajustada(3, 1.0, 80))
        self.assertLess(poucos["resumo"]["total_eventos"],
                        muitos["resumo"]["total_eventos"])

    def test_teto_limita_nivel_e_marca(self):
        r = core.simular(core.config_ajustada(8, 1.0, 65))
        self.assertGreater(r["resumo"]["eventos_limitados"], 0)
        self.assertLessEqual(r["resumo"]["nivel_max_db"], 65)
        for e in r["eventos"]:
            if e["limitado"]:
                self.assertEqual(e["nivel_db_estimado"], 65.0)

    def test_teto_acima_do_maximo_recusado(self):
        with self.assertRaises(core.ErroArte):
            core.simular(core.config_ajustada(3, 0.5, 90))

    def test_config_invalida(self):
        for mutacao in (
                lambda c: c.update(alto_falantes=[]),
                lambda c: c.update(sensores=[]),
                lambda c: c.update(visitantes=[]),
                lambda c: c["sensores"][0].update(tipo="olfato"),
                lambda c: c["sensores"][0].update(x=99),
                lambda c: c.update(sensibilidade=2)):
            cfg = core.config_demo()
            mutacao(cfg)
            with self.assertRaises(core.ErroArte):
                core.simular(cfg)

    def test_exemplo_json_igual_a_demo(self):
        with open(os.path.join(RAIZ, "exemplo", "instalacao.json"),
                  encoding="utf-8") as f:
            r = core.simular(json.load(f))
        self.assertEqual(r["resumo"], core.demo()["resumo"])


class TestWavESvgs(unittest.TestCase):
    def test_wav_estereo_valido_e_deterministico(self):
        dados = core.renderizar_wav(core.demo())
        self.assertEqual(dados, core.renderizar_wav(core.demo()))
        with wave.open(io.BytesIO(dados)) as w:
            self.assertEqual(w.getnchannels(), 2)
            self.assertEqual(w.getframerate(), core.TAXA_WAV)
            self.assertAlmostEqual(w.getnframes() / w.getframerate(), 24.0,
                                   delta=0.01)
            quadros = w.readframes(w.getnframes())
        self.assertTrue(any(quadros))          # não é silêncio

    def test_mapa_svg_tem_sala_falantes_e_sensores(self):
        svg = core.mapa_svg(core.demo())
        for trecho in ("Mapa da sala", "F1", "F4", "claraboia", "porta",
                       "Ana", "teto 80 dB"):
            self.assertIn(trecho, svg)
        self.assertEqual(svg, core.mapa_svg(core.demo()))

    def test_grafico_deterministico_e_bate_com_asset(self):
        svg = core.grafico_svg()
        self.assertEqual(svg, core.grafico_svg())
        caminho = os.path.join(RAIZ, "assets", "grafico.svg")
        if os.path.exists(caminho):
            with open(caminho, encoding="utf-8") as f:
                self.assertEqual(f.read(), svg)


class TestCliEServidor(unittest.TestCase):
    def test_cli_demo_e_version(self):
        self.assertEqual(main(["demo"]), 0)
        with self.assertRaises(SystemExit) as ctx:
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)

    def test_cli_erro_config(self):
        self.assertEqual(main(["instalacao", "/tmp/nao-existe-896.json"]), 1)

    def _servidor(self):
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), fazer_handler(8960))
        fio = threading.Thread(target=servidor.serve_forever, daemon=True)
        fio.start()
        self.addCleanup(servidor.shutdown)
        return f"http://127.0.0.1:{servidor.server_address[1]}"

    def test_health_demo_e_pagina(self):
        base = self._servidor()
        with urllib.request.urlopen(base + "/api/health") as r:
            self.assertEqual(json.load(r),
                             {"ok": True, "agente": "ara896", "porta": 8960})
        with urllib.request.urlopen(base + "/api/demo") as r:
            self.assertEqual(json.load(r)["resumo"]["total_eventos"], 37)
        with urllib.request.urlopen(base + "/") as r:
            pagina = r.read().decode("utf-8")
        self.assertIn("Arte Sonora", pagina)
        self.assertIn("/api/instalacao", pagina)

    def test_post_atalho_e_config_completa(self):
        base = self._servidor()
        for corpo in ({"visitantes": 5, "sensibilidade": 0.8, "teto_db": 75},
                      core.config_demo()):
            req = urllib.request.Request(
                base + "/api/instalacao",
                data=json.dumps(corpo).encode("utf-8"),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req) as r:
                dados = json.load(r)
            self.assertGreater(dados["resumo"]["total_eventos"], 0)
            self.assertIn("mapa_svg", dados)

    def test_post_invalido_400(self):
        base = self._servidor()
        req = urllib.request.Request(
            base + "/api/instalacao",
            data=json.dumps({"visitantes": 3, "teto_db": 95}).encode(),
            headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
