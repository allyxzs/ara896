"""Núcleo do ARA 896 Arte Sonora.

Simula uma instalação sonora interativa: uma sala com alto-falantes e
sensores (presença, distância, luz, toque — todos simulados), visitantes
com trajeto determinístico e eventos sonoros quantizados numa escala
musical. O ganho cai com o inverso do quadrado da distância ao
alto-falante, o pan segue a posição do alto-falante na sala e o nível
estimado em dB é limitado por um teto de segurança auditiva.

Tudo é determinístico: mesma configuração, mesmos eventos, mesmo WAV,
mesmos SVGs byte a byte. Só biblioteca padrão, nenhum dado sai da máquina.
"""
import io
import math
import struct
import wave
from xml.sax.saxutils import escape

DATA_REFERENCIA = "2026-12-16"
TETO_DB_MAXIMO = 85.0          # acima disto a instalação recusa o teto
TETO_DB_PADRAO = 80.0
PASSO_S = 0.25                 # relógio da simulação
COOLDOWN_S = 1.5               # pausa mínima entre eventos do mesmo sensor
TAXA_WAV = 22050
TIPOS_SENSOR = ("presenca", "distancia", "luz", "toque")
# deslocamento de grau por tipo de sensor (matéria sonora de cada um)
DESLOCAMENTO_TIPO = {"presenca": 0, "distancia": 2, "luz": 4, "toque": -2}
DURACAO_EVENTO = {"presenca": 1.6, "distancia": 1.1, "luz": 2.2, "toque": 0.5}


class ErroArte(ValueError):
    """Configuração de instalação inválida."""


def _numero(valor, nome, minimo=None, maximo=None):
    try:
        v = float(valor)
    except (TypeError, ValueError):
        raise ErroArte(f"{nome} deve ser um número") from None
    if not math.isfinite(v):
        raise ErroArte(f"{nome} deve ser finito")
    if minimo is not None and v < minimo:
        raise ErroArte(f"{nome} deve ser >= {minimo}")
    if maximo is not None and v > maximo:
        raise ErroArte(f"{nome} deve ser <= {maximo}")
    return v


def _ponto(valor, nome, largura, comprimento):
    if not isinstance(valor, dict) or "x" not in valor or "y" not in valor:
        raise ErroArte(f"{nome} precisa de x e y")
    x = _numero(valor["x"], f"{nome}.x", 0, largura)
    y = _numero(valor["y"], f"{nome}.y", 0, comprimento)
    return x, y


