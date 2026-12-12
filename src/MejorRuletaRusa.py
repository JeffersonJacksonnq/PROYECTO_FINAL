import math
import os
import random
import sys
import numpy as np
import pygame

try:
    from src.billetera import obtener_saldo, establecer_saldo
except ImportError:
    from billetera import obtener_saldo, establecer_saldo


# ══════════════════════════════════════════════════════════════════════
#  CONFIGURACIÓN
# ══════════════════════════════════════════════════════════════════════
MODOS_BALAS = [
    ("1 Bala  | Riesgo Bajo", 1, 1.20),
    ("2 Balas | Tensión Media", 2, 1.50),
    ("3 Balas | Mitad y Mitad", 3, 2.00),
    ("4 Balas | Suicida", 4, 3.00),
    ("5 Balas | Pacto Mortal", 5, 5.50),
]

APUESTAS = [50, 100, 250, 500, 1000, 2500]

_CACHE_FUENTES_RR = {}
_CACHE_FUENTES_SOULS = {}


def _fuente_rr(tamano, bold=True):
    tamano = max(10, int(round(tamano)))
    clave = (tamano, bold)
    if clave in _CACHE_FUENTES_RR:
        return _CACHE_FUENTES_RR[clave]

    f = pygame.font.SysFont(
        "JetBrains Mono,Ubuntu Mono,DejaVu Sans Mono,Liberation Mono,Noto Sans Mono,Menlo,SF Mono,Consolas",
        tamano,
        bold=bold,
    )
    _CACHE_FUENTES_RR[clave] = f
    return f


def _fuente_souls(tamano):
    tamano = max(16, int(round(tamano)))
    if tamano in _CACHE_FUENTES_SOULS:
        return _CACHE_FUENTES_SOULS[tamano]

    f = pygame.font.SysFont(
        "Times New Roman,Georgia,DejaVu Serif,Liberation Serif,Garamond,serif",
        tamano,
        bold=False,
    )
    _CACHE_FUENTES_SOULS[tamano] = f
    return f


# ══════════════════════════════════════════════════════════════════════
#  FRASES
# ══════════════════════════════════════════════════════════════════════
FRASES_CARGA = [
    "El tambor se abre con un chasquido metálico. Una a una, las balas buscan su lugar...",
    "Cada cartucho cae en su recámara como una moneda en un pozo sin fondo...",
    "Sientes el peso del plomo en la palma. Todavía puedes arrepentirte. No lo harás.",
    "El crupier asiente sin decir palabra. La mesa dejó de ser de juego: ahora es de sentencia.",
    "Cargas {n} bala(s) con dedos que casi no te obedecen. El baño huele a humedad y a miedo.",
]

FRASES_GIRO = [
    "Giras el cilindro con el pulgar. Que decida el azar, que es el único que no miente...",
    "Un zumbido seco llena el baño. Ni el crupier sabe dónde va a parar.",
    "El tambor gira... y con él, tu suerte, tu plata y tus ganas de vivir.",
    "Tic-tic-tic-tic... cada recámara que pasa es una pregunta sin respuesta.",
]

FRASES_APUNTE = [
    "El tambor encaja con un golpe seco. Apoyas el cañón en la sien. ¿Disparas?",
    "Silencio total. Solo se oye la gotera del lavamanos y tu pulso en los oídos. ¿Disparas?",
    "El metal está helado contra tu piel. En el espejo, un desconocido te mira con pena. ¿Disparas?",
    "El crupier enmascarado cruza los brazos. Nadie respira. ¿Disparas?",
]

FRASES_TENSION_BAJO = [
    "Solo aire. Respiras, pero el sudor ya te baja por la nuca.",
    "El crupier sonríe bajo la máscara. Todavía te sobra suerte.",
    "Sigues vivo. Por ahora la casa solo está tomando nota.",
    "Una risa nerviosa se te escapa. El plomo no se ríe contigo.",
]

FRASES_TENSION_MEDIO = [
    "El metal suda entre tus dedos. El siguiente clic pesa el doble.",
    "Tu reflejo en el espejo ya no parece tan seguro de sí mismo.",
    "«Nadie te obliga a seguir apretando, pero el dinero está sobre la mesa.»",
    "Sientes un nudo en la garganta. Las recámaras vacías se acaban.",
]

FRASES_TENSION_ALTO = [
    "Las manos te tiemblan. El tambor ya no es un juego: es una moneda al aire.",
    "El crupier se inclina hacia adelante. Algo en su mirada dice que huele sangre.",
    "El corazón te late en las sienes, justo donde apoya el cañón.",
    "Una gota de sudor cae al piso. Retirarte no es de cobardes... pero tampoco es de valientes.",
]

FRASES_TENSION_EXTREMO = [
    "Esto ya no es codicia. Es locura. Y lo sabes.",
    "Casi no quedan recámaras vacías. Cada clic es un milagro prestado.",
    "Las luces parpadean. Algo en el baño te susurra que pares. No le haces caso.",
    "Si sobrevives a esta, le debes una vela a todos los santos que conozcas.",
]

FRASES_MUERTE = [
    "¡BANG! El disparo retumba en los azulejos. Lo último que ves es al crupier sonriendo.",
    "¡BANG! Todo se vuelve blanco, después negro. La casa recoge tu dinero sin pestañear.",
    "¡BANG! El eco tarda más en apagarse que tu suerte. Alguien ya está trapeando el piso.",
    "¡BANG! Te dijeron que parar era de sabios. Ahora el espejo ya no tiene a quién reflejar.",
    "¡BANG! El humo se disipa. La mesa sigue ahí. Tú, no.",
]

FRASES_RETIRO = [
    "Sueltas el arma con un suspiro y recoges ${gan}. Mira el tambor: ¿viste qué cerca estuviste?",
    "Te levantas con ${gan} y las piernas de gelatina. El crupier chasquea la lengua, decepcionado.",
    "Retirarse a tiempo también es una forma de ganar. ${gan} a salvo en tu bolsillo.",
    "Guardas ${gan} y no miras atrás. Hay balas que es mejor no saber dónde estaban.",
]

FRASES_COMPLETA = [
    "¡Vaciaste todas las recámaras seguras! Sobreviviste y te llevas ${gan}. El crupier ni se atreve a mirarte.",
    "Ya no quedaba ni un clic libre. Sales con ${gan} y la leyenda de la mesa.",
]

FRASES_SIN_PLATA = [
    "«Te falta plata nano»",
    "«Sin plata no hay bala, compadre.»",
    "El crupier niega con la cabeza: ese bolsillo está más vacío que el tambor.",
]


# ══════════════════════════════════════════════════════════════════════
#  UTILIDADES DE ARCHIVOS / AUDIO / IMAGEN
# ══════════════════════════════════════════════════════════════════════
def _raiz_proyecto():
    dir_actual = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(dir_actual).lower() == "src":
        return os.path.dirname(dir_actual)
    return dir_actual


def _buscar_archivo_flexible(palabras_clave, extensiones=None, stems_exactos=()):
    raiz = _raiz_proyecto()
    carpetas = [
        os.path.join(raiz, "assets"),
        os.path.join(raiz, "assets", "sonidos"),
        os.path.join(raiz, "assets", "sounds"),
        os.path.join(raiz, "assets", "img"),
        os.path.join(raiz, "assets", "imagenes"),
        raiz,
    ]
    for carpeta in carpetas:
        if not os.path.isdir(carpeta):
            continue
        for archivo in sorted(os.listdir(carpeta)):
            if archivo.startswith("."):
                continue
            nombre_low = archivo.lower()
            if extensiones and not any(nombre_low.endswith(ext) for ext in extensiones):
                continue
            stem = os.path.splitext(nombre_low)[0]
            if stem in stems_exactos or any(clave in nombre_low for clave in palabras_clave):
                return os.path.join(carpeta, archivo)
    return None


def _recortar_silencios(snd, umbral=350, solo_inicio=False):
    """Recorta el silencio muerto al inicio (y opcionalmente al final) del audio."""
    try:
        arr = pygame.sndarray.array(snd)
        energia = np.abs(arr).max(axis=1) if arr.ndim == 2 else np.abs(arr)
        activos = np.where(energia > umbral)[0]
        if len(activos) > 0:
            inicio = max(0, activos[0] - 200)
            fin = len(arr) if solo_inicio else min(len(arr), activos[-1] + 800)
            return pygame.sndarray.make_sound(np.ascontiguousarray(arr[inicio:fin]))
    except Exception as e:
        print("[AUDIO TRIM WARN]", e)
    return snd


