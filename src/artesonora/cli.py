"""CLI do ARA 896 Arte Sonora."""
import argparse
import json
import os
import sys

from . import __version__, core
from .server import servir


def _carregar(caminho):
    if caminho is None:
        return core.config_demo()
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def _imprimir(resultado):
    cfg, r = resultado["config"], resultado["resumo"]
    print(f"ARA 896 · Arte Sonora — {resultado['nome']}")
    print(f"  sala {cfg['sala']['largura_m']:g}×{cfg['sala']['comprimento_m']:g} m · "
          f"{len(cfg['alto_falantes'])} alto-falantes · "
          f"{len(cfg['sensores'])} sensores · "
          f"{len(cfg['visitantes'])} visitantes · {cfg['duracao_s']:g} s")
    print(f"  escala {cfg['escala']['nome']} (raiz {cfg['escala']['raiz_hz']:g} Hz) · "
          f"sensibilidade {cfg['sensibilidade']:g} · teto {cfg['teto_db']:g} dB")
    print(f"  eventos {r['total_eventos']} "
          f"({', '.join(f'{k}={v}' for k, v in sorted(r['por_tipo'].items()))}) · "
          f"nível máx. estimado {r['nivel_max_db']} dB · "
          f"médio {r['nivel_medio_db']} dB · limitados {r['eventos_limitados']}")
    if r["frequencia_min_hz"] is not None:
        print(f"  notas de {r['frequencia_min_hz']} a {r['frequencia_max_hz']} Hz")
    for e in resultado["eventos"][:8]:
        print(f"    {e['tempo_s']:>5.2f}s {e['sensor']:<13} {e['tipo']:<9} "
              f"{e['frequencia_hz']:>7} Hz → {e['alto_falante']} "
              f"ganho {e['ganho']} pan {e['pan']} · {e['nivel_db_estimado']} dB"
              + (" LIMITADO" if e["limitado"] else ""))
    if len(resultado["eventos"]) > 8:
        print(f"    … e mais {len(resultado['eventos']) - 8} eventos "
              f"(use --json para todos)")
    print(f"  ⚠ {resultado['aviso_seguranca']}")


def _escrever(caminho, conteudo, binario=False):
    pasta = os.path.dirname(os.path.abspath(caminho))
    os.makedirs(pasta, exist_ok=True)
    with open(caminho, "wb" if binario else "w",
              encoding=None if binario else "utf-8") as f:
        f.write(conteudo)


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="ara896",
        description="ARA 896 Arte Sonora — instalação sonora reativa a "
                    "sensores simulados, paisagem WAV e mapa da sala, "
                    "100% local.")
    p.add_argument("--version", action="version",
                   version=f"ARA 896 Arte Sonora {__version__}")
    sub = p.add_subparsers(dest="comando")
    sub.add_parser("demo", help="demonstração determinística offline")
    ins = sub.add_parser("instalacao",
                         help="simula uma instalação (JSON; sem arquivo, a demo)")
    ins.add_argument("arquivo", nargs="?")
    ins.add_argument("--json", action="store_true")
    wav = sub.add_parser("wav", help="grava a paisagem sonora WAV estéreo")
    wav.add_argument("entrada", nargs="?",
                     help="config JSON (ou a saída .wav, usando a demo)")
    wav.add_argument("saida", nargs="?", default="paisagem.wav")
    mapa = sub.add_parser("mapa", help="gera o mapa da sala em SVG")
    mapa.add_argument("entrada", nargs="?")
    mapa.add_argument("saida", nargs="?", default="mapa.svg")
    g = sub.add_parser("grafico", help="gera o SVG de intensidade da demo")
    g.add_argument("arquivo", nargs="?", default="assets/grafico.svg")
    s = sub.add_parser("serve", help="sala de galeria em 127.0.0.1:8960")
    s.add_argument("--porta", type=int, default=8960)
    args = p.parse_args(argv)
    try:
        if args.comando in (None, "demo"):
            _imprimir(core.demo())
        elif args.comando == "instalacao":
            resultado = core.simular(_carregar(args.arquivo))
            if args.json:
                print(json.dumps(resultado, ensure_ascii=False, indent=2))
            else:
                _imprimir(resultado)
        elif args.comando == "wav":
            entrada, saida = args.entrada, args.saida
            if entrada and entrada.endswith(".wav") and saida == "paisagem.wav":
                entrada, saida = None, entrada
            resultado = core.simular(_carregar(entrada))
            _escrever(saida, core.renderizar_wav(resultado), binario=True)
            print(f"paisagem sonora ({resultado['config']['duracao_s']:g} s, "
                  f"estéreo {core.TAXA_WAV} Hz, "
                  f"{resultado['resumo']['total_eventos']} eventos) → {saida}")
        elif args.comando == "mapa":
            entrada, saida = args.entrada, args.saida
            if entrada and entrada.endswith(".svg") and saida == "mapa.svg":
                entrada, saida = None, entrada
            resultado = core.simular(_carregar(entrada))
            _escrever(saida, core.mapa_svg(resultado))
            print(f"mapa da sala escrito em {saida}")
        elif args.comando == "grafico":
            _escrever(args.arquivo, core.grafico_svg())
            print(f"gráfico escrito em {args.arquivo}")
        elif args.comando == "serve":
            servir(args.porta)
    except (core.ErroArte, OSError, json.JSONDecodeError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0
