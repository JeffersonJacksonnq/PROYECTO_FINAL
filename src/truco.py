import math
import os
import random
import pygame


# =====================================================================
# PALETA ARTESANAL EN MADERA Y HERENCIA ARGENTINA (SIN ESTILO CASINO)
# =====================================================================
MADERA = {
    "habitacion": (26, 16, 10),
    "nogal_oscuro": (44, 25, 14),
    "nogal": (66, 39, 22),
    "roble_claro": (134, 84, 46),
    "roble_medio": (108, 64, 34),
    "caoba": (86, 44, 26),
    "ranura": (52, 30, 17),
    "bronce": (198, 156, 88),
    "bronce_suave": (146, 112, 62),
    "bronce_brillo": (235, 198, 126),
    "crema": (246, 238, 222),
    "crema_suave": (212, 198, 174),
    "mate_verde": (48, 116, 70),
    "mate_hover": (62, 142, 86),
    "mate_texto": (146, 228, 166),
    "vino_rojo": (138, 46, 42),
    "vino_hover": (168, 58, 52),
    "vino_texto": (245, 142, 134),
    "celeste_arg": (116, 172, 223),
    "sol_arg": (246, 180, 14),
    "sombra": (18, 10, 5),
}

_CACHE_DORSOS_ARG = {}
_CACHE_TEXTURAS_MADERA = {}
_CACHE_RANURAS = {}


def _cargar_fuente(tamano, bold=True, serif=False):
    familia = (
        "Georgia,Palatino,DejaVu Serif,Liberation Serif,Times New Roman"
        if serif
        else "Inter,Ubuntu,DejaVu Sans,Liberation Sans,Helvetica Neue,Arial"
    )
    return pygame.font.SysFont(familia, max(8, int(tamano)), bold=bold)


class GestorTextosFlotantes:
    """Textos flotantes cálidos para avisos de puntos en el anotador."""

    def __init__(self):
        self.items = []
        self._tamano_actual = 15
        self.fuente = _cargar_fuente(15, bold=True, serif=False)

    def set_tamano(self, tamano):
        tamano = max(10, int(tamano))
        if tamano != self._tamano_actual:
            self._tamano_actual = tamano
            self.fuente = _cargar_fuente(tamano, bold=True, serif=False)

    def agregar(self, texto, x, y, color=None):
        self.items.append({
            "texto": texto,
            "x": float(x),
            "y": float(y),
            "color": color or MADERA["bronce_brillo"],
            "t0": pygame.time.get_ticks(),
            "dur": 1300,
        })

    def draw(self, surface, px_fn, py_fn, ps_fn):
        ahora = pygame.time.get_ticks()
        activos = []
        off_sombra_x = max(1, ps_fn(1))
        off_sombra_y = max(1, ps_fn(2))

        for it in self.items:
            dt = ahora - it["t0"]
            if dt >= it["dur"]:
                continue
            t = dt / float(it["dur"])
            ease = 1.0 - (1.0 - t) ** 3
            alfa = int(255 * (1.0 - t * t))
            cx = px_fn(it["x"])
            cy = py_fn(it["y"] - 28.0 * ease)

            sombra = self.fuente.render(it["texto"], True, MADERA["sombra"])
            lbl = self.fuente.render(it["texto"], True, it["color"])
            sombra.set_alpha(alfa)
            lbl.set_alpha(alfa)

            rect = lbl.get_rect(center=(cx, cy))
            surface.blit(sombra, rect.move(off_sombra_x, off_sombra_y).topleft)
            surface.blit(lbl, rect.topleft)
            activos.append(it)
        self.items = activos


