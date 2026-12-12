import math
import random
import pygame
from src.luces import Luz

MARGEN = 48
SS = 4
_CACHE = {}


def _nucleo(color):
    return (
        min(255, color[0] + int((255 - color[0]) * 0.82)),
        min(255, color[1] + int((255 - color[1]) * 0.82)),
        min(255, color[2] + int((255 - color[2]) * 0.82)),
    )


def _puntos_corazon(cx, cy, radio, pasos=90):
    pts = []
    for i in range(pasos):
        t = (2 * math.pi * i) / pasos
        px = 16 * (math.sin(t) ** 3)
        py = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + (px / 17.0) * radio, cy + (py / 17.0) * radio - radio * 0.08))
    return pts


def _dibujar_palo(forma, surf, color, grosor):
    w, h = surf.get_size()
    cx, cy = w * 0.5, h * 0.5
    radio = min(w, h) * 0.42

    if forma == "corazon":
        pygame.draw.lines(surf, color, True, _puntos_corazon(cx, cy, radio), grosor)

    elif forma == "diamante":
        rx = radio * 0.82
        ry = radio * 1.05
        curva = 0.86
        esquinas = [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]
        pts = []
        for idx in range(4):
            p0 = esquinas[idx]
            p2 = esquinas[(idx + 1) % 4]
            pm = (cx + ((p0[0] + p2[0]) * 0.5 - cx) * curva, cy + ((p0[1] + p2[1]) * 0.5 - cy) * curva)
            for s in range(16):
                t = s / 16.0
                pts.append((
                    (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * pm[0] + t ** 2 * p2[0],
                    (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * pm[1] + t ** 2 * p2[1],
                ))
        pygame.draw.lines(surf, color, True, pts, grosor)

    elif forma == "pica":
        pts_cuerpo = []
        pasos = 90
        for i in range(pasos):
            t = (2 * math.pi * i) / pasos
            px = 16 * (math.sin(t) ** 3)
            py = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            if abs(px) < 2.2 and py > 6:
                continue
            pts_cuerpo.append((cx + (px / 17.5) * radio, cy + (py / 18.5) * radio - radio * 0.12))
        pygame.draw.lines(surf, color, False, pts_cuerpo, grosor)
        y_top = cy + radio * 0.34
        y_bot = cy + radio * 0.98
        pygame.draw.lines(surf, color, False, [
            (cx - radio * 0.08, y_top),
            (cx - radio * 0.34, y_bot),
            (cx + radio * 0.34, y_bot),
            (cx + radio * 0.08, y_top),
        ], grosor)

    elif forma == "trebol":
        r_hoja = radio * 0.36
        dist = radio * 0.35
        centros = [
            (cx, cy - dist * 1.05),
            (cx - dist * 0.95, cy + dist * 0.42),
            (cx + dist * 0.95, cy + dist * 0.42),
        ]
        for hx, hy in centros:
            pygame.draw.circle(surf, color, (int(hx), int(hy)), int(r_hoja), grosor)
        pygame.draw.circle(surf, (0, 0, 0, 0), (int(cx), int(cy + dist * 0.05)), int(r_hoja * 0.52))
        y_top = cy + dist * 0.48
        y_bot = cy + radio * 1.02
        pygame.draw.lines(surf, color, False, [
            (cx - radio * 0.08, y_top),
            (cx - radio * 0.32, y_bot),
            (cx + radio * 0.32, y_bot),
            (cx + radio * 0.08, y_top),
        ], grosor)


def _desenfocar(surf, factor):
    w, h = surf.get_size()
    mini = pygame.transform.smoothscale(surf, (max(4, int(w // factor)), max(4, int(h // factor))))
    return pygame.transform.smoothscale(mini, (w, h))


def _sobre_negro(surf):
    t = pygame.Surface(surf.get_size()).convert()
    t.fill((0, 0, 0))
    t.blit(surf, (0, 0))
    return t


def _construir(forma, color, tamano):
    w = h = tamano + MARGEN * 2
    s4 = pygame.Surface((w * SS, h * SS), pygame.SRCALPHA)

    _dibujar_palo(forma, s4, (55, 50, 68, 175), 11)
    apagado = pygame.transform.smoothscale(s4, (w, h)).convert_alpha()

    s4.fill((0, 0, 0, 0))
    _dibujar_palo(forma, s4, (*color, 255), 16)
    tubo = pygame.transform.smoothscale(s4, (w, h))

    s4.fill((0, 0, 0, 0))
    _dibujar_palo(forma, s4, (*_nucleo(color), 255), 7)
    nucleo = pygame.transform.smoothscale(s4, (w, h))

    encendido = pygame.Surface((w, h), pygame.SRCALPHA)
    encendido.blit(tubo, (0, 0))
    encendido.blit(nucleo, (0, 0))
    encendido = encendido.convert_alpha()

    tubo_negro = _sobre_negro(tubo)
    bloom = pygame.Surface((w, h)).convert()
    bloom.fill((0, 0, 0))
    for factor, k in ((10, 0.34), (5, 0.5), (2.2, 0.65)):
        t = _desenfocar(tubo_negro, factor)
        v = int(255 * k)
        t.fill((v, v, v), special_flags=pygame.BLEND_MULT)
        bloom.blit(t, (0, 0), special_flags=pygame.BLEND_ADD)
    bloom.blit(tubo_negro, (0, 0), special_flags=pygame.BLEND_ADD)
    bloom.blit(_sobre_negro(nucleo), (0, 0), special_flags=pygame.BLEND_ADD)
    return encendido, apagado, bloom


def _obtener(forma, color, tamano):
    clave = (forma, color, tamano)
    r = _CACHE.get(clave)
    if r is None:
        r = _construir(forma, color, tamano)
        _CACHE[clave] = r
    return r


class LetreroNeon:
    COLORES_DEFAULT = {
        "pica": (0, 225, 255),
        "corazon": (255, 35, 110),
        "trebol": (50, 255, 130),
        "diamante": (255, 195, 30),
    }

    def __init__(self, x, y, forma="pica", color=None, tamano=48, parpadeo_electrico=True, radio_luz=210, proyecta_sombras=True):
        self.forma = forma.lower()
        self.color = tuple(color) if color is not None else self.COLORES_DEFAULT.get(self.forma, (255, 40, 180))
        self.tamano = tamano
        self.parpadeo_electrico = parpadeo_electrico

        self.surf_on, self.surf_off, self.bloom = _obtener(self.forma, self.color, tamano)

        w_total, h_total = self.surf_on.get_size()
        self.shape = pygame.Rect(x - MARGEN, y - MARGEN, w_total, h_total)
        self.hitbox = pygame.Rect(x, y, tamano, tamano)

        y_luz = y + tamano // 2 + 45
        self.luz = Luz(
            radio=radio_luz,
            color=self.color,
            parpadeo=False,
            onda=True,
            offset=(0, y_luz - self.hitbox.centery),
            proyecta_sombras=proyecta_sombras,
        )
        self.haz_luz = None
        self.sonido = None

        self._encendido = True
        self._proximo_cambio_ms = pygame.time.get_ticks() + random.randint(2000, 5500)

    def update(self):
        if not self.parpadeo_electrico:
            return
        ahora = pygame.time.get_ticks()
        if ahora >= self._proximo_cambio_ms:
            if self._encendido:
                self._encendido = False
                self._proximo_cambio_ms = ahora + random.randint(45, 95)
            else:
                self._encendido = True
                if random.random() < 0.3:
                    self._proximo_cambio_ms = ahora + random.randint(70, 160)
                else:
                    self._proximo_cambio_ms = ahora + random.randint(2500, 6000)
            self.luz.encendida = self._encendido

    def draw(self, interfaz, offset_x, offset_y):
        self.update()
        sx = self.shape.x - offset_x
        sy = self.shape.y - offset_y
        if sx > interfaz.get_width() or sy > interfaz.get_height() or sx + self.shape.width < 0 or sy + self.shape.height < 0:
            return
        interfaz.blit(self.surf_on if self._encendido else self.surf_off, (sx, sy))

    def dibujar_bloom(self, interfaz, offset_x, offset_y):
        if not self._encendido:
            return
        sx = self.shape.x - offset_x
        sy = self.shape.y - offset_y
        if sx > interfaz.get_width() or sy > interfaz.get_height() or sx + self.shape.width < 0 or sy + self.shape.height < 0:
            return
        interfaz.blit(self.bloom, (sx, sy), special_flags=pygame.BLEND_ADD)


def generar_neones_pared(x_inicio=560, x_fin=1440, y_base=-68, separacion=175, tamano=46):
    palos = ["pica", "corazon", "trebol", "diamante"]
    carteles = []
    idx = 0
    x_actual = x_inicio
    while x_actual <= x_fin:
        carteles.append(
            LetreroNeon(
                x=x_actual,
                y=y_base + random.randint(-2, 2),
                forma=palos[idx % len(palos)],
                tamano=tamano,
            )
        )
        x_actual += separacion
        idx += 1
    return carteles