def _sintetizar(tipo):
    """Genera sonidos por código (respaldo si faltan archivos, latido y golpe Game Over)."""
    freq, _, canales = pygame.mixer.get_init()
    rng = np.random.default_rng(7)

    if tipo == "clic":
        n = int(freq * 0.07)
        t = np.arange(n) / freq
        ruido = rng.uniform(-1, 1, n) * np.exp(-t * 140)
        tono = np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 90) * 0.6
        senal = (ruido * 0.7 + tono) * 0.9

    elif tipo == "disparo":
        n = int(freq * 1.1)
        t = np.arange(n) / freq
        ruido = rng.uniform(-1, 1, n) * np.exp(-t * 7)
        crack = rng.uniform(-1, 1, n) * np.exp(-t * 80)
        boom = np.sin(2 * np.pi * (90 * np.exp(-t * 3) + 30) * t) * np.exp(-t * 5)
        senal = ruido * 0.55 + crack * 0.8 + boom * 0.9

    elif tipo == "giro":
        dur = 1.0
        n = int(freq * dur)
        senal = np.zeros(n)
        tiempo, intervalo = 0.02, 0.025
        m = int(freq * 0.012)
        tt = np.arange(m) / freq
        while tiempo < dur - 0.08:
            i0 = int(tiempo * freq)
            click = rng.uniform(-1, 1, m) * np.exp(-tt * 500) + np.sin(2 * np.pi * 1800 * tt) * np.exp(-tt * 300) * 0.5
            tramo = senal[i0:i0 + m]
            tramo += click[:len(tramo)] * 0.6
            tiempo += intervalo
            intervalo *= 1.12

    elif tipo == "gameover":
        dur = 5.5
        n = int(freq * dur)
        t = np.arange(n) / freq
        ataque = np.minimum(1.0, t / 0.04)
        sub = np.sin(2 * np.pi * (46 * np.exp(-t * 0.35) + 28) * t) * np.exp(-t * 0.75) * 0.85
        campana = (
            np.sin(2 * np.pi * 110.0 * t) * np.exp(-t * 0.95) * 0.35
            + np.sin(2 * np.pi * 164.8 * t) * np.exp(-t * 1.25) * 0.22
            + np.sin(2 * np.pi * 220.0 * t) * np.exp(-t * 1.55) * 0.14
        )
        aire = rng.uniform(-1, 1, n) * np.exp(-t * 2.2) * 0.12
        senal = ataque * (sub + campana + aire)

    else:  # latido
        n = int(freq * 0.5)
        t = np.arange(n) / freq
        senal = np.zeros(n)
        for t0, amp in ((0.0, 1.0), (0.18, 0.7)):
            tt = t - t0
            senal += np.where(tt >= 0, np.sin(2 * np.pi * 55 * tt) * np.exp(-np.maximum(tt, 0) * 28) * amp, 0.0)

    senal = np.clip(senal, -1, 1)
    pcm = (senal * 32767 * 0.9).astype(np.int16)
    if canales >= 2:
        pcm = np.stack([pcm] * canales, axis=1)
    return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))


def _cargar_sonidos():
    sonidos = {"clic": None, "disparo": None, "giro": None, "latido": None, "gameover": None}
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.init()
    except Exception as e:
        print("[AUDIO ERROR]", e)
        return sonidos

    mapa = {
        "clic": (["clic", "click", "dry", "empty", "vacio"], ("1",)),
        "disparo": (["disparo", "gunshot", "shot", "bang", "fire"], ("2",)),
        "giro": (["giro", "spin", "cylinder", "tambor"], ("3",)),
        "gameover": (["gameover", "game_over", "youdied", "you_died", "you-died", "dark-souls", "muerte"], ("4",)),
    }
    for clave, (palabras, stems) in mapa.items():
        ruta = _buscar_archivo_flexible(palabras, (".wav", ".ogg", ".mp3"), stems)
        if ruta:
            try:
                snd = pygame.mixer.Sound(ruta)
                if clave == "gameover":
                    snd = _recortar_silencios(snd, umbral=250, solo_inicio=True)
                else:
                    snd = _recortar_silencios(snd)
                sonidos[clave] = snd
            except Exception as e:
                print(f"[AUDIO ERROR] {ruta}: {e}")
        if sonidos[clave] is None:
            try:
                sonidos[clave] = _sintetizar(clave)
            except Exception as e:
                print(f"[AUDIO SYNTH ERROR] {clave}: {e}")

    try:
        sonidos["latido"] = _sintetizar("latido")
    except Exception as e:
        print("[AUDIO SYNTH ERROR] latido:", e)

    vols = {"clic": 0.85, "disparo": 0.95, "giro": 0.85, "latido": 0.5, "gameover": 0.95}
    for k, v in vols.items():
        if sonidos[k]:
            sonidos[k].set_volume(v)
    return sonidos


def _cargar_revolver(escala=1.0):
    ruta = _buscar_archivo_flexible(["revolver"], (".png", ".webp", ".jpg", ".jpeg"))
    if not ruta:
        return None
    try:
        raw = pygame.image.load(ruta).convert_alpha()
        nuevo_w = max(120, int(round(370 * escala)))
        nuevo_h = max(1, int(raw.get_height() * (nuevo_w / max(1, raw.get_width()))))
        surf = pygame.transform.smoothscale(raw, (nuevo_w, nuevo_h)).convert_alpha()

        bbox = surf.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            surf = surf.subsurface(bbox).copy()

        esquina = surf.get_at((1, 1))
        if esquina.a > 200 and esquina.r > 215 and esquina.g > 215 and esquina.b > 215:
            px = pygame.PixelArray(surf)
            px.replace((esquina.r, esquina.g, esquina.b, 255), (0, 0, 0, 0), distance=0.12)
            del px

        return surf
    except Exception as e:
        print(f"[IMG ERROR] Falló {ruta}: {e}")
        return None


# ══════════════════════════════════════════════════════════════════════
#  DIBUJO: HELPERS
# ══════════════════════════════════════════════════════════════════════
def _fmt(n):
    return f"{int(n):,}".replace(",", ".")


def _lerp(a, b, t):
    return a + (b - a) * t


def _lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(_lerp(a, b, t)) for a, b in zip(c1, c2))


def _aplicar_alfa_srcalpha(surf, alfa):
    """Modula la opacidad respetando el canal alfa por píxel (sin recuadros oscuros)."""
    a = max(0, min(255, int(alfa)))
    if a >= 255:
        return surf
    copia = surf.copy()
    copia.fill((255, 255, 255, a), special_flags=pygame.BLEND_RGBA_MULT)
    return copia


def _render_texto_espaciado(fuente, texto, color, espaciado=0):
    """Renderiza texto con tracking horizontal clásico estilo Dark Souls."""
    if espaciado <= 0 or len(texto) <= 1:
        return fuente.render(texto, True, color)
    glifo_surfs = [fuente.render(ch, True, color) for ch in texto]
    ancho = sum(s.get_width() for s in glifo_surfs) + espaciado * (len(glifo_surfs) - 1)
    alto = max(s.get_height() for s in glifo_surfs)
    lienzo = pygame.Surface((max(1, ancho), max(1, alto)), pygame.SRCALPHA)
    x = 0
    for s in glifo_surfs:
        lienzo.blit(s, (x, 0))
        x += s.get_width() + espaciado
    return lienzo


def _color_riesgo(p):
    verde, ambar, rojo = (60, 165, 80), (215, 160, 30), (200, 30, 30)
    if p < 0.5:
        return _lerp_color(verde, ambar, p / 0.5)
    return _lerp_color(ambar, rojo, (p - 0.5) / 0.5)


def _envolver_texto(texto, fuente, max_ancho):
    palabras = texto.split(" ")
    lineas = []
    actual = ""
    for palabra in palabras:
        prueba = f"{actual} {palabra}".strip()
        if fuente.size(prueba)[0] <= max_ancho:
            actual = prueba
        else:
            if actual:
                lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def _dibujar_boton(superficie, rect, texto, fuente, bg, borde, txt_col,
                   hover=False, habilitado=True, brillo=0.0, escala=1.0):
    if not habilitado:
        bg_final = (22, 22, 26)
        borde_final = (45, 45, 52)
        txt_final = (85, 85, 95)
    else:
        bg_final = tuple(min(255, c + 24) for c in bg) if hover else bg
        borde_final = tuple(min(255, c + 35) for c in borde) if hover else borde
        txt_final = txt_col

    rad = max(5, int(round(6 * escala)))
    borde_w = max(2, int(round(2 * escala)))

    if habilitado and brillo > 0.02:
        pad_g = int(round(8 * escala))
        glow = pygame.Surface((rect.w + pad_g * 2, rect.h + pad_g * 2), pygame.SRCALPHA)
        for k, a in ((int(round(6 * escala)), 40), (int(round(3 * escala)), 70)):
            pygame.draw.rect(
                glow,
                (*borde, int(a * brillo)),
                (pad_g - k, pad_g - k, rect.w + 2 * k, rect.h + 2 * k),
                max(2, int(round(3 * escala))),
                border_radius=rad + k,
            )
        superficie.blit(glow, (rect.x - pad_g, rect.y - pad_g))

    pygame.draw.rect(superficie, bg_final, rect, border_radius=rad)
    pygame.draw.rect(superficie, borde_final, rect, borde_w, border_radius=rad)
    lbl = fuente.render(texto, True, txt_final)
    desplaza = 1 if (hover and habilitado and pygame.mouse.get_pressed()[0]) else 0
    superficie.blit(lbl, lbl.get_rect(center=(rect.centerx, rect.centery + desplaza)))