def normalizar_config(bruta):
    """Valida e completa uma configuração de instalação (dict JSON)."""
    if not isinstance(bruta, dict):
        raise ErroArte("a configuração deve ser um objeto JSON")
    sala = bruta.get("sala") or {}
    largura = _numero(sala.get("largura_m", 10), "sala.largura_m", 2, 60)
    comprimento = _numero(sala.get("comprimento_m", 7),
                          "sala.comprimento_m", 2, 60)
    duracao = _numero(bruta.get("duracao_s", 24), "duracao_s", 1, 300)
    sensibilidade = _numero(bruta.get("sensibilidade", 0.6),
                            "sensibilidade", 0, 1)
    teto = _numero(bruta.get("teto_db", TETO_DB_PADRAO), "teto_db", 40, 120)
    if teto > TETO_DB_MAXIMO:
        raise ErroArte(
            f"teto_db {teto:g} acima do máximo de segurança "
            f"{TETO_DB_MAXIMO:g} dB — baixe o teto para proteger a audição")
    escala_bruta = bruta.get("escala") or {}
    intervalos = escala_bruta.get("intervalos", [0, 2, 4, 7, 9])
    if (not isinstance(intervalos, list) or not intervalos
            or any(not isinstance(i, (int, float)) or isinstance(i, bool)
                   for i in intervalos)):
        raise ErroArte("escala.intervalos deve ser uma lista de semitons")
    intervalos = sorted({int(i) % 12 for i in intervalos})
    escala = {
        "nome": str(escala_bruta.get("nome", "pentatônica maior")),
        "raiz_hz": _numero(escala_bruta.get("raiz_hz", 220.0),
                           "escala.raiz_hz", 40, 1000),
        "intervalos": intervalos,
    }
    falantes = []
    for i, f in enumerate(bruta.get("alto_falantes") or []):
        x, y = _ponto(f, f"alto_falantes[{i}]", largura, comprimento)
        falantes.append({"nome": str(f.get("nome", f"F{i + 1}")),
                         "x": x, "y": y})
    if not falantes:
        raise ErroArte("a instalação precisa de ao menos um alto-falante")
    sensores = []
    for i, s in enumerate(bruta.get("sensores") or []):
        tipo = str(s.get("tipo", "presenca"))
        if tipo not in TIPOS_SENSOR:
            raise ErroArte(f"sensores[{i}].tipo deve ser um de "
                           + ", ".join(TIPOS_SENSOR))
        x, y = _ponto(s, f"sensores[{i}]", largura, comprimento)
        sensores.append({
            "nome": str(s.get("nome", f"S{i + 1}")), "tipo": tipo,
            "x": x, "y": y,
            "raio_m": _numero(s.get("raio_m", 2.5), f"sensores[{i}].raio_m",
                              0.3, 30),
        })
    if not sensores:
        raise ErroArte("a instalação precisa de ao menos um sensor")
    visitantes = []
    for i, v in enumerate(bruta.get("visitantes") or []):
        trajeto = []
        for j, ponto in enumerate(v.get("trajeto") or []):
            if not (isinstance(ponto, (list, tuple)) and len(ponto) == 3):
                raise ErroArte(
                    f"visitantes[{i}].trajeto[{j}] deve ser [t, x, y]")
            t = _numero(ponto[0], f"visitantes[{i}].trajeto[{j}][0]", 0,
                        duracao)
            x = _numero(ponto[1], f"visitantes[{i}].trajeto[{j}][1]", 0,
                        largura)
            y = _numero(ponto[2], f"visitantes[{i}].trajeto[{j}][2]", 0,
                        comprimento)
            trajeto.append([t, x, y])
        if not trajeto:
            raise ErroArte(f"visitantes[{i}] precisa de um trajeto")
        trajeto.sort(key=lambda p: p[0])
        visitantes.append({"nome": str(v.get("nome", f"Visitante {i + 1}")),
                           "trajeto": trajeto})
    if not visitantes:
        raise ErroArte("a instalação precisa de ao menos um visitante "
                       "(simulado) para reagir")
    return {
        "nome": str(bruta.get("nome", "Instalação sem título")),
        "data_referencia": str(bruta.get("data_referencia",
                                         DATA_REFERENCIA)),
        "sala": {"largura_m": largura, "comprimento_m": comprimento},
        "duracao_s": duracao,
        "sensibilidade": sensibilidade,
        "teto_db": teto,
        "escala": escala,
        "alto_falantes": falantes,
        "sensores": sensores,
        "visitantes": visitantes,
    }


def posicao_visitante(visitante, t):
    """Posição (x, y) interpolada linearmente no trajeto, no instante t."""
    trajeto = visitante["trajeto"]
    if t <= trajeto[0][0]:
        return trajeto[0][1], trajeto[0][2]
    for (t0, x0, y0), (t1, x1, y1) in zip(trajeto, trajeto[1:]):
        if t <= t1:
            f = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
    return trajeto[-1][1], trajeto[-1][2]


def quantizar(grau, escala):
    """Grau (pode ser negativo) -> (semitom, frequência) na escala."""
    intervalos = escala["intervalos"]
    oitava, resto = divmod(int(grau), len(intervalos))
    semitom = oitava * 12 + intervalos[resto]
    frequencia = escala["raiz_hz"] * 2 ** (semitom / 12)
    return semitom, frequencia


def _distancia(ax, ay, bx, by):
    return math.hypot(ax - bx, ay - by)


