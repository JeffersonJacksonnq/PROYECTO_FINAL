import math
import numpy as np
import pygame
from src.luces import Luz

NIVELES = 6
BRILLO_MIN = 0.2


class SistemaParticulas:
    def __init__(self, por_fuente=8, semilla=None):
        self.por_fuente = max(5, min(12, int(por_fuente)))
        self.rng = np.random.default_rng(semilla)
        self._preparado = False
        self._n = 0
        self._luces = []
        self._sprites = []

    def preparar(self, luces_sueltas=None, entidades=None):
        luces = []
        px = []
        py = []
        vistos = set()
        if luces_sueltas:
            for it in luces_sueltas:
                if id(it) in vistos:
                    continue
                vistos.add(id(it))
                if isinstance(it, Luz) and it.radio > 0:
                    luces.append(it)
                    px.append(it.x)
                    py.append(it.y)
        if entidades:
            for ent in entidades:
                if id(ent) in vistos:
                    continue
                vistos.add(id(ent))
                luz = getattr(ent, "luz", None)
                if luz is not None and luz.radio > 0:
                    luces.append(luz)
                    px.append(ent.hitbox.centerx + luz.offset[0])
                    py.append(ent.hitbox.centery + luz.offset[1])

        n = len(luces)
        pf = self.por_fuente
        total = n * pf
        self._n = n
        self._luces = luces
        self._preparado = True
        if n == 0:
            return

        self._sx = np.array(px, dtype=np.float32)
        self._sy = np.array(py, dtype=np.float32)
        self._lim = np.array([l.radio * 0.85 for l in luces], dtype=np.float32)
        self._fuente_vis = np.ones(n, dtype=bool)
        self._src = np.repeat(np.arange(n, dtype=np.int32), pf)

        self._x = np.zeros(total, dtype=np.float32)
        self._y = np.zeros(total, dtype=np.float32)
        self._vx = np.zeros(total, dtype=np.float32)
        self._vy = np.zeros(total, dtype=np.float32)
        self._fase = np.zeros(total, dtype=np.float32)
        self._vida = np.zeros(total, dtype=np.float32)
        self._vmax = np.ones(total, dtype=np.float32)
        self._tam = np.zeros(total, dtype=np.int32)
        self._niv = np.zeros(total, dtype=np.int32)

        cache = {}
        self._sprites = []
        for luz in luces:
            base = tuple(min(255, int(c * 0.55 + 115)) for c in luz.color[:3])
            por_tam = []
            for lado in (2, 1):
                niveles = []
                for lvl in range(NIVELES):
                    clave = (base, lado, lvl)
                    s = cache.get(clave)
                    if s is None:
                        b = BRILLO_MIN + (1.0 - BRILLO_MIN) * lvl / (NIVELES - 1)
                        s = pygame.Surface((lado, lado)).convert()
                        s.fill((int(base[0] * b), int(base[1] * b), int(base[2] * b)))
                        cache[clave] = s
                    niveles.append(s)
                por_tam.append(niveles)
            self._sprites.append(por_tam)

        self._reaparecer(np.arange(total))
        self._vida[:] = self._vmax * self.rng.random(total) + 1.0
        self._paso(1.0)

    def _reaparecer(self, idx):
        k = idx.size
        s = self._src[idx]
        r = self.rng
        ang = r.random(k) * math.tau
        d = np.sqrt(r.random(k)) * (self._lim[s] * 0.882)
        self._x[idx] = self._sx[s] + np.cos(ang) * d
        self._y[idx] = self._sy[s] + np.sin(ang) * d
        self._vx[idx] = r.uniform(-0.14, 0.14, k)
        self._vy[idx] = r.uniform(-0.18, -0.04, k)
        self._fase[idx] = r.uniform(0.0, math.tau, k)
        vm = r.integers(140, 260, k).astype(np.float32)
        self._vmax[idx] = vm
        self._vida[idx] = vm
        self._tam[idx] = (r.random(k) < 0.3).astype(np.int32)

    def _paso(self, escala_dt):
        s = self._src
        self._vida -= escala_dt
        self._fase += 0.04 * escala_dt
        self._x += (self._vx + np.sin(self._fase) * 0.06) * escala_dt
        self._y += self._vy * escala_dt
        dist = np.hypot(self._x - self._sx[s], self._y - self._sy[s])
        lim = self._lim[s]
        muertos = np.nonzero((self._vida <= 0.0) | (dist >= lim))[0]
        if muertos.size:
            self._reaparecer(muertos)
            dist[muertos] = 0.0
        fb = np.clip(1.0 - dist / lim, 0.0, 1.0)
        prog = self._vida / self._vmax
        fade = np.minimum(1.0, np.minimum(prog * 4.0, (1.0 - prog) * 4.0))
        br = np.clip(fade * (0.45 + fb * 0.75), BRILLO_MIN, 1.0)
        self._niv[:] = np.rint((br - BRILLO_MIN) / (1.0 - BRILLO_MIN) * (NIVELES - 1))

    def actualizar_y_dibujar(self, ventana, offset_x, offset_y, dt=16.67, luces_sueltas=None, entidades=None):
        if not self._preparado:
            self.preparar(luces_sueltas, entidades)
        if self._n == 0:
            return

        escala_dt = max(0.1, min(3.0, dt / (1000.0 / 60.0)))
        self._paso(escala_dt)

        aw, ah = ventana.get_size()
        fvis = self._fuente_vis
        hay_vis = False
        for i in range(self._n):
            if not getattr(self._luces[i], "encendida", True):
                fvis[i] = False
                continue
            lim = self._lim[i] + 4.0
            sx_f = self._sx[i] - offset_x
            sy_f = self._sy[i] - offset_y
            ok = (-lim < sx_f < aw + lim) and (-lim < sy_f < ah + lim)
            fvis[i] = ok
            if ok:
                hay_vis = True

        if not hay_vis:
            return

        sx = self._x - offset_x
        sy = self._y - offset_y
        vis = fvis[self._src] & (sx > -4.0) & (sx < aw + 4.0) & (sy > -4.0) & (sy < ah + 4.0)
        idx = np.nonzero(vis)[0]
        if idx.size == 0:
            return

        xs = sx[idx].astype(np.int32).tolist()
        ys = sy[idx].astype(np.int32).tolist()
        ss = self._src[idx].tolist()
        ts = self._tam[idx].tolist()
        ls = self._niv[idx].tolist()
        sprites = self._sprites
        add = pygame.BLEND_ADD

        ventana.blits(
            [(sprites[s][t][l], (x, y), None, add) for x, y, s, t, l in zip(xs, ys, ss, ts, ls)],
            doreturn=False,
        )