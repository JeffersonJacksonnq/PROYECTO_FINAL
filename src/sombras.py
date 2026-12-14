import math
import numpy as np
import pygame
from src.luces import Luz, posicion_haz

PASOS_ANGULO = 72
PASOS_LARGO = 12
LARGO_MIN_FACTOR = 0.25
LARGO_MAX_FACTOR = 1.30
NIVELES_ALFA = 8
MAX_LUCES_POR_PERSONAJE = 3


class SistemaSombras:
    def __init__(self, max_personajes=16):
        self.max_personajes = max_personajes
        self.cache_contacto = {}
        self.cache_proy = {}
        self._luces = []
        self._fx = np.zeros(0, dtype=np.float32)
        self._fy = np.zeros(0, dtype=np.float32)
        self._fr = np.zeros(0, dtype=np.float32)
        self._fon = np.zeros(0, dtype=np.float32)
        self._haces = []
        self._preparado = False
        self._px = np.zeros(max_personajes, dtype=np.float32)
        self._py = np.zeros(max_personajes, dtype=np.float32)
        self._ph = np.zeros(max_personajes, dtype=np.float32)
        self._lista = [None] * max_personajes

    def preparar(self, luces_sueltas=None, entidades=None):
        luces = []
        xs = []
        ys = []
        rs = []
        haces = []
        vistos = set()
        if luces_sueltas:
            for it in luces_sueltas:
                if id(it) in vistos:
                    continue
                vistos.add(id(it))
                if isinstance(it, Luz) and it.radio > 0:
                    luces.append(it)
                    xs.append(it.x)
                    ys.append(it.y)
                    rs.append(it.radio)
                elif hasattr(it, "largo_haz"):
                    haces.append((it.x, it.y, it))
        if entidades:
            for ent in entidades:
                if id(ent) in vistos:
                    continue
                vistos.add(id(ent))
                luz = getattr(ent, "luz", None)
                if luz is not None and luz.radio > 0:
                    luces.append(luz)
                    xs.append(ent.hitbox.centerx + luz.offset[0])
                    ys.append(ent.hitbox.centery + luz.offset[1])
                    rs.append(luz.radio)
                haz = getattr(ent, "haz_luz", None)
                if haz is not None:
                    hx, hy = posicion_haz(ent, haz)
                    haces.append((hx, hy, haz))
        self._luces = luces
        self._fx = np.array(xs, dtype=np.float32)
        self._fy = np.array(ys, dtype=np.float32)
        self._fr = np.array(rs, dtype=np.float32)
        self._fon = np.ones(len(luces), dtype=np.float32)
        self._haces = haces
        self._preparado = True

    def precalentar(self, entidades=None, personajes=None):
        if entidades:
            for ent in entidades:
                hb = ent.hitbox
                self._contacto(max(2, int(hb.width * 0.9)), max(10, int(hb.height * 0.32)))
        if personajes:
            vistos_tam = set()
            for ent in personajes:
                w = int(ent.hitbox.width)
                h = int(ent.hitbox.height)
                if (w, h) in vistos_tam:
                    continue
                vistos_tam.add((w, h))
                # Precalienta el 100% de ángulos, largos y niveles para evitar tirones en RPi 4
                for ai in range(PASOS_ANGULO):
                    for li in range(PASOS_LARGO):
                        for ni in range(1, NIVELES_ALFA + 1):
                            self._sprite(w, h, ai, li, ni)

    def _contacto(self, ancho, alto):
        clave = (ancho, alto)
        s = self.cache_contacto.get(clave)
        if s is None:
            s = pygame.Surface((ancho, alto), pygame.SRCALPHA)
            for escala, alfa in ((1.0, 50), (0.78, 75), (0.55, 95)):
                ew = max(2, int(round(ancho * escala)))
                eh = max(2, int(round(alto * escala)))
                ox = (ancho - ew) // 2
                oy = (alto - eh) // 2
                pygame.draw.ellipse(s, (0, 0, 0, alfa), (ox, oy, ew, eh))
            self.cache_contacto[clave] = s
        return s

    def _sprite(self, w, h, ai, li, ni):
        clave = (w, h, ai, li, ni)
        s = self.cache_proy.get(clave)
        if s is not None:
            return s

        escala_alfa = ni / float(NIVELES_ALFA)
        ang = ai * math.tau / PASOS_ANGULO
        t_largo = li / float(max(1, PASOS_LARGO - 1))
        largo = h * (LARGO_MIN_FACTOR + t_largo * (LARGO_MAX_FACTOR - LARGO_MIN_FACTOR))

        tx = math.cos(ang) * largo
        ty = math.sin(ang) * largo

        rx0, ry0 = w * 0.45, max(5.0, h * 0.18)
        rx1, ry1 = w * 0.24, max(3.0, h * 0.10)

        margen_x = int(math.ceil(max(rx0, rx1))) + 4
        margen_y = int(math.ceil(max(ry0, ry1))) + 4
        minx = int(math.floor(min(0.0, tx))) - margen_x
        miny = int(math.floor(min(0.0, ty))) - margen_y
        maxx = int(math.ceil(max(0.0, tx))) + margen_x
        maxy = int(math.ceil(max(0.0, ty))) + margen_y

        surf = pygame.Surface((max(4, maxx - minx), max(4, maxy - miny)), pygame.SRCALPHA)
        bx = -minx
        by = -miny

        for factor_radio, alfa_base in ((1.0, 42.0), (0.68, 52.0)):
            pasos = 6
            for s_idx in range(pasos):
                t = s_idx / float(pasos - 1)
                cx = bx + tx * t
                cy = by + ty * t
                rx = (rx0 + (rx1 - rx0) * t) * factor_radio
                ry = (ry0 + (ry1 - ry0) * t) * factor_radio
                alfa = max(1, int(round((alfa_base * (1.0 - 0.42 * t)) * escala_alfa)))
                rect = pygame.Rect(
                    int(round(cx - rx)),
                    int(round(cy - ry)),
                    max(2, int(round(rx * 2.0))),
                    max(2, int(round(ry * 2.0))),
                )
                pygame.draw.ellipse(surf, (0, 0, 0, alfa), rect)

        s = (surf, minx, miny)
        self.cache_proy[clave] = s
        return s

    def _evaluar_haz(self, pies_x, pies_y, ent_alto, hx, hy, haz):
        ancho_v = haz.ancho_ventana
        largo = haz.largo_haz
        apertura = haz.apertura
        d = haz.direccion
        if d == "abajo":
            avance = pies_y - hy
            lateral = pies_x - (hx + ancho_v * 0.5)
            vx, vy = 0.0, 1.0
        elif d == "arriba":
            avance = hy - pies_y
            lateral = pies_x - (hx + ancho_v * 0.5)
            vx, vy = 0.0, -1.0
        elif d == "derecha":
            avance = pies_x - hx
            lateral = pies_y - (hy + ancho_v * 0.5)
            vx, vy = 1.0, 0.0
        else:
            avance = hx - pies_x
            lateral = pies_y - (hy + ancho_v * 0.5)
            vx, vy = -1.0, 0.0
        if avance < -10 or avance > largo:
            return None
        t = max(0.0, min(1.0, avance / max(1.0, float(largo))))
        semi = ancho_v * 0.5 + apertura * t + 12.0
        if abs(lateral) > semi:
            return None
        borde = 1.0 - max(0.0, (abs(lateral) - (semi - 16.0)) / 16.0)
        alpha = int(130 * ((1.0 - t) ** 1.15) * max(0.0, min(1.0, borde)))
        if alpha < 10:
            return None
        largo_s = ent_alto * (0.75 + t * 0.65)
        incl = (lateral / max(1.0, semi)) * (largo_s * 0.25)
        if d in ("abajo", "arriba"):
            return (incl, vy * largo_s * 0.72, alpha)
        return (vx * largo_s, incl * 0.72, alpha)

    def _obtener_blit_proy(self, sx, sy, ancho, alto, dx, dy, alpha):
        largo = math.hypot(dx, dy)
        if largo < 2.0 or alpha < 10:
            return None
        ai = int(round(math.atan2(dy, dx) / math.tau * PASOS_ANGULO)) % PASOS_ANGULO
        factor = largo / max(1.0, alto)
        t_largo = (factor - LARGO_MIN_FACTOR) / (LARGO_MAX_FACTOR - LARGO_MIN_FACTOR)
        li = int(round(max(0.0, min(1.0, t_largo)) * (PASOS_LARGO - 1)))
        ni = int(round(min(1.0, alpha / 130.0) * NIVELES_ALFA))
        if ni <= 0:
            return None
        surf, ox, oy = self._sprite(int(ancho), int(alto), ai, li, ni)
        return (surf, (int(sx) + ox, int(sy) + oy))

    def _proyectar(self, ventana, offset_x, offset_y, personajes):
        aw, ah = ventana.get_size()
        c = 0
        for ent in personajes:
            if c >= self.max_personajes:
                break
            hb = ent.hitbox
            sx = hb.centerx - offset_x
            sy = hb.bottom - offset_y
            if sx < -200 or sx > aw + 200 or sy < -200 or sy > ah + 200:
                continue
            self._lista[c] = ent
            self._px[c] = hb.centerx
            self._py[c] = hb.bottom
            self._ph[c] = hb.height
            c += 1
        if c == 0:
            return

        n = self._fx.size
        if n:
            for i in range(n):
                objetivo_on = 1.0 if getattr(self._luces[i], "encendida", True) else 0.55
                self._fon[i] += (objetivo_on - self._fon[i]) * 0.25

            dx = self._px[:c, None] - self._fx[None, :]
            dy = self._py[:c, None] - self._fy[None, :]
            dist = np.hypot(dx, dy)
            u = np.clip(1.0 - dist / (self._fr * 1.35)[None, :], 0.0, 1.0)
            pesos = (u * u * (3.0 - 2.0 * u)) * self._fon[None, :]
            denom = np.maximum(dist, 22.0)

        lote_blits = []
        for k in range(c):
            ent = self._lista[k]
            px = float(self._px[k])
            py = float(self._py[k])
            h = float(self._ph[k])
            w_hb = ent.hitbox.width
            sx = px - offset_x
            sy = py - offset_y

            if n:
                fila_pesos = pesos[k]
                activos = np.nonzero(fila_pesos > 0.08)[0]
                if activos.size > MAX_LUCES_POR_PERSONAJE:
                    top = np.argpartition(fila_pesos[activos], -MAX_LUCES_POR_PERSONAJE)[-MAX_LUCES_POR_PERSONAJE:]
                    activos = activos[top]
                for j in activos.tolist():
                    alpha = int(130 * float(fila_pesos[j]))
                    if alpha < 10:
                        continue
                    d = float(denom[k, j])
                    largo = h * (0.55 + (1.0 - float(u[k, j])) * 0.70)
                    sdx = float(dx[k, j]) / d * largo
                    sdy = float(dy[k, j]) / d * largo * 0.68
                    item = self._obtener_blit_proy(sx, sy, w_hb, h, sdx, sdy, alpha)
                    if item is not None:
                        lote_blits.append(item)

            for hx, hy, haz in self._haces:
                res = self._evaluar_haz(px, py, h, hx, hy, haz)
                if res is not None:
                    item = self._obtener_blit_proy(sx, sy, w_hb, h, res[0], res[1], res[2])
                    if item is not None:
                        lote_blits.append(item)

        if lote_blits:
            ventana.blits(lote_blits, doreturn=False)

    def renderizar(self, ventana, offset_x, offset_y, entidades, luces_sueltas=None, jugadores_o_npcs=None, fuentes_entidades=None):
        if not self._preparado:
            self.preparar(luces_sueltas, fuentes_entidades if fuentes_entidades is not None else entidades)
        aw, ah = ventana.get_size()
        lote_contacto = []
        contacto_fn = self._contacto
        for ent in entidades:
            hb = ent.hitbox
            sx = hb.centerx - offset_x
            sy = hb.bottom - offset_y
            if sx < -200 or sx > aw + 200 or sy < -200 or sy > ah + 200:
                continue
            ancho_base = max(2, int(hb.width * 0.9))
            alto_base = max(10, int(hb.height * 0.32))
            lote_contacto.append((contacto_fn(ancho_base, alto_base), (sx - ancho_base // 2, sy - alto_base // 2)))
        if lote_contacto:
            ventana.blits(lote_contacto, doreturn=False)
        if jugadores_o_npcs:
            self._proyectar(ventana, offset_x, offset_y, jugadores_o_npcs)