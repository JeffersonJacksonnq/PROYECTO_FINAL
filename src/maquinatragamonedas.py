import math
import os
import random

import numpy as np
import pygame

try:
    from src.billetera import obtener_saldo, establecer_saldo
except ImportError:
    from billetera import obtener_saldo, establecer_saldo

try:
    from src.estilo_casino import (
        PALETA,
        GestorTextosFlotantes,
        dibujar_chanchito,
        dibujar_marco_grupo,
        dibujar_boton_casino,
    )
except ImportError:
    from estilo_casino import (
        PALETA,
        GestorTextosFlotantes,
        dibujar_chanchito,
        dibujar_marco_grupo,
        dibujar_boton_casino,
    )


# ══════════════════════════════════════════════════════════════════════
#  SÍMBOLOS Y PAGOS
# ══════════════════════════════════════════════════════════════════════
SIMBOLOS = [
    {"id": "cereza",     "nombre": "Cereza",     "peso": 24, "pagos": {3: 1.5, 4: 4.0,  5: 12.0}},
    {"id": "marraqueta", "nombre": "Marraqueta", "peso": 21, "pagos": {3: 2.0, 4: 6.0,  5: 20.0}},
    {"id": "pescado",    "nombre": "Pescado",    "peso": 18, "pagos": {3: 3.0, 4: 10.0, 5: 35.0}},
    {"id": "esmeralda",  "nombre": "Esmeralda",  "peso": 15, "pagos": {3: 5.0, 4: 18.0, 5: 60.0}},
    {"id": "diamante",   "nombre": "Diamante",   "peso": 12, "pagos": {3: 8.0, 4: 30.0, 5: 100.0}},
    {"id": "chanchito",  "nombre": "Chanchito",  "peso": 10, "pagos": {3: 15.0, 4: 50.0, 5: 250.0}},
]

MAPA_SIMBOLOS = {s["id"]: s for s in SIMBOLOS}
IDS_SIMBOLOS = [s["id"] for s in SIMBOLOS]
PESOS_SIMBOLOS = [s["peso"] for s in SIMBOLOS]
SIMBOLOS_ALTOS = {"esmeralda", "diamante", "chanchito"}

MIN_APUESTA = 10
_CACHE_SIMBOLOS = {}
_CACHE_FANTASMAS = {}
_CACHE_GLOW = {}
_CACHE_FUENTES_TM = {}


def _fuente_tm(tamano, bold=True, mono=False):
    tamano = max(10, int(round(tamano)))
    clave = (tamano, bold, mono)
    if clave in _CACHE_FUENTES_TM:
        return _CACHE_FUENTES_TM[clave]

    familia = (
        "JetBrains Mono,Ubuntu Mono,DejaVu Sans Mono,Liberation Mono,Noto Sans Mono,Menlo,SF Mono,Consolas"
        if mono
        else "Inter,Ubuntu,DejaVu Sans,Liberation Sans,Noto Sans,Helvetica Neue,Arial"
    )
    f = pygame.font.SysFont(familia, tamano, bold=bold)
    _CACHE_FUENTES_TM[clave] = f
    return f


def _construir_tabla_combinaciones():
    lista = []
    for simb in SIMBOLOS:
        for cantidad, mult in simb["pagos"].items():
            lista.append({
                "id": simb["id"],
                "nombre": simb["nombre"],
                "cantidad": cantidad,
                "mult": mult,
            })
    lista.sort(key=lambda item: (item["mult"], item["cantidad"]))
    return lista


TABLA_COMBINACIONES = _construir_tabla_combinaciones()


# ══════════════════════════════════════════════════════════════════════
#  NIVELES DE PREMIO Y FRASES
# ══════════════════════════════════════════════════════════════════════
TIERS = {
    1: {"monedas": 16,  "billetes": 0,  "shake": (8.5,  8.5,  430), "flash": 35,  "conteo": 950,  "titulo": None},
    2: {"monedas": 38,  "billetes": 10, "shake": (12.5, 12.0, 550), "flash": 85,  "conteo": 1550, "titulo": "¡BUEN PREMIO!"},
    3: {"monedas": 75,  "billetes": 24, "shake": (17.5, 16.5, 740), "flash": 135, "conteo": 2350, "titulo": "¡BIG WIN!"},
    4: {"monedas": 120, "billetes": 42, "shake": (22.5, 21.0, 920), "flash": 185, "conteo": 3050, "titulo": "¡¡MEGA WIN!!"},
    5: {"monedas": 200, "billetes": 70, "shake": (28.0, 26.0, 1250),"flash": 240, "conteo": 4250, "titulo": "¡¡¡JACKPOT!!!"},
}

FRASES_GANAR = {
    1: [
        "¡Pagó! {cant}x {nombre} (x{mult}) -> +${premio}",
        "Algo es algo: {cant}x {nombre} te deja +${premio}",
        "La chancha suelta unas monedas: +${premio} ({cant}x {nombre})",
    ],
    2: [
        "¡Buen tiro! {cant}x {nombre} (x{mult}) -> +${premio}",
        "¡Ahí sí! {cant}x {nombre} y se te llena el bolsillo: +${premio}",
    ],
    3: [
        "¡BIG WIN! {cant}x {nombre} (x{mult}) -> +${premio}",
        "¡Se cayó la máquina! {cant}x {nombre} -> +${premio}",
    ],
    4: [
        "¡¡MEGA WIN!! {cant}x {nombre} (x{mult}) -> +${premio}",
        "¡Esto no pasa dos veces! {cant}x {nombre} -> +${premio}",
    ],
    5: [
        "JACKPOT: 5x Chanchito (x{mult}) -> +${premio}",
    ],
}

FRASES_PERDER = [
    "Sin premio esta vez. ¡Tira de nuevo!",
    "La chancha no quiso soltar nada.",
    "Nada... la máquina se ríe bajito.",
    "Vacío total. El casino sonríe.",
    "Ni una cereza. Así es esto, compadre.",
    "El Chanchito te guiñó el ojo y se fue.",
]

FRASES_CASI = [
    "¡Uy, casi! {cant}x {nombre} en la línea...",
    "¡Qué cerca! Solo te faltó un {nombre}.",
    "Se asomaron {cant} {nombre} y no alcanzó. ¡Otra!",
]

FRASES_ESCAPO = [
    "¡Se te escapó en el último rodillo!",
    "¡Tan cerca! El quinto rodillo te cobró cara la tensión.",
]

FRASES_APUESTA = [
    "Apostaste ${apuesta} — ¡Suerte!",
    "${apuesta} sobre la mesa. ¡Que giren!",
    "Palanca abajo, ${apuesta} en juego...",
]

FRASES_TENSION = [
    "¡Atención al último rodillo!",
    "¡Ojo! ¡Se viene algo grande!",
    "Todos mirando el quinto rodillo...",
]


