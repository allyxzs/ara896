#!/usr/bin/env python3
"""Gera assets/logo.svg, print.png e demo.gif (960x540): a sala de
galeria vista de cima, com os dados reais da demo; o GIF anima as ondas
dos alto-falantes e os visitantes atravessando a sala."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from artesonora import core
from PIL import Image, ImageDraw, ImageFont

W, H = 960, 540
PAREDE, PISO, TABUA, TINTA, CREME, TERRA, TEAL, OURO = (
    (236, 229, 216), (217, 185, 140), (196, 162, 113), (43, 38, 32),
    (247, 242, 231), (179, 84, 63), (46, 111, 106), (201, 147, 43))
CORES = [(179, 84, 63), (46, 111, 106), (201, 147, 43), (90, 74, 122),
         (122, 59, 46), (51, 105, 30), (69, 90, 100), (142, 91, 47)]
LOGO = """<svg xmlns="http://www.w3.org/2000/svg" width="240" height="240" viewBox="0 0 240 240">
  <rect width="240" height="240" rx="28" fill="#ece5d8"/>
  <rect x="34" y="34" width="172" height="172" fill="#d9b98c" stroke="#2b2620" stroke-width="7"/>
  <g fill="none" stroke="#b3543f" stroke-width="4">
    <circle cx="58" cy="58" r="26" opacity="0.75"/>
    <circle cx="58" cy="58" r="46" opacity="0.45"/>
    <circle cx="182" cy="182" r="26" opacity="0.75"/>
    <circle cx="182" cy="182" r="46" opacity="0.45"/>
  </g>
  <circle cx="58" cy="58" r="15" fill="#2b2620"/>
  <circle cx="58" cy="58" r="6.5" fill="#e8dcc3"/>
  <circle cx="182" cy="182" r="15" fill="#2b2620"/>
  <circle cx="182" cy="182" r="6.5" fill="#e8dcc3"/>
  <rect x="112" y="112" width="16" height="16" fill="#2e6f6a"/>
  <circle cx="120" cy="120" r="34" fill="none" stroke="#2e6f6a" stroke-width="3" stroke-dasharray="6 5"/>
  <circle cx="152" cy="96" r="10" fill="#c9932b" stroke="#f7f2e7" stroke-width="3"/>