def _dibujar_revolver(superficie, gx, gy, angulo, martillo=0.0, escala=1.0):
    """Revólver dibujado por código (respaldo si no hay sprite), escalado a HD."""
    temp = pygame.Surface((360, 170), pygame.SRCALPHA)
    pygame.draw.polygon(temp, (72, 44, 28), [(35, 78), (92, 78), (74, 152), (18, 145)])
    pygame.draw.polygon(temp, (38, 22, 14), [(35, 78), (92, 78), (74, 152), (18, 145)], 3)
    for k in range(4):
        pygame.draw.line(temp, (92, 58, 38), (36 + k * 3, 92 + k * 12), (70 + k * 2, 96 + k * 12), 1)
    pygame.draw.rect(temp, (88, 93, 104), (75, 42, 115, 46), border_radius=8)
    pygame.draw.rect(temp, (52, 55, 62), (105, 44, 58, 42), border_radius=6)
    pygame.draw.line(temp, (135, 140, 150), (112, 54), (156, 54), 3)
    pygame.draw.line(temp, (135, 140, 150), (112, 74), (156, 74), 3)
    pygame.draw.rect(temp, (98, 104, 116), (185, 40, 155, 24), border_radius=4)
    pygame.draw.rect(temp, (140, 146, 158), (188, 42, 148, 5), border_radius=2)
    pygame.draw.rect(temp, (60, 64, 72), (185, 64, 140, 10), border_radius=3)
    pygame.draw.polygon(temp, (125, 130, 140), [(328, 40), (338, 32), (340, 40)])
    pygame.draw.circle(temp, (75, 80, 90), (118, 96), 16, 4)
    pygame.draw.line(temp, (185, 190, 200), (116, 86), (112, 100), 3)
    ang = math.radians(-38 * martillo)
    pts = [(0, 0), (-14, -6), (-24, -26), (-13, -34), (-2, -14)]
    rot = [(88 + x * math.cos(ang) - y * math.sin(ang), 46 + x * math.sin(ang) + y * math.cos(ang)) for x, y in pts]
    pygame.draw.polygon(temp, (70, 74, 84), rot)
    pygame.draw.polygon(temp, (150, 155, 165), rot, 2)

    rotado = pygame.transform.rotozoom(temp, angulo, escala)
    rect = rotado.get_rect(center=(gx + int(round(180 * escala)), gy + int(round(85 * escala))))
    superficie.blit(rotado, rect.topleft)


def _crear_vineta(w, h, color, fuerza=235):
    ys, xs = np.ogrid[:h, :w]
    dx = (xs - w / 2) / (w / 2)
    dy = (ys - h / 2) / (h / 2)
    d = np.sqrt(dx * dx + dy * dy)
    a = (np.clip((d - 0.55) / 0.75, 0, 1) ** 1.6) * fuerza
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    rgb = pygame.surfarray.pixels3d(surf)
    rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2] = color
    del rgb
    al = pygame.surfarray.pixels_alpha(surf)
    al[:, :] = a.T.astype(np.uint8)
    del al
    return surf


def _crear_luz(w, h):
    ys, xs = np.ogrid[:h, :w]
    d = np.sqrt(((xs - w * 0.55) / (w * 0.6)) ** 2 + ((ys + h * 0.15) / (h * 1.15)) ** 2)
    inten = np.clip(1 - d, 0, 1) ** 1.8
    arr = (inten.T[:, :, None] * np.array([62, 54, 38])).astype(np.uint8)
    surf = pygame.Surface((w, h))
    pygame.surfarray.blit_array(surf, arr)
    return surf


def _crear_scanlines(w, h, escala=1.0):
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    paso = max(2, int(round(3 * escala)))
    for y in range(0, h, paso):
        pygame.draw.line(surf, (0, 0, 0, 38), (0, y), (w, y))
    return surf


def _crear_fondo_escena(w, h, escala=1.0):
    fondo = pygame.Surface((w, h))
    fondo.fill((9, 8, 12))
    paso = max(24, int(round(46 * escala)))
    borde_piso = max(24, int(round(34 * escala)))
    for x in range(0, w, paso):
        pygame.draw.line(fondo, (19, 18, 24), (x, 0), (x, h - borde_piso))
    for y in range(0, h - borde_piso, paso):
        pygame.draw.line(fondo, (19, 18, 24), (0, y), (w, y))
    pygame.draw.rect(fondo, (13, 13, 17), (0, h - borde_piso, w, borde_piso))
    pygame.draw.line(fondo, (70, 28, 28), (0, h - borde_piso), (w, h - borde_piso), max(2, int(round(2 * escala))))
    return fondo