def simular(bruta):
    """Roda a instalação: sensores reagem aos visitantes e geram eventos."""
    cfg = normalizar_config(bruta)
    largura = cfg["sala"]["largura_m"]
    limiar = 1.0 - cfg["sensibilidade"]   # sensibilidade alta = dispara fácil
    ultimo_disparo = {s["nome"]: -1e9 for s in cfg["sensores"]}
    eventos = []
    passos = int(round(cfg["duracao_s"] / PASSO_S))
    for passo in range(passos + 1):
        t = round(passo * PASSO_S, 6)
        posicoes = [(v["nome"],) + posicao_visitante(v, t)
                    for v in cfg["visitantes"]]
        for indice, sensor in enumerate(cfg["sensores"]):
            if t - ultimo_disparo[sensor["nome"]] < COOLDOWN_S:
                continue
            nome_v, vx, vy = min(
                posicoes,
                key=lambda p: _distancia(sensor["x"], sensor["y"], p[1], p[2]))
            d_sensor = _distancia(sensor["x"], sensor["y"], vx, vy)
            if sensor["tipo"] == "toque":
                intensidade = 1.0 if d_sensor <= 0.6 else 0.0
            elif sensor["tipo"] == "luz":
                # luz simulada: poça de luz no centro da sala + proximidade
                centro = _distancia(vx, vy, largura / 2,
                                    cfg["sala"]["comprimento_m"] / 2)
                intensidade = max(0.0, 1.0 - d_sensor / sensor["raio_m"]) \
                    * max(0.25, 1.0 - centro / max(largura, 1.0))
            else:
                intensidade = max(0.0, 1.0 - d_sensor / sensor["raio_m"])
            if intensidade <= 0 or intensidade < limiar:
                continue
            ultimo_disparo[sensor["nome"]] = t
            grau = (indice * 2 + DESLOCAMENTO_TIPO[sensor["tipo"]]
                    + round(intensidade * 4))
            semitom, frequencia = quantizar(grau, cfg["escala"])
            falante = min(cfg["alto_falantes"],
                          key=lambda f: _distancia(sensor["x"], sensor["y"],
                                                   f["x"], f["y"]))
            d_falante = _distancia(sensor["x"], sensor["y"],
                                   falante["x"], falante["y"])
            # inverso do quadrado: longe do alto-falante, som mais fraco
            ganho = (0.2 + 0.6 * intensidade) / (1.0 + (d_falante / 4.0) ** 2)
            pan = max(-1.0, min(1.0, 2.0 * falante["x"] / largura - 1.0))
            # nível estimado no visitante: referência 85 dB a 1 m com ganho 1
            d_ouvido = max(0.5, _distancia(vx, vy, falante["x"], falante["y"]))
            nivel = 85.0 + 20 * math.log10(max(ganho, 1e-6)) \
                - 20 * math.log10(d_ouvido)
            limitado = False
            if nivel > cfg["teto_db"]:
                ganho *= 10 ** ((cfg["teto_db"] - nivel) / 20)
                nivel = cfg["teto_db"]
                limitado = True
            eventos.append({
                "tempo_s": t,
                "sensor": sensor["nome"],
                "tipo": sensor["tipo"],
                "visitante": nome_v,
                "distancia_m": round(d_sensor, 3),
                "intensidade": round(intensidade, 3),
                "grau": grau,
                "semitom": semitom,
                "frequencia_hz": round(frequencia, 2),
                "alto_falante": falante["nome"],
                "ganho": round(ganho, 4),
                "pan": round(pan, 3),
                "nivel_db_estimado": round(nivel, 1),
                "limitado": limitado,
                "duracao_s": DURACAO_EVENTO[sensor["tipo"]],
            })
    por_sensor, por_tipo = {}, {}
    for e in eventos:
        por_sensor[e["sensor"]] = por_sensor.get(e["sensor"], 0) + 1
        por_tipo[e["tipo"]] = por_tipo.get(e["tipo"], 0) + 1
    niveis = [e["nivel_db_estimado"] for e in eventos]
    segundos = int(math.ceil(cfg["duracao_s"]))
    serie = []
    for s in range(segundos):
        do_segundo = [e for e in eventos if s <= e["tempo_s"] < s + 1]
        serie.append({
            "tempo_s": s,
            "eventos": len(do_segundo),
            "nivel_max_db": max((e["nivel_db_estimado"] for e in do_segundo),
                                default=None),
            "intensidade_media": round(
                sum(e["intensidade"] for e in do_segundo) / len(do_segundo), 3)
            if do_segundo else 0.0,
        })
    resumo = {
        "total_eventos": len(eventos),
        "por_sensor": por_sensor,
        "por_tipo": por_tipo,
        "nivel_max_db": max(niveis) if niveis else None,
        "nivel_medio_db": round(sum(niveis) / len(niveis), 1) if niveis else None,
        "eventos_limitados": sum(1 for e in eventos if e["limitado"]),
        "frequencia_min_hz": min((e["frequencia_hz"] for e in eventos),
                                 default=None),
        "frequencia_max_hz": max((e["frequencia_hz"] for e in eventos),
                                 default=None),
        "teto_db": cfg["teto_db"],
    }
    return {
        "nome": cfg["nome"],
        "data_referencia": cfg["data_referencia"],
        "config": cfg,
        "eventos": eventos,
        "resumo": resumo,
        "serie_temporal": serie,
        "aviso_seguranca": (
            "Níveis em dB são estimativas de projeto (referência de 85 dB "
            "a 1 m com ganho 1), não medição. Mantenha a instalação abaixo "
            "de limites confortáveis de audição e meça no local antes de "
            "abrir ao público."),
    }