</svg>
"""


def fonte(tamanho, negrito=False):
    nome = "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf"
    for caminho in (f"/usr/share/fonts/truetype/dejavu/{nome}",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(caminho):
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default()


def cena(resultado, t=0.0, fase=0.0):
    cfg, resumo = resultado["config"], resultado["resumo"]
    L, C = cfg["sala"]["largura_m"], cfg["sala"]["comprimento_m"]
    im = Image.new("RGB", (W, H), PAREDE)
    dr = ImageDraw.Draw(im, "RGBA")
    dr.text((36, 26), "ARTE SONORA · ARA 896", font=fonte(25, True), fill=TINTA)
    dr.text((W - 36, 30), "SALA DE GALERIA · 127.0.0.1:8960",
            font=fonte(14), fill=(122, 108, 88), anchor="ra")
    # planta da sala (esquerda) — piso de tábuas e parede grossa
    x0, y0, x1, y1 = 40, 76, 660, 496
    esc = min((x1 - x0) / L, (y1 - y0) / C)
    px = lambda x: x0 + x * esc
    py = lambda y: y0 + y * esc
    dr.rectangle([px(0), py(0), px(L), py(C)], fill=PISO, outline=TINTA, width=7)
    for i in range(1, int(C * 2)):
        dr.line([px(0), py(i / 2), px(L), py(i / 2)], fill=TABUA, width=1)
    dr.rectangle([px(L / 2 - 0.5), py(C) - 4, px(L / 2 + 0.5), py(C) + 4],
                 fill=PAREDE)
    dr.text((px(L / 2), py(C) + 16), "porta", font=fonte(13), fill=TINTA,
            anchor="mm")
    # trajetos e visitantes no instante t
    for i, v in enumerate(cfg["visitantes"]):
        cor = CORES[i % len(CORES)]
        pontos = [(px(p[1]), py(p[2])) for p in v["trajeto"]]
        for a, b in zip(pontos, pontos[1:]):
            passos = 24
            for k in range(0, passos, 2):
                f1, f2 = k / passos, (k + 1) / passos
                dr.line([a[0] + (b[0] - a[0]) * f1, a[1] + (b[1] - a[1]) * f1,
                         a[0] + (b[0] - a[0]) * f2, a[1] + (b[1] - a[1]) * f2],
                        fill=cor + (170,), width=2)
        vx, vy = core.posicao_visitante(v, t)
        dr.ellipse([px(vx) - 10, py(vy) - 10, px(vx) + 10, py(vy) + 10],
                   fill=cor, outline=CREME, width=3)
        dr.text((px(vx) + 14, py(vy)), v["nome"], font=fonte(13, True),
                fill=TINTA, anchor="lm")
    # sensores com raio de escuta
    for s in cfg["sensores"]:
        r = s["raio_m"] * esc
        dr.ellipse([px(s["x"]) - r, py(s["y"]) - r, px(s["x"]) + r,
                    py(s["y"]) + r], fill=TEAL + (12,))
        dr.rectangle([px(s["x"]) - 6, py(s["y"]) - 6, px(s["x"]) + 6,
                      py(s["y"]) + 6], fill=TEAL, outline=CREME)
        rotulo = f"{s['nome']} ({s['tipo']})"
        if s["x"] > L * 0.75:
            dr.text((px(s["x"]) - 10, py(s["y"]) - 12), rotulo,
                    font=fonte(11), fill=(32, 81, 77), anchor="ra")
        else:
            dr.text((px(s["x"]) + 10, py(s["y"]) - 12), rotulo,
                    font=fonte(11), fill=(32, 81, 77))
    # alto-falantes com ondas concêntricas animadas
    for f in cfg["alto_falantes"]:
        for k in range(3):
            r = 16 + ((fase + k / 3) % 1.0) * 58
            alfa = int(190 * (1 - (r - 16) / 58))
            dr.ellipse([px(f["x"]) - r, py(f["y"]) - r, px(f["x"]) + r,
                        py(f["y"]) + r], outline=TERRA + (alfa,), width=3)
        dr.ellipse([px(f["x"]) - 12, py(f["y"]) - 12, px(f["x"]) + 12,
                    py(f["y"]) + 12], fill=TINTA)
        dr.ellipse([px(f["x"]) - 5, py(f["y"]) - 5, px(f["x"]) + 5,
                    py(f["y"]) + 5], fill=(232, 220, 195))
        dy = 24 if f["y"] < C / 2 else -24
        dr.text((px(f["x"]), py(f["y"]) + dy), f["nome"], font=fonte(13, True),
                fill=TINTA, anchor="mm")
    # placa de parede (direita), como as de museu
    dr.rectangle([692, 76, W - 36, 496], fill=(253, 250, 243),
                 outline=(216, 203, 176), width=2)
    x = 716
    dr.text((x, 98), "Maré de Dentro", font=fonte(21, True), fill=TINTA)
    dr.text((x, 128), "sensores simulados e escala", font=fonte(12),
            fill=(122, 108, 88))
    dr.text((x, 146), "pentatônica · 2026", font=fonte(12),
            fill=(122, 108, 88))
    linhas = [
        (f"{resumo['total_eventos']}", "eventos sonoros"),
        (f"{resumo['nivel_max_db']} dB", "nível máx. estimado"),
        (f"{resumo['nivel_medio_db']} dB", "nível médio estimado"),
        (f"{resumo['frequencia_min_hz']:.0f}–{resumo['frequencia_max_hz']:.0f} Hz",
         "faixa de notas"),
        (f"{cfg['teto_db']:g} dB", "teto de segurança"),
    ]
    y = 186
    for valor, rotulo in linhas:
        dr.line([x, y - 8, W - 60, y - 8], fill=OURO, width=2)
        dr.text((x, y), valor, font=fonte(23, True), fill=TINTA)
        dr.text((x, y + 30), rotulo.upper(), font=fonte(10),
                fill=(122, 108, 88))
        y += 56
    dr.text((x, y + 2), f"t = {t:.0f} s de {cfg['duracao_s']:g} s",
            font=fonte(13), fill=TERRA)
    return im


def main():
    resultado = core.demo()
    pasta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
    os.makedirs(pasta, exist_ok=True)
    with open(os.path.join(pasta, "logo.svg"), "w", encoding="utf-8") as f:
        f.write(LOGO)
    cena(resultado, t=12.0, fase=0.35).save(os.path.join(pasta, "print.png"))
    quadros = [cena(resultado, t=i * 24 / 23, fase=i / 8) for i in range(24)]
    quadros[0].save(os.path.join(pasta, "demo.gif"), save_all=True,
                    append_images=quadros[1:], duration=140, loop=0)
    print("assets gerados: logo.svg, print.png, demo.gif")


if __name__ == "__main__":
    main()
