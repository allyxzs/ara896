"""Servidor local (só 127.0.0.1) do ARA 896 Arte Sonora."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import core
from .web import PAGINA

PORTA_PADRAO = 8960


def fazer_handler(porta=PORTA_PADRAO):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _enviar(self, codigo, corpo, tipo="application/json; charset=utf-8"):
            dados = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def _json(self, codigo, obj):
            self._enviar(codigo, json.dumps(obj, ensure_ascii=False))

        def do_GET(self):
            try:
                if self.path == "/":
                    self._enviar(200, PAGINA, "text/html; charset=utf-8")
                elif self.path == "/api/health":
                    self._json(200, {"ok": True, "agente": "ara896",
                                     "porta": porta})
                elif self.path == "/api/demo":
                    self._json(200, core.demo())
                elif self.path == "/api/mapa.svg":
                    self._enviar(200, core.mapa_svg(core.demo()),
                                 "image/svg+xml; charset=utf-8")
                else:
                    self._json(404, {"erro": "rota não encontrada"})
            except core.ErroArte as e:
                self._json(400, {"erro": str(e)})

        def do_POST(self):
            if self.path != "/api/instalacao":
                return self._json(404, {"erro": "rota não encontrada"})
            try:
                tamanho = int(self.headers.get("Content-Length") or 0)
                if tamanho > 262144:
                    raise core.ErroArte("corpo grande demais")
                corpo = json.loads(self.rfile.read(tamanho) or b"{}")
                if not isinstance(corpo, dict):
                    raise core.ErroArte("o corpo deve ser um objeto JSON")
                if "sala" in corpo or "sensores" in corpo:
                    resultado = core.simular(corpo)          # config completa
                else:                                        # atalho da UI
                    resultado = core.simular(core.config_ajustada(
                        visitantes=corpo.get("visitantes", 3),
                        sensibilidade=corpo.get("sensibilidade", 0.65),
                        teto_db=corpo.get("teto_db", 80)))
                resultado["mapa_svg"] = core.mapa_svg(resultado)
                self._json(200, resultado)
            except (ValueError, core.ErroArte) as e:
                self._json(400, {"erro": str(e)})

        def do_PUT(self):
            self._json(405, {"erro": "método não permitido"})

        do_DELETE = do_PUT
        do_PATCH = do_PUT

    return Handler


def servir(porta=PORTA_PADRAO):
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), fazer_handler(porta))
    print(f"ARA 896 Arte Sonora em http://127.0.0.1:{porta} (Ctrl+C para parar)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