def config_demo():
    """Instalação fictícia fixa da demo: galeria 10×7 m, 4 falantes."""
    return {
        "nome": "Maré de Dentro — instalação para galeria",
        "data_referencia": DATA_REFERENCIA,
        "sala": {"largura_m": 10, "comprimento_m": 7},
        "duracao_s": 24,
        "sensibilidade": 0.65,
        "teto_db": 80,
        "escala": {"nome": "pentatônica maior", "raiz_hz": 220.0,
                   "intervalos": [0, 2, 4, 7, 9]},
        "alto_falantes": [
            {"nome": "F1", "x": 0.4, "y": 0.4},
            {"nome": "F2", "x": 9.6, "y": 0.4},
            {"nome": "F3", "x": 0.4, "y": 6.6},
            {"nome": "F4", "x": 9.6, "y": 6.6},
        ],
        "sensores": [
            {"nome": "porta", "tipo": "presenca", "x": 5.0, "y": 0.8,
             "raio_m": 2.6},
            {"nome": "parede-oeste", "tipo": "distancia", "x": 1.2, "y": 3.5,
             "raio_m": 3.0},
            {"nome": "claraboia", "tipo": "luz", "x": 5.0, "y": 3.5,
             "raio_m": 3.4},
            {"nome": "escultura", "tipo": "toque", "x": 7.6, "y": 4.6,
             "raio_m": 1.0},
            {"nome": "parede-leste", "tipo": "distancia", "x": 8.8, "y": 2.2,
             "raio_m": 3.0},
            {"nome": "fundo", "tipo": "presenca", "x": 5.0, "y": 6.2,
             "raio_m": 2.6},
        ],
        "visitantes": [
            {"nome": "Ana", "trajeto": [[0, 5.0, 0.4], [6, 3.0, 2.6],
                                        [12, 5.0, 3.6], [18, 7.6, 4.6],
                                        [24, 5.0, 6.0]]},
            {"nome": "Beto", "trajeto": [[0, 8.6, 1.0], [8, 8.8, 2.4],
                                         [16, 6.4, 5.4], [24, 2.0, 6.2]]},
            {"nome": "Cida", "trajeto": [[0, 1.4, 6.0], [8, 1.2, 3.6],
                                         [16, 4.2, 3.4], [24, 8.8, 6.0]]},
        ],
    }