def _obtener_textura_tablero(ancho, alto):
    """Genera una textura procedural de tablones de madera a resolución nativa."""
    ancho = max(16, int(ancho))
    alto = max(16, int(alto))
    clave = (ancho, alto)
    if clave in _CACHE_TEXTURAS_MADERA:
        return _CACHE_TEXTURAS_MADERA[clave]

    surf = pygame.Surface((ancho, alto)).convert()
    surf.fill(MADERA["roble_medio"])

    rng = random.Random(1810)
    num_tablones = 7
    alto_tablon = alto / float(num_tablones)
    paso_x = max(8, ancho // 64)

    for idx in range(num_tablones):
        y0 = int(round(idx * alto_tablon))
        y1 = int(round((idx + 1) * alto_tablon))
        h_t = max(1, y1 - y0)

        delta = rng.randint(-10, 12)
        base_r = max(40, min(180, MADERA["roble_medio"][0] + delta))
        base_g = max(25, min(130, MADERA["roble_medio"][1] + int(delta * 0.65)))
        base_b = max(12, min(80, MADERA["roble_medio"][2] + int(delta * 0.4)))
        pygame.draw.rect(surf, (base_r, base_g, base_b), (0, y0, ancho, h_t))

        fase = rng.uniform(0, math.tau)
        freq = rng.uniform(0.008, 0.016) * (750.0 / max(200.0, float(ancho)))
        amp = rng.uniform(1.8, 3.8) * (alto / 550.0)
        for v in range(6):
            vy_base = y0 + int((v + 0.5) * (h_t / 6.0))
            tono_v = rng.choice([-9, -6, 6, 9])
            col_v = (
                max(25, min(195, base_r + tono_v)),
                max(15, min(145, base_g + int(tono_v * 0.65))),
                max(8, min(95, base_b + int(tono_v * 0.4))),
            )
            puntos = []
            for x in range(0, ancho + paso_x, paso_x):
                oy = math.sin(x * freq + fase + v * 0.9) * amp
                puntos.append((x, int(vy_base + oy)))
            if len(puntos) >= 2:
                pygame.draw.lines(surf, col_v, False, puntos, max(1, ancho // 760))

        if idx > 0:
            grosor_junta = max(2, alto // 280)
            pygame.draw.line(surf, (48, 27, 14), (0, y0), (ancho, y0), grosor_junta)
            pygame.draw.line(surf, (152, 98, 56), (0, y0 + grosor_junta), (ancho, y0 + grosor_junta), 1)

    vineta = pygame.Surface((ancho, alto), pygame.SRCALPHA)
    cx, cy = ancho * 0.5, alto * 0.48
    max_d = math.hypot(cx, cy)
    pasos = 18
    for i in range(pasos, 0, -1):
        frac = i / float(pasos)
        alfa = int((frac ** 2.2) * 88)
        rx = int(cx * (1.08 - 0.35 * (1.0 - frac)))
        ry = int(cy * (1.08 - 0.35 * (1.0 - frac)))
        rect_v = pygame.Rect(0, 0, rx * 2, ry * 2)
        rect_v.center = (int(cx), int(cy))
        pygame.draw.ellipse(vineta, (18, 9, 4, alfa), rect_v, width=max(8, int(max_d / pasos)))

    surf.blit(vineta, (0, 0))
    if len(_CACHE_TEXTURAS_MADERA) > 6:
        _CACHE_TEXTURAS_MADERA.clear()
    _CACHE_TEXTURAS_MADERA[clave] = surf
    return surf


def _obtener_dorso_argentina(ancho, alto):
    """Renderiza y cachea el dorso de carta con la bandera argentina a resolución nativa."""
    ancho = max(8, int(ancho))
    alto = max(8, int(alto))
    clave = (ancho, alto)
    if clave in _CACHE_DORSOS_ARG:
        return _CACHE_DORSOS_ARG[clave]

    surf = pygame.Surface((ancho, alto), pygame.SRCALPHA)
    radio = max(4, min(14, ancho // 9))

    pygame.draw.rect(surf, MADERA["crema"], (0, 0, ancho, alto), border_radius=radio)

    margen = max(3, min(8, ancho // 14))
    inner = pygame.Rect(margen, margen, ancho - margen * 2, alto - margen * 2)

    if inner.width > 4 and inner.height > 6:
        bandera = pygame.Surface(inner.size, pygame.SRCALPHA)
        bw, bh = inner.size
        h_franja = bh / 3.0

        pygame.draw.rect(bandera, MADERA["celeste_arg"], (0, 0, bw, int(math.ceil(h_franja))))
        pygame.draw.rect(bandera, (250, 250, 252), (0, int(h_franja), bw, int(math.ceil(h_franja))))
        pygame.draw.rect(bandera, MADERA["celeste_arg"], (0, int(h_franja * 2), bw, bh - int(h_franja * 2)))

        pygame.draw.line(bandera, (94, 146, 196), (0, int(h_franja)), (bw, int(h_franja)), 1)
        pygame.draw.line(bandera, (94, 146, 196), (0, int(h_franja * 2)), (bw, int(h_franja * 2)), 1)

        cx, cy = bw // 2, bh // 2
        r_sol = max(3, int(min(bw, bh) * 0.13))
        r_rayo_largo = max(r_sol + 2, int(r_sol * 1.95))
        r_rayo_corto = max(r_sol + 1, int(r_sol * 1.55))

        for i in range(16):
            ang = (i * math.tau) / 16.0
            r_ext = r_rayo_largo if i % 2 == 0 else r_rayo_corto
            x1 = cx + math.cos(ang) * (r_sol * 0.85)
            y1 = cy + math.sin(ang) * (r_sol * 0.85)
            x2 = cx + math.cos(ang) * r_ext
            y2 = cy + math.sin(ang) * r_ext
            pygame.draw.line(bandera, (206, 138, 12), (x1, y1), (x2, y2), max(1, ancho // 36))

        pygame.draw.circle(bandera, MADERA["sol_arg"], (cx, cy), r_sol)
        pygame.draw.circle(bandera, (196, 128, 10), (cx, cy), r_sol, 1)

        mask = pygame.Surface(inner.size, pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=max(2, radio - 2))
        bandera.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(bandera, inner.topleft)

        pygame.draw.rect(surf, MADERA["bronce"], inner, 1, border_radius=max(2, radio - 2))

    pygame.draw.rect(surf, MADERA["nogal_oscuro"], (0, 0, ancho, alto), 1, border_radius=radio)

    if len(_CACHE_DORSOS_ARG) > 32:
        _CACHE_DORSOS_ARG.clear()
    _CACHE_DORSOS_ARG[clave] = surf
    return surf


def _obtener_ranura_madera(ancho, alto):
    """Ranura hundida de madera oscura para apoyar las cartas de cada baza."""
    ancho = max(12, int(ancho))
    alto = max(12, int(alto))
    clave = (ancho, alto)
    if clave in _CACHE_RANURAS:
        return _CACHE_RANURAS[clave]

    radio = max(6, int(ancho * 0.11))
    surf = pygame.Surface((ancho, alto), pygame.SRCALPHA)
    pygame.draw.rect(surf, (38, 21, 11, 185), (0, 0, ancho, alto), border_radius=radio)
    pygame.draw.rect(surf, (24, 13, 6, 210), (1, 1, ancho - 2, alto - 2), 2, border_radius=radio)
    pygame.draw.rect(surf, (158, 118, 66, 135), (0, 0, ancho, alto), 1, border_radius=radio)

    cx, cy = ancho // 2, alto // 2
    rx = max(4, int(ancho * 0.075))
    ry = max(5, int(alto * 0.062))
    rombo = [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]
    pygame.draw.polygon(surf, (158, 118, 66, 95), rombo, 1)

    if len(_CACHE_RANURAS) > 12:
        _CACHE_RANURAS.clear()
    _CACHE_RANURAS[clave] = surf
    return surf


def _dibujar_panel_tallado(surface, rect, ps_fn, titulo=None, fuente_tit=None, activo=False):
    """Panel empotrado de madera noble con moldura de bronce."""
    radio = max(6, ps_fn(10))
    sombra = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(sombra, (14, 7, 3, 135), sombra.get_rect(), border_radius=radio)
    surface.blit(sombra, rect.move(ps_fn(3), ps_fn(4)).topleft)

    fondo = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(fondo, (48, 27, 15, 215), fondo.get_rect(), border_radius=radio)
    surface.blit(fondo, rect.topleft)

    borde = MADERA["bronce_brillo"] if activo else MADERA["bronce_suave"]
    grosor = max(1, ps_fn(2)) if activo else 1
    pygame.draw.rect(surface, borde, rect, grosor, border_radius=radio)
    pygame.draw.rect(surface, (28, 15, 8), rect.inflate(-ps_fn(4), -ps_fn(4)), 1, border_radius=max(4, radio - 2))

    if titulo and fuente_tit:
        lbl = fuente_tit.render(titulo, True, borde)
        pad = ps_fn(10)
        etiqueta_r = pygame.Rect(
            rect.x + ps_fn(14),
            rect.y - lbl.get_height() // 2,
            lbl.get_width() + pad * 2,
            lbl.get_height() + ps_fn(4),
        )
        pygame.draw.rect(surface, MADERA["nogal_oscuro"], etiqueta_r, border_radius=max(4, ps_fn(5)))
        pygame.draw.rect(surface, borde, etiqueta_r, 1, border_radius=max(4, ps_fn(5)))
        surface.blit(lbl, lbl.get_rect(center=etiqueta_r.center))


def _dibujar_boton_madera(surface, rect, texto, fuente, pos_mouse, ps_fn, estilo="normal", icono=None):
    """Botón tallado en madera / cuero con bisel superior y sombra."""
    hover = rect.collidepoint(pos_mouse)
    radio = max(5, ps_fn(8))

    if estilo == "verde":
        bg = MADERA["mate_hover"] if hover else MADERA["mate_verde"]
        borde = MADERA["mate_texto"] if hover else MADERA["bronce"]
        col_txt = MADERA["crema"]
    elif estilo == "rojo":
        bg = MADERA["vino_hover"] if hover else MADERA["vino_rojo"]
        borde = MADERA["vino_texto"] if hover else MADERA["bronce_suave"]
        col_txt = MADERA["crema"]
    else:
        bg = (114, 66, 36) if hover else MADERA["caoba"]
        borde = MADERA["bronce_brillo"] if hover else MADERA["bronce"]
        col_txt = MADERA["bronce_brillo"] if hover else MADERA["crema"]

    r_draw = rect.move(0, -max(1, ps_fn(1))) if hover else rect

    sombra = pygame.Surface(r_draw.size, pygame.SRCALPHA)
    pygame.draw.rect(sombra, (12, 6, 2, 165), sombra.get_rect(), border_radius=radio)
    surface.blit(sombra, r_draw.move(ps_fn(2), ps_fn(3)).topleft)

    pygame.draw.rect(surface, bg, r_draw, border_radius=radio)

    brillo = pygame.Surface((max(2, r_draw.width - ps_fn(6)), max(2, r_draw.height // 3)), pygame.SRCALPHA)
    pygame.draw.rect(brillo, (255, 240, 210, 28 if hover else 18), brillo.get_rect(), border_radius=max(3, radio - 2))
    surface.blit(brillo, (r_draw.x + ps_fn(3), r_draw.y + ps_fn(2)))

    pygame.draw.rect(surface, borde, r_draw, max(1, ps_fn(2)) if hover else 1, border_radius=radio)

    if icono == "fullscreen":
        cx, cy = r_draw.center
        bw = max(8, ps_fn(12))
        bh = max(7, ps_fn(10))
        pygame.draw.rect(surface, col_txt, (cx - bw // 2, cy - bh // 2, bw, bh), max(1, ps_fn(2)), border_radius=2)
    elif texto:
        lbl = fuente.render(texto, True, col_txt)
        surface.blit(lbl, lbl.get_rect(center=r_draw.center))


def _dibujar_fosforos(surface, x, y, puntos, color_cabeza, ps_fn):
    """Dibuja los clásicos fósforos del Truco agrupados de a 5 (cuadrado + diagonal)."""
    grupos = (puntos + 4) // 5
    if grupos <= 0:
        return

    lado = max(8, ps_fn(13))
    sep = max(12, ps_fn(19))
    grosor_palo = max(1, ps_fn(2))
    radio_cab = max(2, ps_fn(2))
    palo_col = (232, 206, 162)

    for g in range(grupos):
        gx = x + g * sep
        gy = y
        rest = min(5, puntos - g * 5)

        segmentos = [
            ((gx, gy), (gx + lado, gy)),
            ((gx + lado, gy), (gx + lado, gy + lado)),
            ((gx + lado, gy + lado), (gx, gy + lado)),
            ((gx, gy + lado), (gx, gy)),
            ((gx, gy), (gx + lado, gy + lado)),
        ]
        for idx_s in range(rest):
            p1, p2 = segmentos[idx_s]
            pygame.draw.line(surface, palo_col, p1, p2, grosor_palo)
            pygame.draw.circle(surface, color_cabeza, p1, radio_cab)


# =====================================================================
# MODELO DE CARTAS ESPAÑOLAS DEL TRUCO
# =====================================================================
class CartaTruco:
    PALOS = ("espadas", "bastos", "oros", "copas")
    VALORES_VALIDOS = (1, 2, 3, 4, 5, 6, 7, 10, 11, 12)

    JERARQUIA = {
        (1, "espadas"): 14,
        (1, "bastos"): 13,
        (7, "espadas"): 12,
        (7, "oros"): 11,
        (3, "espadas"): 10, (3, "bastos"): 10, (3, "oros"): 10, (3, "copas"): 10,
        (2, "espadas"): 9,  (2, "bastos"): 9,  (2, "oros"): 9,  (2, "copas"): 9,
        (1, "oros"): 8,     (1, "copas"): 8,
        (12, "espadas"): 7, (12, "bastos"): 7, (12, "oros"): 7, (12, "copas"): 7,
        (11, "espadas"): 6, (11, "bastos"): 6, (11, "oros"): 6, (11, "copas"): 6,
        (10, "espadas"): 5, (10, "bastos"): 5, (10, "oros"): 5, (10, "copas"): 5,
        (7, "bastos"): 4,   (7, "copas"): 4,
        (6, "espadas"): 3,  (6, "bastos"): 3,  (6, "oros"): 3,  (6, "copas"): 3,
        (5, "espadas"): 2,  (5, "bastos"): 2,  (5, "oros"): 2,  (5, "copas"): 2,
        (4, "espadas"): 1,  (4, "bastos"): 1,  (4, "oros"): 1,  (4, "copas"): 1,
    }

    def __init__(self, valor, palo):
        self.valor = valor
        self.palo = palo
        self.nombre_archivo = f"{valor:02d}-{palo}.png"
        self.poder = self.JERARQUIA[(valor, palo)]
        self.puntos_envido = 0 if valor >= 10 else valor

    def __repr__(self):
        return f"{self.valor} de {self.palo}"


# =====================================================================
# MINIJUEGO TRUCO — RENDERIZADO NATIVO HD Y ANIMACIONES FLUIDAS
# =====================================================================
class MinijuegoTruco:
    def __init__(
        self,
        ancho_pantalla=800,
        alto_pantalla=600,
        carpeta_cartas=None,
        puntos_objetivo=15,
        volumen_sfx=0.85,
        nombre_rival="Argentino",
    ):
        self.activo = False
        self.ancho_base = int(ancho_pantalla)
        self.alto_base = int(alto_pantalla)
        self.ancho_pantalla = self.ancho_base
        self.alto_pantalla = self.alto_base
        self.puntos_objetivo = puntos_objetivo
        self.nombre_rival = nombre_rival
        self.con_flor = True
        self.volumen_sfx = max(0.0, min(1.0, float(volumen_sfx)))
        self.flotantes = GestorTextosFlotantes()

        # Parámetros de escala nativa (evita reescalar un bitmap de 800x600)
        self._render_scale = 1.0
        self._render_offset = (0, 0)
        self._ultimo_surface_size = (self.ancho_base, self.alto_base)
        self._cache_scale = -1.0

        # Mesa de madera en espacio lógico (800x600)
        self.ancho = 768
        self.alto = 568
        self.rect_ventana = pygame.Rect(
            (self.ancho_base - self.ancho) // 2,
            (self.alto_base - self.alto) // 2,
            self.ancho,
            self.alto,
        )

        # Sprites originales sin pérdida + cachés escalados al tamaño actual
        self.raw_sprites = {}
        self.sprites_mano = {}
        self.sprites_mesa = {}
        self.pngs_cargados = self._cargar_sprites_cartas(carpeta_cartas)

        # Tipografías iniciales (se regeneran en resolución nativa al escalar)
        self._actualizar_recursos_escala(1.0)

        # Cargar efectos de sonido de cartas
        self.sonidos = self._cargar_sonidos()

        # Áreas de interacción en espacio lógico
        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        self.btn_cerrar = pygame.Rect(vx + self.ancho - 42, vy + 14, 28, 28)
        self.btn_fullscreen = pygame.Rect(vx + self.ancho - 76, vy + 14, 28, 28)
        self.rects_mano_jugador = []
        self.botones_activos = []
        self.rects_reglas_flor = []
        self.carta_hover_idx = -1
        self.hover_anim = [0.0, 0.0, 0.0]
        self._ultimo_tick_frame = pygame.time.get_ticks()

        # Estados de animación fluida
        self.anim_cartas = []
        self.pendiente_resolver_baza = False
        self.resolver_baza_en = 0
        self.anim_shuffle = None
        self.bot_pensando_hasta = 0

        self.preparar_nueva_partida()

    # --- ESCALA NATIVA DE RECURSOS Y CONVERSIÓN DE COORDENADAS ---
    def _actualizar_recursos_escala(self, scale):
        if abs(scale - self._cache_scale) < 0.002:
            return
        self._cache_scale = scale

        self.font_titulo = _cargar_fuente(round(21 * scale), bold=True, serif=True)
        self.font_sub = _cargar_fuente(round(12 * scale), bold=True, serif=False)
        self.font_texto = _cargar_fuente(round(14 * scale), bold=True, serif=False)
        self.font_btn = _cargar_fuente(round(13 * scale), bold=True, serif=False)
        self.font_globo = _cargar_fuente(round(14 * scale), bold=True, serif=False)
        self.font_carta_fb = _cargar_fuente(round(18 * scale), bold=True, serif=True)
        self.flotantes.set_tamano(round(15 * scale))

        if self.raw_sprites:
            w_mano = max(16, int(round(82 * scale)))
            h_mano = max(24, int(round(122 * scale)))
            w_mesa = max(14, int(round(66 * scale)))
            h_mesa = max(20, int(round(98 * scale)))
            for clave, img_orig in self.raw_sprites.items():
                self.sprites_mano[clave] = pygame.transform.smoothscale(img_orig, (w_mano, h_mano))
                self.sprites_mesa[clave] = pygame.transform.smoothscale(img_orig, (w_mesa, h_mesa))

    def _px(self, x):
        return int(round(self._render_offset[0] + x * self._render_scale))

    def _py(self, y):
        return int(round(self._render_offset[1] + y * self._render_scale))

    def _ps(self, v):
        return max(1, int(round(v * self._render_scale)))

    def _prect(self, rect):
        return pygame.Rect(
            self._px(rect.x),
            self._py(rect.y),
            max(1, int(round(rect.width * self._render_scale))),
            max(1, int(round(rect.height * self._render_scale))),
        )

    def redimensionar(self, ancho, alto):
        self.ancho_pantalla = max(1, int(ancho))
        self.alto_pantalla = max(1, int(alto))

    def _alternar_pantalla_completa(self):
        try:
            display_surf = pygame.display.get_surface()
            if display_surf is None:
                return
            flags = display_surf.get_flags()
            if flags & pygame.SCALED:
                pygame.display.toggle_fullscreen()
                return
            if flags & pygame.FULLSCREEN:
                pygame.display.set_mode((self.ancho_base, self.alto_base), pygame.RESIZABLE)
            else:
                pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        except Exception as e:
            print(f"[AVISO] No se pudo alternar pantalla completa en Truco: {e}")

    def _a_coords_superficie(self, pos, desde_display=False):
        mx, my = float(pos[0]), float(pos[1])
        sw, sh = self._ultimo_surface_size

        display_surf = pygame.display.get_surface()
        if display_surf is not None:
            dw, dh = display_surf.get_size()
            if dw > 0 and dh > 0 and (dw != sw or dh != sh):
                if desde_display or mx >= sw or my >= sh or mx < 0 or my < 0:
                    s_disp = min(dw / float(sw), dh / float(sh))
                    ox_d = (dw - sw * s_disp) * 0.5
                    oy_d = (dh - sh * s_disp) * 0.5
                    mx = (mx - ox_d) / s_disp
                    my = (my - oy_d) / s_disp

        ox, oy = self._render_offset
        scale = self._render_scale if self._render_scale > 0 else 1.0
        lx = int(round((mx - ox) / scale))
        ly = int(round((my - oy) / scale))
        return lx, ly

    # --- CARGA DE SONIDOS DE CARTAS ---
    def _cargar_sonidos(self):
        sonidos = {"jugar": None, "repartir": None, "barajar": None}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except Exception as e:
            print(f"[AVISO] No se pudo inicializar pygame.mixer para Truco: {e}")
            return sonidos

        dir_script = os.path.dirname(os.path.abspath(__file__))
        dir_padre = os.path.dirname(dir_script)

        carpetas = [
            os.path.join("assets", "sonidos"),
            os.path.join(dir_padre, "assets", "sonidos"),
            os.path.join(dir_script, "assets", "sonidos"),
            "sonidos",
            ".",
        ]

        alias = {
            "jugar": ("carta_jugar", "jugar_carta", "tirar_carta", "cardPlace", "place", "slap"),
            "repartir": ("carta_repartir", "repartir_carta", "sacar_carta", "deslizar", "cardSlide", "cardTake", "slide"),
            "barajar": ("carta_barajar", "barajar", "revolver", "shuffle", "cardFan", "riffle"),
        }
        extensiones = (".wav", ".ogg", ".mp3")

        for clave, nombres in alias.items():
            encontrado = None
            for carpeta in carpetas:
                if not os.path.isdir(carpeta):
                    continue
                for base in nombres:
                    for ext in extensiones:
                        ruta = os.path.join(carpeta, base + ext)
                        if os.path.exists(ruta):
                            encontrado = ruta
                            break
                    if encontrado:
                        break
                if encontrado:
                    break

            if encontrado:
                try:
                    sonidos[clave] = pygame.mixer.Sound(encontrado)
                except Exception as e:
                    print(f"[AVISO] Error cargando '{encontrado}': {e}")

        return sonidos

    def set_volumen(self, volumen_sfx):
        self.volumen_sfx = max(0.0, min(1.0, float(volumen_sfx)))

    def _reproducir_sonido(self, clave, escala_vol=1.0, jitter=0.08):
        snd = self.sonidos.get(clave)
        if snd is None or self.volumen_sfx <= 0.0:
            return
        try:
            variacion = random.uniform(1.0 - jitter, 1.0 + jitter) if jitter > 0 else 1.0
            vol = max(0.0, min(1.0, self.volumen_sfx * escala_vol * variacion))
            snd.set_volume(vol)
            snd.play()
        except Exception:
            pass

    # --- CARGA AUTOMÁTICA DE LOS PNG EN assets/cartas_españolas ---
    def _buscar_archivo_carta(self, carpeta, valor, palo):
        posibles_nombres = [
            f"{valor:02d}-{palo}.png",
            f"{valor}-{palo}.png",
            f"{valor:02d}_{palo}.png",
            f"{valor}_{palo}.png",
        ]
        for nombre in posibles_nombres:
            ruta = os.path.join(carpeta, nombre)
            if os.path.exists(ruta):
                return ruta
        return None

    def _cargar_sprites_cartas(self, carpeta_usuario):
        dir_script = os.path.dirname(os.path.abspath(__file__))
        dir_padre = os.path.dirname(dir_script)

        candidatas = []
        if carpeta_usuario:
            candidatas.append(carpeta_usuario)
            candidatas.append(os.path.join(dir_script, carpeta_usuario))
            candidatas.append(os.path.join(dir_padre, carpeta_usuario))

        candidatas.extend([
            os.path.join("assets", "cartas_españolas"),
            os.path.join(dir_padre, "assets", "cartas_españolas"),
            os.path.join(dir_script, "assets", "cartas_españolas"),
            os.path.join("assets", "cartas"),
            "cartas_españolas",
            "cartas",
        ])

        carpeta_encontrada = None
        for carpeta in candidatas:
            if os.path.isdir(carpeta) and self._buscar_archivo_carta(carpeta, 1, "espadas"):
                carpeta_encontrada = carpeta
                break

        if not carpeta_encontrada:
            print("[AVISO] No se encontró 'assets/cartas_españolas'. Usando cartas vectoriales de respaldo.")
            return False

        cargadas = 0
        for palo in CartaTruco.PALOS:
            for valor in CartaTruco.VALORES_VALIDOS:
                ruta = self._buscar_archivo_carta(carpeta_encontrada, valor, palo)
                if ruta:
                    img = pygame.image.load(ruta).convert_alpha()
                    self.raw_sprites[(valor, palo)] = img
                    cargadas += 1

        return cargadas == 40

    # --- CONTROL DE VENTANA Y SELECCIÓN DE MODALIDAD ---
    def preparar_nueva_partida(self):
        self.pts_jugador = 0
        self.pts_bot = 0
        self.fase = "SELECCION_FLOR"
        self.mensaje = "Elegí si querés jugar CON FLOR o SIN FLOR."
        self.anim_cartas = []
        self.pendiente_resolver_baza = False
        self.anim_shuffle = None
        self.globo_jugador = ""
        self.globo_bot = ""
        self.globo_jugador_expira = 0
        self.globo_bot_expira = 0
        self._reconstruir_botones()

    def abrir(self):
        self.activo = True
        if self.fase == "FIN_PARTIDA":
            self.preparar_nueva_partida()

    def cerrar(self):
        self.activo = False

    def iniciar_partida(self, con_flor=None):
        if con_flor is not None:
            self.con_flor = con_flor
        self.pts_jugador = 0
        self.pts_bot = 0
        self.mano_es = random.choice(["jugador", "bot"])
        self.iniciar_mano()

    def iniciar_mano(self):
        baraja = [
            CartaTruco(v, p)
            for p in CartaTruco.PALOS
            for v in CartaTruco.VALORES_VALIDOS
        ]
        random.shuffle(baraja)

        self._mano_jugador_objetivo = [baraja.pop() for _ in range(3)]
        self._mano_bot_objetivo = [baraja.pop() for _ in range(3)]

        self.mano_jugador = []
        self.mano_bot = []
        self.hover_anim = [0.0, 0.0, 0.0]

        self.bazas = [
            {"jugador": None, "bot": None, "ganador": None, "rot_j": 0.0, "rot_b": 0.0}
            for _ in range(3)
        ]
        self.baza_actual = 0
        self.anim_cartas = []
        self.pendiente_resolver_baza = False
        self.resolver_baza_en = 0

        # Estados de Flor
        self.flor_resuelta = False
        self.flor_cantada = []
        self.flor_cantor_actual = None
        self.truco_pendiente_por_flor = False

        # Estados de Envido
        self.envido_disponible = True
        self.envido_cantado = []
        self.envido_cantor_actual = None

        # Estados de Truco
        self.nivel_truco = 0
        self.dueno_truco = None
        self.esperando_resp_truco = False
        self.truco_pendiente_por_envido = False

        # Globos de diálogo separados
        self.globo_jugador = ""
        self.globo_bot = ""
        self.globo_jugador_expira = 0
        self.globo_bot_expira = 0

        self.turno_pendiente = self.mano_es
        self.fase = "BARAJANDO"
        self.mensaje = "Mezclando y repartiendo las cartas..."
        self._iniciar_animacion_shuffle()
        self._reconstruir_botones()

    # --- ANIMACIÓN VISUAL DE SHUFFLE Y REPARTO ---
    def _iniciar_animacion_shuffle(self):
        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        cx = vx + self.ancho // 2
        cy = vy + 244

        riffle_cards = []
        num_riffle = 18
        for i in range(num_riffle):
            lado = -1 if i % 2 == 0 else 1
            riffle_cards.append({
                "lado": lado,
                "t_inicio": 240 + i * 36,
                "dur": 165,
                "rot_ini": lado * random.uniform(11.0, 17.0),
                "rot_fin": random.uniform(-3.5, 3.5),
                "altura_arco": random.uniform(22.0, 34.0),
            })

        paquetes_reparto = []
        dest_bot = [(vx + 38 + i * 44, vy + 96) for i in range(3)]
        total_w_j = 2 * 98 + 82
        inicio_x_j = vx + (self.ancho - total_w_j) // 2
        dest_jug = [(inicio_x_j + i * 98, vy + 422) for i in range(3)]

        orden_reparto = [
            ("bot", 0, dest_bot[0]),
            ("jugador", 0, dest_jug[0]),
            ("bot", 1, dest_bot[1]),
            ("jugador", 1, dest_jug[1]),
            ("bot", 2, dest_bot[2]),
            ("jugador", 2, dest_jug[2]),
        ]
        for idx_p, (destinatario, idx_carta, pos_fin) in enumerate(orden_reparto):
            paquetes_reparto.append({
                "quien": destinatario,
                "idx": idx_carta,
                "t_inicio": 1150 + idx_p * 110,
                "dur": 180,
                "inicio": (cx - 33, cy - 49),
                "destino": pos_fin,
                "sonido_disparado": False,
                "entregada": False,
            })

        self.anim_shuffle = {
            "t0": pygame.time.get_ticks(),
            "centro": (cx, cy),
            "sonido_shuffle_disparado": False,
            "riffle_cards": riffle_cards,
            "reparto": paquetes_reparto,
            "dur_total": 1920,
        }

    def _finalizar_animacion_shuffle(self):
        self.anim_shuffle = None
        self.mano_jugador = list(self._mano_jugador_objetivo)
        self.mano_bot = list(self._mano_bot_objetivo)
        self.turno_pendiente = self.mano_es

        if self.mano_es == "jugador":
            self.fase = "JUGADOR_TURNO"
            if self.con_flor and self._tiene_flor(self.mano_jugador):
                self.mensaje = "¡Tenés FLOR! Podés cantarla o tirar una carta."
            else:
                self.mensaje = "Sos mano: tirá una carta o cantá Envido / Truco."
        else:
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 650
            self.mensaje = f"El {self.nombre_rival} es mano y está pensando su jugada..."

        self._reconstruir_botones()

    def _actualizar_y_dibujar_shuffle(self, surface):
        if self.fase != "BARAJANDO" or not self.anim_shuffle:
            return

        ahora = pygame.time.get_ticks()
        elapsed = ahora - self.anim_shuffle["t0"]
        if elapsed >= self.anim_shuffle["dur_total"]:
            self._finalizar_animacion_shuffle()
            return

        cx, cy = self.anim_shuffle["centro"]
        w_card_px, h_card_px = self._ps(66), self._ps(98)
        dorso_base = _obtener_dorso_argentina(w_card_px, h_card_px)
        radio_sombra = max(4, self._ps(7))

        if elapsed >= 230 and not self.anim_shuffle["sonido_shuffle_disparado"]:
            self.anim_shuffle["sonido_shuffle_disparado"] = True
            self._reproducir_sonido("barajar", escala_vol=0.95, jitter=0.04)

        def _blit_carta_rotada(surf_carta, x_log, y_log, angulo, escala=1.0):
            x_px, y_px = self._px(x_log), self._py(y_log)
            sw_c = max(4, int(round(w_card_px * escala)))
            sh_c = max(4, int(round(h_card_px * escala)))
            sombra = pygame.Surface((sw_c, sh_c), pygame.SRCALPHA)
            pygame.draw.rect(sombra, (12, 6, 2, 105), sombra.get_rect(), border_radius=radio_sombra)
            sombra_rot = pygame.transform.rotozoom(sombra, angulo, 1.0)
            r_som = sombra_rot.get_rect(center=(x_px + self._ps(4), y_px + self._ps(5)))
            surface.blit(sombra_rot, r_som.topleft)

            rot = pygame.transform.rotozoom(surf_carta, angulo, escala)
            r_c = rot.get_rect(center=(x_px, y_px))
            surface.blit(rot, r_c.topleft)

        if elapsed < 980:
            if elapsed < 240:
                p_corte = elapsed / 240.0
                ease_c = 1.0 - (1.0 - p_corte) ** 3
                sep = 74.0 * ease_c
                ang_mitad = 11.0 * ease_c
            else:
                sep = 74.0
                ang_mitad = 11.0

            caidas = sum(1 for c in self.anim_shuffle["riffle_cards"] if elapsed >= c["t_inicio"] + c["dur"])
            restantes_lado = max(1, 9 - caidas // 2)

            for k in range(restantes_lado):
                off_pila = k * 1.6
                _blit_carta_rotada(dorso_base, cx - sep - off_pila, cy - off_pila, ang_mitad)
                _blit_carta_rotada(dorso_base, cx + sep + off_pila, cy - off_pila, -ang_mitad)

            for k in range(min(caidas, 14)):
                off_c = k * 1.1
                ang_c = ((k % 3) - 1) * 1.4
                _blit_carta_rotada(dorso_base, cx, cy - off_c, ang_c)

            for c in self.anim_shuffle["riffle_cards"]:
                dt_c = elapsed - c["t_inicio"]
                if 0 <= dt_c < c["dur"]:
                    t = dt_c / float(c["dur"])
                    ease = 1.0 - (1.0 - t) ** 2
                    x_ini = cx + c["lado"] * sep
                    x_act = x_ini + (cx - x_ini) * ease
                    arco_y = math.sin(t * math.pi) * c["altura_arco"]
                    y_act = cy - arco_y - (caidas * 0.8)
                    ang_act = c["rot_ini"] + (c["rot_fin"] - c["rot_ini"]) * ease
                    _blit_carta_rotada(dorso_base, x_act, y_act, ang_act, escala=1.03)

        elif elapsed < 1150:
            t_sq = (elapsed - 980) / 170.0
            rebote_y = -math.sin(t_sq * math.pi) * 8.0
            for k in range(10):
                _blit_carta_rotada(dorso_base, cx + (k % 2) * 0.6, cy + rebote_y - k * 1.2, 0.0)

        else:
            entregadas = sum(1 for p in self.anim_shuffle["reparto"] if p["entregada"])
            cartas_mazo_rest = max(1, 10 - entregadas)
            for k in range(cartas_mazo_rest):
                _blit_carta_rotada(dorso_base, cx, cy - k * 1.2, 0.0)

            for p in self.anim_shuffle["reparto"]:
                dt_p = elapsed - p["t_inicio"]
                if dt_p < 0:
                    continue

                if not p["sonido_disparado"]:
                    p["sonido_disparado"] = True
                    self._reproducir_sonido("repartir", escala_vol=0.82, jitter=0.09)

                if dt_p >= p["dur"]:
                    if not p["entregada"]:
                        p["entregada"] = True
                        if p["quien"] == "jugador":
                            self.mano_jugador.append(self._mano_jugador_objetivo[p["idx"]])
                        else:
                            self.mano_bot.append(self._mano_bot_objetivo[p["idx"]])
                    continue

                t = dt_p / float(p["dur"])
                ease = 1.0 - (1.0 - t) ** 3
                ix, iy = p["inicio"]
                dx, dy = p["destino"]
                cur_x = ix + (dx - ix) * ease + 33.0
                cur_y = iy + (dy - iy) * ease + 49.0 - math.sin(t * math.pi) * 16.0

                if p["quien"] == "jugador":
                    giro = abs(math.cos(t * math.pi))
                    ancho_flip_px = max(6, self._ps(82.0 * max(0.18, giro)))
                    alto_flip_px = max(10, self._ps(122.0 * (0.82 + 0.18 * ease)))
                    if t < 0.5:
                        surf_vuelo = _obtener_dorso_argentina(ancho_flip_px, alto_flip_px)
                    else:
                        carta_obj = self._mano_jugador_objetivo[p["idx"]]
                        spr_orig = self.raw_sprites.get((carta_obj.valor, carta_obj.palo))
                        if spr_orig:
                            surf_vuelo = pygame.transform.smoothscale(spr_orig, (ancho_flip_px, alto_flip_px))
                        else:
                            surf_vuelo = _obtener_dorso_argentina(ancho_flip_px, alto_flip_px)
                    ang = (1.0 - ease) * (-14.0 if p["idx"] == 0 else (14.0 if p["idx"] == 2 else 0.0))
                    rot = pygame.transform.rotozoom(surf_vuelo, ang, 1.0)
                    surface.blit(rot, rot.get_rect(center=(self._px(cur_x), self._py(cur_y))).topleft)
                else:
                    ang = (1.0 - ease) * 16.0
                    _blit_carta_rotada(dorso_base, cur_x, cur_y, ang, escala=0.92)

    # --- CÁLCULOS DE FLOR, ENVIDO Y PUNTOS ---
    def _todas_cartas_jugador(self):
        return self.mano_jugador + [b["jugador"] for b in self.bazas if b["jugador"]]

    def _todas_cartas_bot(self):
        return self.mano_bot + [b["bot"] for b in self.bazas if b["bot"]]

    def _tiene_flor(self, cartas):
        if not self.con_flor or len(cartas) < 3:
            return False
        return len({c.palo for c in cartas}) == 1

    def _calcular_flor(self, cartas):
        if not self._tiene_flor(cartas):
            return 0
        return 20 + sum(c.puntos_envido for c in cartas)

    def _calcular_envido(self, cartas):
        por_palo = {}
        for c in cartas:
            por_palo.setdefault(c.palo, []).append(c.puntos_envido)

        mejor = 0
        for pts in por_palo.values():
            if len(pts) >= 2:
                pts_ord = sorted(pts, reverse=True)
                mejor = max(mejor, 20 + pts_ord[0] + pts_ord[1])
            else:
                mejor = max(mejor, pts[0])
        return mejor

    def _valor_canto_envido(self, lista_cantos, aceptado):
        if not lista_cantos:
            return 0
        if not aceptado:
            if len(lista_cantos) == 1:
                return 1
            lista_eval = lista_cantos[:-1]
        else:
            lista_eval = lista_cantos

        if "FALTA ENVIDO" in lista_eval:
            lider = max(self.pts_jugador, self.pts_bot)
            return max(1, self.puntos_objetivo - lider)

        total = 0
        for c in lista_eval:
            if c == "ENVIDO":
                total += 2
            elif c == "REAL ENVIDO":
                total += 3
        return total

    def _puntos_truco_actual(self):
        return [1, 2, 3, 4][self.nivel_truco]

    def _nombre_truco(self, nivel):
        return {1: "TRUCO", 2: "RETRUCO", 3: "VALE CUATRO"}[nivel]

    def _decir(self, quien, texto, duracion_ms=2600):
        ahora = pygame.time.get_ticks()
        if quien == "jugador":
            self.globo_jugador = texto
            self.globo_jugador_expira = ahora + duracion_ms
        else:
            self.globo_bot = texto
            self.globo_bot_expira = ahora + duracion_ms

    def _sumar_puntos(self, quien, pts):
        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        etiqueta = f"+{pts} pt{'s' if pts > 1 else ''}"
        if quien == "jugador":
            self.flotantes.agregar(etiqueta, vx + 310, vy + 28, MADERA["mate_texto"])
            self.pts_jugador = min(self.puntos_objetivo, self.pts_jugador + pts)
        else:
            self.flotantes.agregar(etiqueta, vx + 475, vy + 28, MADERA["vino_texto"])
            self.pts_bot = min(self.puntos_objetivo, self.pts_bot + pts)

        if self.pts_jugador >= self.puntos_objetivo or self.pts_bot >= self.puntos_objetivo:
            self.fase = "FIN_PARTIDA"
            ganador = "¡GANASTE LA PARTIDA!" if self.pts_jugador >= self.puntos_objetivo else f"GANÓ EL {self.nombre_rival.upper()}"
            self.mensaje = f"{ganador} ({self.pts_jugador} a {self.pts_bot} pts)."
            self._reconstruir_botones()
            return True
        return False

    # --- FLUJO DE BAZAS Y CARTAS CON ANIMACIÓN SIN FANTASMAS ---
    def _lanzar_carta(self, quien, carta, idx_origen=None):
        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        slot_x = vx + 195 + self.baza_actual * 126
        rot_final = random.uniform(-3.0, 3.0)

        if quien == "jugador":
            if idx_origen is None and carta in self.mano_jugador:
                idx_origen = self.mano_jugador.index(carta)
            if idx_origen is not None and 0 <= idx_origen < len(self.rects_mano_jugador):
                r_orig = self.rects_mano_jugador[idx_origen]
                lift_actual = 16.0 * (1.0 - (1.0 - self.hover_anim[idx_origen]) ** 3)
                inicio = (float(r_orig.x), float(r_orig.y - lift_actual))
            else:
                inicio = (float(vx + 340), float(vy + 422))

            if idx_origen is not None and 0 <= idx_origen < len(self.hover_anim):
                self.hover_anim.pop(idx_origen)
                self.hover_anim.append(0.0)

            self.mano_jugador.remove(carta)
            self.bazas[self.baza_actual]["jugador"] = carta
            self.bazas[self.baza_actual]["rot_j"] = rot_final
            destino = (float(slot_x + 14), float(vy + 220))
            size_ini = (82.0, 122.0)
            rot_ini = random.uniform(-9.0, 9.0)
            voltear = False
        else:
            if idx_origen is None and carta in self.mano_bot:
                idx_origen = self.mano_bot.index(carta)
            idx_b = idx_origen if idx_origen is not None else 0
            inicio = (float(vx + 38 + idx_b * 44), float(vy + 96))

            self.mano_bot.remove(carta)
            self.bazas[self.baza_actual]["bot"] = carta
            self.bazas[self.baza_actual]["rot_b"] = rot_final
            destino = (float(slot_x), float(vy + 188))
            size_ini = (56.0, 82.0)
            rot_ini = random.uniform(-14.0, 14.0)
            voltear = True

        self._reproducir_sonido("jugar", escala_vol=0.92, jitter=0.07)

        ahora = pygame.time.get_ticks()
        dur_vuelo = 320
        self.anim_cartas.append({
            "baza_idx": self.baza_actual,
            "quien": quien,
            "carta": carta,
            "inicio": inicio,
            "destino": destino,
            "size_ini": size_ini,
            "size_fin": (66.0, 98.0),
            "rot_ini": rot_ini,
            "rot_fin": rot_final,
            "voltear": voltear,
            "t0": ahora,
            "dur": dur_vuelo,
        })

        baza = self.bazas[self.baza_actual]
        if baza["jugador"] is not None and baza["bot"] is not None:
            # Espera a que la carta aterrice suavemente antes de resolver la baza
            self.pendiente_resolver_baza = True
            self.resolver_baza_en = ahora + dur_vuelo + 140
            self.fase = "ESPERANDO_BAZA"
            self._reconstruir_botones()
        else:
            if quien == "jugador":
                self.fase = "BOT_TURNO"
                self.turno_pendiente = "bot"
                self.bot_pensando_hasta = ahora + dur_vuelo + 420
                self.mensaje = f"Turno del {self.nombre_rival}..."
            else:
                self.fase = "JUGADOR_TURNO"
                self.turno_pendiente = "jugador"
                if self.baza_actual == 0 and self.con_flor and not self.flor_resuelta and self._tiene_flor(self._todas_cartas_jugador()):
                    self.mensaje = "¡Tenés FLOR! Cantala o respondé con una carta."
                else:
                    self.mensaje = "Tu turno: elegí una carta para responder."
            self._reconstruir_botones()

    def _resolver_baza(self):
        self.pendiente_resolver_baza = False
        baza = self.bazas[self.baza_actual]
        cj, cb = baza["jugador"], baza["bot"]

        if cj.poder > cb.poder:
            baza["ganador"] = "jugador"
        elif cb.poder > cj.poder:
            baza["ganador"] = "bot"
        else:
            baza["ganador"] = "empate"

        if self.baza_actual == 0:
            self.envido_disponible = False
            self.flor_resuelta = True

        ganador_mano = self._verificar_ganador_mano()
        if ganador_mano:
            pts = self._puntos_truco_actual()
            if not self._sumar_puntos(ganador_mano, pts):
                self.fase = "FIN_MANO"
                etiqueta = "Ganaste" if ganador_mano == "jugador" else f"El {self.nombre_rival} ganó"
                self.mensaje = f"{etiqueta} la mano (+{pts} pt{'s' if pts > 1 else ''})."
                self._reconstruir_botones()
            return

        self.baza_actual += 1
        proximo = self.mano_es if baza["ganador"] == "empate" else baza["ganador"]
        self.turno_pendiente = proximo

        if proximo == "jugador":
            self.fase = "JUGADOR_TURNO"
            self.mensaje = f"Baza {self.baza_actual + 1}: te toca salir."
        else:
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 620
            self.mensaje = f"Baza {self.baza_actual + 1}: sale el {self.nombre_rival}..."
        self._reconstruir_botones()

    def _verificar_ganador_mano(self):
        g = [b["ganador"] for b in self.bazas]
        pts_j = g.count("jugador")
        pts_b = g.count("bot")

        if pts_j == 2:
            return "jugador"
        if pts_b == 2:
            return "bot"

        if self.baza_actual == 1:
            if g[0] == "empate" and g[1] in ("jugador", "bot"):
                return g[1]
            if g[1] == "empate" and g[0] in ("jugador", "bot"):
                return g[0]
        elif self.baza_actual == 2:
            if g[2] in ("jugador", "bot"):
                return g[2]
            if g[0] in ("jugador", "bot"):
                return g[0]
            return self.mano_es
        return None

    # --- ACCIONES DE FLOR (JUGADOR Y BOT) ---
    def _cantar_flor(self, quien, tipo="FLOR"):
        self.envido_disponible = False
        self.envido_cantado.clear()
        self.flor_cantada.append(tipo)
        self.flor_cantor_actual = quien
        self._decir(quien, f"¡{tipo}!")

        rival = "bot" if quien == "jugador" else "jugador"
        cartas_rival = self._todas_cartas_bot() if rival == "bot" else self._todas_cartas_jugador()

        if not self._tiene_flor(cartas_rival):
            self.flor_resuelta = True
            self.flor_cantada.clear()
            if self._sumar_puntos(quien, 3):
                return
            quien_txt = "Cantaste ¡FLOR!" if quien == "jugador" else f"El {self.nombre_rival} cantó ¡FLOR!"
            self.mensaje = f"{quien_txt} (+3 pts)."
            self._continuar_tras_flor()
            return

        if quien == "jugador":
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 720
            self.mensaje = f"Cantaste {tipo}. El {self.nombre_rival} también tiene Flor..."
        else:
            self.fase = "RESP_FLOR"
            self.mensaje = f"El {self.nombre_rival} cantó ¡{tipo}! Vos también tenés Flor..."
        self._reconstruir_botones()

    def _resolver_flor(self, quien_responde, accion_resp):
        self.flor_resuelta = True
        self.envido_disponible = False
        quien_canto = "bot" if quien_responde == "jugador" else "jugador"

        if accion_resp == "ACHICO":
            self._decir(quien_responde, "Me achico.")
            pts = 6 if "CONTRAFLOR" in self.flor_cantada else 3
            if self._sumar_puntos(quien_canto, pts):
                return
            quien_txt = "Ganaste la Flor" if quien_canto == "jugador" else f"El {self.nombre_rival} ganó la Flor"
            self.mensaje = f"{quien_txt} por achique (+{pts} pts)."
        else:
            self._decir(quien_responde, "¡Quiero!")
            if "CONTRAFLOR AL RESTO" in self.flor_cantada:
                lider = max(self.pts_jugador, self.pts_bot)
                pts = max(6, self.puntos_objetivo - lider)
            elif "CONTRAFLOR" in self.flor_cantada:
                pts = 6
            else:
                pts = 4

            fj = self._calcular_flor(self._todas_cartas_jugador())
            fb = self._calcular_flor(self._todas_cartas_bot())

            if fj > fb or (fj == fb and self.mano_es == "jugador"):
                ganador_flor = "jugador"
            else:
                ganador_flor = "bot"

            if self._sumar_puntos(ganador_flor, pts):
                return

            quien_txt = "Ganaste la Flor" if ganador_flor == "jugador" else f"{self.nombre_rival} ganó la Flor"
            self.mensaje = f"{quien_txt} ({fj} vs {fb}) -> +{pts} pts."

        self.flor_cantada.clear()
        self._continuar_tras_flor()

    def _continuar_tras_flor(self):
        if self.truco_pendiente_por_flor:
            self.truco_pendiente_por_flor = False
            self.esperando_resp_truco = True
            if self.dueno_truco == "bot":
                self.fase = "RESP_TRUCO"
                self.mensaje += f" | Ahora respondé al TRUCO del {self.nombre_rival}."
            else:
                self.fase = "BOT_TURNO"
                self.bot_pensando_hasta = pygame.time.get_ticks() + 650
                self.mensaje += " | Esperando respuesta al TRUCO..."
            self._reconstruir_botones()
            return

        if self.turno_pendiente == "jugador":
            self.fase = "JUGADOR_TURNO"
        else:
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 680
        self._reconstruir_botones()

    # --- ACCIONES DE CANTOS (JUGADOR Y BOT) ---
    def _cantar_envido(self, quien, tipo):
        self.envido_cantado.append(tipo)
        self.envido_cantor_actual = quien
        self._decir(quien, f"¡{tipo}!")

        if quien == "jugador":
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 720
            self.mensaje = f"Cantaste {tipo}. Esperando respuesta del {self.nombre_rival}..."
        else:
            self.fase = "RESP_ENVIDO"
            self.mensaje = f"El {self.nombre_rival} cantó ¡{tipo}! ¿Querés?"
        self._reconstruir_botones()

    def _resolver_envido(self, quien_responde, aceptado):
        self.envido_disponible = False
        quien_canto = "bot" if quien_responde == "jugador" else "jugador"

        if not aceptado:
            self._decir(quien_responde, "No quiero.")
            pts = self._valor_canto_envido(self.envido_cantado, aceptado=False)
            if self._sumar_puntos(quien_canto, pts):
                return
            self.mensaje = f"Envido no querido (+{pts} pt{'s' if pts > 1 else ''} para {'vos' if quien_canto == 'jugador' else f'el {self.nombre_rival}'})."
        else:
            self._decir(quien_responde, "¡Quiero!")
            pts = self._valor_canto_envido(self.envido_cantado, aceptado=True)
            ej = self._calcular_envido(self._todas_cartas_jugador())
            eb = self._calcular_envido(self._todas_cartas_bot())

            if ej > eb or (ej == eb and self.mano_es == "jugador"):
                ganador_env = "jugador"
            else:
                ganador_env = "bot"

            if self._sumar_puntos(ganador_env, pts):
                return

            quien_txt = "Ganaste el Envido" if ganador_env == "jugador" else f"{self.nombre_rival} ganó el Envido"
            self.mensaje = f"{quien_txt} ({ej} vs {eb}) -> +{pts} pts."

        self.envido_cantado.clear()

        if self.truco_pendiente_por_envido:
            self.truco_pendiente_por_envido = False
            self.esperando_resp_truco = True
            if self.dueno_truco == "bot":
                self.fase = "RESP_TRUCO"
                self.mensaje += f" | Ahora respondé al TRUCO del {self.nombre_rival}."
            else:
                self.fase = "BOT_TURNO"
                self.bot_pensando_hasta = pygame.time.get_ticks() + 650
                self.mensaje += " | Esperando respuesta al TRUCO..."
            self._reconstruir_botones()
            return

        if self.turno_pendiente == "jugador":
            self.fase = "JUGADOR_TURNO"
        else:
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 680
        self._reconstruir_botones()

    def _cantar_truco(self, quien):
        self.nivel_truco += 1
        self.dueno_truco = quien
        self.esperando_resp_truco = True
        nombre = self._nombre_truco(self.nivel_truco)
        self._decir(quien, f"¡{nombre}!")

        if quien == "jugador":
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 720
            self.mensaje = f"Cantaste {nombre}. Esperando al {self.nombre_rival}..."
        else:
            self.fase = "RESP_TRUCO"
            self.mensaje = f"El {self.nombre_rival} cantó ¡{nombre}! ¿Querés?"
        self._reconstruir_botones()

    def _resolver_truco(self, quien_responde, aceptado):
        self.esperando_resp_truco = False
        quien_canto = "bot" if quien_responde == "jugador" else "jugador"
        if not aceptado:
            self._decir(quien_responde, "No quiero.")
            pts_ganados = self.nivel_truco
            if not self._sumar_puntos(quien_canto, pts_ganados):
                self.fase = "FIN_MANO"
                etiqueta = "Ganaste" if quien_canto == "jugador" else f"El {self.nombre_rival} ganó"
                self.mensaje = f"No querido: {etiqueta} +{pts_ganados} pt{'s' if pts_ganados > 1 else ''}."
                self._reconstruir_botones()
            return

        self._decir(quien_responde, "¡Quiero!")
        self.envido_disponible = False
        nombre = self._nombre_truco(self.nivel_truco)
        self.mensaje = f"¡{nombre} querido! ({self._puntos_truco_actual()} pts en juego)."

        if self.turno_pendiente == "jugador":
            self.fase = "JUGADOR_TURNO"
        else:
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 650
        self._reconstruir_botones()

    def _irse_al_mazo(self, quien):
        rival = "bot" if quien == "jugador" else "jugador"
        self.esperando_resp_truco = False
        self._reproducir_sonido("repartir", escala_vol=0.85, jitter=0.05)
        self._decir(quien, "Me voy al mazo.")
        pts = self._puntos_truco_actual()
        if self.baza_actual == 0 and self.envido_disponible and self.nivel_truco == 0:
            pts = 2
        if not self._sumar_puntos(rival, pts):
            self.fase = "FIN_MANO"
            quien_txt = "Te fuiste" if quien == "jugador" else f"El {self.nombre_rival} se fue"
            self.mensaje = f"{quien_txt} al mazo (+{pts} pts para {'el ' + self.nombre_rival if rival == 'bot' else 'vos'})."
            self._reconstruir_botones()

    # --- INTELIGENCIA DEL RIVAL ARGENTINO (BOT) ---
    def _actualizar_bot(self):
        if self.anim_cartas or self.pendiente_resolver_baza:
            return
        if self.fase != "BOT_TURNO" or pygame.time.get_ticks() < self.bot_pensando_hasta:
            return

        cartas_bot_totales = self._todas_cartas_bot()

        # 0A. Responder a Flor / Contraflor del jugador
        if self.flor_cantada and self.flor_cantor_actual == "jugador":
            pts_flor = self._calcular_flor(cartas_bot_totales)
            ultimo = self.flor_cantada[-1]
            if pts_flor >= 32 and ultimo != "CONTRAFLOR AL RESTO" and random.random() < 0.55:
                sig = "CONTRAFLOR" if ultimo == "FLOR" else "CONTRAFLOR AL RESTO"
                self._cantar_flor("bot", sig)
            elif pts_flor >= 26 or ultimo == "FLOR":
                self._resolver_flor("bot", "QUIERO")
            else:
                self._resolver_flor("bot", "ACHICO")
            return

        # 0B. Si el bot tiene Flor en 1ª baza, la canta
        if self.con_flor and self.baza_actual == 0 and not self.flor_resuelta and self._tiene_flor(cartas_bot_totales):
            if self.esperando_resp_truco and self.dueno_truco == "jugador" and self.nivel_truco == 1:
                self.esperando_resp_truco = False
                self.truco_pendiente_por_flor = True
            self._cantar_flor("bot", "FLOR")
            return

        # 1. Responder a Envido del jugador
        if self.envido_cantado and self.envido_cantor_actual == "jugador":
            pts_env = self._calcular_envido(cartas_bot_totales)
            ultimo = self.envido_cantado[-1]

            if pts_env >= 30 and ultimo != "FALTA ENVIDO" and random.random() < 0.55:
                siguiente = "REAL ENVIDO" if ultimo == "ENVIDO" else "FALTA ENVIDO"
                self._cantar_envido("bot", siguiente)
            elif pts_env >= 25 or (pts_env >= 22 and ultimo == "ENVIDO"):
                self._resolver_envido("bot", aceptado=True)
            else:
                self._resolver_envido("bot", aceptado=False)
            return

        # 2. Responder a Truco / Retruco / Vale 4 del jugador
        if self.esperando_resp_truco and self.dueno_truco == "jugador" and self.nivel_truco > 0:
            if self.baza_actual == 0 and self.envido_disponible and self.nivel_truco == 1:
                pts_env = self._calcular_envido(cartas_bot_totales)
                if pts_env >= 28 and random.random() < 0.70:
                    self.esperando_resp_truco = False
                    self.truco_pendiente_por_envido = True
                    self._cantar_envido("bot", "ENVIDO")
                    return

            fuerza = sum(c.poder for c in self.mano_bot) / max(1, len(self.mano_bot))
            if fuerza >= 10.5 and self.nivel_truco < 3 and random.random() < 0.5:
                self._cantar_truco("bot")
            elif fuerza >= 7.2 or random.random() < 0.22:
                self._resolver_truco("bot", aceptado=True)
            else:
                self._resolver_truco("bot", aceptado=False)
            return

        # 3. Turno normal del bot: evaluar cantar Envido
        if self.baza_actual == 0 and self.envido_disponible and self.nivel_truco == 0:
            pts_env = self._calcular_envido(cartas_bot_totales)
            if pts_env >= 27 and random.random() < 0.75:
                self._cantar_envido("bot", "ENVIDO")
                return

        # 4. Evaluar cantar Truco / subir apuesta
        if self.nivel_truco < 3 and self.dueno_truco != "bot" and self.mano_bot:
            mejor_poder = max(c.poder for c in self.mano_bot)
            if mejor_poder >= 11 and random.random() < 0.45:
                self._cantar_truco("bot")
                return

        # 5. Elegir carta táctica para jugar
        if self.mano_bot:
            carta_rival = self.bazas[self.baza_actual]["jugador"]
            ordenadas = sorted(self.mano_bot, key=lambda c: c.poder)

            if carta_rival is not None:
                ganadoras = [c for c in ordenadas if c.poder > carta_rival.poder]
                elegida = ganadoras[0] if ganadoras else ordenadas[0]
            else:
                elegida = ordenadas[-1] if len(ordenadas) <= 2 else ordenadas[1]

            idx_elegida = self.mano_bot.index(elegida)
            self._lanzar_carta("bot", elegida, idx_origen=idx_elegida)

    # --- BOTONES CONTEXTUALES ---
    def _reconstruir_botones(self):
        self.botones_activos = []
        vx, vy = self.rect_ventana.x, self.rect_ventana.y

        if self.fase in ("BARAJANDO", "ESPERANDO_BAZA"):
            return

        if self.fase == "SELECCION_FLOR":
            by = vy + 374
            alto_b = 44
            defs = [
                ("JUGAR CON FLOR", "MODO_CON_FLOR", 215, "verde"),
                ("JUGAR SIN FLOR", "MODO_SIN_FLOR", 215, "normal"),
            ]
            total_w = sum(d[2] for d in defs) + 24
            bx = vx + (self.ancho - total_w) // 2
            for texto, accion, ancho_b, estilo in defs:
                self.botones_activos.append((pygame.Rect(bx, by, ancho_b, alto_b), texto, accion, estilo))
                bx += ancho_b + 24
            return

        by = vy + 378
        alto_b = 34

        def agregar_fila(defs):
            total_w = sum(d[2] for d in defs) + (len(defs) - 1) * 10
            bx = vx + (self.ancho - total_w) // 2
            for texto, accion, ancho_b, estilo in defs:
                self.botones_activos.append((pygame.Rect(bx, by, ancho_b, alto_b), texto, accion, estilo))
                bx += ancho_b + 10

        if self.fase == "FIN_MANO":
            agregar_fila([("SIGUIENTE MANO  ▶", "SIGUIENTE_MANO", 215, "verde")])
            return

        if self.fase == "FIN_PARTIDA":
            agregar_fila([
                ("REVANCHA  ↻", "REINICIAR", 175, "verde"),
                ("CAMBIAR CON/SIN FLOR", "CAMBIAR_MODO", 215, "normal"),
            ])
            return

        tiene_flor_j = (
            self.con_flor
            and self.baza_actual == 0
            and not self.flor_resuelta
            and self._tiene_flor(self._todas_cartas_jugador())
        )

        if self.fase == "RESP_FLOR":
            btns = [
                ("FLOR (4 pts)", "FLOR_QUIERO", 125, "verde"),
                ("ME ACHICO", "FLOR_ACHICO", 115, "rojo"),
            ]
            ultimo = self.flor_cantada[-1] if self.flor_cantada else ""
            if ultimo == "FLOR":
                btns.append(("CONTRAFLOR", "FLOR_CONTRA", 130, "normal"))
            if ultimo != "CONTRAFLOR AL RESTO":
                btns.append(("AL RESTO", "FLOR_RESTO", 115, "normal"))
            agregar_fila(btns)
            return

        if self.fase == "RESP_ENVIDO":
            if tiene_flor_j:
                agregar_fila([("¡TENGO FLOR! (Anula Envido)", "FLOR_ANULA_ENVIDO", 245, "verde")])
                return

            btns = [
                ("QUIERO", "ENV_QUIERO", 105, "verde"),
                ("NO QUIERO", "ENV_NO_QUIERO", 115, "rojo"),
            ]
            ultimo = self.envido_cantado[-1] if self.envido_cantado else ""
            if ultimo == "ENVIDO" and len(self.envido_cantado) == 1:
                btns.append(("ENVIDO", "ENV_ENVIDO", 95, "normal"))
            if ultimo != "FALTA ENVIDO" and "REAL ENVIDO" not in self.envido_cantado:
                btns.append(("REAL ENVIDO", "ENV_REAL", 125, "normal"))
            if ultimo != "FALTA ENVIDO":
                btns.append(("FALTA ENVIDO", "ENV_FALTA", 130, "normal"))
            agregar_fila(btns)
            return

        if self.fase == "RESP_TRUCO":
            btns = [
                ("QUIERO", "TRUCO_QUIERO", 110, "verde"),
                ("NO QUIERO", "TRUCO_NO_QUIERO", 115, "rojo"),
            ]
            if self.nivel_truco < 3:
                sig_txt = self._nombre_truco(self.nivel_truco + 1)
                btns.append((sig_txt, "SUBIR_TRUCO", 130, "normal"))
            if tiene_flor_j and self.nivel_truco == 1:
                btns.append(("¡FLOR! PRIMERO", "FLOR_PRIMERO", 145, "verde"))
            elif self.baza_actual == 0 and self.envido_disponible and self.nivel_truco == 1:
                btns.append(("ENVIDO PRIMERO", "ENVIDO_PRIMERO", 145, "normal"))
            agregar_fila(btns)
            return

        if self.fase == "JUGADOR_TURNO":
            btns = []
            if tiene_flor_j:
                btns.append(("¡FLOR!", "CANTAR_FLOR", 105, "verde"))
            elif self.baza_actual == 0 and self.envido_disponible and self.nivel_truco == 0:
                btns.append(("ENVIDO", "CANTAR_ENVIDO", 95, "normal"))
                btns.append(("REAL ENVIDO", "CANTAR_REAL", 120, "normal"))
                btns.append(("FALTA ENVIDO", "CANTAR_FALTA", 125, "normal"))

            if self.nivel_truco < 3 and self.dueno_truco != "jugador":
                sig_txt = self._nombre_truco(self.nivel_truco + 1)
                btns.append((sig_txt, "CANTAR_TRUCO", 120, "normal"))

            btns.append(("IRSE AL MAZO", "MAZO", 125, "rojo"))
            agregar_fila(btns)

    # --- MANEJO DE EVENTOS (CLIC Y TECLADO) ---
    def manejar_evento(self, event):
        if not self.activo:
            return

        if event.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED):
            w = getattr(event, "w", getattr(event, "x", self.ancho_pantalla))
            h = getattr(event, "h", getattr(event, "y", self.alto_pantalla))
            self.redimensionar(w, h)
            return

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and (event.mod & pygame.KMOD_ALT):
                self._alternar_pantalla_completa()
                return
            if event.key == pygame.K_ESCAPE:
                self.cerrar()
                return
            if self.fase == "BARAJANDO" and event.key in (pygame.K_SPACE, pygame.K_RETURN):
                self._finalizar_animacion_shuffle()
                return
            if self.fase == "FIN_MANO" and event.key in (pygame.K_SPACE, pygame.K_RETURN):
                self._ejecutar_accion_boton("SIGUIENTE_MANO")
                return
            if self.fase == "JUGADOR_TURNO":
                teclas_carta = {
                    pygame.K_1: 0, pygame.K_KP1: 0,
                    pygame.K_2: 1, pygame.K_KP2: 1,
                    pygame.K_3: 2, pygame.K_KP3: 2,
                }
                if event.key in teclas_carta:
                    idx = teclas_carta[event.key]
                    if 0 <= idx < len(self.mano_jugador):
                        self._lanzar_carta("jugador", self.mano_jugador[idx], idx_origen=idx)
                        return

        if event.type == pygame.MOUSEMOTION:
            pos = self._a_coords_superficie(event.pos, desde_display=False)
            prev_hover = self.carta_hover_idx
            self.carta_hover_idx = -1
            if self.fase == "JUGADOR_TURNO":
                for i, r in enumerate(self.rects_mano_jugador):
                    if r.collidepoint(pos):
                        self.carta_hover_idx = i
                        if i != prev_hover:
                            self._reproducir_sonido("repartir", escala_vol=0.22, jitter=0.10)
                        break

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self._a_coords_superficie(event.pos, desde_display=False)

            if self.btn_cerrar.collidepoint(pos):
                self.cerrar()
                return

            if self.btn_fullscreen.collidepoint(pos):
                self._alternar_pantalla_completa()
                return

            if self.fase == "BARAJANDO":
                self._finalizar_animacion_shuffle()
                return

            if self.fase == "SELECCION_FLOR":
                for rect_card, accion_card in self.rects_reglas_flor:
                    if rect_card.collidepoint(pos):
                        self._ejecutar_accion_boton(accion_card)
                        return

            for rect, _, accion, _ in self.botones_activos:
                if rect.collidepoint(pos):
                    self._ejecutar_accion_boton(accion)
                    return

            if self.fase == "JUGADOR_TURNO":
                for i, r in enumerate(self.rects_mano_jugador):
                    if r.collidepoint(pos) and i < len(self.mano_jugador):
                        self._lanzar_carta("jugador", self.mano_jugador[i], idx_origen=i)
                        return

    def _ejecutar_accion_boton(self, accion):
        if accion == "MODO_CON_FLOR":
            self.iniciar_partida(con_flor=True)
        elif accion == "MODO_SIN_FLOR":
            self.iniciar_partida(con_flor=False)
        elif accion == "CAMBIAR_MODO":
            self.preparar_nueva_partida()
        elif accion == "SIGUIENTE_MANO":
            self.mano_es = "bot" if self.mano_es == "jugador" else "jugador"
            self.iniciar_mano()
        elif accion == "REINICIAR":
            self.iniciar_partida()
        elif accion in ("CANTAR_FLOR", "FLOR_ANULA_ENVIDO"):
            self._cantar_flor("jugador", "FLOR")
        elif accion == "FLOR_PRIMERO":
            self.esperando_resp_truco = False
            self.truco_pendiente_por_flor = True
            self._cantar_flor("jugador", "FLOR")
        elif accion == "FLOR_QUIERO":
            self._resolver_flor("jugador", "QUIERO")
        elif accion == "FLOR_ACHICO":
            self._resolver_flor("jugador", "ACHICO")
        elif accion == "FLOR_CONTRA":
            self._cantar_flor("jugador", "CONTRAFLOR")
        elif accion == "FLOR_RESTO":
            self._cantar_flor("jugador", "CONTRAFLOR AL RESTO")
        elif accion == "CANTAR_ENVIDO":
            self._cantar_envido("jugador", "ENVIDO")
        elif accion == "CANTAR_REAL":
            self._cantar_envido("jugador", "REAL ENVIDO")
        elif accion == "CANTAR_FALTA":
            self._cantar_envido("jugador", "FALTA ENVIDO")
        elif accion == "ENV_QUIERO":
            self._resolver_envido("jugador", True)
        elif accion == "ENV_NO_QUIERO":
            self._resolver_envido("jugador", False)
        elif accion == "ENV_ENVIDO":
            self._cantar_envido("jugador", "ENVIDO")
        elif accion == "ENV_REAL":
            self._cantar_envido("jugador", "REAL ENVIDO")
        elif accion == "ENV_FALTA":
            self._cantar_envido("jugador", "FALTA ENVIDO")
        elif accion in ("CANTAR_TRUCO", "SUBIR_TRUCO"):
            self._cantar_truco("jugador")
        elif accion == "TRUCO_QUIERO":
            self._resolver_truco("jugador", True)
        elif accion == "TRUCO_NO_QUIERO":
            self._resolver_truco("jugador", False)
        elif accion == "ENVIDO_PRIMERO":
            self.esperando_resp_truco = False
            self.truco_pendiente_por_envido = True
            self._cantar_envido("jugador", "ENVIDO")
        elif accion == "MAZO":
            self._irse_al_mazo("jugador")

    # --- RENDERIZADO GRÁFICO NATIVO ---
    def _dibujar_dorso(self, surface, rect_log):
        r_px = self._prect(rect_log)
        radio = max(4, self._ps(6))
        sombra = pygame.Surface(r_px.size, pygame.SRCALPHA)
        pygame.draw.rect(sombra, (12, 6, 2, 115), sombra.get_rect(), border_radius=radio)
        surface.blit(sombra, r_px.move(self._ps(3), self._ps(4)).topleft)
        surface.blit(_obtener_dorso_argentina(r_px.width, r_px.height), r_px.topleft)

    def _dibujar_carta_vectorial(self, target, carta, rect_px):
        radio = max(5, self._ps(7))
        pygame.draw.rect(target, MADERA["crema"], rect_px, border_radius=radio)
        colores = {
            "espadas": (38, 92, 148),
            "bastos": (46, 116, 66),
            "oros": (186, 132, 22),
            "copas": (166, 48, 44),
        }
        col = colores[carta.palo]
        txt_v = self.font_carta_fb.render(str(carta.valor), True, col)
        txt_p = self.font_sub.render(carta.palo[:3].upper(), True, col)
        target.blit(txt_v, (rect_px.x + self._ps(7), rect_px.y + self._ps(5)))
        target.blit(txt_p, (rect_px.x + self._ps(7), rect_px.y + self._ps(26)))

    def _dibujar_carta(
        self,
        surface,
        carta,
        rect_log,
        en_mesa=False,
        resaltada=False,
        angulo=0.0,
        elevacion=0.0,
        mostrar_dorso=False,
    ):
        r_px = self._prect(rect_log)
        radio = max(5, self._ps(7))
        off_sx = self._ps(4 + 12 * elevacion)
        off_sy = self._ps(5 + 14 * elevacion)
        alfa_sombra = max(55, int(125 - 48 * elevacion))

        if mostrar_dorso:
            base_surf = _obtener_dorso_argentina(r_px.width, r_px.height)
        else:
            dic = self.sprites_mesa if en_mesa else self.sprites_mano
            sprite = dic.get((carta.valor, carta.palo))
            if sprite and sprite.get_size() == r_px.size:
                base_surf = sprite
            elif (carta.valor, carta.palo) in self.raw_sprites:
                base_surf = pygame.transform.smoothscale(self.raw_sprites[(carta.valor, carta.palo)], r_px.size)
            else:
                base_surf = pygame.Surface(r_px.size, pygame.SRCALPHA)
                self._dibujar_carta_vectorial(base_surf, carta, pygame.Rect(0, 0, r_px.width, r_px.height))

        if abs(angulo) > 0.25:
            w, h = r_px.width, r_px.height
            temp = pygame.Surface((w, h), pygame.SRCALPHA)
            temp.blit(base_surf, (0, 0))
            pygame.draw.rect(temp, MADERA["nogal_oscuro"], temp.get_rect(), 1, border_radius=radio)

            sombra = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(sombra, (12, 6, 2, alfa_sombra), sombra.get_rect(), border_radius=radio)
            sombra_rot = pygame.transform.rotozoom(sombra, angulo, 1.0)
            surface.blit(sombra_rot, sombra_rot.get_rect(center=(r_px.centerx + off_sx, r_px.centery + off_sy)).topleft)

            rot = pygame.transform.rotozoom(temp, angulo, 1.0)
            surface.blit(rot, rot.get_rect(center=r_px.center).topleft)
            return

        sombra = pygame.Surface(r_px.size, pygame.SRCALPHA)
        pygame.draw.rect(sombra, (12, 6, 2, alfa_sombra), sombra.get_rect(), border_radius=radio)
        surface.blit(sombra, r_px.move(off_sx, off_sy).topleft)

        surface.blit(base_surf, r_px.topleft)

        if resaltada:
            grosor_b = max(1, self._ps(2))
            pygame.draw.rect(surface, MADERA["bronce_brillo"], r_px.inflate(self._ps(4), self._ps(4)), grosor_b, border_radius=radio + 1)
            pygame.draw.rect(surface, MADERA["bronce"], r_px, grosor_b, border_radius=radio)
        else:
            pygame.draw.rect(surface, MADERA["nogal_oscuro"], r_px, 1, border_radius=radio)

    def _dibujar_globo(self, surface, texto, pos_centro_log, expira_en, es_rival=True):
        if not texto or pygame.time.get_ticks() > expira_en:
            return
        lbl = self.font_globo.render(texto, True, MADERA["crema"])
        pad_x, pad_y = self._ps(14), self._ps(7)
        w, h = lbl.get_width() + pad_x * 2, lbl.get_height() + pad_y * 2
        rect = pygame.Rect(0, 0, w, h)
        rect.center = (self._px(pos_centro_log[0]), self._py(pos_centro_log[1]))

        limites = self._prect(self.rect_ventana.inflate(-28, -28))
        rect.clamp_ip(limites)

        radio = max(6, self._ps(10))
        sombra = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(sombra, (10, 5, 2, 155), sombra.get_rect(), border_radius=radio)
        surface.blit(sombra, rect.move(self._ps(3), self._ps(4)).topleft)

        pygame.draw.rect(surface, MADERA["nogal_oscuro"], rect, border_radius=radio)
        borde = MADERA["celeste_arg"] if es_rival else MADERA["bronce_brillo"]
        grosor = max(1, self._ps(2))
        pygame.draw.rect(surface, borde, rect, grosor, border_radius=radio)

        punta = [
            (rect.left + self._ps(16), rect.centery - self._ps(5)),
            (rect.left - self._ps(7), rect.centery),
            (rect.left + self._ps(16), rect.centery + self._ps(5)),
        ]
        pygame.draw.polygon(surface, MADERA["nogal_oscuro"], punta)
        pygame.draw.lines(surface, borde, False, [punta[0], punta[1], punta[2]], grosor)

        surface.blit(lbl, lbl.get_rect(center=rect.center))

    def _dibujar_botones_ventana(self, surface, pos_mouse_px):
        _dibujar_boton_madera(
            surface,
            self._prect(self.btn_fullscreen),
            "",
            self.font_btn,
            pos_mouse_px,
            self._ps,
            estilo="normal",
            icono="fullscreen",
        )
        _dibujar_boton_madera(
            surface,
            self._prect(self.btn_cerrar),
            "X",
            self.font_btn,
            pos_mouse_px,
            self._ps,
            estilo="rojo",
        )

    def _dibujar_pantalla_seleccion_flor(self, surface, pos_mouse_px):
        vx, vy = self.rect_ventana.x, self.rect_ventana.y

        titulo = self.font_titulo.render("TRUCO — MESA DE MADERA", True, MADERA["bronce_brillo"])
        surface.blit(titulo, (self._px(vx + 24), self._py(vy + 18)))

        self._dibujar_botones_ventana(surface, pos_mouse_px)

        caja_modal = pygame.Rect(vx + 68, vy + 88, self.ancho - 136, 368)
        caja_modal_px = self._prect(caja_modal)
        _dibujar_panel_tallado(surface, caja_modal_px, self._ps, "Reglas de la Mesa", self.font_sub, activo=True)

        pregunta = self.font_titulo.render("¿Querés jugar CON FLOR o SIN FLOR?", True, MADERA["crema"])
        surface.blit(pregunta, pregunta.get_rect(center=(caja_modal_px.centerx, self._py(caja_modal.y + 44))))

        self.rects_reglas_flor = []
        radio_card = max(6, self._ps(9))

        card_con = pygame.Rect(caja_modal.x + 28, caja_modal.y + 82, caja_modal.width - 56, 76)
        card_con_px = self._prect(card_con)
        hover_con = card_con_px.collidepoint(pos_mouse_px)
        pygame.draw.rect(surface, (62, 36, 20) if hover_con else MADERA["nogal_oscuro"], card_con_px, border_radius=radio_card)
        pygame.draw.rect(
            surface,
            MADERA["mate_texto"] if hover_con else MADERA["mate_verde"],
            card_con_px,
            max(1, self._ps(2)) if hover_con else 1,
            border_radius=radio_card,
        )
        lbl_c1 = self.font_texto.render("CON FLOR  (3 cartas del mismo palo)", True, MADERA["mate_texto"])
        lbl_c2 = self.font_sub.render(
            "Permite cantar Flor (3 pts), Contraflor (6 pts) o Contraflor al Resto.",
            True,
            MADERA["crema_suave"],
        )
        surface.blit(lbl_c1, (card_con_px.x + self._ps(16), card_con_px.y + self._ps(14)))
        surface.blit(lbl_c2, (card_con_px.x + self._ps(16), card_con_px.y + self._ps(42)))
        self.rects_reglas_flor.append((card_con, "MODO_CON_FLOR"))

        card_sin = pygame.Rect(caja_modal.x + 28, caja_modal.y + 172, caja_modal.width - 56, 76)
        card_sin_px = self._prect(card_sin)
        hover_sin = card_sin_px.collidepoint(pos_mouse_px)
        pygame.draw.rect(surface, (62, 36, 20) if hover_sin else MADERA["nogal_oscuro"], card_sin_px, border_radius=radio_card)
        pygame.draw.rect(
            surface,
            MADERA["bronce_brillo"] if hover_sin else MADERA["bronce_suave"],
            card_sin_px,
            max(1, self._ps(2)) if hover_sin else 1,
            border_radius=radio_card,
        )
        lbl_s1 = self.font_texto.render("SIN FLOR  (Modalidad clásica)", True, MADERA["bronce_brillo"])
        lbl_s2 = self.font_sub.render(
            "Se juega únicamente con Envido, Real Envido, Falta Envido y Truco.",
            True,
            MADERA["crema_suave"],
        )
        surface.blit(lbl_s1, (card_sin_px.x + self._ps(16), card_sin_px.y + self._ps(14)))
        surface.blit(lbl_s2, (card_sin_px.x + self._ps(16), card_sin_px.y + self._ps(42)))
        self.rects_reglas_flor.append((card_sin, "MODO_SIN_FLOR"))

        for rect, texto, _, estilo in self.botones_activos:
            _dibujar_boton_madera(surface, self._prect(rect), texto, self.font_btn, pos_mouse_px, self._ps, estilo=estilo)

    def _actualizar_animaciones_mano_y_baza(self):
        ahora = pygame.time.get_ticks()
        dt = max(0.0, min(0.05, (ahora - self._ultimo_tick_frame) / 1000.0))
        self._ultimo_tick_frame = ahora

        # Suavizado continuo de elevación de cartas en mano (hover)
        velocidad = 1.0 - math.exp(-dt * 20.0)
        for i in range(len(self.hover_anim)):
            objetivo = 1.0 if (i == self.carta_hover_idx and self.fase == "JUGADOR_TURNO") else 0.0
            self.hover_anim[i] += (objetivo - self.hover_anim[i]) * velocidad
            if abs(objetivo - self.hover_anim[i]) < 0.005:
                self.hover_anim[i] = objetivo

        # Resolver baza una vez que la carta terminó de aterrizar en la mesa
        if self.pendiente_resolver_baza and not self.anim_cartas and ahora >= self.resolver_baza_en:
            self._resolver_baza()

    def draw(self, surface):
        if not self.activo:
            return

        sw, sh = surface.get_size()
        self._ultimo_surface_size = (sw, sh)

        scale = min(sw / float(self.ancho_base), sh / float(self.alto_base))
        scaled_w = max(1, int(round(self.ancho_base * scale)))
        scaled_h = max(1, int(round(self.alto_base * scale)))
        ox = (sw - scaled_w) // 2
        oy = (sh - scaled_h) // 2

        self._render_scale = scale
        self._render_offset = (ox, oy)
        self._actualizar_recursos_escala(scale)
        self._actualizar_animaciones_mano_y_baza()

        pos_mouse_log = self._a_coords_superficie(pygame.mouse.get_pos(), desde_display=True)
        pos_mouse_px = (self._px(pos_mouse_log[0]), self._py(pos_mouse_log[1]))

        # Fondo completo de madera oscura en toda la pantalla (sin franjas verdes de main.py)
        surface.fill(MADERA["habitacion"])
        if ox > 2:
            pygame.draw.line(surface, MADERA["bronce_suave"], (ox - 1, 0), (ox - 1, sh), 1)
            pygame.draw.line(surface, MADERA["bronce_suave"], (ox + scaled_w, 0), (ox + scaled_w, sh), 1)

        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        rect_ventana_px = self._prect(self.rect_ventana)
        radio_ext = max(10, self._ps(15))

        # 1. Marco exterior tallado en nogal con filete doble de bronce
        sombra_mesa = pygame.Surface(rect_ventana_px.size, pygame.SRCALPHA)
        pygame.draw.rect(sombra_mesa, (8, 4, 1, 190), sombra_mesa.get_rect(), border_radius=radio_ext + 1)
        surface.blit(sombra_mesa, rect_ventana_px.move(self._ps(4), self._ps(6)).topleft)

        pygame.draw.rect(surface, MADERA["nogal_oscuro"], rect_ventana_px, border_radius=radio_ext)
        pygame.draw.rect(surface, MADERA["bronce"], rect_ventana_px, max(2, self._ps(3)), border_radius=radio_ext)

        tablero_rect = self.rect_ventana.inflate(-18, -18)
        tablero_px = self._prect(tablero_rect)
        radio_tab = max(8, self._ps(11))
        textura_tablero = _obtener_textura_tablero(tablero_px.width, tablero_px.height)

        tablero_surf = pygame.Surface(tablero_px.size, pygame.SRCALPHA)
        tablero_surf.blit(textura_tablero, (0, 0))
        mascara = pygame.Surface(tablero_px.size, pygame.SRCALPHA)
        pygame.draw.rect(mascara, (255, 255, 255, 255), mascara.get_rect(), border_radius=radio_tab)
        tablero_surf.blit(mascara, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surface.blit(tablero_surf, tablero_px.topleft)

        pygame.draw.rect(surface, MADERA["bronce_suave"], tablero_px, 1, border_radius=radio_tab)

        if self.fase == "SELECCION_FLOR":
            self._dibujar_pantalla_seleccion_flor(surface, pos_mouse_px)
            return

        self._actualizar_bot()

        # Zona central de bazas tallada en madera
        zona_mesa = pygame.Rect(vx + 166, vy + 158, 434, 174)
        _dibujar_panel_tallado(
            surface,
            self._prect(zona_mesa),
            self._ps,
            "Mesa de Bazas",
            self.font_sub,
            activo=(self.fase == "JUGADOR_TURNO"),
        )

        # 2. Encabezado y Anotador con Fósforos
        titulo = self.font_titulo.render("TRUCO", True, MADERA["bronce_brillo"])
        surface.blit(titulo, (self._px(vx + 24), self._py(vy + 15)))

        caja_pts = pygame.Rect(vx + 188, vy + 12, 344, 46)
        caja_pts_px = self._prect(caja_pts)
        radio_caja = max(6, self._ps(8))
        pygame.draw.rect(surface, MADERA["nogal_oscuro"], caja_pts_px, border_radius=radio_caja)
        pygame.draw.rect(surface, MADERA["bronce"], caja_pts_px, max(1, self._ps(2)), border_radius=radio_caja)
        pygame.draw.line(
            surface,
            MADERA["bronce_suave"],
            (caja_pts_px.centerx, caja_pts_px.y + self._ps(6)),
            (caja_pts_px.centerx, caja_pts_px.bottom - self._ps(6)),
            1,
        )

        txt_j = self.font_sub.render(f"VOS: {self.pts_jugador}/{self.puntos_objetivo}", True, MADERA["mate_texto"])
        surface.blit(txt_j, (caja_pts_px.x + self._ps(12), caja_pts_px.y + self._ps(5)))
        _dibujar_fosforos(
            surface,
            caja_pts_px.x + self._ps(12),
            caja_pts_px.y + self._ps(24),
            self.pts_jugador,
            MADERA["mate_texto"],
            self._ps,
        )

        txt_b = self.font_sub.render(
            f"{self.nombre_rival.upper()}: {self.pts_bot}/{self.puntos_objetivo}",
            True,
            MADERA["celeste_arg"],
        )
        surface.blit(txt_b, (caja_pts_px.centerx + self._ps(12), caja_pts_px.y + self._ps(5)))
        _dibujar_fosforos(
            surface,
            caja_pts_px.centerx + self._ps(12),
            caja_pts_px.y + self._ps(24),
            self.pts_bot,
            MADERA["celeste_arg"],
            self._ps,
        )

        mano_txt = "SOS MANO" if self.mano_es == "jugador" else f"MANO: {self.nombre_rival.upper()}"
        col_mano = MADERA["mate_texto"] if self.mano_es == "jugador" else MADERA["celeste_arg"]
        surface.blit(self.font_sub.render(mano_txt, True, col_mano), (self._px(vx + 544), self._py(vy + 22)))

        badge_modo = pygame.Rect(vx + 24, vy + 45, 98, 22)
        badge_modo_px = self._prect(badge_modo)
        pygame.draw.rect(surface, MADERA["nogal_oscuro"], badge_modo_px, border_radius=max(4, self._ps(6)))
        borde_modo = MADERA["mate_texto"] if self.con_flor else MADERA["bronce_suave"]
        col_modo = MADERA["mate_texto"] if self.con_flor else MADERA["crema_suave"]
        pygame.draw.rect(surface, borde_modo, badge_modo_px, 1, border_radius=max(4, self._ps(6)))
        lbl_modo = self.font_sub.render("CON FLOR" if self.con_flor else "SIN FLOR", True, col_modo)
        surface.blit(lbl_modo, lbl_modo.get_rect(center=badge_modo_px.center))

        if self.nivel_truco > 0:
            badge_t = pygame.Rect(vx + 188, vy + 63, 176, 22)
            badge_t_px = self._prect(badge_t)
            pygame.draw.rect(surface, MADERA["nogal_oscuro"], badge_t_px, border_radius=max(4, self._ps(6)))
            pygame.draw.rect(surface, MADERA["bronce_brillo"], badge_t_px, 1, border_radius=max(4, self._ps(6)))
            lbl_t = self.font_sub.render(
                f"{self._nombre_truco(self.nivel_truco)} ({self._puntos_truco_actual()} pts)",
                True,
                MADERA["bronce_brillo"],
            )
            surface.blit(lbl_t, lbl_t.get_rect(center=badge_t_px.center))

        self._dibujar_botones_ventana(surface, pos_mouse_px)

        # 3. Mano del Argentino (con dorsos de la bandera de Argentina)
        col_rival = MADERA["celeste_arg"] if self.fase == "BOT_TURNO" else MADERA["bronce_brillo"]
        surface.blit(self.font_sub.render(self.nombre_rival.upper(), True, col_rival), (self._px(vx + 40), self._py(vy + 76)))
        for i in range(len(self.mano_bot)):
            r_bot = pygame.Rect(vx + 38 + i * 44, vy + 96, 56, 82)
            self._dibujar_dorso(surface, r_bot)

        # 4. Las 3 Bazas (oculta cartas mientras siguen volando en anim_cartas)
        en_vuelo = {(a["baza_idx"], a["quien"]) for a in self.anim_cartas}
        for idx in range(3):
            slot_x = vx + 195 + idx * 126
            baza = self.bazas[idx]

            col_baza = MADERA["crema_suave"]
            if baza["ganador"] == "jugador":
                col_baza = MADERA["mate_texto"]
            elif baza["ganador"] == "bot":
                col_baza = MADERA["vino_texto"]
            elif baza["ganador"] == "empate":
                col_baza = MADERA["celeste_arg"]

            lbl_b = self.font_sub.render(f"{idx + 1}ª BAZA", True, col_baza)
            surface.blit(lbl_b, (self._px(slot_x + 12), self._py(vy + 168)))

            guia_px = self._prect(pygame.Rect(slot_x, vy + 188, 80, 130))
            surface.blit(_obtener_ranura_madera(guia_px.width, guia_px.height), guia_px.topleft)

            if baza["bot"] is not None and (idx, "bot") not in en_vuelo:
                self._dibujar_carta(
                    surface,
                    baza["bot"],
                    pygame.Rect(slot_x, vy + 188, 66, 98),
                    en_mesa=True,
                    angulo=baza.get("rot_b", 0.0),
                )
            if baza["jugador"] is not None and (idx, "jugador") not in en_vuelo:
                self._dibujar_carta(
                    surface,
                    baza["jugador"],
                    pygame.Rect(slot_x + 14, vy + 220, 66, 98),
                    en_mesa=True,
                    angulo=baza.get("rot_j", 0.0),
                )

        # Indicadores de Flor y Envido
        if self.fase != "BARAJANDO":
            todas_j = self._todas_cartas_jugador()
            if self.con_flor and self._tiene_flor(todas_j):
                pts_flor_j = self._calcular_flor(todas_j)
                caja_flor_px = self._prect(pygame.Rect(vx + 612, vy + 266, 130, 28))
                pygame.draw.rect(surface, MADERA["nogal_oscuro"], caja_flor_px, border_radius=max(5, self._ps(7)))
                pygame.draw.rect(surface, MADERA["mate_texto"], caja_flor_px, 1, border_radius=max(5, self._ps(7)))
                lbl_flor = self.font_sub.render(f"Tu Flor: {pts_flor_j}", True, MADERA["mate_texto"])
                surface.blit(lbl_flor, lbl_flor.get_rect(center=caja_flor_px.center))

            pts_env_j = self._calcular_envido(todas_j)
            caja_env_px = self._prect(pygame.Rect(vx + 612, vy + 300, 130, 28))
            pygame.draw.rect(surface, MADERA["nogal_oscuro"], caja_env_px, border_radius=max(5, self._ps(7)))
            pygame.draw.rect(surface, MADERA["bronce"], caja_env_px, 1, border_radius=max(5, self._ps(7)))
            lbl_env = self.font_sub.render(f"Tu Envido: {pts_env_j}", True, MADERA["bronce_brillo"])
            surface.blit(lbl_env, lbl_env.get_rect(center=caja_env_px.center))

        # 5. Barra de mensajes tallada
        barra_px = self._prect(pygame.Rect(vx + 24, vy + 340, self.ancho - 48, 30))
        borde_barra = MADERA["mate_texto"] if self.fase in ("FIN_MANO", "FIN_PARTIDA") else MADERA["bronce_suave"]
        pygame.draw.rect(surface, MADERA["nogal_oscuro"], barra_px, border_radius=max(5, self._ps(7)))
        pygame.draw.rect(surface, borde_barra, barra_px, 1, border_radius=max(5, self._ps(7)))
        txt_msg = self.font_texto.render(self.mensaje, True, MADERA["crema"])
        surface.blit(txt_msg, (barra_px.x + self._ps(12), barra_px.y + self._ps(6)))

        # 6. Botones de acción contextuales
        for rect, texto, _, estilo in self.botones_activos:
            _dibujar_boton_madera(surface, self._prect(rect), texto, self.font_btn, pos_mouse_px, self._ps, estilo=estilo)

        # 7. Mano del jugador con elevación interpolada fluida
        self.rects_mano_jugador = []
        n = len(self.mano_jugador)
        if n > 0:
            espacio = 98
            total_w = (n - 1) * espacio + 82
            inicio_x = vx + (self.ancho - total_w) // 2
            base_y = vy + 422

            for i, carta in enumerate(self.mano_jugador):
                r_base = pygame.Rect(inicio_x + i * espacio, base_y, 82, 122)
                self.rects_mano_jugador.append(r_base)

                h_val = self.hover_anim[i] if i < len(self.hover_anim) else 0.0
                h_ease = 1.0 - (1.0 - h_val) ** 3
                lift_y = -16.0 * h_ease
                escala_h = 1.0 + 0.045 * h_ease
                w_h = int(round(82 * escala_h))
                h_h = int(round(122 * escala_h))
                r_draw = pygame.Rect(
                    int(round(r_base.centerx - w_h * 0.5)),
                    int(round(r_base.centery - h_h * 0.5 + lift_y)),
                    w_h,
                    h_h,
                )
                ang_h = (i - (n - 1) * 0.5) * 2.2 * h_ease
                self._dibujar_carta(
                    surface,
                    carta,
                    r_draw,
                    en_mesa=False,
                    resaltada=(h_val > 0.35),
                    angulo=ang_h,
                    elevacion=0.35 * h_ease,
                )

        # 8. Animación visual de barajado y reparto
        if self.fase == "BARAJANDO":
            self._actualizar_y_dibujar_shuffle(surface)

        # 9. Animación fluida de cartas volando hacia la mesa
        if self.anim_cartas:
            ahora = pygame.time.get_ticks()
            activas = []
            for anim in self.anim_cartas:
                t = (ahora - anim["t0"]) / float(anim["dur"])
                if t >= 1.0:
                    continue

                # Ease-out cuártico + arco de elevación física
                ease = 1.0 - (1.0 - t) ** 4
                arco = math.sin(t * math.pi)

                ix, iy = anim["inicio"]
                dx, dy = anim["destino"]
                wi, hi = anim["size_ini"]
                wf, hf = anim["size_fin"]

                escala_vuelo = 1.0 + 0.11 * arco
                w_cur = (wi + (wf - wi) * ease) * escala_vuelo
                h_cur = (hi + (hf - hi) * ease) * escala_vuelo

                # Giro de volteo si viene de la mano oculta del rival
                mostrar_dorso = False
                if anim.get("voltear", False) and t < 0.42:
                    fase_flip = t / 0.42
                    factor_x = max(0.16, abs(math.cos(fase_flip * math.pi)))
                    w_cur *= factor_x
                    mostrar_dorso = fase_flip < 0.5

                cx = ix + (dx - ix) * ease + (wi + (wf - wi) * ease) * 0.5
                cy = iy + (dy - iy) * ease + (hi + (hf - hi) * ease) * 0.5 - 18.0 * arco
                ang = anim["rot_ini"] + (anim["rot_fin"] - anim["rot_ini"]) * ease

                rect_vuelo = pygame.Rect(
                    int(round(cx - w_cur * 0.5)),
                    int(round(cy - h_cur * 0.5)),
                    max(6, int(round(w_cur))),
                    max(10, int(round(h_cur))),
                )
                self._dibujar_carta(
                    surface,
                    anim["carta"],
                    rect_vuelo,
                    en_mesa=True,
                    angulo=ang,
                    elevacion=arco,
                    mostrar_dorso=mostrar_dorso,
                )
                activas.append(anim)
            self.anim_cartas = activas

        # 10. Globos de diálogo independientes
        self._dibujar_globo(surface, self.globo_bot, (vx + 305, vy + 124), self.globo_bot_expira, es_rival=True)
        self._dibujar_globo(surface, self.globo_jugador, (vx + 640, vy + 462), self.globo_jugador_expira, es_rival=False)

        # 11. Textos flotantes de puntos
        self.flotantes.draw(surface, self._px, self._py, self._ps)


# --- PRUEBA INDEPENDIENTE DEL TRUCO (PANTALLA COMPLETA NATIVA F11 / ALT+ENTER) ---
if __name__ == "__main__":
    os.environ.setdefault("SDL_VIDEO_HIGHDPI_DISABLED", "0")
    pygame.init()
    pantalla = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
    pygame.display.set_caption("Truco - Mesa de Madera")
    reloj = pygame.time.Clock()

    truco = MinijuegoTruco(800, 600)
    truco.abrir()

    ejecutando = True
    try:
        while ejecutando:
            reloj.tick(60)
            pantalla.fill(MADERA["habitacion"])

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    ejecutando = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                    truco._alternar_pantalla_completa()
                    pantalla = pygame.display.get_surface()
                else:
                    truco.manejar_evento(event)
                    pantalla = pygame.display.get_surface()

            if not truco.activo:
                ejecutando = False

            truco.draw(pantalla)
            pygame.display.update()
    finally:
        pygame.quit()