# ══════════════════════════════════════════════════════════════════════
#  DIBUJO DE SÍMBOLOS
# ══════════════════════════════════════════════════════════════════════
def _render_simbolo_raw(superficie, id_simbolo, cx, cy, radio):
    if id_simbolo == "cereza":
        r_fruta = max(5, int(radio * 0.45))
        c1 = (cx - int(radio * 0.42), cy + int(radio * 0.28))
        c2 = (cx + int(radio * 0.42), cy + int(radio * 0.35))
        tallo_top = (cx + int(radio * 0.1), cy - int(radio * 0.68))

        pygame.draw.line(superficie, (46, 160, 67), c1, tallo_top, max(2, radio // 9))
        pygame.draw.line(superficie, (46, 160, 67), c2, tallo_top, max(2, radio // 9))
        hoja = [
            tallo_top,
            (tallo_top[0] + int(radio * 0.45), tallo_top[1] - int(radio * 0.15)),
            (tallo_top[0] + int(radio * 0.25), tallo_top[1] + int(radio * 0.22)),
        ]
        pygame.draw.polygon(superficie, (63, 185, 80), hoja)

        for centro in (c1, c2):
            pygame.draw.circle(superficie, (170, 20, 40), centro, r_fruta)
            pygame.draw.circle(superficie, (235, 45, 70), centro, max(3, r_fruta - 2))
            pygame.draw.circle(
                superficie,
                (255, 200, 210),
                (centro[0] - r_fruta // 3, centro[1] - r_fruta // 3),
                max(1, r_fruta // 4),
            )

    elif id_simbolo == "marraqueta":
        w = int(radio * 1.85)
        h = int(radio * 1.15)
        pan_rect = pygame.Rect(cx - w // 2, cy - h // 2, w, h)
        pygame.draw.ellipse(superficie, (145, 82, 25), pan_rect.move(0, 2))
        pygame.draw.ellipse(superficie, (218, 145, 58), pan_rect)
        lomo_w = int(w * 0.46)
        lomo_h = int(h * 0.72)
        izq = pygame.Rect(pan_rect.left + 3, pan_rect.top + 3, lomo_w, lomo_h)
        der = pygame.Rect(pan_rect.right - lomo_w - 3, pan_rect.top + 3, lomo_w, lomo_h)
        pygame.draw.ellipse(superficie, (242, 182, 92), izq)
        pygame.draw.ellipse(superficie, (242, 182, 92), der)
        pygame.draw.line(
            superficie, (130, 68, 18),
            (cx, pan_rect.top + 3), (cx, pan_rect.bottom - 3),
            max(2, radio // 8),
        )
        pygame.draw.ellipse(superficie, (120, 62, 15), pan_rect, max(1, radio // 12))

    elif id_simbolo == "pescado":
        cuerpo_w = int(radio * 1.45)
        cuerpo_h = int(radio * 0.85)
        cuerpo = pygame.Rect(cx - int(cuerpo_w * 0.6), cy - cuerpo_h // 2, cuerpo_w, cuerpo_h)
        cola = [
            (cuerpo.right - 3, cy),
            (cuerpo.right + int(radio * 0.55), cy - int(radio * 0.48)),
            (cuerpo.right + int(radio * 0.55), cy + int(radio * 0.48)),
        ]
        pygame.draw.polygon(superficie, (45, 130, 195), cola)
        aleta = [
            (cx - int(radio * 0.2), cuerpo.top + 2),
            (cx + int(radio * 0.15), cuerpo.top - int(radio * 0.32)),
            (cx + int(radio * 0.3), cuerpo.top + 2),
        ]
        pygame.draw.polygon(superficie, (70, 165, 225), aleta)
        pygame.draw.ellipse(superficie, (86, 182, 238), cuerpo)
        pygame.draw.ellipse(superficie, (165, 225, 255), cuerpo.inflate(-6, -int(cuerpo_h * 0.35)))
        pygame.draw.ellipse(superficie, (25, 85, 135), cuerpo, max(1, radio // 12))
        ojo_pos = (cuerpo.left + int(cuerpo_w * 0.24), cy - int(cuerpo_h * 0.12))
        pygame.draw.circle(superficie, (255, 255, 255), ojo_pos, max(2, radio // 6))
        pygame.draw.circle(superficie, (15, 25, 40), ojo_pos, max(1, radio // 11))

    elif id_simbolo == "esmeralda":
        w = int(radio * 1.35)
        h = int(radio * 1.65)
        corte = int(w * 0.28)
        x0, y0 = cx - w // 2, cy - h // 2
        x1, y1 = cx + w // 2, cy + h // 2
        puntos = [
            (x0 + corte, y0), (x1 - corte, y0), (x1, y0 + corte), (x1, y1 - corte),
            (x1 - corte, y1), (x0 + corte, y1), (x0, y1 - corte), (x0, y0 + corte),
        ]
        pygame.draw.polygon(superficie, (16, 155, 72), puntos)
        internos = [
            (x0 + corte + 3, y0 + 5), (x1 - corte - 3, y0 + 5), (x1 - 5, y0 + corte + 3), (x1 - 5, y1 - corte - 3),
            (x1 - corte - 3, y1 - 5), (x0 + corte + 3, y1 - 5), (x0 + 5, y1 - corte - 3), (x0 + 5, y0 + corte + 3),
        ]
        pygame.draw.polygon(superficie, (52, 225, 118), internos)
        pygame.draw.polygon(superficie, (200, 255, 220), puntos, max(1, radio // 11))

    elif id_simbolo == "diamante":
        top_y = cy - int(radio * 0.78)
        mid_y = cy - int(radio * 0.22)
        bot_y = cy + int(radio * 0.88)
        w_top = int(radio * 0.58)
        w_mid = int(radio * 0.95)

        corona = [(cx - w_top, top_y), (cx + w_top, top_y), (cx + w_mid, mid_y), (cx - w_mid, mid_y)]
        punta = [(cx - w_mid, mid_y), (cx + w_mid, mid_y), (cx, bot_y)]
        pygame.draw.polygon(superficie, (115, 232, 255), corona)
        pygame.draw.polygon(superficie, (36, 175, 235), punta)
        pygame.draw.polygon(
            superficie, (185, 248, 255),
            [(cx - w_top // 2, top_y), (cx + w_top // 2, top_y), (cx + w_mid // 2, mid_y), (cx - w_mid // 2, mid_y)],
        )
        pygame.draw.line(superficie, (235, 252, 255), (cx - w_mid // 2, mid_y), (cx, bot_y), 1)
        pygame.draw.line(superficie, (235, 252, 255), (cx + w_mid // 2, mid_y), (cx, bot_y), 1)
        pygame.draw.polygon(
            superficie, (230, 252, 255),
            [(cx - w_top, top_y), (cx + w_top, top_y), (cx + w_mid, mid_y), (cx, bot_y), (cx - w_mid, mid_y)],
            max(1, radio // 11),
        )

    elif id_simbolo == "chanchito":
        dibujar_chanchito(superficie, cx, cy, radio)


def _obtener_sprite(id_simbolo, w, h):
    w, h = max(8, int(w)), max(8, int(h))
    clave = (id_simbolo, w, h)
    sprite = _CACHE_SIMBOLOS.get(clave)
    if sprite is None:
        esc = 2
        w2, h2 = w * esc, h * esc
        surf2 = pygame.Surface((w2, h2), pygame.SRCALPHA)
        radio = max(10, int(min(w2, h2) * 0.36))
        _render_simbolo_raw(surf2, id_simbolo, w2 // 2, h2 // 2, radio)
        sprite = pygame.transform.smoothscale(surf2, (w, h))
        _CACHE_SIMBOLOS[clave] = sprite
    return sprite


def _obtener_sprite_fantasma(id_simbolo, w, h, alfa):
    """Genera el duplicado translúcido de desenfoque sin alterar el fondo transparente."""
    w, h = max(8, int(w)), max(8, int(h))
    alfa_q = max(8, min(248, (int(alfa) // 8) * 8))
    clave = (id_simbolo, w, h, alfa_q)
    fantasma = _CACHE_FANTASMAS.get(clave)
    if fantasma is None:
        base = _obtener_sprite(id_simbolo, w, h)
        fantasma = base.copy()
        fantasma.fill((255, 255, 255, alfa_q), special_flags=pygame.BLEND_RGBA_MULT)
        _CACHE_FANTASMAS[clave] = fantasma
    return fantasma


def dibujar_simbolo(superficie, id_simbolo, rect):
    superficie.blit(_obtener_sprite(id_simbolo, rect.width, rect.height), rect.topleft)


# ══════════════════════════════════════════════════════════════════════
#  UTILIDADES
# ══════════════════════════════════════════════════════════════════════
def _fmt(n):
    return f"{int(round(n)):,}".replace(",", ".")


def _lerp(a, b, t):
    return a + (b - a) * t


def _mezcla(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(_lerp(a, b, t)) for a, b in zip(c1[:3], c2[:3]))


def _ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def _ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def _rgb(c):
    return tuple(c[:3])


def _aplicar_alfa_srcalpha(surf, alfa):
    """Aplica opacidad global respetando el canal alfa por píxel (sin recuadros oscuros)."""
    a = max(0, min(255, int(alfa)))
    if a >= 255:
        return surf
    copia = surf.copy()
    copia.fill((255, 255, 255, a), special_flags=pygame.BLEND_RGBA_MULT)
    return copia


def _glow(radio, color, fuerza=190):
    clave = (int(radio), _rgb(color), fuerza)
    s = _CACHE_GLOW.get(clave)
    if s is None:
        r = max(2, int(radio))
        d = 2 * r
        ys, xs = np.ogrid[:d, :d]
        dist = np.sqrt((xs - r + 0.5) ** 2 + (ys - r + 0.5) ** 2) / r
        a = (np.clip(1 - dist, 0, 1) ** 2 * fuerza).astype(np.uint8)
        s = pygame.Surface((d, d), pygame.SRCALPHA)
        rgb = pygame.surfarray.pixels3d(s)
        rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2] = _rgb(color)
        del rgb
        al = pygame.surfarray.pixels_alpha(s)
        al[:, :] = a.T
        del al
        _CACHE_GLOW[clave] = s
    return s


def _texto_sombra(superficie, fuente, texto, color, centro, off=2, alfa=255):
    sombra = fuente.render(texto, True, (0, 0, 0))
    txt = fuente.render(texto, True, color)
    if alfa < 255:
        sombra = _aplicar_alfa_srcalpha(sombra, int(alfa * 0.8))
        txt = _aplicar_alfa_srcalpha(txt, alfa)
    superficie.blit(sombra, sombra.get_rect(center=(centro[0] + off, centro[1] + off)))
    superficie.blit(txt, txt.get_rect(center=centro))


# ══════════════════════════════════════════════════════════════════════
#  SONIDO
# ══════════════════════════════════════════════════════════════════════
def _sintetizar(tipo, extra=0):
    freq, _, canales = pygame.mixer.get_init()
    rng = np.random.default_rng(11)

    def t_arr(dur):
        return np.arange(int(freq * dur)) / freq

    def tono(f, t, arm=(1.0, 0.5, 0.25)):
        return sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(arm))

    if tipo == "tick":
        t = t_arr(0.026)
        cuerpo = np.sin(2 * np.pi * 420 * t) * np.exp(-t * 190) * 0.65
        golpe = rng.uniform(-1, 1, t.size) * np.exp(-t * 320) * 0.45
        s = cuerpo + golpe
    elif tipo == "latido":
        t = t_arr(0.22)
        f = 72 + 28 * (t / 0.22)
        fase = 2 * np.pi * np.cumsum(f) / freq
        env = np.sin(np.pi * np.minimum(1.0, t / 0.22)) ** 1.4
        s = (np.sin(fase) + 0.35 * np.sin(2 * fase)) * env * 0.75
    elif tipo == "palanca":
        t = t_arr(0.28)
        thump = np.sin(2 * np.pi * (110 * np.exp(-t * 9) + 45) * t) * np.exp(-t * 16)
        clack = rng.uniform(-1, 1, t.size) * np.exp(-t * 90) * 0.7
        metal = np.sin(2 * np.pi * 1150 * t) * np.exp(-t * 65) * 0.3
        s = thump + clack + metal
    elif tipo == "freno":
        t = t_arr(0.16)
        s = np.sin(2 * np.pi * (82 * np.exp(-t * 14) + 48) * t) * np.exp(-t * 24) \
            + rng.uniform(-1, 1, t.size) * np.exp(-t * 160) * 0.45
    elif tipo == "moneda":
        f = (1568, 1760, 2093)[extra % 3]
        t = t_arr(0.12)
        s = tono(f, t) * np.exp(-t * 34) * np.minimum(1, t * 800) * 0.6
    elif tipo in ("premio", "jackpot"):
        notas = [523.25, 659.25, 783.99, 1046.5] if tipo == "premio" else \
            [523.25, 659.25, 783.99, 1046.5, 1318.5, 1568.0, 2093.0, 1568.0, 2093.0]
        paso = 0.085 if tipo == "premio" else 0.075
        dur = len(notas) * paso + (0.45 if tipo == "premio" else 1.1)
        s = np.zeros(int(freq * dur))
        for k, f in enumerate(notas):
            i0 = int(k * paso * freq)
            t = t_arr(0.5 if tipo == "premio" else 0.8)
            n = tono(f, t, (1.0, 0.35, 0.15)) * np.exp(-t * (7 if tipo == "premio" else 4.5)) * 0.5
            n = n[: s.size - i0]
            s[i0:i0 + n.size] += n
        if tipo == "jackpot":
            t = t_arr(dur)
            s += np.sin(2 * np.pi * 3135 * t) * np.exp(-np.abs(t - dur * 0.6) * 9) * 0.12
    else:
        t = t_arr(0.62)
        f = 310 * np.exp(-t * 1.7)
        fase = 2 * np.pi * np.cumsum(f) / freq
        thud = np.sin(2 * np.pi * 65 * t) * np.exp(-t * 14) * 0.5
        s = (np.sin(fase) + 0.45 * np.sign(np.sin(fase))) * np.exp(-t * 3.0) * 0.42 + thud

    s = np.clip(s / max(1.0, np.abs(s).max()), -1, 1)
    pcm = (s * 32767 * 0.9).astype(np.int16)
    if canales >= 2:
        pcm = np.stack([pcm] * canales, axis=1)
    return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))


def _cargar_sfx():
    sfx = {k: None for k in ("palanca", "tick", "freno", "premio", "jackpot", "perder", "latido",
                             "moneda0", "moneda1", "moneda2")}
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.init()
    except Exception as e:
        print("[AUDIO ERROR]", e)
        return sfx

    carpeta_sfx = os.path.join("assets", "sonidos")
    archivos = {
        "palanca": "slot_palanca.wav", "tick": "slot_tick.wav", "freno": "slot_freno.wav",
        "premio": "slot_premio.wav", "jackpot": "slot_jackpot.wav", "perder": "slot_perder.wav",
        "latido": "slot_latido.wav",
    }
    for clave in sfx:
        try:
            ruta = os.path.join(carpeta_sfx, archivos[clave]) if clave in archivos else None
            if ruta and os.path.exists(ruta):
                sfx[clave] = pygame.mixer.Sound(ruta)
            elif clave.startswith("moneda"):
                sfx[clave] = _sintetizar("moneda", int(clave[-1]))
            else:
                sfx[clave] = _sintetizar(clave)
        except Exception as e:
            print(f"[AUDIO] {clave}: {e}")
    return sfx


# ══════════════════════════════════════════════════════════════════════
#  PARTÍCULAS
# ══════════════════════════════════════════════════════════════════════
class Particula:
    def __init__(self, x, y, vx, vy, vida, r, color, tipo, g=0.0, vrot=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.vida = self.max = vida
        self.r, self.color, self.tipo, self.g = r, color, tipo, g
        self.fase = random.uniform(0, 6.28)
        self.vrot = vrot

    def actualizar(self, f):
        if self.tipo == "onda":
            self.r += self.vx * f
            self.vida -= f
            return self.vida > 0
        if self.tipo == "billete":
            self.x += (self.vx + math.sin(self.fase * 1.6) * 1.4) * f
            self.y += self.vy * f
            self.vy = min(3.8, self.vy + self.g * f)
            self.vx *= 0.985 ** f
            self.fase += self.vrot * f
            self.vida -= f
            return self.vida > 0
        if self.tipo == "humo":
            self.x += (self.vx + math.sin(self.fase) * 0.35) * f
            self.y += self.vy * f
            self.r += 0.35 * f
            self.fase += 0.08 * f
            self.vida -= f
            return self.vida > 0

        self.x += self.vx * f
        self.y += self.vy * f
        self.vy += self.g * f
        self.vx *= 0.995 ** f
        self.fase += self.vrot * f
        self.vida -= f
        return self.vida > 0

    def dibujar(self, capa, ox, oy):
        k = max(0.0, self.vida / self.max)
        x, y = int(self.x - ox), int(self.y - oy)
        if self.tipo == "onda":
            rad = max(2, int(self.r))
            grosor = max(1, int(4 * k))
            pygame.draw.circle(capa, (*self.color, int(210 * k)), (x, y), rad, grosor)
        elif self.tipo == "humo":
            a = int(95 * (k ** 1.3))
            if a > 2:
                pygame.draw.circle(capa, (*self.color, a), (x, y), max(3, int(self.r)))
        elif self.tipo == "billete":
            a = int(255 * min(1.0, k * 3))
            ca, sa = math.cos(self.fase), math.sin(self.fase)
            w, h = self.r * 1.65, self.r * 0.82 * (0.45 + 0.55 * abs(math.sin(self.fase * 1.3)))
            pts = [(x + px * ca - py * sa, y + px * sa + py * ca)
                   for px, py in ((-w, -h), (w, -h), (w, h), (-w, h))]
            pygame.draw.polygon(capa, (34, 138, 68, a), pts)
            pygame.draw.polygon(capa, (185, 245, 195, a), pts, 1)
            pygame.draw.circle(capa, (150, 235, 165, a), (x, y), max(2, int(min(w, h) * 0.42)))
        elif self.tipo == "moneda":
            a = int(255 * min(1.0, k * 3))
            w = max(1, int(self.r * abs(math.cos(self.fase))))
            r = int(self.r)
            pygame.draw.ellipse(capa, (150, 105, 20, a), (x - w - 1, y - r - 1, 2 * w + 2, 2 * r + 2))
            pygame.draw.ellipse(capa, (*self.color, a), (x - w, y - r, 2 * w, 2 * r))
            if w > 2:
                pygame.draw.ellipse(capa, (255, 240, 170, a), (x - w // 2, y - r // 2, max(1, w // 2), max(1, r // 2)))
        elif self.tipo == "chispa":
            dx, dy = self.vx * 1.8, self.vy * 1.8
            mag = math.hypot(dx, dy)
            if mag < 3.0:
                ang = self.fase
                dx, dy = math.cos(ang) * 3.0, math.sin(ang) * 3.0
            cola = (int(round(x - dx)), int(round(y - dy)))
            pygame.draw.line(capa, (*self.color, int(255 * k)), (x, y), cola, 2)
        elif self.tipo == "estrella":
            r = self.r * (0.4 + 0.6 * math.sin(math.pi * (1 - k)))
            a = int(255 * min(1.0, k * 2.5))
            c = (*self.color, a)
            pygame.draw.line(capa, c, (x - r, y), (x + r, y), 2)
            pygame.draw.line(capa, c, (x, y - r), (x, y + r), 2)
            rr = r * 0.5
            pygame.draw.line(capa, c, (x - rr, y - rr), (x + rr, y + rr), 1)
            pygame.draw.line(capa, c, (x - rr, y + rr), (x + rr, y - rr), 1)
        elif self.tipo == "confeti":
            a = int(255 * min(1.0, k * 3))
            ca, sa = math.cos(self.fase), math.sin(self.fase)
            w, h = self.r, self.r * 0.5
            pts = [(x + px * ca - py * sa, y + px * sa + py * ca)
                   for px, py in ((-w, -h), (w, -h), (w, h), (-w, h))]
            pygame.draw.polygon(capa, (*self.color, a), pts)


# ══════════════════════════════════════════════════════════════════════
#  RODILLO CON FÍSICA
# ══════════════════════════════════════════════════════════════════════
class Rodillo:
    VMAX = 0.025
    ACEL_MS = 280.0

    def __init__(self, columna):
        self.strip = {}
        self.pos = 1000.0
        self._poner_columna(1000, columna)
        self.estado = "reposo"
        self.t = 0.0
        self.v = 0.0
        self.off = 0.0
        self.t_freno = 0.0
        self.lento = False
        self.rapido = False
        self.final = None
        self.pos0 = self.d = self.Tb = 0.0
        self.P = 1000
        self.derrota_t = 9999.0

    def _poner_columna(self, P, col):
        self.strip[P] = col[0]
        self.strip[P - 1] = col[1]
        self.strip[P - 2] = col[2]

    def sym(self, idx):
        s = self.strip.get(idx)
        if s is None:
            s = random.choices(IDS_SIMBOLOS, weights=PESOS_SIMBOLOS, k=1)[0]
            self.strip[idx] = s
        return s

    @property
    def activo(self):
        return self.estado != "reposo"

    @property
    def girando_rapido(self):
        return self.estado in ("preroll", "acel", "crucero", "freno")

    def iniciar(self, t_freno, final, lento=False):
        self.estado = "preroll"
        self.t = 0.0
        self.v = 0.0
        self.off = 0.0
        self.derrota_t = 9999.0
        self.t_freno = t_freno
        self.final = final
        self.lento = lento
        self.rapido = False
        self.pos = float(round(self.pos))

    def activar_derrota(self, delay_ms=0.0):
        self.derrota_t = -delay_ms

    def frenar_ya(self, elapsed):
        if self.estado in ("preroll", "acel", "crucero"):
            self.t_freno = elapsed
            self.rapido = True
            self.lento = False

    def _frenar(self):
        v0 = max(self.v, 0.012)
        d_min = 3.5 if self.rapido else (22.0 if self.lento else 9.5)
        self.P = int(math.ceil(self.pos + d_min))
        self._poner_columna(self.P, self.final)
        self.pos0 = self.pos
        self.d = self.P - self.pos
        self.Tb = 2.0 * self.d / v0
        self.t = 0.0
        self.estado = "freno"

    def actualizar_pasivo(self, dt):
        if self.derrota_t < 900.0:
            self.derrota_t += dt
            if 0.0 <= self.derrota_t <= 650.0 and self.estado == "reposo":
                k = self.derrota_t / 650.0
                self.off = 0.17 * math.sin(min(1.0, k * 2.2) * math.pi * 0.5) * math.exp(-k * 2.6) * math.cos(k * math.pi * 1.5)
            elif self.derrota_t > 650.0 and self.estado == "reposo":
                self.off = 0.0

    def actualizar(self, dt, elapsed):
        evento = None
        if self.estado == "preroll":
            self.t += dt
            u = min(1.0, self.t / 120.0)
            self.off = -0.15 * math.sin(math.pi * u)
            if u >= 1.0:
                self.estado, self.t, self.off = "acel", 0.0, 0.0
        elif self.estado == "acel":
            self.t += dt
            self.v = min(self.VMAX, self.VMAX * self.t / self.ACEL_MS)
            self.pos += self.v * dt
            if elapsed >= self.t_freno:
                self._frenar()
            elif self.v >= self.VMAX:
                self.estado = "crucero"
        elif self.estado == "crucero":
            self.v = self.VMAX
            self.pos += self.v * dt
            if elapsed >= self.t_freno:
                self._frenar()
        elif self.estado == "freno":
            self.t += dt
            u = min(1.0, self.t / self.Tb)
            self.pos = self.pos0 + self.d * (1 - (1 - u) ** 2)
            self.v = 2.0 * self.d / self.Tb * (1 - u)
            if u >= 1.0:
                self.pos = float(self.P)
                self.v = 0.0
                self.estado, self.t = "rebote", 0.0
                evento = "aterrizo"
        elif self.estado == "rebote":
            self.t += dt
            k = self.t / 520.0
            self.off = 0.11 * math.exp(-k * 4.2) * math.sin(k * 2 * math.pi * 2.2)
            if k >= 1.0:
                self.off = 0.0
                self.estado = "reposo"
                base = int(self.pos)
                for key in [k2 for k2 in self.strip if k2 < base - 8]:
                    del self.strip[key]
        return evento


def _calcular_area_tragamonedas(win_w, win_h):
    """Mantiene la proporción exacta 1020x700 centrada en HD sin estirar los rodillos."""
    base_w, base_h = 1020, 700
    if win_w <= 0 or win_h <= 0:
        return pygame.Rect(0, 0, base_w, base_h)
    escala = min(win_w / float(base_w), win_h / float(base_h))
    dst_w = max(1, int(round(base_w * escala)))
    dst_h = max(1, int(round(base_h * escala)))
    dst_x = (win_w - dst_w) // 2
    dst_y = (win_h - dst_h) // 2
    return pygame.Rect(dst_x, dst_y, dst_w, dst_h)


# ══════════════════════════════════════════════════════════════════════
#  MÁQUINA (100% HD Y ADAPTATIVA A PANTALLA COMPLETA / VENTANA)
# ══════════════════════════════════════════════════════════════════════
class MaquinaTragamonedas:
    def __init__(self, ventana, saldo_inicial=None):
        self.ventana_real = ventana
        self.area_juego = _calcular_area_tragamonedas(*ventana.get_size())
        self.pantalla = self.ventana_real.subsurface(self.area_juego)
        self.flotantes = GestorTextosFlotantes()

        saldo_real = obtener_saldo() if saldo_inicial is None else saldo_inicial
        self.saldo_inicial = saldo_real
        self.saldo = saldo_real
        self.saldo_disp = float(saldo_real)
        self.texto_apuesta = str(min(100, self.saldo)) if self.saldo > 0 else "0"
        self.input_activo = True
        self.reemplazar_apuesta = True
        self.ultima_apuesta = 100

        self.num_rodillos = 5
        self.rodillos = [Rodillo(self._generar_columna()) for _ in range(self.num_rodillos)]
        self.girando = False
        self.t_giro = 0.0
        self.resultados_finales = [None] * self.num_rodillos
        self.tease = False
        self.ultimo_tick = 0.0
        self.ultimo_latido = 0.0
        self._ultimo_idx = [0] * self.num_rodillos

        self.sfx = _cargar_sfx()

        self.mensaje_estado = "Escribe tu apuesta y dale a GIRAR [Espacio]"
        self.color_estado = PALETA["texto_sec"]
        self.combo_ganador_actual = None
        self.rodillos_ganadores = set()
        self.rodillos_ganadores_orden = []
        self.ultimo_premio = 0
        self.tier = 0
        self.t_win = 0.0
        self.pops_win_hechos = set()
        self.contando = False
        self.premio_t = 0.0
        self.premio_vis = 0.0
        self.count_ms = 1000.0
        self.ultimo_coin = 0.0
        self.banner = None
        self.t_derrota = 9999.0
        self.casi = False

        self.giros = 0
        self.ganados = 0
        self.mejor_premio = 0
        self.racha = 0

        self.tms = 0.0
        self.shake_t = 0.0
        self.shake_dur = 0.0
        self.shake_ax = 0.0
        self.shake_ay = 0.0
        self.shake_freq = 0.075
        self.flash_dorado = 0.0
        self.flash_rojo = 0.0
        self.luces_modo = "idle"
        self.luces_timer = 0.0
        self.palanca_t = 9999.0
        self.fade_in = 255.0
        self.particulas = []

        self.ancho = 0
        self.alto = 0
        self._recalcular_layout()

    def actualizar_ventana(self, ventana_real):
        self.ventana_real = ventana_real
        self.area_juego = _calcular_area_tragamonedas(*ventana_real.get_size())
        self.pantalla = self.ventana_real.subsurface(self.area_juego)
        self._recalcular_layout()

    def _ajustar_pos_mouse(self, pos):
        mx, my = pos
        surf = pygame.display.get_surface() or self.ventana_real
        if not (surf.get_flags() & pygame.SCALED):
            win_w, win_h = pygame.display.get_window_size()
            surf_w, surf_h = surf.get_size()
            if win_w > 0 and win_h > 0 and (win_w != surf_w or win_h != surf_h):
                mx = int(round(mx * (surf_w / float(win_w))))
                my = int(round(my * (surf_h / float(win_h))))
        return mx - self.area_juego.x, my - self.area_juego.y

    def _recalcular_layout(self):
        """Recalcula todo el layout y fuentes HD según el área centrada 1020x700."""
        self.ancho, self.alto = self.pantalla.get_size()
        try:
            self.lienzo = pygame.Surface((self.ancho, self.alto)).convert()
        except pygame.error:
            self.lienzo = pygame.Surface((self.ancho, self.alto))
        self.ventana = self.lienzo

        escala = min(self.ancho / 1020.0, self.alto / 700.0)
        escala = max(0.55, escala)
        self.escala = escala

        self.f_titulo = _fuente_tm(24 * escala, bold=True, mono=False)
        self.f_subtitulo = _fuente_tm(17 * escala, bold=True, mono=False)
        self.f_texto = _fuente_tm(14 * escala, bold=True, mono=False)
        self.f_tabla = _fuente_tm(13 * escala, bold=True, mono=False)
        self.f_chica = _fuente_tm(12 * escala, bold=True, mono=True)
        self.f_gigante = _fuente_tm(54 * escala, bold=True, mono=False)
        self.f_media = _fuente_tm(28 * escala, bold=True, mono=False)

        margen = int(round(18 * escala))
        gap = int(round(14 * escala))
        ancho_panel = max(int(round(290 * escala)), int(self.ancho * 0.31))
        ancho_maq = self.ancho - margen * 2 - gap - ancho_panel
        self.rect_maquina = pygame.Rect(margen, margen, ancho_maq, self.alto - margen * 2)
        self.rect_panel = pygame.Rect(self.rect_maquina.right + gap, margen, ancho_panel, self.alto - margen * 2)

        marq_h = int(round(48 * escala))
        marq_top = self.rect_maquina.y + int(round(18 * escala))
        visor_x = self.rect_maquina.x + int(round(20 * escala))
        visor_y = marq_top + marq_h + int(round(24 * escala))
        palanca_w = int(round(50 * escala))
        visor_w = self.rect_maquina.width - int(round(40 * escala)) - palanca_w

        zona_inferior = int(round(206 * escala))
        visor_h = max(int(round(160 * escala)), self.rect_maquina.bottom - visor_y - zona_inferior)
        self.rect_visor = pygame.Rect(visor_x, visor_y, visor_w, visor_h)
        self.rect_palanca = pygame.Rect(
            self.rect_visor.right + int(round(16 * escala)),
            self.rect_visor.y,
            self.rect_maquina.right - int(round(14 * escala)) - (self.rect_visor.right + int(round(16 * escala))),
            self.rect_visor.height,
        )

        saldo_y = self.rect_visor.bottom + int(round(22 * escala))
        saldo_w = int(round(220 * escala))
        saldo_h = int(round(36 * escala))
        self.rect_saldo = pygame.Rect(visor_x, saldo_y, saldo_w, saldo_h)
        self.rect_estado = pygame.Rect(
            self.rect_saldo.right + int(round(10 * escala)),
            saldo_y,
            self.rect_visor.right - (self.rect_saldo.right + int(round(10 * escala))),
            saldo_h,
        )

        ctrl_y = saldo_y + saldo_h + int(round(12 * escala))
        btn_h = int(round(46 * escala))
        self.rect_input_apuesta = pygame.Rect(visor_x, ctrl_y, int(visor_w * 0.39), btn_h)
        self.rect_btn_girar = pygame.Rect(
            self.rect_input_apuesta.right + int(round(10 * escala)),
            ctrl_y,
            int(visor_w * 0.38),
            btn_h,
        )
        self.rect_btn_salir = pygame.Rect(
            self.rect_btn_girar.right + int(round(10 * escala)),
            ctrl_y,
            visor_x + visor_w - (self.rect_btn_girar.right + int(round(10 * escala))),
            btn_h,
        )

        chips_y = ctrl_y + btn_h + int(round(8 * escala))
        chip_h = int(round(28 * escala))
        etiquetas = ["MIN", "½", "x2", "ÚLTIMA", "MAX"]
        n = len(etiquetas)
        cgap = int(round(8 * escala))
        cw = (visor_w - cgap * (n - 1)) // n
        self.chips = []
        for i, etq in enumerate(etiquetas):
            self.chips.append((etq, pygame.Rect(visor_x + i * (cw + cgap), chips_y, cw, chip_h)))
        self.y_stats = chips_y + chip_h + int(round(10 * escala))

        self._precalcular()

    # ── precálculo ──────────────────────────────────────────────────
    def _precalcular(self):
        v = self.rect_visor
        w, h = v.size
        esc = self.escala

        ys = np.linspace(0, 1, h)
        a = np.clip(1 - ys / 0.32, 0, 1) ** 1.45
        b = np.clip((ys - 0.68) / 0.32, 0, 1) ** 1.45
        al = (np.maximum(a, b) * 185).astype(np.uint8)
        self.sombra_visor = pygame.Surface((w, h), pygame.SRCALPHA)
        rgb = pygame.surfarray.pixels3d(self.sombra_visor)
        rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2] = 6, 10, 14
        del rgb
        pa = pygame.surfarray.pixels_alpha(self.sombra_visor)
        pa[:, :] = np.tile(al, (w, 1))
        del pa

        yy, xx = np.ogrid[:h, :w]
        dd = (xx * 0.38 + yy - h * 0.30) / (h * 0.10)
        refl = (np.exp(-dd ** 2) * 24).astype(np.uint8)
        self.reflejo = pygame.Surface((w, h), pygame.SRCALPHA)
        rgb = pygame.surfarray.pixels3d(self.reflejo)
        rgb[:, :, :] = 255
        del rgb
        pa = pygame.surfarray.pixels_alpha(self.reflejo)
        pa[:, :] = refl.T
        del pa

        alto_celda = max(4, int(h / 3.0))
        bw = max(40, int(round(150 * esc)))
        grad = (np.sin(np.linspace(0, math.pi, bw)) ** 1.5 * 165).astype(np.uint8)
        self.haz = pygame.Surface((bw, alto_celda), pygame.SRCALPHA)
        rgb = pygame.surfarray.pixels3d(self.haz)
        rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2] = 255, 240, 170
        del rgb
        pa = pygame.surfarray.pixels_alpha(self.haz)
        pa[:, :] = np.tile(grad[:, None], (1, alto_celda))
        del pa

        ancho_rodillo = max(4, int(w / self.num_rodillos))
        self.celda_oscura = pygame.Surface((ancho_rodillo, alto_celda), pygame.SRCALPHA)
        self.celda_oscura.fill((8, 12, 16, 115))

        self.capa_visor = pygame.Surface((w, h), pygame.SRCALPHA)
        self.capa_part = pygame.Surface(self.rect_maquina.size, pygame.SRCALPHA)
        self.surf_flash_dorado = pygame.Surface(self.rect_maquina.size)
        self.surf_flash_dorado.fill((255, 226, 120))
        self.surf_sombra_visor = pygame.Surface((w, h))
        self.surf_sombra_visor.fill((10, 6, 8))
        self.surf_tease_col = pygame.Surface((ancho_rodillo, h), pygame.SRCALPHA)

        inf = int(round(28 * esc))
        r = v.inflate(inf, inf)
        paso = max(20, int(round(28 * esc)))
        n_h = max(4, int(r.width / paso))
        n_v = max(3, int(r.height / paso))
        pts = []
        for k in range(n_h):
            pts.append((r.left + r.width * k / n_h, r.top))
        for k in range(n_v):
            pts.append((r.right, r.top + r.height * k / n_v))
        for k in range(n_h):
            pts.append((r.right - r.width * k / n_h, r.bottom))
        for k in range(n_v):
            pts.append((r.left, r.bottom - r.height * k / n_v))
        self.bombillas = [(int(x), int(y)) for x, y in pts]

    # ── utilidades ──────────────────────────────────────────────────
    def _activar_shake(self, ax, ay, dur_ms, freq=0.075, forzar=False):
        rem_x = self.shake_ax * max(0.0, 1.0 - self.shake_t / self.shake_dur) if self.shake_dur > 0 else 0.0
        rem_y = self.shake_ay * max(0.0, 1.0 - self.shake_t / self.shake_dur) if self.shake_dur > 0 else 0.0
        if forzar or ax >= rem_x or ay >= rem_y:
            self.shake_ax = max(ax, rem_x)
            self.shake_ay = max(ay, rem_y)
            self.shake_dur = max(dur_ms, (self.shake_dur - self.shake_t) * 0.6)
            self.shake_t = 0.0
            self.shake_freq = freq

    def _tocar_sfx(self, clave, vol=0.75):
        s = self.sfx.get(clave)
        if s is not None:
            s.set_volume(vol)
            s.play()

    def _generar_columna(self):
        return random.choices(IDS_SIMBOLOS, weights=PESOS_SIMBOLOS, k=3)

    def _generar_resultados(self):
        return [self._generar_columna() for _ in range(self.num_rodillos)]

    def obtener_apuesta_actual(self):
        digitos = "".join(c for c in self.texto_apuesta if '0' <= c <= '9')
        return int(digitos) if digitos else 0

    def _poner_apuesta(self, valor):
        valor = int(max(1, min(valor, self.saldo))) if self.saldo > 0 else 0
        self.texto_apuesta = str(valor)
        self.reemplazar_apuesta = True

    def _msg(self, texto, color):
        self.mensaje_estado = texto
        self.color_estado = color

    def _emitir(self, p):
        self.particulas.append(p)

    # ── giro ────────────────────────────────────────────────────────
    def iniciar_giro(self):
        if self.girando:
            return

        if self.saldo <= 0:
            self._msg("Te quedaste en $0. Sal al casino [ESC].", PALETA["rojo_carta"])
            self._activar_shake(6.0, 2.0, 260, freq=0.09)
            return

        apuesta = self.obtener_apuesta_actual()
        if apuesta <= 0:
            self._msg("Ingresa un monto mayor a $0 para apostar.", PALETA["rojo_carta"])
            self._activar_shake(5.0, 1.5, 220, freq=0.09)
            return

        if apuesta > self.saldo:
            self._msg("No te alcanza el saldo para esa apuesta.", PALETA["rojo_carta"])
            self._activar_shake(7.0, 2.0, 280, freq=0.09)
            return

        self._terminar_conteo()
        self.banner = None
        self.t_derrota = 9999.0
        self.reemplazar_apuesta = True

        self.saldo -= apuesta
        establecer_saldo(self.saldo)
        self.ultima_apuesta = apuesta
        self.giros += 1

        self.flotantes.agregar(f"-${_fmt(apuesta)}", self.rect_saldo.centerx,
                               self.rect_saldo.y - 4, PALETA["rojo_carta"])

        self.girando = True
        self._tocar_sfx("palanca", vol=0.85)
        self._activar_shake(2.5, 4.0, 190, freq=0.07)
        self.palanca_t = 0.0
        self.combo_ganador_actual = None
        self.rodillos_ganadores = set()
        self.rodillos_ganadores_orden = []
        self.pops_win_hechos = set()
        self.ultimo_premio = 0
        self.tier = 0
        self.casi = False
        self._msg(random.choice(FRASES_APUESTA).format(apuesta=_fmt(apuesta)), PALETA["dorado"])
        self.luces_modo, self.luces_timer = "giro", 0.0

        self.resultados_finales = self._generar_resultados()
        primeros = [self.resultados_finales[i][1] for i in range(4)]
        conteos = {s: primeros.count(s) for s in set(primeros)}
        hay_cuatro = any(c == 4 for c in conteos.values())
        hay_dos_altos = any(c == 2 and s in SIMBOLOS_ALTOS for s, c in conteos.items())
        self.tease = hay_cuatro or hay_dos_altos

        self.t_giro = 0.0
        for i, r in enumerate(self.rodillos):
            t_freno = 1550 + i * 480
            lento = False
            if i == 4 and self.tease:
                t_freno += 1800
                lento = True
            r.iniciar(t_freno, self.resultados_finales[i], lento)
            self._ultimo_idx[i] = int(r.pos)

    def detener_rapido(self):
        if not self.girando:
            return
        k = 0
        for r in self.rodillos:
            if r.estado in ("preroll", "acel", "crucero"):
                r.frenar_ya(self.t_giro + k * 105)
                k += 1
        self.tease = False

    # ── evaluación y celebración ────────────────────────────────────
    def _evaluar_resultado(self):
        linea_central = [self.resultados_finales[i][1] for i in range(self.num_rodillos)]

        mejor_combo = None
        mejor_premio = 0
        mejores_indices = set()
        for simb in SIMBOLOS:
            sid = simb["id"]
            indices = [idx for idx, val in enumerate(linea_central) if val == sid]
            cant = len(indices)
            if cant in simb["pagos"]:
                mult = simb["pagos"][cant]
                premio = int(round(self.ultima_apuesta * mult))
                if premio > mejor_premio:
                    mejor_premio = premio
                    mejor_combo = (sid, cant, mult)
                    mejores_indices = set(indices)

        if mejor_combo is not None:
            self._celebrar(mejor_combo, mejor_premio, mejores_indices)
        else:
            self._derrota(linea_central)

    def _celebrar(self, combo, premio, indices):
        sid, cant, mult = combo
        nombre = MAPA_SIMBOLOS[sid]["nombre"]
        es_jackpot = (sid == "chanchito" and cant == 5)
        if es_jackpot:
            tier = 5
        elif mult >= 100:
            tier = 4
        elif mult >= 20:
            tier = 3
        elif mult >= 5:
            tier = 2
        else:
            tier = 1
        cfg = TIERS[tier]

        self.saldo += premio
        establecer_saldo(self.saldo)
        self.ultimo_premio = premio
        self.combo_ganador_actual = (sid, cant)
        self.rodillos_ganadores = indices
        self.rodillos_ganadores_orden = sorted(indices)
        self.pops_win_hechos = set()
        self.tier = tier
        self.t_win = 0.0
        self.ganados += 1
        self.racha += 1
        self.mejor_premio = max(self.mejor_premio, premio)

        self.contando = True
        self.premio_t = 0.0
        self.premio_vis = 0.0
        self.count_ms = float(cfg["conteo"])

        color = PALETA["dorado"] if tier >= 3 else PALETA["verde_activo"]
        frase = random.choice(FRASES_GANAR[tier]).format(
            cant=cant, nombre=nombre, mult=f"{mult:g}", premio=_fmt(premio))
        self._msg(frase, color)

        self.flotantes.agregar(f"+${_fmt(premio)}", self.rect_saldo.centerx, self.rect_saldo.y - 4, color)
        self.flotantes.agregar(f"x{mult:g} (+${_fmt(premio)})", self.rect_visor.centerx,
                               self.rect_visor.y + int(24 * self.escala), color)

        self._tocar_sfx("jackpot" if tier == 5 else "premio", vol=0.9 if tier >= 3 else 0.75)
        sx, sy, sdur = cfg["shake"]
        self._activar_shake(sx, sy, sdur, freq=0.08, forzar=True)
        self.flash_dorado = float(cfg["flash"])
        self.luces_modo, self.luces_timer = "win", 0.0

        if cfg["titulo"]:
            dur = cfg["conteo"] + (1350 if tier >= 3 else 750)
            self.banner = {"t": 0.0, "tier": tier, "titulo": cfg["titulo"], "dur": dur}

        v = self.rect_visor
        col_onda = (255, 220, 80) if tier >= 2 else (90, 235, 130)
        self._emitir(Particula(v.centerx, v.centery, 8.5 * self.escala, 0, 32, 16 * self.escala, col_onda, "onda"))
        if tier >= 3:
            self._emitir(Particula(v.centerx, v.centery, 5.5 * self.escala, 0, 42, 10 * self.escala, (255, 255, 230), "onda"))

        self._lluvia_monedas(cfg["monedas"], tier)
        if cfg["billetes"] > 0:
            self._lluvia_billetes(cfg["billetes"], tier)
        self._estrellas_ganadoras(indices, tier)
        if tier >= 4:
            self._confeti(65 if tier == 4 else 160)

    def _centro_celda(self, i):
        v = self.rect_visor
        aw = v.width / self.num_rodillos
        ah = v.height / 3.0
        return v.x + aw * (i + 0.5), v.y + ah * 1.5

    def _lluvia_monedas(self, n, tier):
        v = self.rect_visor
        esc = self.escala
        for _ in range(n):
            ox = v.x + v.width * random.uniform(0.12, 0.88)
            oy = v.centery + random.uniform(-12, 22) * esc
            a = random.uniform(-2.5, -0.65)
            sp = random.uniform(6.5, 13.5 + tier * 1.5) * esc
            self._emitir(Particula(ox, oy, math.cos(a) * sp, math.sin(a) * sp, random.uniform(75, 135),
                                   random.uniform(5, 8.5) * esc, (245, 190, 40), "moneda", g=0.33 * esc,
                                   vrot=random.uniform(0.15, 0.42)))

    def _lluvia_billetes(self, n, tier):
        v = self.rect_visor
        esc = self.escala
        for _ in range(n):
            ox = v.x + v.width * random.uniform(0.08, 0.92)
            oy = v.y + random.uniform(8, 35) * esc
            a = random.uniform(-2.6, -0.55)
            sp = random.uniform(4.5, 9.5 + tier * 0.9) * esc
            self._emitir(Particula(ox, oy, math.cos(a) * sp, math.sin(a) * sp, random.uniform(110, 175),
                                   random.uniform(6, 9) * esc, (46, 165, 82), "billete", g=0.14 * esc,
                                   vrot=random.uniform(-0.14, 0.14)))

    def _estrellas_ganadoras(self, indices, tier):
        esc = self.escala
        for i in indices:
            cx, cy = self._centro_celda(i)
            for _ in range(8 + tier * 3):
                a = random.uniform(0, 6.28)
                d = random.uniform(8, 48) * esc
                self._emitir(Particula(cx + math.cos(a) * d, cy + math.sin(a) * d,
                                       random.uniform(-0.35, 0.35) * esc, random.uniform(-0.85, -0.1) * esc,
                                       random.uniform(34, 68), random.uniform(5, 11.5) * esc,
                                       random.choice([(255, 244, 170), (255, 255, 255), (255, 214, 70)]),
                                       "estrella"))

    def _confeti(self, n):
        v = self.rect_visor
        esc = self.escala
        colores = [(255, 214, 70), (255, 80, 110), (80, 220, 140), (90, 170, 255), (255, 255, 255), (255, 140, 40)]
        for _ in range(n):
            izquierda = random.random() < 0.5
            ox = self.rect_maquina.x + 20 * esc if izquierda else self.rect_maquina.right - 20 * esc
            oy = v.centery + random.uniform(-20, 40) * esc
            a = random.uniform(-1.4, -0.4) if izquierda else random.uniform(-2.7, -1.75)
            sp = random.uniform(8, 16) * esc
            self._emitir(Particula(ox, oy, math.cos(a) * sp, math.sin(a) * sp, random.uniform(100, 180),
                                   random.uniform(4, 7) * esc, random.choice(colores), "confeti",
                                   g=0.22 * esc, vrot=random.uniform(-0.3, 0.3)))

    def _derrota(self, linea):
        self.racha = 0
        self.t_derrota = 0.0
        self.flash_rojo = 115.0
        self._activar_shake(11.5, 4.5, 480, freq=0.088, forzar=True)
        self.luces_modo, self.luces_timer = "perder", 0.0
        self._tocar_sfx("perder", vol=0.65)

        v = self.rect_visor
        esc = self.escala
        aw = v.width / self.num_rodillos
        for i, r in enumerate(self.rodillos):
            r.activar_derrota(i * 45)
            rx = v.x + aw * (i + 0.5)
            for _ in range(3):
                self._emitir(Particula(
                    rx + random.uniform(-aw * 0.28, aw * 0.28),
                    v.bottom - random.uniform(6, 18) * esc,
                    random.uniform(-0.4, 0.4) * esc,
                    random.uniform(-1.6, -0.7) * esc,
                    random.uniform(35, 58),
                    random.uniform(6, 10) * esc,
                    (95, 88, 92),
                    "humo",
                ))
            for _ in range(4):
                a = random.uniform(-2.7, -0.4)
                sp = random.uniform(1.8, 4.2) * esc
                self._emitir(Particula(
                    rx + random.uniform(-aw * 0.25, aw * 0.25),
                    v.centery + random.uniform(-12, 12) * esc,
                    math.cos(a) * sp,
                    math.sin(a) * sp,
                    random.uniform(22, 38),
                    2.5 * esc,
                    random.choice([(235, 65, 55), (185, 45, 40), (255, 130, 65)]),
                    "chispa",
                    g=0.26 * esc,
                ))

        self._emitir(Particula(v.centerx, v.centery, 6.0 * esc, 0, 26, 12 * esc, (220, 50, 50), "onda"))

        mejor_sid, mejor_cant = None, 0
        for sid in ("chanchito", "diamante", "esmeralda"):
            c = linea.count(sid)
            if c >= 2 and c > mejor_cant:
                mejor_sid, mejor_cant = sid, c
        if self.saldo <= 0:
            self._msg("Sin premio y te quedaste en $0. Sal con [ESC].", PALETA["rojo_carta"])
            self._activar_shake(14.0, 6.0, 600, freq=0.09, forzar=True)
        elif self.tease:
            self.casi = True
            self._msg(random.choice(FRASES_ESCAPO), PALETA["dorado"])
        elif mejor_sid:
            self.casi = True
            self._msg(random.choice(FRASES_CASI).format(
                cant=mejor_cant, nombre=MAPA_SIMBOLOS[mejor_sid]["nombre"]), PALETA["dorado"])
        else:
            self._msg(random.choice(FRASES_PERDER), PALETA["texto_sec"])

    def _terminar_conteo(self):
        if self.contando:
            self.contando = False
            self.premio_vis = float(self.ultimo_premio)
            self.saldo_disp = float(self.saldo)

    # ── update ──────────────────────────────────────────────────────
    def update(self, dt_ms):
        dt = min(dt_ms, 50)
        f = dt / 16.667
        esc = self.escala
        self.tms += dt
        self.t_win += dt
        self.t_derrota += dt
        self.luces_timer += dt
        self.fade_in = max(0.0, self.fade_in - 6.0 * f)
        self.flash_dorado = max(0.0, self.flash_dorado - 4.0 * f)
        self.flash_rojo = max(0.0, self.flash_rojo - 3.2 * f)
        if self.shake_t < self.shake_dur:
            self.shake_t += dt
        if self.palanca_t < 5000:
            self.palanca_t += dt

        for r in self.rodillos:
            r.actualizar_pasivo(dt)

        if self.girando:
            self.t_giro += dt
            ahora = self.tms
            for i, r in enumerate(self.rodillos):
                if not r.activo:
                    continue
                ev = r.actualizar(dt, self.t_giro)
                idx = int(math.floor(r.pos))
                if idx != self._ultimo_idx[i]:
                    self._ultimo_idx[i] = idx
                    if r.estado in ("crucero", "acel", "freno") and ahora - self.ultimo_tick >= 64:
                        self.ultimo_tick = ahora
                        vol = 0.22 + 0.22 * (r.v / Rodillo.VMAX)
                        self._tocar_sfx("tick", vol=min(0.6, vol))
                if ev == "aterrizo":
                    self._al_aterrizar(i)

            if self.tease and all(not self.rodillos[j].girando_rapido for j in range(4)) \
                    and self.rodillos[4].girando_rapido:
                if self.luces_modo != "tease":
                    self.luces_modo, self.luces_timer = "tease", 0.0
                if ahora - self.ultimo_latido >= 270:
                    self.ultimo_latido = ahora
                    self._tocar_sfx("latido", vol=0.55)

            if not any(r.activo for r in self.rodillos):
                self.girando = False
                self._evaluar_resultado()
                self.tease = False

        if not self.girando and self.rodillos_ganadores_orden:
            for orden, idx_rod in enumerate(self.rodillos_ganadores_orden):
                if orden not in self.pops_win_hechos and self.t_win >= orden * 85:
                    self.pops_win_hechos.add(orden)
                    cx, cy = self._centro_celda(idx_rod)
                    col_o = (255, 224, 90) if self.tier >= 2 else (95, 240, 140)
                    self._emitir(Particula(cx, cy, 4.2 * esc, 0, 22, 8 * esc, col_o, "onda"))
                    for _ in range(5):
                        a = random.uniform(0, 6.28)
                        sp = random.uniform(2.0, 5.2) * esc
                        self._emitir(Particula(cx, cy, math.cos(a) * sp, math.sin(a) * sp,
                                               random.uniform(18, 30), 2.5 * esc, (255, 238, 150), "chispa", g=0.12 * esc))

            if self.t_win < 2400 and random.random() < 0.35:
                idx_rod = random.choice(self.rodillos_ganadores_orden)
                cx, cy = self._centro_celda(idx_rod)
                ang = random.uniform(0, 6.28)
                rad = random.uniform(18, 38) * esc
                self._emitir(Particula(cx + math.cos(ang) * rad, cy + math.sin(ang) * rad,
                                       0, -0.35 * esc, 24, random.uniform(4, 8) * esc, (255, 248, 190), "estrella"))

        if self.contando:
            self.premio_t += dt
            p = min(1.0, self.premio_t / self.count_ms)
            self.premio_vis = self.ultimo_premio * _ease_out_cubic(p)
            self.saldo_disp = (self.saldo - self.ultimo_premio) + self.premio_vis
            if p < 1.0 and self.tms - self.ultimo_coin >= 75:
                self.ultimo_coin = self.tms
                self._tocar_sfx(f"moneda{min(2, int(p * 3))}", vol=0.3)
            if p >= 1.0:
                self.contando = False
                self.premio_vis = float(self.ultimo_premio)
        else:
            self.saldo_disp += (self.saldo - self.saldo_disp) * min(1.0, 0.2 * f)
            if abs(self.saldo - self.saldo_disp) < 1:
                self.saldo_disp = float(self.saldo)

        if self.banner:
            self.banner["t"] += dt
            if self.banner["t"] > self.banner["dur"]:
                self.banner = None

        if self.luces_modo == "win" and self.luces_timer > (self.count_ms + 900):
            self.luces_modo = "idle"
        elif self.luces_modo == "perder" and self.luces_timer > 1250:
            self.luces_modo = "idle"
        elif self.luces_modo in ("giro", "tease") and not self.girando:
            self.luces_modo = "idle"

        if random.random() < 0.012 and not self.girando:
            mx = self.rect_maquina.x + 30 * esc + random.random() * (self.rect_maquina.width - 60 * esc)
            my = self.rect_maquina.y + 24 * esc + random.random() * 40 * esc
            self._emitir(Particula(mx, my, 0, 0, 34, random.uniform(5, 9) * esc, (255, 236, 150), "estrella"))

        self.particulas = [p for p in self.particulas if p.actualizar(f)]

    def _al_aterrizar(self, i):
        self._tocar_sfx("freno", vol=0.75)
        self._activar_shake(2.0, 5.0 if i < 4 else 7.5, 190, freq=0.07)
        v = self.rect_visor
        esc = self.escala
        aw = v.width / self.num_rodillos
        x = v.x + aw * (i + 0.5)
        for _ in range(7):
            a = random.uniform(-3.0, -0.15)
            sp = random.uniform(1.5, 4.5) * esc
            self._emitir(Particula(x + random.uniform(-aw * 0.3, aw * 0.3), v.bottom - 6 * esc,
                                   math.cos(a) * sp, math.sin(a) * sp, random.uniform(14, 26), 2 * esc,
                                   (255, 214, 120), "chispa", g=0.18 * esc))
        if i == 3 and self.tease:
            self._msg(random.choice(FRASES_TENSION), PALETA["dorado"])

    # ── entrada ─────────────────────────────────────────────────────
    def manejar_clic(self, pos):
        mx, my = self._ajustar_pos_mouse(pos)

        if self.rect_input_apuesta.collidepoint((mx, my)):
            self.input_activo = True
            self.reemplazar_apuesta = True
            return None

        self.input_activo = False

        if self.rect_btn_girar.collidepoint((mx, my)) or self.rect_palanca.collidepoint((mx, my)):
            if self.girando:
                self.detener_rapido()
            else:
                self.iniciar_giro()
            return None

        if self.rect_btn_salir.collidepoint((mx, my)):
            return "salir"

        if not self.girando:
            for etq, rect in self.chips:
                if rect.collidepoint((mx, my)):
                    self._aplicar_chip(etq)
                    return None
        return None

    def manejar_rueda(self, delta_y):
        if self.girando or self.saldo <= 0:
            return
        actual = self.obtener_apuesta_actual()
        paso = 50 if actual >= 200 else 10
        nuevo = actual + (paso if delta_y > 0 else -paso)
        self._poner_apuesta(max(MIN_APUESTA, nuevo))

    def _aplicar_chip(self, etq):
        if self.saldo <= 0:
            return
        actual = self.obtener_apuesta_actual() or MIN_APUESTA
        if etq == "MIN":
            self._poner_apuesta(MIN_APUESTA)
        elif etq == "½":
            self._poner_apuesta(actual // 2)
        elif etq == "x2":
            self._poner_apuesta(actual * 2)
        elif etq == "ÚLTIMA":
            self._poner_apuesta(self.ultima_apuesta)
        elif etq == "MAX":
            self._poner_apuesta(self.saldo)
        self.input_activo = True

    def manejar_tecla(self, event):
        if event.key == pygame.K_ESCAPE:
            return "salir"

        if event.key in (pygame.K_SPACE, pygame.K_RETURN):
            if self.girando:
                self.detener_rapido()
            else:
                self.iniciar_giro()
            return None

        if not self.girando:
            if event.key == pygame.K_UP:
                self._aplicar_chip("x2")
            elif event.key == pygame.K_DOWN:
                self._aplicar_chip("½")
            elif event.key == pygame.K_m:
                self._aplicar_chip("MAX")
            elif event.key == pygame.K_r:
                self._aplicar_chip("ÚLTIMA")
            elif event.key == pygame.K_BACKSPACE:
                self.reemplazar_apuesta = False
                self.texto_apuesta = self.texto_apuesta[:-1]
            elif event.unicode and '0' <= event.unicode <= '9':
                if self.reemplazar_apuesta or self.texto_apuesta == "0":
                    self.texto_apuesta = event.unicode
                    self.reemplazar_apuesta = False
                elif len(self.texto_apuesta) < 9:
                    self.texto_apuesta += event.unicode
        return None

    # ══════════════════════════════════════════════════════════════
    #  DIBUJO
    # ══════════════════════════════════════════════════════════════
    def _dibujar_bombillas(self):
        V = self.ventana
        esc = self.escala
        modo = self.luces_modo
        f = int(self.tms / 16.667)
        dorado = (255, 214, 70)
        total_b = max(1, len(self.bombillas))
        r_glow = max(8, int(round(11 * esc)))
        r_ext = max(4, int(round(5 * esc)))
        r_int = max(3, int(round(4 * esc)))

        for k, (x, y) in enumerate(self.bombillas):
            on = True
            if modo == "idle":
                on = (k - f // 6) % 3 == 0
                col = dorado if on else (84, 68, 24)
            elif modo == "giro":
                on = (k - f // 2) % 2 == 0
                col = dorado if on else (84, 68, 24)
            elif modo == "win":
                ritmo = 3 if self.tier >= 3 else 6
                on = ((f // ritmo) + k) % 2 == 0
                col = (255, 255, 235) if on and (k % 3 == 0) else (dorado if on else (120, 96, 30))
                if self.tier == 5:
                    c = pygame.Color(0)
                    c.hsva = ((k * 14 + self.tms * 0.35) % 360, 70, 100, 100)
                    col = (c.r, c.g, c.b)
                    on = True
            elif modo == "perder":
                prog = self.luces_timer / 1250.0
                umbral = (k / total_b) * 0.45
                if prog < 0.65:
                    apagada = prog > umbral
                    parpadeo = abs(prog - umbral) < 0.08 and ((f // 2) % 2 == 0)
                    on = parpadeo or not apagada
                    col = (230, 55, 55) if on else (48, 16, 18)
                else:
                    on = ((f // 8 + k) % 3 == 0)
                    col = (195, 55, 55) if on else (58, 20, 22)
            else:
                on = (f // 3) % 2 == 0
                col = (255, 70, 60) if (on ^ (k % 2 == 0)) else dorado
                on = True
            if on:
                V.blit(_glow(r_glow, col, 150), (x - r_glow, y - r_glow))
            pygame.draw.circle(V, (20, 16, 8), (x, y), r_ext)
            pygame.draw.circle(V, col, (x, y), r_int)
            if on:
                pygame.draw.circle(V, (255, 255, 235), (x - 1, y - 1), max(1, int(round(esc))))

    def _dibujar_palanca(self, pos_mouse):
        V = self.ventana
        esc = self.escala
        r = self.rect_palanca
        pivot_x = r.centerx
        pivot_y = self.rect_visor.centery
        L = min(self.rect_visor.height * 0.30, 84 * esc)

        if self.palanca_t < 900:
            t = self.palanca_t
            if t < 140:
                val = _ease_out_cubic(t / 140.0)
            else:
                u = min(1.0, (t - 140) / 560.0)
                val = 1 - _ease_out_back(u) if u < 1 else 0.0
        else:
            val = 0.0
        theta = val * math.pi
        ball_y = pivot_y - L * math.cos(theta)
        radio = (13 + 2.5 * math.sin(theta)) * esc

        slot_w = max(8, int(round(12 * esc)))
        slot = pygame.Rect(0, 0, slot_w, int(2 * L + 36 * esc))
        slot.center = (pivot_x, pivot_y)
        pygame.draw.rect(V, (10, 14, 18), slot, border_radius=slot_w // 2)
        pygame.draw.rect(V, PALETA["dorado_suave"], slot, 1, border_radius=slot_w // 2)

        base = pygame.Rect(0, 0, int(round(34 * esc)), int(round(30 * esc)))
        base.center = (pivot_x, pivot_y)
        pygame.draw.rect(V, (58, 64, 72), base, border_radius=int(round(8 * esc)))
        pygame.draw.rect(V, PALETA["dorado"], base, max(2, int(round(2 * esc))), border_radius=int(round(8 * esc)))
        pygame.draw.circle(V, (150, 156, 166), (pivot_x, pivot_y), max(4, int(round(6 * esc))))
        pygame.draw.line(V, (95, 100, 110), (pivot_x, pivot_y), (pivot_x, ball_y), max(5, int(round(8 * esc))))
        pygame.draw.line(V, (190, 195, 205), (pivot_x - 2, pivot_y), (pivot_x - 2, ball_y), max(1, int(round(2 * esc))))

        hover = r.collidepoint(pos_mouse) and not self.girando
        col = (235, 45, 60) if not hover else (255, 90, 100)
        if hover:
            rg = int(round(26 * esc))
            V.blit(_glow(rg, (255, 70, 80), 130), (pivot_x - rg, ball_y - rg))
        pygame.draw.circle(V, (110, 12, 24), (pivot_x, int(ball_y)), int(radio) + 2)
        pygame.draw.circle(V, col, (pivot_x, int(ball_y)), int(radio))
        pygame.draw.circle(
            V,
            (255, 190, 195),
            (pivot_x - int(radio * 0.3), int(ball_y - radio * 0.3)),
            max(2, int(radio * 0.28)),
        )

    def _dibujar_visor(self):
        V = self.ventana
        v = self.rect_visor
        esc = self.escala
        alto_celda = v.height / 3.0
        ancho_rodillo = v.width / self.num_rodillos
        y_central = v.y + alto_celda
        cy_visor = v.y + v.height * 0.5
        rad_v = max(8, int(round(10 * esc)))

        pygame.draw.rect(V, PALETA["panel_oscuro"], v, border_radius=rad_v)
        rect_linea = pygame.Rect(v.x + 2, int(y_central), v.width - 4, int(alto_celda))
        pygame.draw.rect(V, PALETA["panel_activo"], rect_linea)
        pygame.draw.line(V, PALETA["dorado_suave"], (v.x + 4, int(y_central)), (v.right - 4, int(y_central)), 1)
        pygame.draw.line(V, PALETA["dorado_suave"], (v.x + 4, int(y_central + alto_celda)),
                         (v.right - 4, int(y_central + alto_celda)), 1)

        mostrar_win = (not self.girando) and bool(self.rodillos_ganadores)
        en_derrota = (not self.girando) and (not self.rodillos_ganadores) and (self.t_derrota < 1150.0)

        clip_anterior = V.get_clip()
        V.set_clip(v.inflate(-4, -4))

        pad_sym_x = max(4, int(round(6 * esc)))
        pad_sym_y = max(3, int(round(4 * esc)))

        for i, rod in enumerate(self.rodillos):
            rx = int(v.x + i * ancho_rodillo)
            rw = int(ancho_rodillo)

            pos_vis = rod.pos + rod.off
            base = math.floor(pos_vis)
            frac = pos_vis - base
            vel = rod.v / Rodillo.VMAX if rod.girando_rapido else 0.0
            es_ganador = mostrar_win and i in self.rodillos_ganadores

            for fila in (-1, 0, 1, 2):
                ry = int(v.y + (fila + frac) * alto_celda)
                cw_, ch_ = max(8, rw - pad_sym_x * 2), max(8, int(alto_celda) - pad_sym_y * 2)
                simb_id = rod.sym(base - fila)
                x0, y0 = rx + pad_sym_x, ry + pad_sym_y

                if es_ganador and fila == 1 and rod.estado == "reposo":
                    sprite = _obtener_sprite(simb_id, cw_, ch_)
                    orden = self.rodillos_ganadores_orden.index(i)
                    self._dibujar_ganador(sprite, x0, y0, cw_, ch_, orden)
                    continue

                centro_sym = ry + alto_celda * 0.5
                ny = abs(centro_sym - cy_visor) / (v.height * 0.5)
                esc_y = max(0.62, math.cos(min(1.1, ny) * 0.72))
                if esc_y < 0.97:
                    ch_vis = max(6, int(round((ch_ * esc_y) / 2.0)) * 2)
                    y0_dib = y0 + (ch_ - ch_vis) // 2
                else:
                    ch_vis = ch_
                    y0_dib = y0

                sprite_dib = _obtener_sprite(simb_id, cw_, ch_vis)

                if vel > 0.14:
                    gh = int(alto_celda * 0.24 * vel)
                    fantasma = _obtener_sprite_fantasma(simb_id, cw_, ch_vis, int(85 * vel))
                    V.blit(fantasma, (x0, y0_dib - gh))
                    V.blit(fantasma, (x0, y0_dib + gh))
                V.blit(sprite_dib, (x0, y0_dib))

            if mostrar_win and not es_ganador:
                V.blit(self.celda_oscura, (rx, int(y_central)))

            if self.tease and i == 4 and rod.girando_rapido and all(not self.rodillos[j].girando_rapido for j in range(4)):
                pulso = 0.5 + 0.5 * math.sin(self.tms * 0.022)
                col = _mezcla((255, 70, 60), (255, 214, 70), pulso)
                self.surf_tease_col.fill((0, 0, 0, 0))
                pygame.draw.rect(
                    self.surf_tease_col,
                    (*col, int(75 + 75 * pulso)),
                    self.surf_tease_col.get_rect(),
                    max(4, int(round(6 * esc))),
                )
                V.blit(self.surf_tease_col, (rx, v.y))

            if i > 0:
                pygame.draw.line(V, PALETA["dorado_suave"], (rx, v.y), (rx, v.bottom), 1)

        if mostrar_win and len(self.rodillos_ganadores_orden) >= 2:
            cs = [self._centro_celda(i) for i in self.rodillos_ganadores_orden]
            pulso = 0.5 + 0.5 * math.sin(self.t_win * 0.015)
            col = PALETA["dorado"] if self.tier >= 3 else PALETA["verde_activo"]
            col_brillo = _mezcla(_rgb(col), (255, 255, 255), pulso * 0.55)
            pygame.draw.lines(V, col_brillo, False, [(int(x), int(y)) for x, y in cs], max(3, int(round(4 * esc))))

            rg_orb = max(10, int(round(14 * esc)))
            for seg in range(len(cs) - 1):
                p0, p1 = cs[seg], cs[seg + 1]
                u = ((self.t_win * 0.0024) - seg * 0.25) % 1.0
                ox = int(_lerp(p0[0], p1[0], u))
                oy = int(_lerp(p0[1], p1[1], u))
                V.blit(_glow(rg_orb, (255, 255, 210), 210), (ox - rg_orb, oy - rg_orb))
                pygame.draw.circle(V, (255, 255, 255), (ox, oy), max(3, int(round(4 * esc))))

        if mostrar_win and self.t_win < 750:
            bw = self.haz.get_width()
            px = v.x - bw + (v.width + bw) * _ease_out_cubic(self.t_win / 750.0)
            V.blit(self.haz, (int(px), int(y_central)))

        V.blit(self.sombra_visor, v.topleft)
        V.blit(self.reflejo, v.topleft)

        if en_derrota:
            k_loss = max(0.0, 1.0 - self.t_derrota / 1150.0)
            col_loss = _rgb(PALETA["dorado"]) if self.casi else (240, 65, 65)

            borde_linea = _mezcla(_rgb(PALETA["dorado_suave"]), col_loss, min(1.0, k_loss * 1.4))
            pygame.draw.rect(
                V,
                borde_linea,
                (v.x + 3, int(y_central) + 1, v.width - 6, int(alto_celda) - 2),
                max(2, int(round(3 * esc))),
                border_radius=6,
            )

            prog_corte = min(1.0, self.t_derrota / 220.0)
            x_fin = int(v.x + 14 * esc + (v.width - 28 * esc) * _ease_out_cubic(prog_corte))
            pygame.draw.line(V, col_loss, (v.x + int(14 * esc), int(v.centery)), (x_fin, int(v.centery)), 2)

            if self.t_derrota < 950:
                t_sello = self.t_derrota
                esc_s = _ease_out_back(min(1.0, t_sello / 220.0))
                alfa_s = int(255 * min(1.0, (950.0 - t_sello) / 280.0))
                etq_sello = "¡CASI!" if self.casi else "SIN PREMIO"
                txt_s = self.f_subtitulo.render(etq_sello, True, col_loss)
                sh_s = self.f_subtitulo.render(etq_sello, True, (0, 0, 0))
                w_s = max(2, int(txt_s.get_width() * esc_s))
                h_s = max(2, int(txt_s.get_height() * esc_s))
                txt_s = _aplicar_alfa_srcalpha(pygame.transform.smoothscale(txt_s, (w_s, h_s)), alfa_s)
                sh_s = _aplicar_alfa_srcalpha(pygame.transform.smoothscale(sh_s, (w_s, h_s)), int(alfa_s * 0.85))

                pill_s = pygame.Rect(0, 0, w_s + int(26 * esc), h_s + int(8 * esc))
                pill_s.center = (v.centerx, v.bottom - int(20 * esc))
                capa_s = pygame.Surface(pill_s.size, pygame.SRCALPHA)
                pygame.draw.rect(capa_s, (16, 10, 12, int(215 * (alfa_s / 255.0))), capa_s.get_rect(), border_radius=int(12 * esc))
                pygame.draw.rect(capa_s, (*col_loss, alfa_s), capa_s.get_rect(), 2, border_radius=int(12 * esc))
                V.blit(capa_s, pill_s.topleft)

                V.blit(sh_s, sh_s.get_rect(center=(pill_s.centerx + 2, pill_s.centery + 2)))
                V.blit(txt_s, txt_s.get_rect(center=pill_s.center))

        self._dibujar_overlay_visor()
        V.set_clip(clip_anterior)

        borde = PALETA["dorado"]
        if self.flash_dorado > 0:
            borde = _mezcla(_rgb(PALETA["dorado"]), (255, 255, 255), min(1.0, self.flash_dorado / 200.0))
        elif self.flash_rojo > 0:
            borde = _mezcla(_rgb(PALETA["dorado"]), (240, 55, 55), min(1.0, self.flash_rojo / 115.0))
        grosor_b = max(2, int(round((3 if (self.flash_dorado > 20 or self.flash_rojo > 20) else 2) * esc)))
        pygame.draw.rect(V, borde, v, grosor_b, border_radius=rad_v)

        cy_linea = int(v.centery)
        pulso_f = 0.5 + 0.5 * math.sin(self.tms * 0.01) if self.girando else 0
        mov = int(3 * pulso_f * esc)
        tri_w = int(round(8 * esc))
        tri_h = int(round(10 * esc))
        pygame.draw.polygon(V, borde, [(v.left - tri_w - mov, cy_linea - tri_h),
                                        (v.left + tri_w - mov, cy_linea),
                                        (v.left - tri_w - mov, cy_linea + tri_h)])
        pygame.draw.polygon(V, borde, [(v.right + tri_w + mov, cy_linea - tri_h),
                                        (v.right - tri_w + mov, cy_linea),
                                        (v.right + tri_w + mov, cy_linea + tri_h)])

    def _dibujar_ganador(self, sprite, x0, y0, w, h, orden=0):
        V = self.ventana
        esc = self.escala
        t_local = max(0.0, self.t_win - orden * 85.0)
        pop = _ease_out_back(min(1.0, t_local / 260.0)) if t_local > 0 else 0.85
        rebote = max(0.0, 1.0 - t_local / 480.0)
        escala = pop * (1.0 + 0.20 * rebote + 0.06 * math.sin(self.t_win * 0.013 + orden))
        ang = 8 * math.sin(self.t_win * 0.016 + orden * 0.7) * (0.45 + 0.55 * min(1.0, self.tier / 3))
        col = PALETA["dorado"] if self.tier >= 3 else PALETA["verde_activo"]
        cx, cy = x0 + w // 2, y0 + h // 2
        radio = int(max(w, h) * (0.65 + 0.10 * math.sin(self.t_win * 0.012)))
        V.blit(_glow(radio, col, 185), (cx - radio, cy - radio))

        rot = pygame.transform.rotozoom(sprite, ang, escala)
        V.blit(rot, rot.get_rect(center=(cx, cy)))

        if 0.0 < t_local < 180.0:
            flash_k = 1.0 - (t_local / 180.0)
            rf = int(max(w, h) * 0.55)
            V.blit(_glow(rf, (255, 255, 245), int(180 * flash_k)), (cx - rf, cy - rf))

        pulso = 0.5 + 0.5 * math.sin(self.t_win * 0.015)
        gan = pygame.Rect(x0 - 2, y0 - 2, w + 4, h + 4)
        pygame.draw.rect(
            V,
            _mezcla(_rgb(col), (255, 255, 255), pulso * 0.45),
            gan,
            max(2, int(round(3 * esc))),
            border_radius=max(6, int(round(8 * esc))),
        )

    def _dibujar_overlay_visor(self):
        V = self.ventana
        v = self.rect_visor
        b = self.banner
        esc_ui = self.escala

        if self.saldo <= 0 and not self.girando and not self.contando:
            k = min(1.0, max(0.0, (self.t_derrota - 550) / 700.0))
            self.surf_sombra_visor.set_alpha(int(180 * k))
            V.blit(self.surf_sombra_visor, v.topleft)
            if k > 0.2:
                _texto_sombra(V, self.f_media, "SIN FONDOS", (230, 60, 60),
                              (v.centerx, v.centery - int(8 * esc_ui)), alfa=int(255 * k))
                t2 = _aplicar_alfa_srcalpha(
                    self.f_texto.render("Presiona [ESC] para volver al casino", True, (210, 210, 220)),
                    int(255 * k),
                )
                V.blit(t2, t2.get_rect(center=(v.centerx, v.centery + int(28 * esc_ui))))
            return

        if not b:
            if self.ultimo_premio and self.tier == 1 and not self.girando and (self.contando or self.t_win < 1900):
                txt = self.f_subtitulo.render(f"+${_fmt(self.premio_vis)}", True, PALETA["blanco"])
                pill = pygame.Rect(0, 0, txt.get_width() + int(30 * esc_ui), txt.get_height() + int(10 * esc_ui))
                pill.center = (v.centerx, v.bottom - int(22 * esc_ui))
                pygame.draw.rect(V, (10, 30, 20), pill, border_radius=int(14 * esc_ui))
                pygame.draw.rect(V, PALETA["verde_activo"], pill, 2, border_radius=int(14 * esc_ui))
                V.blit(txt, txt.get_rect(center=pill.center))
            return

        t = b["t"]
        tier = b["tier"]
        fade = max(0.0, min(1.0, t / 220.0, (b["dur"] - t) / 350.0))

        if tier >= 3:
            capa = self.capa_visor
            capa.fill((0, 0, 0, 0))
            cx, cy = v.width // 2, v.height // 2
            n = 14
            giro = self.tms * 0.00045 * (1 + 0.3 * tier)
            col = (255, 214, 70) if tier != 5 else (255, 120, 220)
            for k in range(0, n, 2):
                a0 = giro + k * 2 * math.pi / n
                a1 = giro + (k + 1) * 2 * math.pi / n
                R = v.width
                pygame.draw.polygon(capa, (*col, int(40 * fade)),
                                    [(cx, cy), (cx + math.cos(a0) * R, cy + math.sin(a0) * R),
                                     (cx + math.cos(a1) * R, cy + math.sin(a1) * R)])
            V.blit(capa, v.topleft)

        if tier == 2:
            centro = (v.centerx, v.y + int(30 * esc_ui))
            fuente = self.f_media
        else:
            centro = (v.centerx, v.y + int(34 * esc_ui))
            fuente = self.f_gigante
        esc = _ease_out_back(t / 480.0) * (1 + 0.03 * math.sin(t * 0.012))
        if tier == 5:
            c = pygame.Color(0)
            c.hsva = ((self.tms * 0.25) % 360, 70, 100, 100)
            color = (c.r, c.g, c.b)
        elif tier == 4:
            color = (255, 150, 50)
        elif tier == 3:
            color = _rgb(PALETA["dorado"])
        else:
            color = _rgb(PALETA["verde_activo"])
        if esc > 0.04:
            txt = fuente.render(b["titulo"], True, color)
            sh = fuente.render(b["titulo"], True, (0, 0, 0))
            w2, h2 = max(2, int(txt.get_width() * esc)), max(2, int(txt.get_height() * esc))
            txt = _aplicar_alfa_srcalpha(pygame.transform.smoothscale(txt, (w2, h2)), int(255 * fade))
            sh = _aplicar_alfa_srcalpha(pygame.transform.smoothscale(sh, (w2, h2)), int(210 * fade))
            V.blit(sh, sh.get_rect(center=(centro[0] + 3, centro[1] + 3)))
            V.blit(txt, txt.get_rect(center=centro))

        if tier >= 3:
            num_txt = f"+${_fmt(self.premio_vis)}"
            num = _aplicar_alfa_srcalpha(self.f_media.render(num_txt, True, (255, 255, 255)), int(255 * fade))
            pill = pygame.Rect(0, 0, num.get_width() + int(28 * esc_ui), num.get_height() + int(8 * esc_ui))
            pill.center = (v.centerx, v.bottom - int(28 * esc_ui))
            s_pill = pygame.Surface(pill.size, pygame.SRCALPHA)
            pygame.draw.rect(s_pill, (10, 12, 16, int(200 * fade)), s_pill.get_rect(), border_radius=int(12 * esc_ui))
            pygame.draw.rect(s_pill, (*color, int(230 * fade)), s_pill.get_rect(), 2, border_radius=int(12 * esc_ui))
            V.blit(s_pill, pill.topleft)
            V.blit(num, num.get_rect(center=pill.center))

    def _dibujar_maquina(self, pos_mouse):
        V = self.ventana
        esc = self.escala
        dibujar_marco_grupo(V, self.rect_maquina, "Máquina Tragamonedas (5 Rodillos)",
                            self.f_chica, activo=bool(self.combo_ganador_actual))

        marq = pygame.Rect(
            self.rect_maquina.x + int(round(20 * esc)),
            self.rect_maquina.y + int(round(18 * esc)),
            self.rect_maquina.width - int(round(40 * esc)),
            int(round(48 * esc)),
        )
        pygame.draw.rect(V, PALETA["panel_oscuro"], marq, border_radius=max(6, int(round(8 * esc))))
        brillo = self.flash_dorado / 230.0 if self.flash_dorado > 0 else 0.0
        pygame.draw.rect(
            V,
            _mezcla(_rgb(PALETA["dorado"]), (255, 255, 255), brillo),
            marq,
            max(2, int(round(2 * esc))),
            border_radius=max(6, int(round(8 * esc))),
        )
        pulso = 0.5 + 0.5 * math.sin(self.tms * 0.003)
        col_tit = _mezcla(_rgb(PALETA["dorado"]), (255, 245, 190), 0.25 * pulso + brillo)
        _texto_sombra(V, self.f_titulo, "CHANCHITO— 5 SLOTS", col_tit, marq.center, off=max(2, int(round(2 * esc))))

        self._dibujar_bombillas()
        self._dibujar_visor()
        self._dibujar_palanca(pos_mouse)

        color_saldo = PALETA["verde_activo"] if self.saldo > 0 else PALETA["rojo_carta"]
        if self.contando:
            color_saldo = _mezcla(_rgb(PALETA["verde_activo"]), (255, 255, 255), 0.5 + 0.5 * math.sin(self.tms * 0.03))
        rs = self.rect_saldo
        pygame.draw.rect(V, PALETA["panel_oscuro"], rs, border_radius=max(6, int(round(7 * esc))))
        pygame.draw.rect(V, PALETA["dorado"], rs, max(2, int(round(2 * esc))), border_radius=max(6, int(round(7 * esc))))
        txt_saldo = self.f_subtitulo.render(f"BANCA: ${_fmt(self.saldo_disp)}", True, color_saldo)
        V.blit(txt_saldo, txt_saldo.get_rect(center=rs.center))

        re = self.rect_estado
        pygame.draw.rect(V, PALETA["panel_oscuro"], re, border_radius=max(6, int(round(7 * esc))))
        pygame.draw.rect(V, PALETA["dorado_suave"], re, 1, border_radius=max(6, int(round(7 * esc))))
        txt_estado = self.f_texto.render(self.mensaje_estado, True, self.color_estado)
        if txt_estado.get_width() > re.width - int(14 * esc):
            k = (re.width - int(14 * esc)) / txt_estado.get_width()
            txt_estado = pygame.transform.smoothscale(
                txt_estado, (max(2, int(txt_estado.get_width() * k)), max(2, int(txt_estado.get_height() * k))))
        V.blit(txt_estado, txt_estado.get_rect(center=re.center))

        borde_input = PALETA["dorado"] if self.input_activo else PALETA["dorado_suave"]
        ri = self.rect_input_apuesta
        pygame.draw.rect(V, PALETA["panel_oscuro"], ri, border_radius=max(6, int(round(8 * esc))))
        pygame.draw.rect(V, borde_input, ri, max(2, int(round(2 * esc))), border_radius=max(6, int(round(8 * esc))))
        V.blit(self.f_chica.render("APUESTA ($):", True, PALETA["dorado"]), (ri.x + int(10 * esc), ri.y + int(4 * esc)))
        cursor = "|" if (self.input_activo and not self.girando and (pygame.time.get_ticks() // 450) % 2 == 0) else ""
        valor = self.texto_apuesta if self.texto_apuesta else "0"
        V.blit(self.f_subtitulo.render(f"${valor}{cursor}", True, PALETA["blanco"]), (ri.x + int(10 * esc), ri.y + int(21 * esc)))

        puede_girar = (not self.girando) and (self.saldo > 0)
        txt_btn = "SIN SALDO" if self.saldo <= 0 else ("FRENAR [Espacio]" if self.girando else "GIRAR [Espacio]")
        dibujar_boton_casino(V, self.rect_btn_girar, txt_btn, self.f_subtitulo, pos_mouse,
                             estilo="verde", activo=(puede_girar or self.girando))
        dibujar_boton_casino(V, self.rect_btn_salir, "Salir [ESC]", self.f_texto, pos_mouse,
                             estilo="rojo", activo=True)

        rad_chip = max(10, int(round(14 * esc)))
        for etq, rect in self.chips:
            activo = (not self.girando) and self.saldo > 0
            hover = activo and rect.collidepoint(pos_mouse)
            bg = (36, 46, 56) if hover else _rgb(PALETA["panel_oscuro"])
            borde = PALETA["dorado"] if hover else PALETA["dorado_suave"]
            if not activo:
                bg, borde = (24, 28, 32), (60, 64, 70)
            pygame.draw.rect(V, bg, rect, border_radius=rad_chip)
            pygame.draw.rect(V, borde, rect, 1, border_radius=rad_chip)
            col = PALETA["blanco"] if activo else (95, 100, 108)
            t = self.f_chica.render(etq, True, col)
            V.blit(t, t.get_rect(center=rect.center))

        stats = (f"Giros: {self.giros}   Ganados: {self.ganados}   Racha: {self.racha}   "
                 f"Mejor premio: ${_fmt(self.mejor_premio)}")
        ts = self.f_chica.render(stats, True, PALETA["texto_sec"])
        V.blit(ts, (self.rect_maquina.centerx - ts.get_width() // 2, self.y_stats))

        ayuda = "Teclea o usa rueda  |  ↑ x2  ↓ ½  M Max  R Repetir  |  3, 4 o 5 iguales pagan"
        if self.saldo == 0 and not self.girando:
            ayuda = "Te quedaste en $0 — Presiona [ESC] o Salir para volver al casino"
        txt_ayuda = self.f_chica.render(ayuda, True, PALETA["texto_sec"])
        V.blit(txt_ayuda, (self.rect_maquina.centerx - txt_ayuda.get_width() // 2, self.rect_maquina.bottom - int(22 * esc)))

    def _dibujar_panel_combinaciones(self, pos_mouse):
        V = self.ventana
        esc = self.escala
        dibujar_marco_grupo(V, self.rect_panel, "Tabla de Pagos", self.f_chica,
                            activo=bool(self.combo_ganador_actual))

        apuesta_ref = self.ultima_apuesta if self.girando else max(1, self.obtener_apuesta_actual())
        titulo = self.f_subtitulo.render("COMBINACIONES", True, PALETA["dorado"])
        sub = self.f_chica.render(f"Pago estimado con apuesta ${_fmt(apuesta_ref)}", True, PALETA["texto_sec"])
        V.blit(titulo, (self.rect_panel.centerx - titulo.get_width() // 2, self.rect_panel.y + int(14 * esc)))
        V.blit(sub, (self.rect_panel.centerx - sub.get_width() // 2, self.rect_panel.y + int(34 * esc)))

        inicio_y = self.rect_panel.y + int(56 * esc)
        alto_disponible = self.rect_panel.bottom - inicio_y - int(10 * esc)
        alto_fila = alto_disponible / len(TABLA_COMBINACIONES)

        for idx, combo in enumerate(TABLA_COMBINACIONES):
            y = int(inicio_y + idx * alto_fila)
            h = max(18, int(alto_fila) - 2)
            fila_rect = pygame.Rect(
                self.rect_panel.x + int(12 * esc),
                y,
                self.rect_panel.width - int(24 * esc),
                h,
            )

            es_ganadora = (self.combo_ganador_actual is not None
                           and self.combo_ganador_actual == (combo["id"], combo["cantidad"]))
            es_jackpot = combo["id"] == "chanchito" and combo["cantidad"] == 5
            hover_fila = fila_rect.collidepoint(pos_mouse)

            if es_ganadora:
                pulso = 0.5 + 0.5 * math.sin(self.tms * 0.012)
                pygame.draw.rect(V, _mezcla(_rgb(PALETA["panel_activo"]), (60, 120, 70), pulso * 0.6), fila_rect, border_radius=6)
                pygame.draw.rect(V, _mezcla(_rgb(PALETA["verde_activo"]), (255, 255, 255), pulso * 0.5), fila_rect, 2, border_radius=6)
            elif es_jackpot:
                pygame.draw.rect(V, PALETA["panel_oscuro"], fila_rect, border_radius=6)
                brillo = 0.5 + 0.5 * math.sin(self.tms * 0.004)
                pygame.draw.rect(V, _mezcla(_rgb(PALETA["dorado"]), (255, 255, 255), brillo * 0.4), fila_rect, 1, border_radius=6)
            elif hover_fila:
                pygame.draw.rect(V, (28, 36, 44), fila_rect, border_radius=5)
                pygame.draw.rect(V, PALETA["dorado_suave"], fila_rect, 1, border_radius=5)
            elif idx % 2 == 0:
                pygame.draw.rect(V, PALETA["panel_oscuro"], fila_rect, border_radius=5)

            icono_size = min(h - 2, max(16, int(round(24 * esc))))
            icono_rect = pygame.Rect(fila_rect.x + int(6 * esc), fila_rect.centery - icono_size // 2, icono_size, icono_size)
            dibujar_simbolo(V, combo["id"], icono_rect)

            color_txt = PALETA["dorado"] if es_jackpot else PALETA["blanco"]
            txt_nombre = self.f_tabla.render(f"{combo['cantidad']}x {combo['nombre']}", True, color_txt)
            V.blit(txt_nombre, (icono_rect.right + int(8 * esc), fila_rect.centery - txt_nombre.get_height() // 2))

            pago_estimado = int(round(apuesta_ref * combo["mult"]))
            mult_str = f"x{combo['mult']:g} (${_fmt(pago_estimado)})"
            color_mult = (PALETA["verde_activo"] if es_ganadora
                          else (PALETA["dorado"] if es_jackpot else PALETA["cian_info"]))
            txt_mult = self.f_chica.render(mult_str, True, color_mult)
            V.blit(txt_mult, (fila_rect.right - txt_mult.get_width() - int(8 * esc),
                              fila_rect.centery - txt_mult.get_height() // 2))

    def _dibujar_particulas(self):
        if not self.particulas:
            return
        capa = self.capa_part
        capa.fill((0, 0, 0, 0))
        ox, oy = self.rect_maquina.topleft
        for p in self.particulas:
            p.dibujar(capa, ox, oy)
        self.ventana.blit(capa, (ox, oy))

    def draw(self):
        if self.pantalla.get_size() != (self.ancho, self.alto):
            self._recalcular_layout()

        V = self.ventana
        V.fill(PALETA["fondo_pano"])
        pos_mouse = self._ajustar_pos_mouse(pygame.mouse.get_pos())
        self._dibujar_maquina(pos_mouse)
        self._dibujar_panel_combinaciones(pos_mouse)
        self._dibujar_particulas()
        self.flotantes.draw(V)

        if self.flash_dorado > 0:
            self.surf_flash_dorado.set_alpha(int(min(110, self.flash_dorado * 0.50)))
            V.blit(self.surf_flash_dorado, self.rect_maquina.topleft)

        if self.fade_in > 0:
            self.surf_sombra_visor.set_alpha(int(self.fade_in))
            fo = pygame.transform.scale(self.surf_sombra_visor, (self.ancho, self.alto))
            V.blit(fo, (0, 0))

        ox = oy = 0
        if self.shake_t < self.shake_dur and self.shake_dur > 0:
            u = self.shake_t / self.shake_dur
            env = (1.0 - u) ** 1.7
            fase = self.shake_t * self.shake_freq
            jx = math.sin(fase) * 0.78 + random.uniform(-0.32, 0.32)
            jy = math.cos(fase * 1.31 + 0.7) * 0.78 + random.uniform(-0.32, 0.32)
            ox = int(round(self.shake_ax * env * jx * self.escala))
            oy = int(round(self.shake_ay * env * jy * self.escala))

        if self.tease and self.girando and all(not self.rodillos[j].girando_rapido for j in range(4)):
            ox += random.randint(-2, 2)
            oy += random.randint(-1, 1)

        self.pantalla.fill(PALETA["fondo_pano"])
        self.pantalla.blit(self.lienzo, (ox, oy))


def iniciar_tragamonedas(ventana, saldo_inicial=None):
    """Abre la máquina tragamonedas centrada en HD con la misma resolución del casino."""
    reloj = pygame.time.Clock()
    tam_ventana_previo = ventana.get_size()
    maquina = MaquinaTragamonedas(ventana, saldo_inicial=saldo_inicial)

    corriendo = True
    while corriendo:
        dt_ms = reloj.tick(60)
        maquina.update(dt_ms)

        ventana.fill((8, 9, 14))
        maquina.draw()
        pygame.draw.rect(ventana, (34, 38, 50), maquina.area_juego, 1)
        pygame.display.update()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                corriendo = False

            elif event.type == pygame.VIDEORESIZE:
                tam_ventana_previo = (max(640, event.w), max(480, event.h))
                try:
                    ventana = pygame.display.set_mode(tam_ventana_previo, pygame.RESIZABLE, allow_highdpi=True)
                except TypeError:
                    ventana = pygame.display.set_mode(tam_ventana_previo, pygame.RESIZABLE)
                maquina.actualizar_ventana(ventana)

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                accion = maquina.manejar_clic(event.pos)
                if accion == "salir":
                    corriendo = False

            elif event.type == pygame.MOUSEWHEEL:
                maquina.manejar_rueda(event.y)

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11:
                    es_full = bool(ventana.get_flags() & (pygame.FULLSCREEN | pygame.NOFRAME))
                    if es_full:
                        ventana = pygame.display.set_mode(tam_ventana_previo, pygame.RESIZABLE)
                    else:
                        ventana = pygame.display.set_mode((0, 0), pygame.NOFRAME)
                    maquina.actualizar_ventana(ventana)
                    continue

                accion = maquina.manejar_tecla(event)
                if accion == "salir":
                    corriendo = False

    establecer_saldo(maquina.saldo)

    if maquina.saldo > maquina.saldo_inicial:
        return "ganaste"
    elif maquina.saldo < maquina.saldo_inicial:
        return "perdiste"
    return "salio"


if __name__ == "__main__":
    pygame.init()
    pantalla = pygame.display.set_mode((1100, 740), pygame.RESIZABLE)
    pygame.display.set_caption("CHANCHITO - 5 Slots")
    iniciar_tragamonedas(pantalla)
    pygame.quit()