def config_ajustada(visitantes=3, sensibilidade=0.65, teto_db=80):
    """Demo com N visitantes gerados deterministicamente (para a UI)."""
    cfg = config_demo()
    n = max(1, min(8, int(visitantes)))
    base = cfg["visitantes"]
    gerados = []
    for i in range(n):
        if i < len(base):
            gerados.append(base[i])
        else:
            fase = i * 1.7
            trajeto = []
            for t in (0, 6, 12, 18, 24):
                x = 5.0 + 3.6 * math.sin(fase + t / 24 * 2 * math.pi)
                y = 3.5 + 2.6 * math.cos(fase * 0.9 + t / 24 * 2 * math.pi)
                trajeto.append([t, round(max(0.4, min(9.6, x)), 2),
                                round(max(0.4, min(6.6, y)), 2)])
            gerados.append({"nome": f"Visitante {i + 1}", "trajeto": trajeto})
    cfg["visitantes"] = gerados
    cfg["sensibilidade"] = _numero(sensibilidade, "sensibilidade", 0, 1)
    cfg["teto_db"] = _numero(teto_db, "teto_db", 40, 120)
    return cfg


def demo():
    return simular(config_demo())


# ---------------------------------------------------------------- WAV

def renderizar_wav(resultado, taxa=TAXA_WAV):
    """Paisagem sonora estéreo procedural: senoides + harmônicos, pan."""
    duracao = resultado["config"]["duracao_s"]
    total = int(round(duracao * taxa))
    esq = [0.0] * total
    dir_ = [0.0] * total
    for e in resultado["eventos"]:
        inicio = int(e["tempo_s"] * taxa)
        n = int(e["duracao_s"] * taxa)
        freq = e["frequencia_hz"]
        # pan de potência constante
        angulo = (e["pan"] + 1.0) * math.pi / 4.0
        g_esq = e["ganho"] * math.cos(angulo)
        g_dir = e["ganho"] * math.sin(angulo)
        for i in range(n):
            idx = inicio + i
            if idx >= total:
                break
            t = i / taxa
            envelope = min(1.0, t / 0.03) * math.exp(-2.6 * t / e["duracao_s"])
            onda = (math.sin(2 * math.pi * freq * t)
                    + 0.35 * math.sin(4 * math.pi * freq * t)
                    + 0.12 * math.sin(6 * math.pi * freq * t)) / 1.47
            esq[idx] += onda * envelope * g_esq
            dir_[idx] += onda * envelope * g_dir
    pico = max([abs(v) for v in esq + dir_] or [0.0])
    escala = 0.89 / pico if pico > 0.89 else 1.0
    quadros = bytearray()
    for l, r in zip(esq, dir_):
        quadros += struct.pack(
            "<hh",
            int(max(-1.0, min(1.0, l * escala)) * 32767),
            int(max(-1.0, min(1.0, r * escala)) * 32767))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes(bytes(quadros))
    return buffer.getvalue()


def escrever_wav(caminho, resultado, taxa=TAXA_WAV):
    with open(caminho, "wb") as f:
        f.write(renderizar_wav(resultado, taxa))


# ---------------------------------------------------------------- SVGs

