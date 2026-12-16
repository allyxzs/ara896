# ARA 896 — Arte Sonora

![Demonstração do Arte Sonora](assets/demo.gif)

<img src="assets/logo.svg" width="96" align="left" alt="Logo do ARA 896">

**Som como matéria: a sala escuta quem entra e responde em notas.**

Uma instalação sonora interativa que você projeta e testa na sua
máquina, sem hardware e sem nuvem: uma sala com alto-falantes nas
paredes e sensores **simulados** (presença, distância, luz e toque)
reage aos visitantes que a atravessam. Cada aproximação vira um evento
sonoro quantizado numa escala musical, com ganho pelo inverso do
quadrado da distância, pan pela posição do alto-falante e um **teto de
segurança** para o nível estimado em dB. Dá para ouvir o resultado:
a paisagem sonora sai em WAV estéreo procedural.

![Sala de galeria do ARA 896, vista de cima](assets/print.png)

## O que ele faz

- **Simula a instalação** a cada 0,25 s: visitantes seguem trajetos
  determinísticos, cada sensor mede o visitante mais próximo e dispara
  quando a intensidade passa do limiar da sensibilidade (com pausa
  mínima de 1,5 s por sensor, para a sala respirar).
- **Quatro matérias de sensor**: presença e distância respondem à
  proximidade, luz combina proximidade com a poça de luz no centro da
  sala e toque só dispara a até 0,6 m da obra — cada tipo tem seu
  deslocamento de grau e sua duração de nota.
- **Notas sempre na escala**: o grau do evento (sensor + tipo +
  intensidade) é quantizado nos intervalos da escala configurada —
  pentatônica maior a partir de 220 Hz na demo, mas qualquer escala
  serve.
- **Espaço audível**: o evento sai pelo alto-falante mais próximo do
  sensor, o ganho cai com o inverso do quadrado da distância até ele e
  o pan (potência constante) segue a posição do alto-falante na sala.
- **Segurança auditiva de projeto**: o nível estimado no visitante
  (referência de 85 dB a 1 m com ganho 1) nunca passa do teto
  configurado — o ganho é reduzido e o evento é marcado como
  `LIMITADO`. Tetos acima de 85 dB são recusados.
- **Paisagem sonora em WAV**: senoides com harmônicos e envelope por
  evento, misturadas em estéreo com o pan de cada alto-falante.
- **Mapa da sala em SVG**: planta com piso de tábuas, porta, falantes
  com ondas concêntricas, sensores com raio de escuta e trajetos.

## Exemplo real (demo offline, valores conferidos)

A demo é a instalação fictícia “Maré de Dentro”: galeria de 10×7 m,
4 alto-falantes nos cantos, 6 sensores, 3 visitantes (Ana, Beto e
Cida) atravessando a sala em 24 s.

```text
ARA 896 · Arte Sonora — Maré de Dentro — instalação para galeria
  sala 10×7 m · 4 alto-falantes · 6 sensores · 3 visitantes · 24 s
  escala pentatônica maior (raiz 220 Hz) · sensibilidade 0.65 · teto 80 dB
  eventos 37 (distancia=16, luz=9, presenca=9, toque=3) · nível máx. estimado 76.7 dB · médio 64.6 dB · limitados 0
  notas de 277.18 a 1479.98 Hz
     0.00s porta         presenca   329.63 Hz → F1 ganho 0.3034 pan -0.92 · 61.4 dB
     0.00s parede-leste  distancia  1108.73 Hz → F2 ganho 0.448 pan 0.92 · 76.7 dB
     1.50s porta         presenca   329.63 Hz → F1 ganho 0.2913 pan -0.92 · 62.0 dB
```

- Com 8 visitantes, sensibilidade máxima e teto de 65 dB, a mesma sala
  gera **96 eventos** e **30 deles são limitados** pelo teto — nenhum
  passa de 65,0 dB estimados.
- Mesma configuração, mesmos eventos, mesmo WAV e mesmos SVGs,
  byte a byte, sempre.

![Eventos e nível estimado por segundo na demo](assets/grafico.svg)

## Como rodar

Só Python 3.10+ da biblioteca padrão — nenhuma dependência.

```bash
./bin/ara896 demo                                     # demonstração offline
./bin/ara896 instalacao exemplo/instalacao.json       # simula a sua instalação
./bin/ara896 instalacao exemplo/instalacao.json --json
./bin/ara896 wav exemplo/instalacao.json paisagem.wav # ouve a sala (WAV estéreo)
./bin/ara896 wav paisagem.wav                         # idem, com a demo
./bin/ara896 mapa exemplo/instalacao.json mapa.svg    # planta da sala
./bin/ara896 grafico                                  # regera assets/grafico.svg
./bin/ara896 serve                                    # http://127.0.0.1:8960
./bin/ara896 --version
```

A configuração é um JSON simples — sala, alto-falantes, sensores,
escala, sensibilidade, teto e visitantes com trajeto `[t, x, y]`.
Veja [`exemplo/instalacao.json`](exemplo/instalacao.json), que é a
própria instalação da demo.

## Interface web

Em `http://127.0.0.1:8960` (só localhost) fica a **sala de galeria
vista de cima**: planta com piso de tábuas e porta, alto-falantes nos
cantos emitindo ondas concêntricas animadas, sensores com seu raio de
escuta, trajetos tracejados dos visitantes e, ao lado, a placa de
parede da obra — onde você ajusta visitantes, sensibilidade e teto de
segurança e remonta a instalação de verdade, via API, com o catálogo
de eventos recalculado na hora.

## API JSON

| Rota | O que devolve |
|---|---|
| `GET /api/health` | `{"ok": true, "agente": "ara896", "porta": 8960}` |
| `GET /api/demo` | simulação completa da demo (eventos, resumo, série) |
| `GET /api/mapa.svg` | planta da sala da demo em SVG |
| `POST /api/instalacao` | simula uma configuração completa **ou** o atalho `{"visitantes": 5, "sensibilidade": 0.8, "teto_db": 75}`; devolve eventos, resumo e `mapa_svg` |

## Testes

```bash
make test    # unittest: núcleo, WAV, SVGs, CLI e servidor
make check   # testes + gráfico byte a byte + exemplo (instalação/WAV/mapa)
```

## Privacidade e segurança auditiva

Tudo roda na sua máquina: servidor só em `127.0.0.1`, sem rede externa,
sem telemetria, sem conta. Os sensores e visitantes são simulados —
nenhum dado de pessoas reais entra ou sai.

> ⚠ Os níveis em dB são **estimativas de projeto** (referência de
> 85 dB a 1 m com ganho 1), não medição acústica. Mantenha a instalação
> abaixo de limites confortáveis de audição, respeite o teto
> configurado e meça o nível real no local, com medidor apropriado,
> antes de abrir ao público.

## Licença

MIT — Copyright (c) 2026 allyxzs. Veja [LICENSE](LICENSE).
