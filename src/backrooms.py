import math
import os
import random
import sys
import numpy as np
import pygame

# Asegura rutas relativas si se ejecuta desde src/ o desde la raíz
_DIR_ACTUAL = os.path.dirname(os.path.abspath(__file__))
_DIR_RAIZ = os.path.dirname(_DIR_ACTUAL) if os.path.basename(_DIR_ACTUAL).lower() == "src" else _DIR_ACTUAL
for _ruta in (_DIR_ACTUAL, os.path.join(_DIR_RAIZ, "src"), _DIR_RAIZ):
    if os.path.isdir(_ruta) and _ruta not in sys.path:
        sys.path.insert(0, _ruta)

try:
    from src.logros import _desbloquear_en_disco
except Exception:
    try:
        from logros import _desbloquear_en_disco
    except Exception:
        def _desbloquear_en_disco(_logro_id, _slot_id=None):
            return False


# ══════════════════════════════════════════════════════════════════════
#  CONFIGURACIÓN DEL MOTOR RAYCASTING Y DEL NIVEL 0
# ══════════════════════════════════════════════════════════════════════
TEX_SIZE = 64               # Resolución de texturas (64x64)
CHUNK_TILES = 18            # 18x18 baldosas por chunk (6x6 macro-celdas de 3x3)
SUB_RES = 4                 # Sub-muestreo 4x4 por baldosa para lightmap suave
RADIO_CHUNKS_ACTIVOS = 2    # Mantiene cargados 5x5 chunks alrededor del jugador
CHUNK_ORIGEN = 500_000      # Coordenada inicial segura para caminar infinito

RENDER_W = 480              # Resolución interna del raycaster (16:10)
RENDER_H = 300
FOV_SCALE = 0.74            # Campo de visión (~73 grados)
MAX_DIST = 21.0             # Distancia máxima de visión antes de oscuridad total
MAX_PASOS_DDA = 28          # Suficiente para cubrir MAX_DIST=21 en diagonal

VEL_CAMINAR = 3.6           # Unidades (baldosas) por segundo
VEL_CORRER = 6.0
VEL_GIRO_TECLADO = 2.2
SENSIBILIDAD_MOUSE_X = 0.0024
SENSIBILIDAD_MOUSE_Y = 0.78
RADIO_JUGADOR = 0.26


# ══════════════════════════════════════════════════════════════════════
#  AUDIO AMBIENTAL (ZUMBIDO FLUORESCENTE TENUE, SIN PISADAS)
# ══════════════════════════════════════════════════════════════════════
def _sintetizar_zumbido_fluorescente():
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.pre_init(frequency=22050, size=-16, channels=2, buffer=512)
            pygame.mixer.init()
        freq, _, canales = pygame.mixer.get_init()

        dur = 2.0
        n = int(freq * dur)
        t = np.arange(n, dtype=np.float32) / freq
        hum = (
            np.sin(2 * np.pi * 60.0 * t) * 0.44
            + np.sin(2 * np.pi * 120.0 * t) * 0.36
            + np.sin(2 * np.pi * 180.0 * t) * 0.12
            + np.sin(2 * np.pi * 240.0 * t) * 0.08
        )
        hum *= 0.88 + 0.12 * np.sin(2 * np.pi * 0.5 * t)
        pcm = (np.clip(hum, -1.0, 1.0) * 32767 * 0.07).astype(np.int16)
        if canales >= 2:
            pcm = np.stack([pcm] * canales, axis=1)
        return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))
    except Exception as e:
        print("[BACKROOMS AUDIO WARN]", e)
        return None