def mapa_svg(resultado):
    """Planta da sala: falantes com ondas, sensores, trajetos, visitantes."""
    cfg = resultado["config"]
    largura = cfg["sala"]["largura_m"]
    comprimento = cfg["sala"]["comprimento_m"]
    W, H, M = 760, 560, 56
    escala_x = (W - 2 * M) / largura
    escala_y = (H - 2 * M - 30) / comprimento
    esc = min(escala_x, escala_y)

    def px(x):
        return M + x * esc

    def py(y):
        return M + 30 + y * esc

    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}">',
        f'<rect width="{W}" height="{H}" fill="#f4efe6"/>',
        f'<text x="{M}" y="34" font-family="sans-serif" font-size="19" '
        f'font-weight="bold" fill="#2b2620">Mapa da sala — '
        f'{escape(cfg["nome"])}</text>',
        # piso de tábuas
        f'<rect x="{px(0):.1f}" y="{py(0):.1f}" width="{largura * esc:.1f}" '
        f'height="{comprimento * esc:.1f}" fill="#d9b98c" '
        f'stroke="#2b2620" stroke-width="5"/>',
    ]
    for i in range(1, int(comprimento * 2)):
        y = py(i / 2)
        partes.append(f'<line x1="{px(0):.1f}" y1="{y:.1f}" '
                      f'x2="{px(largura):.1f}" y2="{y:.1f}" '
                      f'stroke="#c4a271" stroke-width="1"/>')
    # porta na parede sul
    partes.append(
        f'<rect x="{px(largura / 2 - 0.5):.1f}" y="{py(comprimento) - 3:.1f}" '
        f'width="{1.0 * esc:.1f}" height="7" fill="#f4efe6"/>'
        f'<text x="{px(largura / 2):.1f}" y="{py(comprimento) + 22:.1f}" '
        f'font-family="sans-serif" font-size="12" text-anchor="middle" '
        f'fill="#2b2620">porta</text>')
    cores = ["#b3543f", "#2e6f6a", "#c9932b", "#5a4a7a",
             "#7a3b2e", "#33691e", "#455a64", "#8e5b2f"]
    for i, v in enumerate(cfg["visitantes"]):
        pontos = " ".join(f"{px(p[1]):.1f},{py(p[2]):.1f}"
                          for p in v["trajeto"])
        cor = cores[i % len(cores)]
        partes.append(f'<polyline points="{pontos}" fill="none" '
                      f'stroke="{cor}" stroke-width="2" '
                      f'stroke-dasharray="5 4" opacity="0.75"/>')
        x0, y0 = v["trajeto"][0][1], v["trajeto"][0][2]
        partes.append(
            f'<circle cx="{px(x0):.1f}" cy="{py(y0):.1f}" r="8" fill="{cor}" '
            f'stroke="#f4efe6" stroke-width="2"/>'
            f'<text x="{px(x0) + 11:.1f}" y="{py(y0) + 4:.1f}" '
            f'font-family="sans-serif" font-size="12" fill="#2b2620">'
            f'{escape(v["nome"])}</text>')
    for s in cfg["sensores"]:
        partes.append(
            f'<circle cx="{px(s["x"]):.1f}" cy="{py(s["y"]):.1f}" '
            f'r="{s["raio_m"] * esc:.1f}" fill="#2e6f6a" opacity="0.07"/>'
            f'<rect x="{px(s["x"]) - 6:.1f}" y="{py(s["y"]) - 6:.1f}" '
            f'width="12" height="12" fill="#2e6f6a" stroke="#f4efe6"/>'
            f'<text x="{px(s["x"]) + 9:.1f}" y="{py(s["y"]) - 8:.1f}" '
            f'font-family="sans-serif" font-size="11" fill="#20514d">'
            f'{escape(s["nome"])} ({escape(s["tipo"])})</text>')
    for f in cfg["alto_falantes"]:
        for r in (18, 34, 50):
            partes.append(
                f'<circle cx="{px(f["x"]):.1f}" cy="{py(f["y"]):.1f}" '
                f'r="{r}" fill="none" stroke="#b3543f" stroke-width="1.6" '
                f'opacity="{0.55 - r / 130:.2f}"/>')
        partes.append(
            f'<circle cx="{px(f["x"]):.1f}" cy="{py(f["y"]):.1f}" r="11" '
            f'fill="#2b2620"/><circle cx="{px(f["x"]):.1f}" '
            f'cy="{py(f["y"]):.1f}" r="5" fill="#e8dcc3"/>'
            f'<text x="{px(f["x"]):.1f}" y="{py(f["y"]) - 16:.1f}" '
            f'font-family="sans-serif" font-size="12" font-weight="bold" '
            f'text-anchor="middle" fill="#2b2620">{escape(f["nome"])}</text>')
    partes.append(
        f'<text x="{M}" y="{H - 14}" font-family="sans-serif" '
        f'font-size="12" fill="#5c5347">sala {largura:g}×{comprimento:g} m · '
        f'{len(cfg["alto_falantes"])} alto-falantes · '
        f'{len(cfg["sensores"])} sensores · '
        f'{resultado["resumo"]["total_eventos"]} eventos em '
        f'{cfg["duracao_s"]:g} s · teto {cfg["teto_db"]:g} dB</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"


def grafico_svg(resultado=None):
    """Eventos por segundo (barras) e nível máximo estimado (linha)."""
    r = resultado if resultado is not None else demo()
    serie = r["serie_temporal"]
    W, H, M = 760, 420, 56
    base, topo = H - 58, 64
    max_eventos = max([s["eventos"] for s in serie] + [1])
    teto = r["config"]["teto_db"]
    largura_barra = (W - 2 * M) / max(len(serie), 1)

    def y_db(db):
        return base - (db - 40) / max(teto - 40, 1) * (base - topo)

    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}">',
        f'<rect width="{W}" height="{H}" fill="#f4efe6"/>',
        f'<text x="{M}" y="34" font-family="sans-serif" font-size="19" '
        f'font-weight="bold" fill="#2b2620">Intensidade da instalação — '
        f'eventos e nível por segundo</text>',
        f'<text x="{M}" y="54" font-family="sans-serif" font-size="12" '
        f'fill="#5c5347">{escape(r["nome"])} · demo de '
        f'{r["config"]["duracao_s"]:g} s · teto de segurança '
        f'{teto:g} dB</text>',
    ]
    for db in range(40, int(teto) + 1, 10):
        y = y_db(db)
        partes.append(
            f'<line x1="{M}" y1="{y:.1f}" x2="{W - M}" y2="{y:.1f}" '
            f'stroke="#ddd2bd"/><text x="{M - 8}" y="{y + 4:.1f}" '
            f'font-family="sans-serif" font-size="11" text-anchor="end" '
            f'fill="#5c5347">{db} dB</text>')
    for i, s in enumerate(serie):
        x = M + i * largura_barra
        h = s["eventos"] / max_eventos * (base - topo) * 0.55
        partes.append(
            f'<rect x="{x + 1:.1f}" y="{base - h:.1f}" '
            f'width="{max(largura_barra - 2, 1):.1f}" height="{h:.1f}" '
            f'fill="#c9932b" opacity="0.85"/>')
        if i % 4 == 0:
            partes.append(
                f'<text x="{x + largura_barra / 2:.1f}" y="{base + 18}" '
                f'font-family="sans-serif" font-size="11" '
                f'text-anchor="middle" fill="#5c5347">{s["tempo_s"]}s</text>')
    pontos = []
    for i, s in enumerate(serie):
        if s["nivel_max_db"] is not None:
            x = M + (i + 0.5) * largura_barra
            pontos.append(f"{x:.1f},{y_db(s['nivel_max_db']):.1f}")
    if pontos:
        partes.append(f'<polyline points="{" ".join(pontos)}" fill="none" '
                      f'stroke="#b3543f" stroke-width="2.5"/>')
        for p in pontos:
            x, y = p.split(",")
            partes.append(f'<circle cx="{x}" cy="{y}" r="3.2" '
                          f'fill="#b3543f"/>')
    y_teto = y_db(teto)
    partes.append(
        f'<line x1="{M}" y1="{y_teto:.1f}" x2="{W - M}" y2="{y_teto:.1f}" '
        f'stroke="#b3543f" stroke-dasharray="6 4"/>'
        f'<text x="{W - M}" y="{y_teto - 6:.1f}" font-family="sans-serif" '
        f'font-size="11" text-anchor="end" fill="#b3543f">'
        f'teto {teto:g} dB</text>')
    partes.append(
        f'<line x1="{M}" y1="{base}" x2="{W - M}" y2="{base}" '
        f'stroke="#2b2620" stroke-width="2"/>'
        f'<text x="{M}" y="{H - 12}" font-family="sans-serif" '
        f'font-size="12" fill="#5c5347">barras douradas: eventos/s · '
        f'linha terracota: nível máximo estimado (dB) · '
        f'{r["resumo"]["total_eventos"]} eventos no total</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"