# ══════════════════════════════════════════════════════════════════════
#  PARTÍCULAS
# ══════════════════════════════════════════════════════════════════════
class Particula:
    def __init__(self, x, y, vx, vy, vida, r, color, tipo, g=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.vida = self.max = vida
        self.r, self.color, self.tipo, self.g = r, color, tipo, g
        self.ang = math.atan2(vy, vx) if (vx != 0 or vy != 0) else random.uniform(0, 6.28)

    def actualizar(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.g * dt
        if self.tipo == "humo":
            self.r += 0.32 * dt
            self.vx *= 0.985
            self.vy *= 0.985
        self.vida -= dt
        return self.vida > 0

    def dibujar(self, capa):
        k = max(0.0, self.vida / self.max)
        if self.tipo == "humo":
            pygame.draw.circle(capa, (*self.color, int(105 * k)), (int(self.x), int(self.y)), int(self.r))
        elif self.tipo == "chispa":
            dx, dy = self.vx * 1.6, self.vy * 1.6
            if math.hypot(dx, dy) < 2.5:
                dx, dy = math.cos(self.ang) * 2.5, math.sin(self.ang) * 2.5
            x0, y0 = int(round(self.x)), int(round(self.y))
            cola = (int(round(self.x - dx)), int(round(self.y - dy)))
            pygame.draw.line(capa, (*self.color, int(255 * k)), (x0, y0), cola, 2)
        elif self.tipo == "moneda":
            a = int(255 * min(1.0, k * 3))
            pygame.draw.circle(capa, (150, 105, 20, a), (int(self.x), int(self.y)), int(self.r) + 1)
            pygame.draw.circle(capa, (*self.color, a), (int(self.x), int(self.y)), int(self.r))
            pygame.draw.circle(capa, (255, 240, 170, a), (int(self.x) - 1, int(self.y) - 1), max(1, int(self.r) // 3))


# ══════════════════════════════════════════════════════════════════════
#  JUEGO (100% HD Y ADAPTATIVO A PANTALLA COMPLETA / VENTANA)
# ══════════════════════════════════════════════════════════════════════
class _Ruleta:
    def __init__(self, ventana):
        self.v = ventana
        self.sonidos = _cargar_sonidos()

        # economía
        self.saldo_inicial = obtener_saldo()
        self.saldo = self.saldo_inicial
        self.saldo_vis = float(self.saldo)
        self.pozo = 0
        self.pozo_vis = 0.0
        self.apuesta_ronda = 0
        self.idx_apuesta = 1
        for i, monto in enumerate(APUESTAS):
            if monto <= self.saldo:
                self.idx_apuesta = min(i, 1)
        if self.saldo < APUESTAS[self.idx_apuesta]:
            self.idx_apuesta = 0
        self.idx_modo = 0
        self.clics = 0
        self.rondas_ganadas = 0
        self.rondas_perdidas = 0

        # estado de juego
        self.en_ronda = False
        self.cargando = False
        self.girando = False
        self.muerto = False
        self.timer_muerte = 0
        self.frames_cierre_muerte = 420
        self.pasos_giro = 0
        self.max_pasos_giro = 48
        self.recamaras = [False] * 6
        self.balas_pendientes = []
        self.balas_visibles = set()
        self.timer_carga = 0
        self.progreso_bala = 0.0
        self.probadas = set()
        self.indice_actual = 0
        self.indice_final = 0
        self.fatal_idx = -1
        self.revelar = False
        self.reveal_t = 0
        self.ang_vis = 0.0
        self.ang_obj = 0.0
        self.giro_ini = 0.0
        self.giro_fin = 0.0

        # efectos
        self.frames = 0
        self.retroceso_x = 0.0
        self.retroceso_ang = 0.0
        self.martillo = 0.0
        self.fogonazo = 0
        self.flash_rojo = 0.0
        self.flash_blanco = 0.0
        self.trauma = 0.0
        self.slowmo = 0
        self.estatica = 0
        self.fade_in = 255.0
        self.pulso_pozo = 0.0
        self.pulso_latido = 0.0
        self.latido_timer = 0.0
        self.riesgo_vis = 0.0
        self.oscuridad = 0.0
        self.particulas = []
        self.overlay = None

        self._ultimo_tamano = (0, 0)
        self._tam_ventana_previo = ventana.get_size()
        self.esc = 1.0
        self.cx_vis = 104.0
        self.polvo = []
        self._cache_vineta_roja = {}
        self._recalcular_layout()

        self.msg("Un revólver antiguo descansa sobre el paño negro. Elige apuesta, balas y carga el tambor...")

    def _recalcular_layout(self):
        aw, ah = self.v.get_size()
        if (aw, ah) == self._ultimo_tamano:
            return
        self._ultimo_tamano = (aw, ah)

        esc = max(0.85, min((aw - 24) / 780.0, (ah - 24) / 630.0))
        self.esc = esc
        self.cx_vis = (94.0 if self.cargando else 104.0) * esc

        self.panel_w = int(round(780 * esc))
        self.panel_h = int(round(630 * esc))
        self.panel_x = (aw - self.panel_w) // 2
        self.panel_y = (ah - self.panel_h) // 2
        px, py, pw, ph = self.panel_x, self.panel_y, self.panel_w, self.panel_h
        self.lienzo = pygame.Surface((aw, ah))
        self.surf_fade = pygame.Surface((aw, ah))
        self.surf_fade.fill((0, 0, 0))

        # fuentes HD escaladas
        self.f_titulo = _fuente_rr(22 * esc, bold=True)
        self.f_sub = _fuente_rr(12 * esc, bold=False)
        self.f_stat = _fuente_rr(15 * esc, bold=True)
        self.f_ui = _fuente_rr(14 * esc, bold=True)
        self.f_narrativa = _fuente_rr(14 * esc, bold=False)
        self.f_chica = _fuente_rr(11 * esc, bold=True)
        self.f_gigante = _fuente_rr(58 * esc, bold=True)
        self.f_media = _fuente_rr(20 * esc, bold=True)
        self.f_souls = _fuente_souls(min(aw * 0.145, ah * 0.21))

        self.sprite = _cargar_revolver(esc)

        pad = int(round(18 * esc))
        inner_w = pw - pad * 2
        top_header = int(round(108 * esc))
        bottom_controls = int(round(270 * esc))
        esc_h = max(int(round(180 * esc)), ph - top_header - bottom_controls)

        self.escena_rect = pygame.Rect(px + pad, py + top_header, inner_w, esc_h)
        self.barra_rect = pygame.Rect(px + pad, self.escena_rect.bottom + int(round(10 * esc)), inner_w, int(round(22 * esc)))
        self.consola_rect = pygame.Rect(px + pad, self.barra_rect.bottom + int(round(10 * esc)), inner_w, int(round(68 * esc)))

        fila1_y = self.consola_rect.bottom + int(round(12 * esc))
        h_btn1 = int(round(38 * esc))
        gap_btn = int(round(10 * esc))
        self.btn_apuesta = pygame.Rect(px + pad, fila1_y, int(inner_w * 0.24), h_btn1)
        self.btn_balas = pygame.Rect(self.btn_apuesta.right + gap_btn, fila1_y, int(inner_w * 0.46), h_btn1)
        self.btn_cargar = pygame.Rect(
            self.btn_balas.right + gap_btn,
            fila1_y,
            px + pw - pad - (self.btn_balas.right + gap_btn),
            h_btn1,
        )

        fila2_y = fila1_y + h_btn1 + int(round(10 * esc))
        h_btn2 = int(round(44 * esc))
        self.btn_gatillo = pygame.Rect(px + pad, fila2_y, int(inner_w * 0.62), h_btn2)
        self.btn_cobrar = pygame.Rect(
            self.btn_gatillo.right + gap_btn,
            fila2_y,
            px + pw - pad - (self.btn_gatillo.right + gap_btn),
            h_btn2,
        )
        self.btn_salir = pygame.Rect(px + pad, fila2_y + h_btn2 + int(round(8 * esc)), inner_w, int(round(34 * esc)))
        self.pad, self.inner_w = pad, inner_w

        ew, eh = self.escena_rect.size
        self.ew, self.eh = ew, eh
        self.fondo_escena = _crear_fondo_escena(ew, eh, esc)
        self.luz = _crear_luz(ew, eh)
        self.vineta = _crear_vineta(ew, eh, (0, 0, 0), 235)
        self.vineta_roja = _crear_vineta(ew, eh, (150, 0, 0), 255)
        self._cache_vineta_roja.clear()
        self.scanlines = _crear_scanlines(ew, eh, esc)
        self.capa_escena = pygame.Surface((ew, eh), pygame.SRCALPHA)
        self.surf_oscuridad = pygame.Surface((ew, eh))
        self.surf_oscuridad.fill((0, 0, 0))
        self.surf_flash_rojo = pygame.Surface((ew, eh))
        self.surf_flash_rojo.fill((190, 0, 0))
        self.surf_flash_blanco = pygame.Surface((ew, eh))
        self.surf_flash_blanco.fill((255, 255, 255))

        borde_piso = int(round(40 * esc))
        self.polvo = [
            [
                random.uniform(0, ew),
                random.uniform(0, max(10, eh - borde_piso)),
                random.uniform(-0.15, 0.15) * esc,
                random.uniform(-0.12, 0.08) * esc,
                random.uniform(1, 2.2) * esc,
                random.uniform(0, 6.28),
            ]
            for _ in range(30)
        ]

    def _pos_mouse_real(self, pos=None):
        mx, my = pos if pos is not None else pygame.mouse.get_pos()
        surf = pygame.display.get_surface() or self.v
        if surf.get_flags() & pygame.SCALED:
            return mx, my
        surf_w, surf_h = surf.get_size()
        win_w, win_h = pygame.display.get_window_size()
        if win_w > 0 and win_h > 0 and (win_w != surf_w or win_h != surf_h):
            mx = int(round(mx * (surf_w / float(win_w))))
            my = int(round(my * (surf_h / float(win_h))))
        return mx, my

    def salir_al_casino(self, forzar=False):
        if forzar and (self.en_ronda or self.girando or self.cargando):
            if self.en_ronda and self.clics > 0:
                self.cobrar()
            else:
                self.saldo += self.apuesta_ronda
                establecer_saldo(self.saldo)
                self.en_ronda = False
                self.cargando = False
                self.girando = False
                self.pozo = 0
            return self.resultado_sesion()

        if self.en_ronda and not self.girando and not self.cargando:
            if self.clics > 0:
                self.cobrar()
            else:
                self.saldo += self.apuesta_ronda
                establecer_saldo(self.saldo)
                self.en_ronda = False
                self.pozo = 0
        return self.resultado_sesion()

    # ── mensajes ─────────────────────────────────────────────────────
    def msg(self, texto, color=(212, 212, 216), bg=(15, 15, 19), borde=(45, 45, 52)):
        self.mensaje = texto
        self.msg_color, self.msg_bg, self.msg_borde = color, bg, borde
        self.msg_chars = 0.0

    def riesgo(self):
        if not self.en_ronda:
            return 0.0
        nb = MODOS_BALAS[self.idx_modo][1]
        return min(1.0, nb / max(1, 6 - self.clics))

    def frase_tension(self, r):
        if r <= 0.20:
            return random.choice(FRASES_TENSION_BAJO)
        if r <= 0.40:
            return random.choice(FRASES_TENSION_MEDIO)
        if r <= 0.70:
            return random.choice(FRASES_TENSION_ALTO)
        return random.choice(FRASES_TENSION_EXTREMO)

    # ── geometría de la escena ──────────────────────────────────────
    def boca(self):
        esc = self.esc
        if self.sprite is not None:
            return (
                int(round(245 * esc)) + self.sprite.get_width() - int(round(10 * esc)),
                int(round(32 * esc)) + int(self.sprite.get_height() * 0.22),
            )
        return int(round((215 + 345) * esc)), int(round((38 + 45) * esc))

    def pos_recamara(self, i):
        esc = self.esc
        ang = math.radians(self.ang_vis + i * 60 - 90)
        cy = self.eh // 2 + int(round(4 * esc))
        radio_orb = 37.0 * esc
        return self.cx_vis + math.cos(ang) * radio_orb, cy + math.sin(ang) * radio_orb

    # ── efectos ─────────────────────────────────────────────────────
    def emitir_disparo(self):
        mx, my = self.boca()
        esc = self.esc
        for _ in range(26):
            a = random.uniform(-0.55, 0.55)
            v = random.uniform(4, 16) * esc
            self.particulas.append(Particula(mx, my, math.cos(a) * v, math.sin(a) * v - esc,
                                             random.uniform(14, 30), max(2, int(2 * esc)),
                                             random.choice([(255, 210, 90), (255, 140, 40), (255, 245, 200)]),
                                             "chispa", g=0.22 * esc))
        for _ in range(14):
            self.particulas.append(Particula(mx + random.uniform(-6, 6) * esc, my + random.uniform(-6, 6) * esc,
                                             random.uniform(0.4, 3.2) * esc, random.uniform(-1.4, -0.2) * esc,
                                             random.uniform(60, 120), random.uniform(7, 15) * esc,
                                             (175, 175, 188), "humo"))

    def emitir_chispas_recamara(self, i):
        x, y = self.pos_recamara(i)
        esc = self.esc
        for _ in range(7):
            a = random.uniform(0, 6.28)
            v = random.uniform(1, 3.5) * esc
            self.particulas.append(Particula(x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(8, 16),
                                             max(2, int(2 * esc)), (255, 215, 120), "chispa", g=0.12 * esc))

    def emitir_monedas(self, ganancia):
        n = max(14, min(46, ganancia // 120))
        ox, oy = self.ew * 0.68, self.eh * 0.55
        esc = self.esc
        for _ in range(n):
            a = random.uniform(-2.6, -0.55)
            v = random.uniform(4, 10) * esc
            self.particulas.append(Particula(ox, oy, math.cos(a) * v, math.sin(a) * v,
                                             random.uniform(55, 100), random.uniform(3.5, 6) * esc,
                                             (245, 190, 40), "moneda", g=0.28 * esc))

    def nuevo_overlay(self, titulo, sub, color):
        self.overlay = {"t": 0, "titulo": titulo, "sub": sub, "color": color}

    # ── acciones de juego ───────────────────────────────────────────
    def preparar_ronda(self):
        if self.cargando or self.girando or self.en_ronda or self.muerto:
            return
        apuesta = APUESTAS[self.idx_apuesta]
        if self.saldo < apuesta or self.saldo <= 0:
            self.msg(random.choice(FRASES_SIN_PLATA), (248, 113, 113), (31, 10, 12), (127, 29, 29))
            self.trauma = max(self.trauma, 0.3)
            return

        self.saldo -= apuesta
        establecer_saldo(self.saldo)
        self.apuesta_ronda = apuesta
        self.pozo = apuesta
        self.pozo_vis = 0.0
        self.clics = 0
        self.overlay = None

        _, nb, _ = MODOS_BALAS[self.idx_modo]
        self.recamaras = [False] * 6
        elegidas = sorted(random.sample(range(6), nb))
        for pos in elegidas:
            self.recamaras[pos] = True

        self.probadas.clear()
        self.balas_visibles.clear()
        self.balas_pendientes = list(elegidas)
        self.timer_carga = 0
        self.progreso_bala = 0.0
        self.ang_vis = self.ang_obj = 0.0
        self.revelar = False
        self.fatal_idx = -1
        self.fogonazo = 0
        self.cargando = True
        self.girando = False
        self.pasos_giro = 0
        self.msg(random.choice(FRASES_CARGA).format(n=nb), (251, 191, 36), (15, 15, 19), (65, 55, 25))

    def cobrar(self, total=False):
        if not self.en_ronda or self.muerto:
            return
        self.en_ronda = False
        ganancia = self.pozo
        self.saldo += ganancia
        establecer_saldo(self.saldo)
        self.pozo = 0
        self.revelar = True
        self.reveal_t = 0
        self.rondas_ganadas += 1
        self.emitir_monedas(ganancia)
        self.latido_timer = 0
        frase = random.choice(FRASES_COMPLETA if total else FRASES_RETIRO).format(gan=_fmt(ganancia))
        self.msg(frase, (74, 222, 128), (11, 36, 22), (34, 197, 94))
        self.nuevo_overlay("RULETA COMPLETA" if total else "SOBREVIVISTE",
                           f"+${_fmt(ganancia - self.apuesta_ronda)} netos", (74, 222, 128))

    def gatillo(self):
        if not self.en_ronda or self.girando or self.cargando or self.muerto:
            return
        _, nb, factor = MODOS_BALAS[self.idx_modo]

        if self.recamaras[self.indice_actual]:
            if self.sonidos["disparo"]:
                self.sonidos["disparo"].play()
            self.en_ronda = False
            self.muerto = True
            self.timer_muerte = 0
            self.fatal_idx = self.indice_actual
            self.revelar = True
            self.reveal_t = 0
            self.retroceso_x, self.retroceso_ang = 30.0, 14.0
            self.fogonazo = 5
            self.flash_rojo = 200.0
            self.flash_blanco = 255.0
            self.trauma = 1.0
            self.slowmo = 40
            self.estatica = 40
            self.pozo = 0
            establecer_saldo(self.saldo)
            self.rondas_perdidas += 1
            self.emitir_disparo()
            self.msg(random.choice(FRASES_MUERTE), (255, 85, 85), (36, 8, 10), (220, 38, 38))
            self.nuevo_overlay("BANG.", f"-${_fmt(self.apuesta_ronda)}", (230, 40, 40))
            return

        riesgo_prev = self.riesgo()
        if self.sonidos["clic"]:
            self.sonidos["clic"].play()
        self.retroceso_x, self.retroceso_ang = 7.0, 3.0
        self.martillo = 1.0
        self.trauma = max(self.trauma, 0.14 + 0.2 * riesgo_prev)
        self.probadas.add(self.indice_actual)
        self.indice_actual = (self.indice_actual + 1) % 6
        self.ang_obj -= 60.0
        self.clics += 1
        self.pozo = int(round(self.pozo * factor))
        self.pulso_pozo = 1.0

        if 6 - self.clics == nb:
            self.cobrar(total=True)
        else:
            r = self.riesgo()
            frase = self.frase_tension(r)
            color = _lerp_color((134, 239, 172), (252, 165, 165), r)
            borde = _color_riesgo(r)
            self.msg(f"*CLIC*... Recámara vacía (Pozo: ${_fmt(self.pozo)}). {frase}",
                     color, (15, 15, 19), borde)

    def resultado_sesion(self):
        if self.saldo > self.saldo_inicial:
            return "ganaste"
        if self.saldo < self.saldo_inicial:
            return "perdiste"
        return "salio"

    def libre(self):
        return not self.en_ronda and not self.girando and not self.cargando and not self.muerto

    # ── actualización por frame ─────────────────────────────────────
    def actualizar(self):
        self.frames += 1
        dt = 0.35 if self.slowmo > 0 else 1.0
        if self.slowmo > 0:
            self.slowmo -= 1

        if self.muerto:
            self.timer_muerte += 1
            if self.timer_muerte == 42:
                self.overlay = None
                if self.sonidos["gameover"]:
                    self.sonidos["gameover"].play()
                    dur_frames = int(round(self.sonidos["gameover"].get_length() * 60))
                    self.frames_cierre_muerte = 42 + max(180, dur_frames) + 12
                else:
                    self.frames_cierre_muerte = 420
            elif self.timer_muerte >= self.frames_cierre_muerte:
                pygame.quit()
                sys.exit()

        if self.cargando:
            if self.balas_pendientes:
                self.timer_carga += 1
                self.progreso_bala = min(1.0, self.timer_carga / 15.0)
                if self.timer_carga == 15:
                    slot = self.balas_pendientes.pop(0)
                    self.balas_visibles.add(slot)
                    if self.sonidos["clic"]:
                        self.sonidos["clic"].play()
                    self.emitir_chispas_recamara(slot)
                    self.trauma = max(self.trauma, 0.08)
                elif self.timer_carga >= 21:
                    self.timer_carga = 0
                    self.progreso_bala = 0.0
            else:
                self.timer_carga += 1
                if self.timer_carga >= 22:
                    self.cargando = False
                    self.girando = True
                    self.pasos_giro = 0
                    self.msg(random.choice(FRASES_GIRO), (251, 191, 36), (15, 15, 19), (65, 55, 25))
                    if self.sonidos["giro"]:
                        self.sonidos["giro"].play()
                        self.max_pasos_giro = max(25, int(self.sonidos["giro"].get_length() * 60))
                    else:
                        self.max_pasos_giro = 48
                    self.indice_final = random.randint(0, 5)
                    self.giro_ini = self.ang_vis
                    delta = (-self.indice_final * 60 - self.giro_ini) % 360
                    self.giro_fin = self.giro_ini + 360 * 3 + delta

        if self.girando:
            self.pasos_giro += 1
            t = min(1.0, self.pasos_giro / self.max_pasos_giro)
            c1 = 0.9
            c3 = c1 + 1
            e = 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2
            self.ang_vis = self.giro_ini + (self.giro_fin - self.giro_ini) * e
            if self.pasos_giro >= self.max_pasos_giro:
                self.girando = False
                self.en_ronda = True
                self.indice_actual = self.indice_final
                self.ang_vis = self.ang_obj = self.giro_fin
                self.latido_timer = 999
                self.trauma = max(self.trauma, 0.2)
                self.msg(random.choice(FRASES_APUNTE), (228, 228, 231), (15, 15, 19), (82, 82, 91))
        else:
            self.ang_vis += (self.ang_obj - self.ang_vis) * min(1.0, 0.28 * dt)

        objetivo_cx = (94.0 if self.cargando else 104.0) * self.esc
        self.cx_vis += (objetivo_cx - self.cx_vis) * 0.25

        self.fogonazo = max(0, self.fogonazo - 1)
        self.retroceso_x = max(0.0, self.retroceso_x - 2.0 * dt)
        self.retroceso_ang = max(0.0, self.retroceso_ang - 0.9 * dt)
        self.martillo = max(0.0, self.martillo - 0.12 * dt)
        self.flash_rojo = max(0.0, self.flash_rojo - 5.5 * dt)
        self.flash_blanco = max(0.0, self.flash_blanco - 20.0 * dt)
        self.trauma = max(0.0, self.trauma - 0.022 * dt)
        self.estatica = max(0, self.estatica - 1)
        self.pulso_pozo = max(0.0, self.pulso_pozo - 0.05 * dt)
        self.pulso_latido *= 0.88
        self.fade_in = max(0.0, self.fade_in - 7.0)
        if self.reveal_t >= 0 and self.revelar:
            self.reveal_t += 1

        if random.random() < 0.012:
            self.oscuridad = random.uniform(25, 70)
        self.oscuridad *= 0.82

        self.saldo_vis += (self.saldo - self.saldo_vis) * min(1.0, 0.12 * dt)
        if abs(self.saldo - self.saldo_vis) < 1:
            self.saldo_vis = float(self.saldo)
        self.pozo_vis += (self.pozo - self.pozo_vis) * min(1.0, 0.18 * dt)
        if abs(self.pozo - self.pozo_vis) < 1:
            self.pozo_vis = float(self.pozo)
        r = self.riesgo()
        self.riesgo_vis += (r - self.riesgo_vis) * 0.15

        if self.en_ronda:
            self.latido_timer += 1
            intervalo = max(22, 74 - r * 52)
            if self.latido_timer >= intervalo:
                self.latido_timer = 0
                self.pulso_latido = 1.0
                if self.sonidos["latido"]:
                    self.sonidos["latido"].set_volume(0.3 + 0.5 * r)
                    self.sonidos["latido"].play()

        borde_piso = int(round(40 * self.esc))
        self.particulas = [p for p in self.particulas if p.actualizar(dt)]
        for m in self.polvo:
            m[0] += m[2] * dt
            m[1] += m[3] * dt + math.sin(self.frames * 0.02 + m[5]) * 0.05 * self.esc
            if m[0] < 0:
                m[0] = self.ew
            elif m[0] > self.ew:
                m[0] = 0
            if m[1] < 0:
                m[1] = max(10, self.eh - borde_piso)
            elif m[1] > max(10, self.eh - borde_piso):
                m[1] = 0

        if self.overlay:
            self.overlay["t"] += 1
            if self.overlay["t"] > 170:
                self.overlay = None

        return None

    # ── eventos ─────────────────────────────────────────────────────
    def eventos(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if self.muerto:
                    pygame.quit()
                    sys.exit()
                return self.salir_al_casino(forzar=True)

            if event.type == pygame.VIDEORESIZE:
                surf = pygame.display.get_surface()
                if surf is not None:
                    self.v = surf
                if not (self.v.get_flags() & (pygame.FULLSCREEN | pygame.NOFRAME)):
                    self._tam_ventana_previo = self.v.get_size()
                self._recalcular_layout()
                continue

            if self.muerto:
                continue

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11:
                    es_full = bool(self.v.get_flags() & (pygame.FULLSCREEN | pygame.NOFRAME))
                    if es_full:
                        self.v = pygame.display.set_mode(self._tam_ventana_previo, pygame.RESIZABLE)
                    else:
                        self._tam_ventana_previo = self.v.get_size()
                        self.v = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                    self._recalcular_layout()
                    continue

                if event.key == pygame.K_ESCAPE and not self.girando and not self.cargando:
                    return self.salir_al_casino()

                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    if self.en_ronda and not self.girando and not self.cargando:
                        self.gatillo()
                    elif self.libre():
                        self.preparar_ronda()
                elif event.key == pygame.K_r and self.en_ronda and self.clics > 0:
                    self.cobrar()
                elif self.libre():
                    if event.key == pygame.K_UP:
                        self.idx_apuesta = (self.idx_apuesta + 1) % len(APUESTAS)
                    elif event.key == pygame.K_DOWN:
                        self.idx_apuesta = (self.idx_apuesta - 1) % len(APUESTAS)
                    elif event.key == pygame.K_RIGHT:
                        self.idx_modo = (self.idx_modo + 1) % len(MODOS_BALAS)
                    elif event.key == pygame.K_LEFT:
                        self.idx_modo = (self.idx_modo - 1) % len(MODOS_BALAS)

            if event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                pos_clic = self._pos_mouse_real(event.pos)
                sentido = 1 if event.button == 1 else -1

                if event.button == 1 and not self.girando and not self.cargando:
                    if self.btn_salir.collidepoint(pos_clic):
                        return self.salir_al_casino()

                if self.libre():
                    if self.btn_apuesta.collidepoint(pos_clic):
                        self.idx_apuesta = (self.idx_apuesta + sentido) % len(APUESTAS)
                    elif self.btn_balas.collidepoint(pos_clic):
                        self.idx_modo = (self.idx_modo + sentido) % len(MODOS_BALAS)
                    elif event.button == 1 and self.btn_cargar.collidepoint(pos_clic):
                        self.preparar_ronda()
                elif event.button == 1 and self.en_ronda and not self.girando and not self.cargando:
                    if self.btn_gatillo.collidepoint(pos_clic):
                        self.gatillo()
                    elif self.btn_cobrar.collidepoint(pos_clic) and self.clics > 0:
                        self.cobrar()
        return None

    # ── dibujo ──────────────────────────────────────────────────────
    def _obtener_vineta_roja(self, alfa):
        alfa_q = max(8, min(248, (int(alfa) // 8) * 8))
        surf = self._cache_vineta_roja.get(alfa_q)
        if surf is None:
            surf = _aplicar_alfa_srcalpha(self.vineta_roja, alfa_q)
            self._cache_vineta_roja[alfa_q] = surf
        return surf

    def dibujar_escena(self):
        ew, eh = self.ew, self.eh
        esc_ui = self.esc
        esc = self.fondo_escena.copy()
        esc.blit(self.luz, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

        for m in self.polvo:
            a = 40 + int(35 * math.sin(self.frames * 0.04 + m[5]))
            c = (a + 40, a + 36, a + 25)
            pygame.draw.circle(esc, c, (int(m[0]), int(m[1])), max(1, int(m[4] * 0.8)))

        seg = self.frames // 60
        if (self.frames // 30) % 2 == 0:
            pygame.draw.circle(esc, (200, 40, 40), (int(20 * esc_ui), int(16 * esc_ui)), max(3, int(4 * esc_ui)))
        esc.blit(self.f_chica.render(f"REC  CAM-04 // BAÑO DEL CASINO   {seg // 60:02d}:{seg % 60:02d}",
                                     True, (185, 42, 42)), (int(30 * esc_ui), int(10 * esc_ui)))

        # revólver
        gx = int(round((245 - self.retroceso_x) * esc_ui))
        gy = int(round(32 * esc_ui))
        if self.sprite is not None:
            rot = pygame.transform.rotozoom(self.sprite, self.retroceso_ang, 1.0)
            rr = rot.get_rect(center=(gx + self.sprite.get_width() // 2, gy + self.sprite.get_height() // 2))
            esc.blit(rot, rr.topleft)
        else:
            _dibujar_revolver(
                esc,
                int(round((215 - self.retroceso_x) * esc_ui)),
                int(round(38 * esc_ui)),
                self.retroceso_ang,
                self.martillo,
                escala=esc_ui,
            )
        mx, my = self.boca()

        # tambor
        cx = int(self.cx_vis)
        cy = eh // 2 + int(round(4 * esc_ui))
        R = max(28, int(round(64 * esc_ui)))
        pygame.draw.circle(esc, (42, 44, 52), (cx, cy), R)
        pygame.draw.circle(esc, (24, 25, 30), (cx, cy), max(20, R - int(round(6 * esc_ui))))
        pygame.draw.circle(esc, (115, 118, 128), (cx, cy), R, max(2, int(round(2 * esc_ui))))
        r_in_est = int(round(18 * esc_ui))
        r_out_est = max(r_in_est + 4, R - int(round(7 * esc_ui)))
        for i in range(6):
            a = math.radians(self.ang_vis + i * 60 + 30 - 90)
            pygame.draw.line(esc, (34, 35, 42),
                             (cx + math.cos(a) * r_in_est, cy + math.sin(a) * r_in_est),
                             (cx + math.cos(a) * r_out_est, cy + math.sin(a) * r_out_est),
                             max(2, int(round(2 * esc_ui))))
        r_eje = max(6, int(round(12 * esc_ui)))
        pygame.draw.circle(esc, (12, 12, 15), (cx, cy), r_eje)
        pygame.draw.circle(esc, (70, 72, 82), (cx, cy), r_eje, 1)

        r_rec = max(7, int(round(13 * esc_ui)))
        for i in range(6):
            rx, ry = self.pos_recamara(i)
            rx, ry = int(rx), int(ry)
            activa = (i == self.indice_actual) and self.en_ronda
            borde_rec = (235, 45, 45) if activa else (22, 22, 26)

            escala = 0.0
            if self.cargando and i in self.balas_visibles:
                escala = 1.0
            elif self.revelar and self.recamaras[i]:
                escala = min(1.0, max(0.0, (self.reveal_t - i * 3) / 8.0))
            if escala > 0:
                pygame.draw.circle(esc, (11, 12, 15), (rx, ry), r_rec)
                rb = max(2, int(r_rec * escala))
                pygame.draw.circle(esc, (195, 140, 50), (rx, ry), rb)
                pygame.draw.circle(esc, (240, 200, 110), (rx - max(2, int(4 * esc_ui)), ry - max(2, int(4 * esc_ui))), max(1, rb // 4))
                pygame.draw.circle(esc, (215, 30, 30), (rx, ry), max(1, int(round(5 * esc_ui * escala))))
            elif i in self.probadas:
                pygame.draw.circle(esc, (10, 10, 12), (rx, ry), r_rec)
                d_x = max(3, int(round(5 * esc_ui)))
                pygame.draw.line(esc, (110, 110, 120), (rx - d_x, ry - d_x), (rx + d_x, ry + d_x), max(2, int(round(2 * esc_ui))))
                pygame.draw.line(esc, (110, 110, 120), (rx + d_x, ry - d_x), (rx - d_x, ry + d_x), max(2, int(round(2 * esc_ui))))
            else:
                pygame.draw.circle(esc, (11, 12, 15), (rx, ry), r_rec)
                pygame.draw.circle(esc, (20, 21, 26), (rx, ry), max(4, int(round(9 * esc_ui))), 1)

            pygame.draw.circle(esc, borde_rec, (rx, ry), r_rec, max(2, int(round(2 * esc_ui))))
            if activa:
                pygame.draw.circle(esc, (150, 30, 30), (rx, ry), int(round((16 + 3 * self.pulso_latido) * esc_ui)), 1)
            if self.revelar and i == self.fatal_idx:
                pygame.draw.circle(esc, (255, 60, 60), (rx, ry), int(round(17 * esc_ui)), max(2, int(round(3 * esc_ui))))

        # bala volando hacia la recámara
        if self.cargando and self.balas_pendientes and self.timer_carga < 15:
            tx, ty = self.pos_recamara(self.balas_pendientes[0])
            p = self.progreso_bala
            e = 1 - (1 - p) ** 2
            bx = int((tx - 44 * esc_ui) + 44 * esc_ui * e)
            by = int((ty - 14 * esc_ui) + 14 * esc_ui * e)
            rb = max(4, int(round((16 - 3 * e) * esc_ui)))
            pygame.draw.circle(esc, (220, 165, 55), (bx, by), rb)
            pygame.draw.circle(esc, (255, 225, 140), (bx - max(2, int(4 * esc_ui)), by - max(2, int(4 * esc_ui))), max(1, rb // 4))
            pygame.draw.circle(esc, (215, 30, 30), (bx, by), max(3, rb // 3))

        tri_w = max(5, int(round(7 * esc_ui)))
        tri_h = max(8, int(round(13 * esc_ui)))
        pygame.draw.polygon(esc, (220, 35, 35), [(cx, cy - R - 2), (cx - tri_w, cy - R - tri_h), (cx + tri_w, cy - R - tri_h)])
        lbl = self.f_chica.render("TAMBOR ABIERTO" if self.cargando else "TAMBOR", True, (160, 160, 170))
        esc.blit(lbl, lbl.get_rect(center=(cx, cy + R + int(round(14 * esc_ui)))))

        # fogonazo, partículas, estática
        if self.fogonazo > 0 or self.particulas or self.estatica > 0:
            capa = self.capa_escena
            capa.fill((0, 0, 0, 0))
            if self.fogonazo > 0:
                fw, fh = int(round(150 * esc_ui)), int(round(90 * esc_ui))
                f = pygame.Surface((fw, fh), pygame.SRCALPHA)
                pygame.draw.ellipse(f, (220, 40, 15, 150), (0, 0, fw, fh))
                pygame.draw.ellipse(f, (255, 165, 40, 230), (int(18 * esc_ui), int(17 * esc_ui), int(110 * esc_ui), int(56 * esc_ui)))
                pygame.draw.ellipse(f, (255, 255, 230, 255), (int(30 * esc_ui), int(30 * esc_ui), int(76 * esc_ui), int(30 * esc_ui)))
                capa.blit(f, (mx - int(12 * esc_ui), my - fh // 2))
            for p in self.particulas:
                p.dibujar(capa)
            if self.estatica > 0:
                for _ in range(45):
                    y = random.randint(0, eh - 1)
                    x = random.randint(0, max(1, ew - int(60 * esc_ui)))
                    g = random.randint(70, 200)
                    pygame.draw.line(
                        capa,
                        (g, g, g, random.randint(40, 120)),
                        (x, y),
                        (x + random.randint(int(15 * esc_ui), int(80 * esc_ui)), y),
                        random.randint(1, 2),
                    )
            esc.blit(capa, (0, 0))

        if self.oscuridad > 1:
            self.surf_oscuridad.set_alpha(int(self.oscuridad))
            esc.blit(self.surf_oscuridad, (0, 0))
        esc.blit(self.vineta, (0, 0))
        r = self.riesgo_vis
        if r > 0.01 and self.en_ronda:
            alfa_vr = int(255 * min(1.0, (0.10 + 0.55 * r) * (0.35 + 0.65 * self.pulso_latido)))
            if alfa_vr > 4:
                esc.blit(self._obtener_vineta_roja(alfa_vr), (0, 0))
        esc.blit(self.scanlines, (0, 0))

        if self.flash_rojo > 0:
            self.surf_flash_rojo.set_alpha(int(min(255, self.flash_rojo)))
            esc.blit(self.surf_flash_rojo, (0, 0))
        if self.flash_blanco > 0:
            self.surf_flash_blanco.set_alpha(int(min(255, self.flash_blanco)))
            esc.blit(self.surf_flash_blanco, (0, 0))
        return esc

    def dibujar_overlay(self, destino):
        o = self.overlay
        if not o:
            return
        esc_ui = self.esc
        t = o["t"]
        alpha = max(0, min(255, t * 22, (170 - t) * 8))
        if alpha <= 0:
            return
        zoom = 1.0 + max(0.0, (14 - t) / 14.0) * 0.9
        tit = self.f_gigante.render(o["titulo"], True, o["color"])
        sombra = self.f_gigante.render(o["titulo"], True, (0, 0, 0))
        w, h = max(2, int(tit.get_width() * zoom)), max(2, int(tit.get_height() * zoom))
        tit = _aplicar_alfa_srcalpha(pygame.transform.smoothscale(tit, (w, h)), alpha)
        sombra = _aplicar_alfa_srcalpha(pygame.transform.smoothscale(sombra, (w, h)), int(alpha * 0.8))
        c = self.escena_rect.center
        off_y1 = int(round(12 * esc_ui))
        off_y2 = int(round(36 * esc_ui))
        destino.blit(sombra, sombra.get_rect(center=(c[0] + 3, c[1] - off_y1 + 3)))
        destino.blit(tit, tit.get_rect(center=(c[0], c[1] - off_y1)))
        sub = _aplicar_alfa_srcalpha(self.f_media.render(o["sub"], True, (235, 235, 240)), alpha)
        destino.blit(sub, sub.get_rect(center=(c[0], c[1] + off_y2)))

    def dibujar_pantalla_gameover(self, destino):
        """Pantalla completa estilo Dark Souls ('YOU DIED' -> 'GAME OVER')."""
        if not self.muerto or self.timer_muerte < 35:
            return

        aw, ah = destino.get_size()
        t = self.timer_muerte - 35
        dur_total = max(120, self.frames_cierre_muerte - 35)

        # 1. Fundido progresivo a negro total en toda la ventana
        alfa_negro = min(255, int(t * 7.5))
        self.surf_fade.set_alpha(alfa_negro)
        destino.blit(self.surf_fade, (0, 0))

        # 2. Aparición, leve expansión y desvanecimiento sincronizado con el sonido
        alfa_txt = max(0, min(255, int((t - 8) * 6.5), int((dur_total - 8 - t) * 5.0)))
        if alfa_txt <= 0:
            return

        esp = max(2, int(round(6 * self.esc)))
        base_txt = _render_texto_espaciado(self.f_souls, "YOU DIED", (132, 16, 16), espaciado=esp)
        base_halo = _render_texto_espaciado(self.f_souls, "YOU DIED", (68, 6, 6), espaciado=esp)

        progreso = min(1.0, max(0.0, (t - 8) / max(1.0, float(dur_total - 20))))
        escala_zoom = 1.0 + 0.075 * progreso
        w = max(2, int(round(base_txt.get_width() * escala_zoom)))
        h = max(2, int(round(base_txt.get_height() * (1.0 + 0.03 * progreso))))

        txt = _aplicar_alfa_srcalpha(pygame.transform.smoothscale(base_txt, (w, h)), alfa_txt)
        halo = _aplicar_alfa_srcalpha(
            pygame.transform.smoothscale(base_halo, (int(w * 1.015), int(h * 1.03))),
            int(alfa_txt * 0.55),
        )

        cx, cy = aw // 2, ah // 2
        destino.blit(halo, halo.get_rect(center=(cx, cy)))
        destino.blit(txt, txt.get_rect(center=(cx, cy)))

    def dibujar(self):
        if self.v.get_size() != self._ultimo_tamano:
            self._recalcular_layout()

        L = self.lienzo
        L.fill((12, 12, 16))
        px, py, pw, ph = self.panel_x, self.panel_y, self.panel_w, self.panel_h
        esc_ui = self.esc
        pos = self._pos_mouse_real()
        r = self.riesgo_vis

        marco = pygame.Rect(px, py, pw, ph)
        rad_m = max(8, int(round(10 * esc_ui)))
        pygame.draw.rect(L, (10, 10, 13), marco, border_radius=rad_m)
        borde_marco = _lerp_color((125, 22, 32), (235, 40, 40), r * (0.4 + 0.6 * self.pulso_latido)) if self.en_ronda else (125, 22, 32)
        pygame.draw.rect(L, borde_marco, marco, max(2, int(round(2 * esc_ui))), border_radius=rad_m)

        glitch = (self.frames % 260) < 5 or self.flash_rojo > 120
        titulo = "BAÑO // RULETA RUSA"
        cpos = (px + pw // 2, py + int(round(26 * esc_ui)))
        if glitch:
            a = self.f_titulo.render(titulo, True, (40, 200, 220))
            L.blit(a, a.get_rect(center=(cpos[0] - 3, cpos[1])))
            b = self.f_titulo.render(titulo, True, (255, 40, 60))
            L.blit(b, b.get_rect(center=(cpos[0] + 3, cpos[1] + 1)))
        t = self.f_titulo.render(titulo, True, (220, 38, 38))
        L.blit(t, t.get_rect(center=cpos))
        s = self.f_sub.render("[ TAI VIO QUE ERAI ]", True, (115, 115, 125))
        L.blit(s, s.get_rect(center=(px + pw // 2, py + int(round(48 * esc_ui)))))
        rec = self.f_chica.render(f"VIVIDAS: {self.rondas_ganadas}   MUERTES: {self.rondas_perdidas}", True, (110, 110, 120))
        L.blit(rec, (px + pw - int(round(18 * esc_ui)) - rec.get_width(), py + int(round(12 * esc_ui))))

        # cajas de saldo y pozo
        gap_box = int(round(12 * esc_ui))
        half_w = (self.inner_w - gap_box) // 2
        box_y = py + int(round(64 * esc_ui))
        box_h = int(round(34 * esc_ui))
        stripe_w = max(3, int(round(4 * esc_ui)))

        caja_saldo = pygame.Rect(px + self.pad, box_y, half_w, box_h)
        caja_pozo = pygame.Rect(caja_saldo.right + gap_box, box_y, half_w, box_h)
        pygame.draw.rect(L, (17, 17, 21), caja_saldo)
        pygame.draw.rect(L, (42, 42, 48), caja_saldo, 1)
        pygame.draw.rect(L, (135, 30, 30), (caja_saldo.x, caja_saldo.y, stripe_w, caja_saldo.height))
        sube = self.saldo_vis < self.saldo - 1
        baja = self.saldo_vis > self.saldo + 1
        col_saldo = (110, 240, 150) if sube else ((255, 120, 120) if baja else (230, 230, 235))
        lbl_s = self.f_stat.render(f"SALDO: ${_fmt(round(self.saldo_vis))}", True, col_saldo)
        L.blit(lbl_s, (caja_saldo.x + int(round(12 * esc_ui)), caja_saldo.centery - lbl_s.get_height() // 2))

        pygame.draw.rect(L, (26, 11, 13), caja_pozo)
        pygame.draw.rect(L, _lerp_color((75, 16, 16), (255, 90, 60), self.pulso_pozo), caja_pozo, 1)
        pygame.draw.rect(L, (220, 38, 38), (caja_pozo.x, caja_pozo.y, stripe_w, caja_pozo.height))
        txt_pozo = self.f_stat.render(f"EN JUEGO: ${_fmt(round(self.pozo_vis))}  [{self.clics}/6]", True,
                                      _lerp_color((252, 165, 165), (255, 255, 255), self.pulso_pozo))
        if self.pulso_pozo > 0.02:
            z = 1 + 0.22 * self.pulso_pozo
            txt_pozo = pygame.transform.smoothscale(txt_pozo, (int(txt_pozo.get_width() * z), int(txt_pozo.get_height() * z)))
        L.blit(txt_pozo, (caja_pozo.x + int(round(12 * esc_ui)), caja_pozo.centery - txt_pozo.get_height() // 2))

        # escena
        esc_surf = self.dibujar_escena()
        L.blit(esc_surf, self.escena_rect.topleft)
        pygame.draw.rect(L, (42, 42, 48), self.escena_rect, max(2, int(round(2 * esc_ui))))
        self.dibujar_overlay(L)

        # barra de riesgo
        br = self.barra_rect
        pygame.draw.rect(L, (18, 18, 22), br)
        if self.en_ronda:
            p = self.riesgo()
            fill_w = int((br.width - 2) * min(1.0, self.riesgo_vis))
            if fill_w > 0:
                col = _color_riesgo(self.riesgo_vis)
                pygame.draw.rect(L, col, (br.x + 1, br.y + 1, fill_w, br.height - 2))
                brillo = _lerp_color(col, (255, 255, 255), 0.35 * self.pulso_latido)
                pygame.draw.rect(L, brillo, (br.x + 1, br.y + 1, fill_w, max(2, int(round(3 * esc_ui)))))
            factor = MODOS_BALAS[self.idx_modo][2]
            txt = f"RIESGO LETAL: {int(round(p * 100))}%   |   SI SOBREVIVES: ${_fmt(round(self.pozo * factor))}"
        else:
            txt = "RIESGO LETAL: --%"
        pygame.draw.rect(L, _lerp_color((45, 45, 52), (210, 45, 45), self.pulso_latido * r), br, 1)
        lb = self.f_chica.render(txt, True, (245, 245, 245))
        L.blit(lb, lb.get_rect(center=br.center))

        # consola con efecto máquina de escribir
        cr = self.consola_rect
        pygame.draw.rect(L, self.msg_bg, cr)
        pygame.draw.rect(L, self.msg_borde, cr, 1)
        lineas = _envolver_texto(self.mensaje, self.f_narrativa, cr.width - int(round(20 * esc_ui)))[:3]
        restantes = int(self.msg_chars)
        self.msg_chars += 1.7 if self.slowmo == 0 else 0.6
        interlineado = self.f_narrativa.get_height() + int(round(3 * esc_ui))
        for i, linea in enumerate(lineas):
            if restantes <= 0:
                break
            parte = linea[:restantes]
            restantes -= len(linea) + 1
            L.blit(
                self.f_narrativa.render(parte, True, self.msg_color),
                (cr.x + int(round(10 * esc_ui)), cr.y + int(round(8 * esc_ui)) + i * interlineado),
            )
        total_vis = sum(len(l) + 1 for l in lineas)
        if int(self.msg_chars) < total_vis and (self.frames // 10) % 2 == 0:
            pygame.draw.rect(
                L,
                self.msg_color,
                (cr.right - int(round(16 * esc_ui)), cr.bottom - int(round(14 * esc_ui)), int(round(8 * esc_ui)), max(2, int(round(3 * esc_ui)))),
            )

        # botones
        puede_config = self.libre() and self.saldo > 0
        activo_gatillo = self.en_ronda and not self.girando and not self.cargando and not self.muerto
        _dibujar_boton(L, self.btn_apuesta, f"Apuesta: ${APUESTAS[self.idx_apuesta]}", self.f_ui,
                       (24, 24, 30), (75, 75, 85), (235, 235, 240),
                       self.btn_apuesta.collidepoint(pos), puede_config, escala=esc_ui)
        _dibujar_boton(L, self.btn_balas,
                       f"{MODOS_BALAS[self.idx_modo][0]} (x{MODOS_BALAS[self.idx_modo][2]:.2f})", self.f_ui,
                       (24, 24, 30), (75, 75, 85), (235, 235, 240),
                       self.btn_balas.collidepoint(pos), puede_config, escala=esc_ui)
        _dibujar_boton(L, self.btn_cargar, "CARGAR Y GIRAR", self.f_ui,
                       (45, 45, 54), (110, 110, 125), (250, 250, 255),
                       self.btn_cargar.collidepoint(pos), puede_config,
                       brillo=0.5 + 0.5 * math.sin(self.frames * 0.08) if puede_config else 0.0, escala=esc_ui)
        _dibujar_boton(L, self.btn_gatillo, "APRETAR GATILLO [ESPACIO]", self.f_ui,
                       (136, 19, 29), (239, 68, 68), (255, 255, 255),
                       self.btn_gatillo.collidepoint(pos), activo_gatillo,
                       brillo=0.35 + 0.65 * self.pulso_latido if activo_gatillo else 0.0, escala=esc_ui)
        _dibujar_boton(L, self.btn_cobrar, "RETIRARSE [R]", self.f_ui,
                       (20, 83, 45), (34, 197, 94), (187, 247, 208),
                       self.btn_cobrar.collidepoint(pos), activo_gatillo and self.clics > 0, escala=esc_ui)
        _dibujar_boton(L, self.btn_salir, "Volver al Casino Principal [ESC]", self.f_ui,
                       (18, 18, 22), (75, 75, 85), (210, 210, 220),
                       self.btn_salir.collidepoint(pos), not self.girando and not self.cargando and not self.muerto, escala=esc_ui)

        if self.fade_in > 0:
            self.surf_fade.set_alpha(int(self.fade_in))
            L.blit(self.surf_fade, (0, 0))

        self.dibujar_pantalla_gameover(L)

        sh = (self.trauma ** 2) * 16 * esc_ui
        ox = int(random.uniform(-1, 1) * sh)
        oy = int(random.uniform(-1, 1) * sh)
        self.v.fill((12, 12, 16))
        self.v.blit(L, (ox, oy))
        pygame.display.update()


def iniciar_ruleta_rusa(ventana):
    """Minijuego de Ruleta Rusa en Pygame integrado en la ventana principal."""
    pygame.event.pump()
    reloj = pygame.time.Clock()
    juego = _Ruleta(ventana)

    while True:
        reloj.tick(60)
        resultado = juego.eventos()
        if resultado is not None:
            return resultado
        resultado_act = juego.actualizar()
        if resultado_act is not None:
            return resultado_act
        juego.dibujar()