# ══════════════════════════════════════════════════════════════════════
#  GENERADOR PROCEDURAL DE TEXTURAS Y SPRITES 3D (NUMPY)
# ══════════════════════════════════════════════════════════════════════
def _generar_texturas_y_sprites():
    """
    Construye todas las texturas en formato (TEX_SIZE, TEX_SIZE, 3) [y, x, rgb]
    y los sprites billboard en formato (H, W, 4) [y, x, rgba] para el motor 3D.
    """
    rng = np.random.default_rng(1989)
    S = TEX_SIZE

    # ── 1. Atlas de Paredes (0=vacío, 1=normal, 2=humedad, 3=enchufe, 4=puerta baño) ──
    wall_atlas = np.zeros((5, S, S, 3), dtype=np.float32)

    base_wall = np.zeros((S, S, 3), dtype=np.float32)
    base_wall[:, :, 0] = 208.0
    base_wall[:, :, 1] = 189.0
    base_wall[:, :, 2] = 104.0

    # Rayas verticales clásicas del papel mural del Nivel 0
    for x in range(0, S, 8):
        base_wall[:, x:x + 3, :] -= 10.0
        if x + 4 < S:
            base_wall[:, x + 4:x + 5, :] += 5.0

    base_wall += rng.normal(0.0, 3.0, (S, S, 1))

    # Moldura superior (techo) y guardapolvo inferior de madera oscura
    base_wall[0:4, :, :] = np.array([76.0, 68.0, 38.0])
    base_wall[4:6, :, :] = np.array([138.0, 124.0, 68.0])
    base_wall[S - 8:, :, :] = np.array([68.0, 56.0, 31.0])
    base_wall[S - 10:S - 8, :, :] = np.array([44.0, 36.0, 19.0])

    wall_atlas[1] = np.clip(base_wall, 0, 255)

    # Variante 2: Pared con mancha de humedad
    wall_humeda = base_wall.copy()
    ys, xs = np.ogrid[:S, :S]
    d_mancha = np.sqrt(((xs - S * 0.48) / 21.0) ** 2 + ((ys - S * 0.72) / 16.0) ** 2)
    mancha = np.clip(1.0 - d_mancha, 0.0, 1.0) ** 1.45
    wall_humeda -= mancha[:, :, None] * np.array([46.0, 42.0, 26.0])
    wall_atlas[2] = np.clip(wall_humeda, 0, 255)

    # Variante 3: Pared con placa de enchufe eléctrico
    wall_enchufe = base_wall.copy()
    wall_enchufe[42:52, 27:37, :] = np.array([178.0, 170.0, 134.0])
    wall_enchufe[42:43, 27:37, :] = np.array([95.0, 90.0, 70.0])
    wall_enchufe[51:52, 27:37, :] = np.array([95.0, 90.0, 70.0])
    wall_enchufe[42:52, 27:28, :] = np.array([95.0, 90.0, 70.0])
    wall_enchufe[42:52, 36:37, :] = np.array([95.0, 90.0, 70.0])
    wall_enchufe[45:47, 31:33, :] = np.array([34.0, 32.0, 26.0])
    wall_enchufe[49:50, 31:33, :] = np.array([34.0, 32.0, 26.0])
    wall_atlas[3] = np.clip(wall_enchufe, 0, 255)

    # Variante 4: Puerta del baño de regreso al casino (assets/baño.png)
    wall_puerta = base_wall.copy()
    cargada_puerta = False
    for ruta_bano in (
        os.path.join(_DIR_RAIZ, "assets", "baño.png"),
        os.path.join("assets", "baño.png"),
    ):
        if os.path.exists(ruta_bano):
            try:
                img_bano = pygame.image.load(ruta_bano).convert_alpha()
                w_p = int(round(S * 0.66))
                h_p = int(round(S * 0.90))
                x_p = (S - w_p) // 2
                y_p = S - h_p
                img_esc = pygame.transform.scale(img_bano, (w_p, h_p))
                rgb_p = np.transpose(pygame.surfarray.array3d(img_esc), (1, 0, 2)).astype(np.float32)
                alpha_p = (np.transpose(pygame.surfarray.array_alpha(img_esc), (1, 0)) / 255.0)[:, :, None]
                region = wall_puerta[y_p:y_p + h_p, x_p:x_p + w_p]
                wall_puerta[y_p:y_p + h_p, x_p:x_p + w_p] = rgb_p * alpha_p + region * (1.0 - alpha_p)
                cargada_puerta = True
                break
            except Exception:
                pass

    if not cargada_puerta:
        x0, x1 = int(S * 0.20), int(S * 0.80)
        y0 = int(S * 0.12)
        wall_puerta[y0:, x0:x1] = np.array([62.0, 44.0, 26.0])
        wall_puerta[y0 + 3:, x0 + 3:x1 - 3] = np.array([108.0, 76.0, 44.0])
        wall_puerta[S // 2:S // 2 + 3, x1 - 8:x1 - 5] = np.array([225.0, 195.0, 85.0])

    wall_atlas[4] = np.clip(wall_puerta, 0, 255)

    # ── 2. Atlas de Alfombras (4 variantes de baldosa de piso) ─────────
    floor_atlas = np.zeros((4, S, S, 3), dtype=np.float32)
    for v in range(4):
        fl = np.zeros((S, S, 3), dtype=np.float32)
        fl[:, :, 0] = 160.0
        fl[:, :, 1] = 146.0
        fl[:, :, 2] = 86.0

        grano = rng.normal(0.0, 6.0, (S, S, 1))
        tejido_x = (np.arange(S)[None, :] % 4 == 0).astype(np.float32)[:, :, None] * -3.5
        tejido_y = (np.arange(S)[:, None] % 4 == 0).astype(np.float32)[:, :, None] * -2.5
        fl = fl + grano + tejido_x + tejido_y

        if v == 1:
            fl[0, :, :] -= 10.0
            fl[:, 0, :] -= 10.0
        elif v == 2:
            d = np.sqrt(((xs - S * 0.5) / 22.0) ** 2 + ((ys - S * 0.5) / 19.0) ** 2)
            m = np.clip(1.0 - d, 0.0, 1.0) ** 1.6
            fl -= m[:, :, None] * np.array([32.0, 29.0, 19.0])
        elif v == 3:
            d = np.sqrt(((xs - S * 0.5) / 26.0) ** 2 + ((ys - S * 0.5) / 26.0) ** 2)
            m = np.clip(1.0 - d, 0.0, 1.0) ** 1.4
            fl += m[:, :, None] * np.array([10.0, 9.0, 5.0])

        floor_atlas[v] = np.clip(fl, 0, 255)

    # ── 3. Textura de Cielo Raso Acústico (paneles modulares) ──────────
    ceil_tex = np.zeros((S, S, 3), dtype=np.float32)
    ceil_tex[:, :, 0] = 152.0
    ceil_tex[:, :, 1] = 144.0
    ceil_tex[:, :, 2] = 102.0
    ceil_tex += rng.normal(0.0, 4.5, (S, S, 1))
    poros = rng.random((S, S)) < 0.09
    ceil_tex[poros] -= 22.0
    for borde in (0, 1, S // 2, S - 1):
        ceil_tex[borde, :, :] = np.array([82.0, 78.0, 56.0])
        ceil_tex[:, borde, :] = np.array([82.0, 78.0, 56.0])
    ceil_tex = np.clip(ceil_tex, 0, 255)

    # ── 4. Sprites 3D Billboard (convertidos a arrays RGBA NumPy) ─────
    def _surf_a_rgba(surf):
        rgb = pygame.surfarray.array3d(surf)
        alpha = pygame.surfarray.array_alpha(surf)
        rgba = np.dstack((rgb, alpha))
        return np.ascontiguousarray(np.transpose(rgba, (1, 0, 2)))

    sprites = {}

    # Escritorio con monitor CRT
    desk = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.rect(desk, (116, 84, 48), (4, 34, 56, 7), border_radius=2)
    pygame.draw.rect(desk, (144, 108, 64), (5, 34, 54, 3))
    pygame.draw.rect(desk, (84, 60, 34), (7, 41, 14, 22))
    pygame.draw.rect(desk, (84, 60, 34), (43, 41, 14, 22))
    pygame.draw.line(desk, (52, 36, 20), (7, 51), (21, 51), 2)
    pygame.draw.line(desk, (52, 36, 20), (43, 51), (57, 51), 2)
    pygame.draw.rect(desk, (182, 176, 154), (21, 16, 22, 16), border_radius=2)
    pygame.draw.rect(desk, (32, 42, 40), (23, 18, 18, 11))
    pygame.draw.rect(desk, (148, 142, 124), (26, 32, 12, 2))
    sprites["escritorio"] = _surf_a_rgba(desk)

    # Silla giratoria de oficina
    chair = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.rect(chair, (68, 72, 80), (21, 22, 22, 18), border_radius=4)
    pygame.draw.rect(chair, (42, 44, 50), (21, 22, 22, 18), 2, border_radius=4)
    pygame.draw.rect(chair, (58, 62, 68), (19, 41, 26, 6), border_radius=2)
    pygame.draw.line(chair, (44, 46, 50), (32, 47), (32, 59), 3)
    pygame.draw.line(chair, (44, 46, 50), (20, 60), (44, 60), 3)
    sprites["silla"] = _surf_a_rgba(chair)

    # Archivero metálico
    arch = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.rect(arch, (116, 120, 124), (16, 10, 32, 53), border_radius=2)
    pygame.draw.rect(arch, (72, 75, 78), (16, 10, 32, 53), 2, border_radius=2)
    for dy in (23, 36, 49):
        pygame.draw.line(arch, (74, 78, 82), (18, dy), (46, dy), 2)
        pygame.draw.rect(arch, (190, 195, 200), (28, dy + 4, 8, 3))
    sprites["archivero"] = _surf_a_rgba(arch)

    # Dispensador de agua
    cooler = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.rect(cooler, (196, 196, 190), (20, 28, 24, 35), border_radius=2)
    pygame.draw.rect(cooler, (124, 124, 118), (20, 28, 24, 35), 2, border_radius=2)
    pygame.draw.rect(cooler, (92, 165, 208), (22, 10, 20, 18), border_radius=5)
    pygame.draw.rect(cooler, (145, 210, 240), (25, 13, 6, 11), border_radius=2)
    pygame.draw.circle(cooler, (205, 55, 55), (28, 37), 2)
    pygame.draw.circle(cooler, (55, 120, 215), (36, 37), 2)
    sprites["dispensador"] = _surf_a_rgba(cooler)

    # Cono amarillo de piso mojado
    cono = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.polygon(cono, (224, 188, 42), [(32, 34), (44, 62), (20, 62)])
    pygame.draw.polygon(cono, (138, 112, 20), [(32, 34), (44, 62), (20, 62)], 2)
    pygame.draw.rect(cono, (36, 34, 28), (29, 47, 6, 7))
    sprites["cono"] = _surf_a_rgba(cono)

    # Hojas de papel tiradas en el piso
    papeles = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.polygon(papeles, (216, 212, 196), [(16, 58), (30, 56), (34, 61), (18, 63)])
    pygame.draw.polygon(papeles, (198, 194, 178), [(32, 59), (47, 57), (50, 62), (34, 63)])
    sprites["papeles"] = _surf_a_rgba(papeles)

    # Letrero colgante EXIT
    exit_sign = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.line(exit_sign, (60, 62, 58), (24, 0), (24, 8), 2)
    pygame.draw.line(exit_sign, (60, 62, 58), (40, 0), (40, 8), 2)
    pygame.draw.rect(exit_sign, (38, 44, 40), (14, 8, 36, 14), border_radius=2)
    pygame.draw.rect(exit_sign, (46, 195, 92), (16, 10, 32, 10), border_radius=1)
    pygame.draw.rect(exit_sign, (215, 255, 225), (19, 12, 4, 6))
    pygame.draw.rect(exit_sign, (215, 255, 225), (26, 12, 4, 6))
    pygame.draw.rect(exit_sign, (215, 255, 225), (33, 12, 3, 6))
    pygame.draw.rect(exit_sign, (215, 255, 225), (39, 12, 5, 6))
    sprites["exit"] = _surf_a_rgba(exit_sign)

    return {
        "walls": wall_atlas,
        "floors": floor_atlas,
        "ceiling": ceil_tex,
        "sprites": sprites,
    }


# ══════════════════════════════════════════════════════════════════════
#  GENERADOR INFINITO DE PASILLOS Y SALAS + ILUMINACIÓN OCLUIDA SUAVE
# ══════════════════════════════════════════════════════════════════════
class MundoBackrooms3D:
    """
    Genera chunks infinitos de 18x18 tiles con redes de pasillos cerrados,
    salas con pilares, mobiliario 3D, faroles fluorescentes en el techo
    y mapas de luz suavizados 4x4 por baldosa con oclusión en paredes.
    """

    def __init__(self, semilla):
        self.semilla = semilla if semilla is not None else random.randint(100_000, 999_999)
        self.chunks = {}
        self.ventana_actual = None

    def _rng_chunk(self, cx, cy):
        h = (
            (self.semilla * 0x9E3779B97F4A7C15)
            ^ (cx * 0xBF58476D1CE4E5B9)
            ^ (cy * 0x94D049BB133111EB)
        ) & 0xFFFFFFFFFFFFFFFF
        return np.random.default_rng(h)

    def _generar_chunk(self, cx, cy):
        rng = self._rng_chunk(cx, cy)
        N = CHUNK_TILES  # 18
        M = N // 3         # 6 macro-celdas por eje
        grid = np.ones((N, N), dtype=np.uint8)

        for my in range(M):
            for mx in range(M):
                grid[my * 3:my * 3 + 2, mx * 3:mx * 3 + 2] = 0

        # Laberinto de pasillos mediante DFS
        visitado = np.zeros((M, M), dtype=bool)
        pila = [(int(rng.integers(0, M)), int(rng.integers(0, M)))]
        visitado[pila[0][1], pila[0][0]] = True

        while pila:
            ux, uy = pila[-1]
            vecinos = []
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                vx, vy = ux + dx, uy + dy
                if 0 <= vx < M and 0 <= vy < M and not visitado[vy, vx]:
                    vecinos.append((vx, vy, dx, dy))
            if vecinos:
                vx, vy, dx, dy = vecinos[int(rng.integers(0, len(vecinos)))]
                visitado[vy, vx] = True
                if dx == 1:
                    grid[uy * 3:uy * 3 + 2, ux * 3 + 2] = 0
                elif dx == -1:
                    grid[uy * 3:uy * 3 + 2, vx * 3 + 2] = 0
                elif dy == 1:
                    grid[uy * 3 + 2, ux * 3:ux * 3 + 2] = 0
                elif dy == -1:
                    grid[vy * 3 + 2, ux * 3:ux * 3 + 2] = 0
                pila.append((vx, vy))
            else:
                pila.pop()

        # Bucles extra para intersecciones en T y en cruz
        for my in range(M):
            for mx in range(M):
                if mx + 1 < M and rng.random() < 0.25:
                    grid[my * 3:my * 3 + 2, mx * 3 + 2] = 0
                if my + 1 < M and rng.random() < 0.25:
                    grid[my * 3 + 2, mx * 3:mx * 3 + 2] = 0

        # Sala abierta con columna central en ~50% de los chunks
        if rng.random() < 0.50:
            rx = int(rng.integers(1, M - 2))
            ry = int(rng.integers(1, M - 2))
            tx0, ty0 = rx * 3, ry * 3
            grid[ty0:ty0 + 5, tx0:tx0 + 5] = 0
            grid[ty0 + 2, tx0 + 2] = 1

        # Enlaces fijos en bordes derecho e inferior para continuidad infinita
        for m_borde in (1, 4):
            tb = m_borde * 3
            grid[tb:tb + 2, N - 1] = 0
            grid[N - 1, tb:tb + 2] = 0

        # Cruce inicial despejado en el spawn y muro trasero para la puerta de salida
        if cx == CHUNK_ORIGEN and cy == CHUNK_ORIGEN:
            grid[9:11, 9:13] = 0
            grid[7:11, 9:11] = 0
            grid[11, 9:12] = 1

        var_pared = rng.choice([1, 1, 1, 1, 2, 3], size=(N, N)).astype(np.uint8)
        grid = np.where(grid > 0, var_pared, 0).astype(np.uint8)

        # Puerta del baño de regreso justo detrás del jugador al entrar
        if cx == CHUNK_ORIGEN and cy == CHUNK_ORIGEN:
            grid[11, 10] = 4

        # ── Faroles / tubos fluorescentes en el techo ─────────────────
        luces = []
        for my in range(M):
            for mx in range(M):
                es_spawn = (cx == CHUNK_ORIGEN and cy == CHUNK_ORIGEN and mx == 3 and my == 3)
                if not es_spawn:
                    if (mx + my) % 2 != 0:
                        continue
                    if rng.random() > 0.65:
                        continue

                tx = mx * 3
                ty = my * 3
                if np.any(grid[ty:ty + 2, tx:tx + 2] != 0):
                    continue

                lx = cx * N + tx + 0.5
                ly = cy * N + ty + 0.5
                parpadea = (not es_spawn) and bool(rng.random() < 0.06)

                luces.append({
                    "wx": lx,
                    "wy": ly,
                    "tx": tx,
                    "ty": ty,
                    "parpadea": parpadea,
                    "encendida": True,
                    "fase": float(rng.uniform(0.0, 6.28)),
                    "vel": float(rng.uniform(10.0, 19.0)),
                    "patch_data": None,
                })

        # ── Mobiliario y props 3D en el chunk ─────────────────────────
        props = []
        ocupado = (grid > 0).astype(np.uint8)
        if cx == CHUNK_ORIGEN and cy == CHUNK_ORIGEN:
            ocupado[8:12, 8:14] = 1

        for ty in range(1, N - 1):
            for tx in range(1, N - 1):
                if ocupado[ty, tx] != 0:
                    continue

                wx = cx * N + tx + 0.5
                wy = cy * N + ty + 0.5

                tiene_muro_cerca = (
                    grid[ty - 1, tx] > 0
                    or grid[ty + 1, tx] > 0
                    or grid[ty, tx - 1] > 0
                    or grid[ty, tx + 1] > 0
                )
                if tiene_muro_cerca:
                    r_m = rng.random()
                    if r_m < 0.045:
                        props.append({
                            "tipo": "escritorio",
                            "wx": wx,
                            "wy": wy,
                            "h_scale": 0.92,
                            "align": "floor",
                            "solido": True,
                            "radio": 0.34,
                        })
                        ocupado[ty, tx] = 1
                        continue
                    elif r_m < 0.085:
                        tipo = "archivero" if rng.random() < 0.6 else "dispensador"
                        props.append({
                            "tipo": tipo,
                            "wx": wx,
                            "wy": wy,
                            "h_scale": 0.95,
                            "align": "floor",
                            "solido": True,
                            "radio": 0.28,
                        })
                        ocupado[ty, tx] = 1
                        continue

                r_p = rng.random()
                if r_p < 0.016:
                    props.append({
                        "tipo": "cono",
                        "wx": wx,
                        "wy": wy,
                        "h_scale": 0.85,
                        "align": "floor",
                        "solido": True,
                        "radio": 0.20,
                    })
                    ocupado[ty, tx] = 1
                elif r_p < 0.036:
                    props.append({
                        "tipo": "papeles",
                        "wx": wx,
                        "wy": wy,
                        "h_scale": 0.85,
                        "align": "floor",
                        "solido": False,
                        "radio": 0.0,
                    })
                elif r_p < 0.044:
                    props.append({
                        "tipo": "exit",
                        "wx": wx,
                        "wy": wy,
                        "h_scale": 0.90,
                        "align": "ceiling",
                        "solido": False,
                        "radio": 0.0,
                        "emissive": True,
                    })

        datos = {
            "grid": grid,
            "luces": luces,
            "props": props,
            "luces_cacheadas": False,
        }
        self.chunks[(cx, cy)] = datos
        return datos

    def obtener_chunk(self, cx, cy):
        ch = self.chunks.get((cx, cy))
        if ch is None:
            ch = self._generar_chunk(cx, cy)
        return ch

    @staticmethod
    def _calcular_patch_luz_local(grid_54, tx, ty, radio=7.8):
        """
        Precalcula el parche compacto de oclusión (~66x66 sub-texels) de una luminaria
        en su vecindario 3x3 una sola vez para evitar cálculos de 216x216 repetidos.
        """
        N = CHUNK_TILES
        G = grid_54.shape[0]        # 54
        L = G * SUB_RES             # 216

        lx_local = N + tx + 0.5
        ly_local = N + ty + 0.5

        r_sub = int(math.ceil(radio * SUB_RES)) + 2
        cx_sub = int(lx_local * SUB_RES)
        cy_sub = int(ly_local * SUB_RES)

        x0 = max(0, cx_sub - r_sub)
        x1 = min(L, cx_sub + r_sub + 1)
        y0 = max(0, cy_sub - r_sub)
        y1 = min(L, cy_sub + r_sub + 1)

        inv_sub = 1.0 / SUB_RES
        ys = (np.arange(y0, y1, dtype=np.float32)[:, None] + 0.5) * inv_sub
        xs = (np.arange(x0, x1, dtype=np.float32)[None, :] + 0.5) * inv_sub

        dx = xs - lx_local
        dy = ys - ly_local
        dist = np.hypot(dx, dy)
        en_rango = dist < radio

        vis = en_rango.copy()
        for t in (0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.68, 0.76, 0.84, 0.90, 0.96):
            mx = np.clip((lx_local + dx * t).astype(np.int32), 0, G - 1)
            my = np.clip((ly_local + dy * t).astype(np.int32), 0, G - 1)
            vis &= (grid_54[my, mx] == 0)

        u = np.clip(1.0 - dist / radio, 0.0, 1.0)
        intensidad = (u * u * (3.0 - 2.0 * u)) * 1.18
        sub_patch = np.where(vis, intensidad, 0.0)

        for _ in range(2):
            pad = np.pad(sub_patch, 1, mode="edge")
            sub_patch = (
                pad[1:-1, 1:-1] * 4.0
                + (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:]) * 2.0
                + (pad[:-2, :-2] + pad[:-2, 2:] + pad[2:, :-2] + pad[2:, 2:])
            ) * (1.0 / 16.0)

        off_sx = x0 - N * SUB_RES
        off_sy = y0 - N * SUB_RES
        return np.ascontiguousarray(sub_patch, dtype=np.float32), off_sx, off_sy

    def _asegurar_luces_chunk(self, cx, cy):
        ch = self.obtener_chunk(cx, cy)
        if ch["luces_cacheadas"]:
            return
        N = CHUNK_TILES
        grid_54 = np.zeros((N * 3, N * 3), dtype=np.uint8)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                c_vec = self.obtener_chunk(cx + dx, cy + dy)
                grid_54[(dy + 1) * N:(dy + 2) * N, (dx + 1) * N:(dx + 2) * N] = c_vec["grid"]

        for luz in ch["luces"]:
            if luz["patch_data"] is None:
                luz["patch_data"] = self._calcular_patch_luz_local(grid_54, luz["tx"], luz["ty"], radio=7.8)
        ch["luces_cacheadas"] = True

    @staticmethod
    def _acumular_patch(lightmap, patch_data, ch_cx, ch_cy, cx_c, cy_c):
        patch, off_sx, off_sy = patch_data
        ph, pw = patch.shape
        L = lightmap.shape[0]
        base_x = (ch_cx - (cx_c - 1)) * CHUNK_TILES * SUB_RES + off_sx
        base_y = (ch_cy - (cy_c - 1)) * CHUNK_TILES * SUB_RES + off_sy

        dx0 = max(0, base_x)
        dy0 = max(0, base_y)
        dx1 = min(L, base_x + pw)
        dy1 = min(L, base_y + ph)
        if dx0 < dx1 and dy0 < dy1:
            px0 = dx0 - base_x
            py0 = dy0 - base_y
            lightmap[dy0:dy1, dx0:dx1] += patch[py0:py0 + (dy1 - dy0), px0:px0 + (dx1 - dx0)]

    def actualizar_ventana(self, px, py):
        cx_c = int(math.floor(px / CHUNK_TILES))
        cy_c = int(math.floor(py / CHUNK_TILES))

        for dy in range(-RADIO_CHUNKS_ACTIVOS, RADIO_CHUNKS_ACTIVOS + 1):
            for dx in range(-RADIO_CHUNKS_ACTIVOS, RADIO_CHUNKS_ACTIVOS + 1):
                self.obtener_chunk(cx_c + dx, cy_c + dy)

        lim = RADIO_CHUNKS_ACTIVOS + 2
        for k in list(self.chunks.keys()):
            if abs(k[0] - cx_c) > lim or abs(k[1] - cy_c) > lim:
                del self.chunks[k]

        if self.ventana_actual is not None and self.ventana_actual["centro"] == (cx_c, cy_c):
            return self.ventana_actual

        N = CHUNK_TILES
        G = N * 3          # 54
        L = G * SUB_RES    # 216
        origin_tx = (cx_c - 1) * N
        origin_ty = (cy_c - 1) * N

        grid_54 = np.zeros((G, G), dtype=np.uint8)
        lightmap_estatico = np.full((L, L), 0.14, dtype=np.float32)
        luces_vecinas = []
        luces_parpadeantes = []
        props_vecinos = []
        ceil_lamp_base = np.zeros((G, G), dtype=np.uint8)

        rng_dust = np.random.default_rng((cx_c * 928371) ^ (cy_c * 123791) ^ self.semilla)
        dust_list = []

        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                ch_cx = cx_c + dx
                ch_cy = cy_c + dy
                self._asegurar_luces_chunk(ch_cx, ch_cy)
                ch = self.obtener_chunk(ch_cx, ch_cy)

                gx = (dx + 1) * N
                gy = (dy + 1) * N
                grid_54[gy:gy + N, gx:gx + N] = ch["grid"]
                props_vecinos.extend(ch["props"])

                for luz in ch["luces"]:
                    idx_l = len(luces_vecinas)
                    luces_vecinas.append(luz)
                    tx_loc = gx + luz["tx"]
                    ty_loc = gy + luz["ty"]

                    if luz["parpadea"]:
                        luces_parpadeantes.append((luz, tx_loc, ty_loc, ch_cx, ch_cy))
                    else:
                        self._acumular_patch(lightmap_estatico, luz["patch_data"], ch_cx, ch_cy, cx_c, cy_c)
                        ceil_lamp_base[ty_loc, tx_loc] = 1

                    for _ in range(14):
                        ang = float(rng_dust.uniform(0.0, math.tau))
                        rad = float(math.sqrt(rng_dust.random()) * 1.15)
                        dust_list.append({
                            "luz_idx": idx_l,
                            "bx": luz["wx"] + math.cos(ang) * rad,
                            "by": luz["wy"] + math.sin(ang) * rad,
                            "bz": float(rng_dust.uniform(-0.44, 0.42)),
                            "fase": float(rng_dust.uniform(0.0, math.tau)),
                            "radio_orb": float(rng_dust.uniform(0.04, 0.14)),
                        })

        self.ventana_actual = {
            "centro": (cx_c, cy_c),
            "origin_tx": origin_tx,
            "origin_ty": origin_ty,
            "grid_54": grid_54,
            "lightmap_estatico": lightmap_estatico,
            "luces_vecinas": luces_vecinas,
            "luces_parpadeantes": luces_parpadeantes,
            "ceil_lamp_base": ceil_lamp_base,
            "props": props_vecinos,
            "dust": dust_list,
        }
        return self.ventana_actual


# ══════════════════════════════════════════════════════════════════════
#  RENDERIZADOR RAYCASTING 2.5D VECTORIZADO CON LUZ BILINEAL
# ══════════════════════════════════════════════════════════════════════
class MotorRaycasting3D:
    def __init__(self, width, height, atlas):
        self.W = width
        self.H = height
        self.walls = atlas["walls"]
        self.floors = atlas["floors"]
        self.ceiling = atlas["ceiling"]
        self.sprites = atlas["sprites"]

        # Buffer en layout nativo de Pygame (W, H, 3) para evitar np.transpose por frame
        self.frame_buf = np.zeros((width, height, 3), dtype=np.float32)
        self.surf_3d = pygame.Surface((width, height))
        self.z_buffer = np.zeros(width, dtype=np.float32)

        self.cam_x = 2.0 * np.arange(width, dtype=np.float32) / width - 1.0
        self.t_col = (np.arange(width, dtype=np.float32) / width)[:, None]
        self.ys_col = np.arange(height, dtype=np.int32)[None, :]
        self.ys_float = np.arange(height, dtype=np.float32)[None, :]

    @staticmethod
    def _muestrear_luz_bilineal(lightmap, wx, wy):
        """Interpolación bilineal continua sobre el lightmap para cero bordes cuadrados."""
        L = lightmap.shape[0]
        fx = np.clip(wx * SUB_RES - 0.5, 0.0, L - 1.001)
        fy = np.clip(wy * SUB_RES - 0.5, 0.0, L - 1.001)

        x0 = fx.astype(np.int32)
        y0 = fy.astype(np.int32)
        x1 = x0 + 1
        y1 = y0 + 1

        tx = fx - x0
        ty = fy - y0
        om_tx = 1.0 - tx
        om_ty = 1.0 - ty

        return (
            om_ty * (om_tx * lightmap[y0, x0] + tx * lightmap[y0, x1])
            + ty * (om_tx * lightmap[y1, x0] + tx * lightmap[y1, x1])
        )

    def renderizar(self, px, py, yaw, pitch_px, ventana_mundo, lightmap, ceil_lamp_grid, t_seg):
        W, H = self.W, self.H
        fb = self.frame_buf
        fb[:, :, 0] = 12.0
        fb[:, :, 1] = 11.0
        fb[:, :, 2] = 8.0

        origin_tx = ventana_mundo["origin_tx"]
        origin_ty = ventana_mundo["origin_ty"]
        grid_54 = ventana_mundo["grid_54"]
        G = grid_54.shape[0]  # 54

        lx = px - origin_tx
        ly = py - origin_ty

        dir_x = math.cos(yaw)
        dir_y = math.sin(yaw)
        plane_x = -dir_y * FOV_SCALE
        plane_y = dir_x * FOV_SCALE
        horizon = H * 0.5 + pitch_px

        # ── 1. FLOOR & CEILING CASTING VECTORIZADO ───────────────────
        ray_dir_x0 = dir_x - plane_x
        ray_dir_y0 = dir_y - plane_y
        ray_dir_x1 = dir_x + plane_x
        ray_dir_y1 = dir_y + plane_y

        p = np.abs(self.ys_float - horizon)
        row_dist = (0.5 * H) / np.maximum(p, 0.5)  # (1, H)

        filas_vis = (row_dist[0, :] < MAX_DIST) & (p[0, :] >= 0.5)
        idx_filas = np.nonzero(filas_vis)[0]

        if idx_filas.size > 0:
            rd_sub = row_dist[:, idx_filas]  # (1, R)
            is_floor_sub = self.ys_float[0, idx_filas] > horizon

            wx = lx + rd_sub * (ray_dir_x0 + self.t_col * (ray_dir_x1 - ray_dir_x0))
            wy = ly + rd_sub * (ray_dir_y0 + self.t_col * (ray_dir_y1 - ray_dir_y0))

            cell_x = np.floor(wx).astype(np.int32)
            cell_y = np.floor(wy).astype(np.int32)
            u = wx - cell_x
            v = wy - cell_y

            tx = (u * TEX_SIZE).astype(np.int32) & (TEX_SIZE - 1)
            ty = (v * TEX_SIZE).astype(np.int32) & (TEX_SIZE - 1)

            # Iluminación suave sin bordes cuadrados
            lum = self._muestrear_luz_bilineal(lightmap, wx, wy)

            fog = np.clip(1.0 - (rd_sub / MAX_DIST) ** 1.45, 0.03, 1.0)
            shade = np.clip(lum * fog, 0.03, 1.35)[:, :, None]

            # Filas de piso (alfombra)
            f_rows = idx_filas[is_floor_sub]
            if f_rows.size > 0:
                tx_f = tx[:, is_floor_sub]
                ty_f = ty[:, is_floor_sub]
                cx_f = cell_x[:, is_floor_sub]
                cy_f = cell_y[:, is_floor_sub]
                var_f = ((cx_f * 73856093) ^ (cy_f * 19349663)) & 3
                fb[:, f_rows] = self.floors[var_f, ty_f, tx_f] * shade[:, is_floor_sub]

            # Filas de techo (cielo raso + luminarias fluorescentes)
            c_rows = idx_filas[~is_floor_sub]
            if c_rows.size > 0:
                tx_c = tx[:, ~is_floor_sub]
                ty_c = ty[:, ~is_floor_sub]
                cx_c = np.clip(cell_x[:, ~is_floor_sub], 0, G - 1)
                cy_c = np.clip(cell_y[:, ~is_floor_sub], 0, G - 1)
                u_c = u[:, ~is_floor_sub]
                v_c = v[:, ~is_floor_sub]
                fog_c = np.broadcast_to(fog[:, ~is_floor_sub], u_c.shape)

                col_techo = self.ceiling[ty_c, tx_c] * shade[:, ~is_floor_sub]

                lamp_st = ceil_lamp_grid[cy_c, cx_c]
                en_caja = (lamp_st > 0) & (u_c > 0.14) & (u_c < 0.86) & (v_c > 0.28) & (v_c < 0.72)
                if np.any(en_caja):
                    # Dos tubos fluorescentes paralelos dentro del plafón metálico
                    en_tubos = (
                        en_caja
                        & (u_c > 0.19)
                        & (u_c < 0.81)
                        & (((v_c > 0.33) & (v_c < 0.46)) | ((v_c > 0.54) & (v_c < 0.67)))
                    )
                    en_carcasa = en_caja & (~en_tubos)

                    col_techo[en_carcasa] = np.array([68.0, 65.0, 48.0]) * fog_c[en_carcasa][:, None]

                    enc_mask = en_tubos & (lamp_st == 1)
                    apa_mask = en_tubos & (lamp_st == 2)
                    if np.any(enc_mask):
                        brillo_enc = np.clip(fog_c[enc_mask] * 1.18, 0.15, 1.0)[:, None]
                        col_techo[enc_mask] = np.array([255.0, 251.0, 222.0]) * brillo_enc
                    if np.any(apa_mask):
                        col_techo[apa_mask] = np.array([48.0, 50.0, 44.0]) * fog_c[apa_mask][:, None]

                fb[:, c_rows] = col_techo

        # ── 2. RAYCASTING DDA DE PAREDES (VECTORIZADO POR COLUMNAS) ───
        ray_dir_x = dir_x + plane_x * self.cam_x
        ray_dir_y = dir_y + plane_y * self.cam_x

        inv_rdx = np.where(np.abs(ray_dir_x) < 1e-8, 1e8, 1.0 / ray_dir_x)
        inv_rdy = np.where(np.abs(ray_dir_y) < 1e-8, 1e8, 1.0 / ray_dir_y)
        delta_dist_x = np.abs(inv_rdx)
        delta_dist_y = np.abs(inv_rdy)

        map_x = np.full(W, int(math.floor(lx)), dtype=np.int32)
        map_y = np.full(W, int(math.floor(ly)), dtype=np.int32)

        step_x = np.where(ray_dir_x < 0, -1, 1).astype(np.int32)
        step_y = np.where(ray_dir_y < 0, -1, 1).astype(np.int32)

        side_dist_x = np.where(
            ray_dir_x < 0, (lx - map_x) * delta_dist_x, (map_x + 1.0 - lx) * delta_dist_x
        )
        side_dist_y = np.where(
            ray_dir_y < 0, (ly - map_y) * delta_dist_y, (map_y + 1.0 - ly) * delta_dist_y
        )

        hit = np.zeros(W, dtype=bool)
        side = np.zeros(W, dtype=np.int32)
        wall_type = np.ones(W, dtype=np.uint8)

        for _ in range(MAX_PASOS_DDA):
            if np.all(hit):
                break
            active = ~hit
            go_x = active & (side_dist_x < side_dist_y)
            go_y = active & (~go_x)

            side_dist_x = np.where(go_x, side_dist_x + delta_dist_x, side_dist_x)
            map_x = np.where(go_x, map_x + step_x, map_x)
            side = np.where(go_x, 0, side)

            side_dist_y = np.where(go_y, side_dist_y + delta_dist_y, side_dist_y)
            map_y = np.where(go_y, map_y + step_y, map_y)
            side = np.where(go_y, 1, side)

            fuera = (map_x < 0) | (map_x >= G) | (map_y < 0) | (map_y >= G)
            mx_safe = np.clip(map_x, 0, G - 1)
            my_safe = np.clip(map_y, 0, G - 1)
            celda = grid_54[my_safe, mx_safe]

            nuevo_hit = active & ((celda > 0) | fuera)
            if np.any(nuevo_hit):
                hit |= nuevo_hit
                wall_type = np.where(nuevo_hit, np.where(celda > 0, celda, 1), wall_type)

        perp_dist = np.where(side == 0, side_dist_x - delta_dist_x, side_dist_y - delta_dist_y)
        perp_dist = np.maximum(perp_dist, 0.05)
        self.z_buffer[:] = perp_dist

        wall_x = np.where(side == 0, ly + perp_dist * ray_dir_y, lx + perp_dist * ray_dir_x)
        wall_x -= np.floor(wall_x)

        tex_x = (wall_x * TEX_SIZE).astype(np.int32) & (TEX_SIZE - 1)
        flip = ((side == 0) & (ray_dir_x > 0)) | ((side == 1) & (ray_dir_y < 0))
        tex_x = np.where(flip, (TEX_SIZE - 1) - tex_x, tex_x)

        hit_wx = np.where(
            side == 0,
            map_x + np.where(step_x < 0, 1.06, -0.06),
            lx + perp_dist * ray_dir_x,
        )
        hit_wy = np.where(
            side == 1,
            map_y + np.where(step_y < 0, 1.06, -0.06),
            ly + perp_dist * ray_dir_y,
        )
        wall_lum = self._muestrear_luz_bilineal(lightmap, hit_wx, hit_wy)

        side_shade = np.where(side == 0, 1.0, 0.82)
        wall_fog = np.clip(1.0 - (perp_dist / MAX_DIST) ** 1.45, 0.03, 1.0)
        col_shade = np.clip(wall_lum * side_shade * wall_fog, 0.03, 1.35)

        line_height = H / perp_dist
        draw_start = np.floor(horizon - line_height * 0.5).astype(np.int32)
        draw_end = np.ceil(horizon + line_height * 0.5).astype(np.int32)

        wall_mask = (self.ys_col >= draw_start[:, None]) & (self.ys_col < draw_end[:, None])
        v_frac = (self.ys_col - draw_start[:, None]) / np.maximum(line_height[:, None], 1.0)
        tex_y = np.clip((v_frac * TEX_SIZE).astype(np.int32), 0, TEX_SIZE - 1)

        wt_2d = np.broadcast_to(wall_type[:, None], (W, H))
        tx_2d = np.broadcast_to(tex_x[:, None], (W, H))
        wall_pixels = self.walls[wt_2d, tex_y, tx_2d] * col_shade[:, None, None]
        fb[wall_mask] = wall_pixels[wall_mask]

        # ── 3. BILLBOARD SPRITES 3D (MOBILIARIO Y LETREROS) ───────────
        inv_det = 1.0 / (plane_x * dir_y - dir_x * plane_y)
        vis_sprites = []

        for prop in ventana_mundo["props"]:
            dx = prop["wx"] - px
            dy = prop["wy"] - py
            trans_y = inv_det * (-plane_y * dx + plane_x * dy)
            if trans_y <= 0.14 or trans_y >= MAX_DIST:
                continue
            trans_x = inv_det * (dir_y * dx - dir_x * dy)
            if abs(trans_x) > trans_y * 1.45:
                continue
            vis_sprites.append((trans_y, trans_x, prop))

        vis_sprites.sort(key=lambda it: it[0], reverse=True)

        for trans_y, trans_x, prop in vis_sprites:
            spr_rgba = self.sprites[prop["tipo"]]
            sh, sw, _ = spr_rgba.shape

            screen_x = int((W * 0.5) * (1.0 + trans_x / trans_y))
            proj_h = (H / trans_y) * prop["h_scale"]
            spr_h = max(1, int(proj_h))
            spr_w = max(1, int(spr_h * (sw / float(sh))))

            if prop["align"] == "ceiling":
                y0 = int(horizon - (H / trans_y) * 0.5)
                y1 = y0 + spr_h
            else:
                y1 = int(horizon + (H / trans_y) * 0.5)
                y0 = y1 - spr_h

            x0 = screen_x - spr_w // 2
            x1 = x0 + spr_w

            cx0 = max(0, x0)
            cx1 = min(W, x1)
            cy0 = max(0, y0)
            cy1 = min(H, y1)
            if cx0 >= cx1 or cy0 >= cy1:
                continue

            cols = np.arange(cx0, cx1, dtype=np.int32)
            col_vis = trans_y < self.z_buffer[cols]
            if not np.any(col_vis):
                continue

            cols = cols[col_vis]
            rows = np.arange(cy0, cy1, dtype=np.int32)

            tx_s = np.clip(((cols - x0) * sw // max(1, spr_w)), 0, sw - 1)
            ty_s = np.clip(((rows - y0) * sh // max(1, spr_h)), 0, sh - 1)

            patch = spr_rgba[ty_s[None, :], tx_s[:, None]]
            alpha_mask = patch[:, :, 3] > 128
            if not np.any(alpha_mask):
                continue

            fog_s = max(0.03, 1.0 - (trans_y / MAX_DIST) ** 1.45)

            if prop.get("emissive", False):
                shade_s = max(0.35, fog_s * 1.15)
            else:
                lum_s = float(
                    self._muestrear_luz_bilineal(
                        lightmap,
                        np.array([prop["wx"] - origin_tx], dtype=np.float32),
                        np.array([prop["wy"] - origin_ty], dtype=np.float32),
                    )[0]
                )
                shade_s = min(1.35, max(0.03, lum_s * fog_s))

            rgb_patch = patch[:, :, :3].astype(np.float32) * shade_s
            destino = fb[cols[:, None], rows[None, :]]
            destino[alpha_mask] = rgb_patch[alpha_mask]
            fb[cols[:, None], rows[None, :]] = destino

        # ── 4. MOTAS DE POLVO EN 3D BAJO LOS FAROLES ACTIVOS ──────────
        luces_vecinas = ventana_mundo["luces_vecinas"]
        for mote in ventana_mundo["dust"]:
            luz = luces_vecinas[mote["luz_idx"]]
            if not luz["encendida"]:
                continue

            ang_m = t_seg * 1.1 + mote["fase"]
            mx = mote["bx"] + math.cos(ang_m) * mote["radio_orb"]
            my = mote["by"] + math.sin(ang_m * 0.85) * mote["radio_orb"]
            mz = mote["bz"] + math.sin(t_seg * 0.7 + mote["fase"] * 1.7) * 0.04

            dx = mx - px
            dy = my - py
            trans_y = inv_det * (-plane_y * dx + plane_x * dy)
            if trans_y <= 0.18 or trans_y >= 11.5:
                continue

            trans_x = inv_det * (dir_y * dx - dir_x * dy)
            sx = int((W * 0.5) * (1.0 + trans_x / trans_y))
            if sx < 0 or sx >= W or trans_y >= self.z_buffer[sx]:
                continue

            sy = int(horizon + mz * (H / trans_y))
            if sy < 0 or sy >= H:
                continue

            brillo = max(35.0, 215.0 * (1.0 - trans_y / 11.5))
            tam = 2 if trans_y < 3.4 else 1
            x_end = min(W, sx + tam)
            y_end = min(H, sy + tam)
            fb[sx:x_end, sy:y_end, 0] = np.minimum(255.0, fb[sx:x_end, sy:y_end, 0] + brillo)
            fb[sx:x_end, sy:y_end, 1] = np.minimum(255.0, fb[sx:x_end, sy:y_end, 1] + brillo * 0.96)
            fb[sx:x_end, sy:y_end, 2] = np.minimum(255.0, fb[sx:x_end, sy:y_end, 2] + brillo * 0.72)

        arr_u8 = np.clip(fb, 0, 255).astype(np.uint8)
        pygame.surfarray.blit_array(self.surf_3d, arr_u8)
        return self.surf_3d


# ══════════════════════════════════════════════════════════════════════
#  COLISIÓN DESLIZANTE (CÍRCULO CONTRA CUADRÍCULA Y MUEBLES)
# ══════════════════════════════════════════════════════════════════════
def _hay_colision(nx, ny, radio, ventana_mundo):
    origin_tx = ventana_mundo["origin_tx"]
    origin_ty = ventana_mundo["origin_ty"]
    grid_54 = ventana_mundo["grid_54"]
    G = grid_54.shape[0]

    lx = nx - origin_tx
    ly = ny - origin_ty

    min_tx = int(math.floor(lx - radio))
    max_tx = int(math.floor(lx + radio))
    min_ty = int(math.floor(ly - radio))
    max_ty = int(math.floor(ly + radio))

    for ty in range(min_ty, max_ty + 1):
        for tx in range(min_tx, max_tx + 1):
            if 0 <= tx < G and 0 <= ty < G:
                if grid_54[ty, tx] > 0:
                    return True

    for prop in ventana_mundo["props"]:
        if prop["solido"]:
            r_sum = radio + prop["radio"]
            dx = nx - prop["wx"]
            dy = ny - prop["wy"]
            if dx * dx + dy * dy < r_sum * r_sum:
                return True

    return False


# ══════════════════════════════════════════════════════════════════════
#  BUCLE PRINCIPAL EN PRIMERA PERSONA (BACKROOMS NIVEL 0)
# ══════════════════════════════════════════════════════════════════════
def iniciar_backrooms(ventana, semilla=None):
    """
    Inicia la exploración infinita en primera persona (Raycasting 2.5D)
    del Nivel 0 de los Backrooms en pantalla completa.
    """
    _desbloquear_en_disco("backrooms")

    era_fullscreen = bool(ventana.get_flags() & (pygame.FULLSCREEN | pygame.NOFRAME))
    tam_ventana_previo = ventana.get_size()
    if not era_fullscreen:
        ventana = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        if tam_ventana_previo[0] <= 0 or tam_ventana_previo[1] <= 0:
            tam_ventana_previo = (1024, 640)

    pygame.event.pump()
    reloj = pygame.time.Clock()

    atlas = _generar_texturas_y_sprites()
    mundo = MundoBackrooms3D(semilla=semilla)
    motor = MotorRaycasting3D(RENDER_W, RENDER_H, atlas)
    sonido_hum = _sintetizar_zumbido_fluorescente()

    px = float(CHUNK_ORIGEN * CHUNK_TILES + 10.5)
    py = float(CHUNK_ORIGEN * CHUNK_TILES + 10.5)
    yaw = -math.pi * 0.5
    pitch_px = 0.0

    # Coordenada de la puerta del baño ubicada justo detrás del punto de inicio
    puerta_salida_x = float(CHUNK_ORIGEN * CHUNK_TILES + 10.5)
    puerta_salida_y = float(CHUNK_ORIGEN * CHUNK_TILES + 11.0)

    mouse_capturado = True
    pygame.mouse.set_visible(False)
    pygame.event.set_grab(True)
    pygame.mouse.get_rel()

    canal_hum = None
    if sonido_hum is not None:
        canal_hum = sonido_hum.play(loops=-1)

    fuente_chica = pygame.font.SysFont(
        "JetBrains Mono,Ubuntu Mono,DejaVu Sans Mono,Consolas", 13, bold=False
    )
    fuente_prompt = pygame.font.SysFont(
        "JetBrains Mono,Ubuntu Mono,DejaVu Sans Mono,Consolas", 15, bold=True
    )

    estamina = 100.0
    cansado = False
    mostrar_debug = False
    fase_paso = 0.0
    t_seg = 0.0

    try:
        while True:
            dt = min(0.05, reloj.tick(60) / 1000.0)
            t_seg += dt

            dist_puerta = math.hypot(px - puerta_salida_x, py - puerta_salida_y)
            cerca_puerta_salida = dist_puerta <= 1.85

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return "salir"

                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return "salio"
                    elif event.key == pygame.K_x and cerca_puerta_salida:
                        return "salio"
                    elif event.key == pygame.K_F3:
                        mostrar_debug = not mostrar_debug
                    elif event.key == pygame.K_c:
                        pitch_px = 0.0
                    elif event.key == pygame.K_TAB:
                        mouse_capturado = not mouse_capturado
                        pygame.mouse.set_visible(not mouse_capturado)
                        pygame.event.set_grab(mouse_capturado)
                        pygame.mouse.get_rel()
                    elif event.key == pygame.K_F11:
                        es_full = bool(ventana.get_flags() & (pygame.FULLSCREEN | pygame.NOFRAME))
                        if es_full:
                            ventana = pygame.display.set_mode(tam_ventana_previo, pygame.RESIZABLE)
                        else:
                            tam_ventana_previo = ventana.get_size()
                            ventana = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)

                elif event.type == pygame.MOUSEBUTTONDOWN and not mouse_capturado:
                    mouse_capturado = True
                    pygame.mouse.set_visible(False)
                    pygame.event.set_grab(True)
                    pygame.mouse.get_rel()

            # ── Mirada con el mouse (amplio rango vertical arriba/abajo) ──
            max_pitch = RENDER_H * 1.15
            if mouse_capturado:
                rel_x, rel_y = pygame.mouse.get_rel()
                yaw += rel_x * SENSIBILIDAD_MOUSE_X
                pitch_px -= rel_y * SENSIBILIDAD_MOUSE_Y
                pitch_px = max(-max_pitch, min(max_pitch, pitch_px))

            # ── Movimiento WASD / Flechas ─────────────────────────────
            teclas = pygame.key.get_pressed()

            if teclas[pygame.K_LEFT]:
                yaw -= VEL_GIRO_TECLADO * dt
            if teclas[pygame.K_RIGHT]:
                yaw += VEL_GIRO_TECLADO * dt
            if teclas[pygame.K_PAGEUP]:
                pitch_px = min(max_pitch, pitch_px + 340.0 * dt)
            if teclas[pygame.K_PAGEDOWN]:
                pitch_px = max(-max_pitch, pitch_px - 340.0 * dt)

            fwd = 0.0
            strafe = 0.0
            if teclas[pygame.K_w] or teclas[pygame.K_UP]:
                fwd += 1.0
            if teclas[pygame.K_s] or teclas[pygame.K_DOWN]:
                fwd -= 1.0
            if teclas[pygame.K_d]:
                strafe += 1.0
            if teclas[pygame.K_a]:
                strafe -= 1.0

            se_mueve = (fwd != 0.0 or strafe != 0.0)
            quiere_correr = (
                (teclas[pygame.K_LSHIFT] or teclas[pygame.K_RSHIFT])
                and se_mueve
                and not cansado
            )

            if quiere_correr:
                vel = VEL_CORRER
                estamina = max(0.0, estamina - 28.0 * dt)
                if estamina <= 0.0:
                    cansado = True
            else:
                vel = VEL_CAMINAR
                estamina = min(100.0, estamina + 18.0 * dt)
                if estamina >= 30.0:
                    cansado = False

            ventana_mundo = mundo.actualizar_ventana(px, py)

            if se_mueve:
                norm = math.hypot(fwd, strafe)
                fwd /= norm
                strafe /= norm

                dir_x = math.cos(yaw)
                dir_y = math.sin(yaw)
                right_x = -dir_y
                right_y = dir_x

                vx = (dir_x * fwd + right_x * strafe) * vel * dt
                vy = (dir_y * fwd + right_y * strafe) * vel * dt

                if not _hay_colision(px + vx, py, RADIO_JUGADOR, ventana_mundo):
                    px += vx
                if not _hay_colision(px, py + vy, RADIO_JUGADOR, ventana_mundo):
                    py += vy

                freq_bob = 13.0 if quiere_correr else 9.0
                amp_bob = 6.5 if quiere_correr else 3.8
                fase_paso += dt * freq_bob
                bob_px = math.sin(fase_paso) * amp_bob
            else:
                fase_paso = 0.0
                bob_px = 0.0

            # ── Actualizar estado de las pocas luces parpadeantes ──────
            lightmap_actual = ventana_mundo["lightmap_estatico"]
            ceil_lamp_grid = ventana_mundo["ceil_lamp_base"]
            luces_parp = ventana_mundo["luces_parpadeantes"]

            if luces_parp:
                lightmap_actual = lightmap_actual.copy()
                ceil_lamp_grid = ceil_lamp_grid.copy()
                cx_c, cy_c = ventana_mundo["centro"]
                min_dist_parp = 9999.0

                for luz, tx_loc, ty_loc, ch_cx, ch_cy in luces_parp:
                    onda = (
                        math.sin(t_seg * luz["vel"] + luz["fase"])
                        + 0.55 * math.sin(t_seg * 37.0 + luz["fase"] * 1.7)
                        + 0.35 * math.cos(t_seg * 73.0)
                    )
                    enc = onda > -0.75
                    luz["encendida"] = enc

                    if 0 <= tx_loc < ceil_lamp_grid.shape[1] and 0 <= ty_loc < ceil_lamp_grid.shape[0]:
                        ceil_lamp_grid[ty_loc, tx_loc] = 1 if enc else 2

                    if enc:
                        MundoBackrooms3D._acumular_patch(
                            lightmap_actual, luz["patch_data"], ch_cx, ch_cy, cx_c, cy_c
                        )

                    d = math.hypot(luz["wx"] - px, luz["wy"] - py)
                    if d < min_dist_parp:
                        min_dist_parp = d

                if canal_hum is not None:
                    cercania = max(0.0, min(1.0, 1.0 - min_dist_parp / 9.0))
                    canal_hum.set_volume(0.32 + 0.68 * cercania)
            elif canal_hum is not None:
                canal_hum.set_volume(0.32)

            # ── Renderizado 3D Raycasting ─────────────────────────────
            surf_3d = motor.renderizar(
                px,
                py,
                yaw,
                pitch_px + bob_px,
                ventana_mundo,
                lightmap_actual,
                ceil_lamp_grid,
                t_seg,
            )

            w_pant, h_pant = ventana.get_size()
            if (w_pant, h_pant) == (RENDER_W, RENDER_H):
                ventana.blit(surf_3d, (0, 0))
            else:
                pygame.transform.scale(surf_3d, (w_pant, h_pant), ventana)

            # ── Punto central sutil y aviso al acercarse a la puerta ──
            cx_pant, cy_pant = w_pant // 2, h_pant // 2
            pygame.draw.rect(ventana, (220, 215, 185), (cx_pant - 1, cy_pant - 1, 2, 2))

            if cerca_puerta_salida:
                lbl_salir = fuente_prompt.render("[X] Salir por la puerta del baño", True, (255, 255, 255))
                caja_s = lbl_salir.get_rect(center=(cx_pant, cy_pant + 34)).inflate(22, 12)
                ventana.fill((14, 16, 22), caja_s)
                pygame.draw.rect(ventana, (245, 245, 245), caja_s, 1)
                ventana.blit(lbl_salir, lbl_salir.get_rect(center=caja_s.center))

            if mostrar_debug:
                rel_x = int(px - (CHUNK_ORIGEN * CHUNK_TILES + 10.5))
                rel_y = int(py - (CHUNK_ORIGEN * CHUNK_TILES + 10.5))
                fps = int(reloj.get_fps())
                info = (
                    f"FPS: {fps}  |  POS: ({rel_x:+d}, {rel_y:+d})  |  "
                    f"SEED: {mundo.semilla}  |  ESTAMINA: {int(estamina)}%"
                )
                lbl_info = fuente_chica.render(info, True, (195, 190, 155))
                ventana.blit(lbl_info, (20, h_pant - 44))

            estado_mouse = "TAB: Liberar mouse" if mouse_capturado else "Click: Capturar mouse"
            lbl_ayuda = fuente_chica.render(
                f"[WASD] Mover  [Mouse] Mirar  [SHIFT] Correr  [{estado_mouse}]  [X en puerta] Salir  [F3] Info",
                True,
                (165, 160, 132),
            )
            ventana.blit(lbl_ayuda, (20, h_pant - 24))

            pygame.display.flip()

    finally:
        pygame.event.set_grab(False)
        pygame.mouse.set_visible(True)
        if canal_hum is not None:
            canal_hum.stop()
        if not era_fullscreen:
            pygame.display.set_mode(tam_ventana_previo, pygame.RESIZABLE)


if __name__ == "__main__":
    pygame.init()
    pantalla = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    pygame.display.set_caption("Backrooms - Nivel 0 (Raycasting 3D)")
    iniciar_backrooms(pantalla)
    pygame.quit()