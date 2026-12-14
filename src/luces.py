import math
import numpy as np
import pygame

NEGRO = (0, 0, 0)
PASO_NIVEL = 0.025
NIVEL_MAX = 2


def posicion_haz(ent, haz):
    d = haz.direccion
    if d == "abajo":
        return (ent.shape.centerx - (haz.ancho_ventana // 2) + haz.offset[0], ent.hitbox.bottom + haz.offset[1])
    if d == "arriba":
        return (ent.shape.centerx - (haz.ancho_ventana // 2) + haz.offset[0], ent.shape.top + haz.offset[1])
    if d == "derecha":
        return (ent.shape.right + haz.offset[0], ent.shape.centery - (haz.ancho_ventana // 2) + haz.offset[1])
    return (ent.shape.left + haz.offset[0], ent.shape.centery - (haz.ancho_ventana // 2) + haz.offset[1])


class Luz:
    def __init__(self, radio=180, color=(255, 220, 150), parpadeo=False, onda=True, offset=(0, 0), x=0, y=0, proyecta_sombras=True):
        self.radio = radio
        self.color = color
        self.parpadeo = parpadeo
        self.onda = onda
        self.offset = offset
        self.x = x
        self.y = y
        self.encendida = True
        self.proyecta_sombras = proyecta_sombras


class ZonaLuz:
    def __init__(self, x, y, ancho, alto, color=(150, 145, 130), difuminado=45, onda=False):
        self.x = x
        self.y = y
        self.ancho = ancho
        self.alto = alto
        self.color = color
        self.difuminado = difuminado
        self.onda = onda
        self.radio = 0


class HazVentana:
    def __init__(
        self,
        x=0,
        y=0,
        ancho_ventana=64,
        largo_haz=190,
        apertura=38,
        direccion="abajo",
        color=(185, 195, 175),
        offset=(0, 0),
        onda=True,
    ):
        self.x = x
        self.y = y
        self.ancho_ventana = ancho_ventana
        self.largo_haz = largo_haz
        self.apertura = apertura
        self.direccion = direccion
        self.color = color
        self.offset = offset
        self.onda = onda
        self.radio = 0


class SistemaLuces:
    def __init__(self, ancho, alto, oscuridad=(65, 60, 85), escala=2, suavizado=True, max_oclusores=24):
        self.ancho = ancho
        self.alto = alto
        self.oscuridad = oscuridad
        self.escala = max(1, int(escala))
        e = self.escala
        self.w_bajo = -(-ancho // e)
        self.h_bajo = -(-alto // e)
        self.capa_bajo = pygame.Surface((self.w_bajo, self.h_bajo)).convert()
        self.capa_alta = pygame.Surface((ancho, alto)).convert() if e > 1 else None
        self.suavizado = bool(suavizado) and self.capa_bajo.get_bitsize() >= 24
        self.max_oclusores = max_oclusores
        self.cache_focos = {}
        self.cache_zonas = {}
        self.cache_haces = {}
        self.cache_scratch = {}
        self.oclusores = np.zeros((0, 4), dtype=np.float32)
        self._estaticas = []
        self._luces = []
        self._texs = []
        self._radios = []
        self._fx = np.zeros(0, dtype=np.float32)
        self._fy = np.zeros(0, dtype=np.float32)
        self._fr = np.zeros(0, dtype=np.float32)
        self._fon = np.zeros(0, dtype=np.float32)
        self._fpar = np.zeros(0, dtype=np.float32)
        self._fdes = (self._fx + self._fy) * 0.015
        self._preparado = False

    def invalidar(self):
        self._preparado = False

    def definir_oclusores(self, rects):
        arr = np.empty((len(rects), 4), dtype=np.float32)
        for i, r in enumerate(rects):
            r = getattr(r, "hitbox", r)
            arr[i, 0] = r.left
            arr[i, 1] = r.top
            arr[i, 2] = r.right
            arr[i, 3] = r.bottom
        self.oclusores = arr
        self._preparado = False

    def _radio_bajo(self, radio, nivel):
        return max(4, int(round(radio * (1.0 + nivel * PASO_NIVEL) / self.escala)))

    def _textura_foco(self, r, color):
        clave = (r, color)
        s = self.cache_focos.get(clave)
        if s is None:
            n = r * 2
            ejes = np.arange(n, dtype=np.float32) + 0.5 - r
            d = np.hypot(ejes[:, None], ejes[None, :]) / r
            inten = np.clip(1.0 - d, 0.0, 1.0) ** 1.8
            arr = (inten[:, :, None] * np.array(color[:3], dtype=np.float32)).astype(np.uint8)
            s = pygame.Surface((n, n)).convert()
            pygame.surfarray.blit_array(s, arr)
            self.cache_focos[clave] = s
        return s

    def _textura_zona(self, ancho, alto, color, difuminado):
        clave = (ancho, alto, color, difuminado)
        s = self.cache_zonas.get(clave)
        if s is None:
            e = self.escala
            w = max(2, -(-ancho // e))
            h = max(2, -(-alto // e))
            dif = max(0.0, min(difuminado / e, w * 0.5, h * 0.5))
            x = np.arange(w, dtype=np.float32)
            y = np.arange(h, dtype=np.float32)
            d = np.minimum(np.minimum(x, w - 1 - x)[:, None], np.minimum(y, h - 1 - y)[None, :])
            if dif <= 0.0:
                inten = np.ones((w, h), dtype=np.float32)
            else:
                inten = np.clip((d + 1.0) / dif, 0.0, 1.0) ** 1.4
            arr = (inten[:, :, None] * np.array(color[:3], dtype=np.float32)).astype(np.uint8)
            s = pygame.Surface((w, h)).convert()
            pygame.surfarray.blit_array(s, arr)
            self.cache_zonas[clave] = s
        return s

    def _textura_haz(self, ancho_v, largo, apertura, direccion, color):
        clave = (ancho_v, largo, apertura, direccion, color)
        s = self.cache_haces.get(clave)
        if s is None:
            e = self.escala
            w = max(4, -(-(ancho_v + apertura * 2) // e))
            h = max(4, -(-largo // e))
            lat = np.abs(np.arange(w, dtype=np.float32) + 0.5 - w * 0.5)[:, None]
            t = ((np.arange(h, dtype=np.float32) + 0.5) / h)[None, :]
            semi = (ancho_v * 0.5 + apertura * t) / e
            borde = np.clip((semi - lat) / 5.0, 0.0, 1.0)
            inten = ((1.0 - t) ** 1.65) * np.minimum(1.0, t / 0.15) * borde
            arr = (inten[:, :, None] * np.array(color[:3], dtype=np.float32)).astype(np.uint8)
            if direccion == "arriba":
                arr = arr[:, ::-1]
            elif direccion == "derecha":
                arr = arr.transpose(1, 0, 2)
            elif direccion == "izquierda":
                arr = arr.transpose(1, 0, 2)[::-1]
            arr = np.ascontiguousarray(arr)
            s = pygame.Surface((arr.shape[0], arr.shape[1])).convert()
            pygame.surfarray.blit_array(s, arr)
            self.cache_haces[clave] = s
        return s

    def _scratch(self, lado):
        sc = self.cache_scratch.get(lado)
        if sc is None:
            sc = pygame.Surface((lado, lado)).convert()
            self.cache_scratch[lado] = sc
        return sc

    def preparar(self, luces_sueltas=None, entidades=None):
        zonas = []
        haces = []
        luces = []
        px = []
        py = []
        vistos = set()
        if luces_sueltas:
            for it in luces_sueltas:
                if id(it) in vistos:
                    continue
                vistos.add(id(it))
                if isinstance(it, ZonaLuz):
                    zonas.append(it)
                elif isinstance(it, HazVentana):
                    haces.append((it.x, it.y, it))
                elif isinstance(it, Luz):
                    luces.append(it)
                    px.append(it.x)
                    py.append(it.y)
        if entidades:
            for ent in entidades:
                if id(ent) in vistos:
                    continue
                vistos.add(id(ent))
                haz = getattr(ent, "haz_luz", None)
                if haz is not None:
                    hx, hy = posicion_haz(ent, haz)
                    haces.append((hx, hy, haz))
                luz = getattr(ent, "luz", None)
                if luz is not None:
                    luces.append(luz)
                    px.append(ent.hitbox.centerx + luz.offset[0])
                    py.append(ent.hitbox.centery + luz.offset[1])

        self._estaticas = []
        for z in zonas:
            tex = self._textura_zona(z.ancho, z.alto, tuple(z.color), z.difuminado)
            self._estaticas.append((z.x, z.y, tex))
        for hx, hy, haz in haces:
            tex = self._textura_haz(haz.ancho_ventana, haz.largo_haz, haz.apertura, haz.direccion, tuple(haz.color))
            d = haz.direccion
            if d == "abajo":
                wx, wy = hx - haz.apertura, hy
            elif d == "arriba":
                wx, wy = hx - haz.apertura, hy - haz.largo_haz
            elif d == "derecha":
                wx, wy = hx, hy - haz.apertura
            else:
                wx, wy = hx - haz.largo_haz, hy - haz.apertura
            self._estaticas.append((wx, wy, tex))

        self._luces = luces
        self._texs = []
        self._radios = []
        for i, luz in enumerate(luces):
            color = tuple(luz.color)
            texs = []
            radios = []
            proyecta = getattr(luz, "proyecta_sombras", True)
            wx_luz = float(px[i])
            wy_luz = float(py[i])
            for k in range(-NIVEL_MAX, NIVEL_MAX + 1):
                r = self._radio_bajo(luz.radio, k)
                tex = self._textura_foco(r, color)
                if proyecta:
                    sombr = self._sombrear(tex, r, wx_luz, wy_luz)
                    tex = sombr.copy() if sombr is not tex else tex
                texs.append(tex)
                radios.append(r)
            self._texs.append(texs)
            self._radios.append(radios)

        self._fx = np.array(px, dtype=np.float32)
        self._fy = np.array(py, dtype=np.float32)
        self._fr = np.array([l.radio for l in luces], dtype=np.float32)
        self._fon = np.array([1.0 if getattr(l, "onda", True) else 0.0 for l in luces], dtype=np.float32)
        self._fpar = np.array([1.0 if l.parpadeo else 0.0 for l in luces], dtype=np.float32)
        self._fdes = (self._fx + self._fy) * 0.015
        self._preparado = True

    def _sombrear(self, tex, r, wx, wy):
        occ = self.oclusores
        if occ.shape[0] == 0:
            return tex
        e = self.escala
        R = r * e
        m = (occ[:, 2] > wx - R) & (occ[:, 0] < wx + R) & (occ[:, 3] > wy - R) & (occ[:, 1] < wy + R)
        m &= ~((occ[:, 0] - 4.0 < wx) & (wx < occ[:, 2] + 4.0) & (occ[:, 1] - 4.0 < wy) & (wy < occ[:, 3] + 4.0))
        sel = np.nonzero(m)[0]
        n = sel.size
        if n == 0:
            return tex
        rc = occ[sel]
        if n > self.max_oclusores:
            cx = (rc[:, 0] + rc[:, 2]) * 0.5 - wx
            cy = (rc[:, 1] + rc[:, 3]) * 0.5 - wy
            orden = np.argpartition(cx * cx + cy * cy, self.max_oclusores)[: self.max_oclusores]
            rc = rc[orden]
        inv = 1.0 / e
        l = (rc[:, 0] - wx) * inv
        t = (rc[:, 1] - wy) * inv
        rd = (rc[:, 2] - wx) * inv
        b = (rc[:, 3] - wy) * inv
        mt = t > 0.0
        mb = b < 0.0
        ml = l > 0.0
        mr = rd < 0.0
        ax = np.concatenate((l[mt], l[mb], l[ml], rd[mr]))
        k = ax.size
        if k == 0:
            return tex
        ay = np.concatenate((t[mt], b[mb], t[ml], t[mr]))
        bx = np.concatenate((rd[mt], rd[mb], l[ml], rd[mr]))
        by = np.concatenate((t[mt], b[mb], b[ml], b[mr]))
        mx = (ax + bx) * 0.5
        my = (ay + by) * 0.5

        dist_m = np.hypot(mx, my)
        degen = dist_m < 1e-2
        if np.any(degen):
            nx = -(by[degen] - ay[degen])
            ny = bx[degen] - ax[degen]
            nlen = np.maximum(np.hypot(nx, ny), 1e-3)
            mx[degen] += (nx / nlen) * 0.5
            my[degen] += (ny / nlen) * 0.5
            dist_m = np.hypot(mx, my)

        far = r * 2.5
        quads = np.empty((k, 5, 2), dtype=np.float32)
        quads[:, 0, 0] = ax
        quads[:, 0, 1] = ay
        quads[:, 1, 0] = bx
        quads[:, 1, 1] = by
        fb = 1.0 + far / np.maximum(np.hypot(bx, by), 1e-3)
        fm = 1.0 + far / np.maximum(dist_m, 1e-3)
        fa = 1.0 + far / np.maximum(np.hypot(ax, ay), 1e-3)
        quads[:, 2, 0] = bx * fb
        quads[:, 2, 1] = by * fb
        quads[:, 3, 0] = mx * fm
        quads[:, 3, 1] = my * fm
        quads[:, 4, 0] = ax * fa
        quads[:, 4, 1] = ay * fa
        quads += r
        sc = self._scratch(tex.get_width())
        sc.blit(tex, (0, 0))
        dibujar = pygame.draw.polygon
        for q in quads.astype(np.int32).tolist():
            dibujar(sc, NEGRO, q)
        return sc

    def renderizar(self, ventana, offset_x, offset_y, luces_sueltas=None, entidades=None):
        if not self._preparado:
            self.preparar(luces_sueltas, entidades)
        e = self.escala
        cap = self.capa_bajo
        wb = self.w_bajo
        hb = self.h_bajo
        cap.fill(self.oscuridad)
        add = pygame.BLEND_ADD

        for wx, wy, tex in self._estaticas:
            sx = int(round((wx - offset_x) / e))
            sy = int(round((wy - offset_y) / e))
            tw, th = tex.get_size()
            if sx >= wb or sy >= hb or sx + tw <= 0 or sy + th <= 0:
                continue
            ax = max(0, -sx)
            ay = max(0, -sy)
            aw_clip = min(tw, wb - sx) - ax
            ah_clip = min(th, hb - sy) - ay
            if aw_clip > 0 and ah_clip > 0:
                cap.blit(tex, (sx + ax, sy + ay), area=(ax, ay, aw_clip, ah_clip), special_flags=add)

        if self._fx.size:
            t_ms = pygame.time.get_ticks()
            cx = offset_x + self.ancho * 0.5
            cy = offset_y + self.alto * 0.5
            vis = (np.abs(self._fx - cx) < self._fr * 1.12 + self.ancho * 0.5) & (np.abs(self._fy - cy) < self._fr * 1.12 + self.alto * 0.5)
            idx = np.nonzero(vis)[0]
            if idx.size:
                des = self._fdes[idx]
                var = self._fon[idx] * np.sin(t_ms * 0.0022 + des) * 0.035 + self._fpar[idx] * np.sin(t_ms * 0.017 + des * 2.0) * 0.02
                niv = np.clip(np.rint(var / PASO_NIVEL), -NIVEL_MAX, NIVEL_MAX).astype(np.int32) + NIVEL_MAX
                lista = idx.tolist()
                niveles = niv.tolist()
                lote_luces = []
                for j in range(len(lista)):
                    i = lista[j]
                    luz = self._luces[i]
                    if not luz.encendida:
                        continue
                    k = niveles[j]
                    tex = self._texs[i][k]
                    r = self._radios[i][k]
                    sx = int(round((float(self._fx[i]) - offset_x) / e)) - r
                    sy = int(round((float(self._fy[i]) - offset_y) / e)) - r
                    lote_luces.append((tex, (sx, sy), None, add))
                if lote_luces:
                    cap.blits(lote_luces, doreturn=False)

        if self.capa_alta is not None:
            if self.suavizado:
                pygame.transform.smoothscale(cap, (self.ancho, self.alto), self.capa_alta)
            else:
                pygame.transform.scale(cap, (self.ancho, self.alto), self.capa_alta)
            ventana.blit(self.capa_alta, (0, 0), special_flags=pygame.BLEND_MULT)
        else:
            ventana.blit(cap, (0, 0), special_flags=pygame.BLEND_MULT)