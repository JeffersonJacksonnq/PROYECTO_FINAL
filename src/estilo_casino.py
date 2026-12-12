import pygame

# =====================================================================
# PALETA OFICIAL UNIFICADA (Idéntica a RaspyPoker PySide6)
# =====================================================================
PALETA = {
    "fondo_pano": (7, 59, 26),          # #073b1a - Verde paño principal
    "panel_oscuro": (30, 39, 46),       # #1e272e - Cajas HUD, botones y bordes oscuros
    "panel_grupo": (12, 42, 22),        # Fondo interno de QGroupBox sobre el paño
    "panel_activo": (11, 78, 44),       # Fondo cuando es el turno / premio activo
    "dorado": (255, 211, 42),           # #ffd32a - Títulos, bordes y detalles oro
    "dorado_suave": (140, 128, 36),     # Borde dorado inactivo de los paneles
    "verde_activo": (11, 232, 129),     # #0be881 - Resaltado de turno activo / éxito
    "verde_accion": (5, 196, 107),      # #05c46b - Botón principal (Nueva mano / Girar)
    "cian_info": (15, 188, 249),        # #0fbcf9 - Estados y barras de progreso
    "rojo_carta": (232, 65, 24),        # #e84118 - Corazones y Diamantes
    "rojo_btn": (194, 54, 22),          # #c23616 - Botones de salir / botar
    "rojo_hover": (232, 65, 24),        # #e84118 - Hover botones rojos
    "dorso_rojo": (235, 47, 6),         # #eb2f06 - Borde exterior dorso de carta
    "dorso_grad_1": (183, 21, 64),      # #b71540 - Degradado dorso (arriba izq)
    "dorso_grad_2": (12, 36, 97),       # #0c2461 - Degradado dorso (abajo der)
    "rosa_chancho": (215, 75, 125),     # Color texto/borde del Joker Chanchito
    "blanco": (255, 255, 255),          # #ffffff
    "texto_sec": (220, 221, 225),       # #dcdde1
    "deshab_bg": (72, 84, 96),          # #485460
    "deshab_borde": (128, 142, 155),    # #808e9b
    "deshab_txt": (149, 165, 166),      # #95a5a6
}

_CACHE_CARTAS = {}
_CACHE_DORSOS = {}
_CACHE_VACIAS = {}


def _normalizar_pinta(pinta):
    p = str(pinta).lower().strip()
    if p in ("corazon", "corazones", "♥", "h"):
        return "corazon"
    if p in ("diamante", "diamantes", "♦", "d"):
        return "diamante"
    if p in ("pica", "picas", "♠", "s"):
        return "pica"
    if p in ("trebol", "trébol", "treboles", "♣", "c"):
        return "trebol"
    return "joker"


def dibujar_chanchito(superficie, cx, cy, radio):
    """Dibuja el Chanchito con corona (compartido entre el Joker de Carioca y el Slot)."""
    cx, cy = int(cx), int(cy)
    radio = max(4, int(radio))
    r_cara = max(4, int(radio * 0.82))
    cy_cara = cy + max(1, int(radio * 0.08))

    oreja_izq = [
        (cx - int(r_cara * 0.78), cy_cara - int(r_cara * 0.35)),
        (cx - int(r_cara * 0.92), cy_cara - int(r_cara * 1.05)),
        (cx - int(r_cara * 0.28), cy_cara - int(r_cara * 0.78)),
    ]
    oreja_der = [
        (cx + int(r_cara * 0.78), cy_cara - int(r_cara * 0.35)),
        (cx + int(r_cara * 0.92), cy_cara - int(r_cara * 1.05)),
        (cx + int(r_cara * 0.28), cy_cara - int(r_cara * 0.78)),
    ]
    pygame.draw.polygon(superficie, (235, 115, 155), oreja_izq)
    pygame.draw.polygon(superficie, (235, 115, 155), oreja_der)

    pygame.draw.circle(superficie, (255, 158, 190), (cx, cy_cara), r_cara)
    if radio >= 10:
        pygame.draw.circle(superficie, (215, 95, 135), (cx, cy_cara), r_cara, max(1, radio // 11))

    # Corona dorada
    corona_y = cy_cara - r_cara + max(1, int(r_cara * 0.08))
    cw = max(3, int(r_cara * 0.55))
    ch = max(3, int(r_cara * 0.38))
    pts_corona = [
        (cx - cw, corona_y),
        (cx - cw, corona_y - ch),
        (cx - cw // 3, corona_y - ch // 2),
        (cx, corona_y - ch - max(1, ch // 4)),
        (cx + cw // 3, corona_y - ch // 2),
        (cx + cw, corona_y - ch),
        (cx + cw, corona_y),
    ]
    pygame.draw.polygon(superficie, PALETA["dorado"], pts_corona)

    # Ojos
    ojo_dx = max(2, int(r_cara * 0.38))
    ojo_y = cy_cara - int(r_cara * 0.18)
    r_ojo = max(1, r_cara // 7)
    pygame.draw.circle(superficie, (30, 20, 25), (cx - ojo_dx, ojo_y), r_ojo)
    pygame.draw.circle(superficie, (30, 20, 25), (cx + ojo_dx, ojo_y), r_ojo)

    # Hocico
    hocico_w = max(5, int(r_cara * 0.92))
    hocico_h = max(4, int(r_cara * 0.62))
    hocico = pygame.Rect(cx - hocico_w // 2, cy_cara + int(r_cara * 0.06), hocico_w, hocico_h)
    pygame.draw.ellipse(superficie, (245, 118, 160), hocico)
    if radio >= 10:
        pygame.draw.ellipse(superficie, (195, 75, 115), hocico, 1)
    fosa_r = max(1, r_cara // 8)
    pygame.draw.circle(superficie, (145, 45, 80), (cx - max(1, hocico_w // 5), hocico.centery), fosa_r)
    pygame.draw.circle(superficie, (145, 45, 80), (cx + max(1, hocico_w // 5), hocico.centery), fosa_r)


def _dibujar_pinta_vectorial(surf, pinta, cx, cy, color, radio):
    """Dibuja las pintas con geometría limpia a cualquier escala."""
    r = max(2, int(radio))
    if pinta == "diamante":
        pts = [
            (cx, cy - int(r * 1.15)),
            (cx + int(r * 0.9), cy),
            (cx, cy + int(r * 1.15)),
            (cx - int(r * 0.9), cy),
        ]
        pygame.draw.polygon(surf, color, pts)

    elif pinta == "corazon":
        rl = max(2, int(r * 0.52))
        y_lob = cy - int(r * 0.25)
        pygame.draw.circle(surf, color, (cx - rl, y_lob), rl)
        pygame.draw.circle(surf, color, (cx + rl, y_lob), rl)
        pts = [
            (cx - rl * 2, y_lob + int(rl * 0.2)),
            (cx + rl * 2, y_lob + int(rl * 0.2)),
            (cx, cy + int(r * 1.1)),
        ]
        pygame.draw.polygon(surf, color, pts)

    elif pinta == "pica":
        rl = max(2, int(r * 0.5))
        y_lob = cy + int(r * 0.22)
        pts = [
            (cx, cy - int(r * 1.1)),
            (cx + rl * 2, y_lob),
            (cx - rl * 2, y_lob),
        ]
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.circle(surf, color, (cx - rl, y_lob), rl)
        pygame.draw.circle(surf, color, (cx + rl, y_lob), rl)
        pie_w = max(2, int(r * 0.36))
        pygame.draw.polygon(
            surf,
            color,
            [(cx, cy + int(r * 0.2)), (cx + pie_w, cy + int(r * 1.1)), (cx - pie_w, cy + int(r * 1.1))],
        )

    elif pinta == "trebol":
        rl = max(2, int(r * 0.48))
        pygame.draw.circle(surf, color, (cx, cy - int(r * 0.48)), rl)
        pygame.draw.circle(surf, color, (cx - int(r * 0.52), cy + int(r * 0.22)), rl)
        pygame.draw.circle(surf, color, (cx + int(r * 0.52), cy + int(r * 0.22)), rl)
        pygame.draw.circle(surf, color, (cx, cy + int(r * 0.05)), max(1, rl // 2))
        pie_w = max(2, int(r * 0.36))
        pygame.draw.polygon(
            surf,
            color,
            [(cx, cy + int(r * 0.15)), (cx + pie_w, cy + int(r * 1.1)), (cx - pie_w, cy + int(r * 1.1))],
        )

    else:
        # Joker = Chanchito coronado de La Chancha de Oro
        dibujar_chanchito(surf, cx, cy + int(r * 0.1), r * 1.15)


def _dibujar_rect_discontinuo(surf, color, rect, grosor=2, largo_trazo=6, hueco=4):
    x0, y0, w, h = rect
    x1, y1 = x0 + w, y0 + h
    paso = largo_trazo + hueco
    for x in range(x0, x1, paso):
        pygame.draw.line(surf, color, (x, y0), (min(x + largo_trazo, x1), y0), grosor)
        pygame.draw.line(surf, color, (x, y1), (min(x + largo_trazo, x1), y1), grosor)
    for y in range(y0, y1, paso):
        pygame.draw.line(surf, color, (x0, y), (x0, min(y + largo_trazo, y1)), grosor)
        pygame.draw.line(surf, color, (x1, y), (x1, min(y + largo_trazo, y1)), grosor)


def obtener_sprite_carta_vacia(ancho, alto):
    clave = (ancho, alto)
    if clave in _CACHE_VACIAS:
        return _CACHE_VACIAS[clave]

    surf = pygame.Surface((ancho, alto), pygame.SRCALPHA)
    rect = pygame.Rect(1, 1, ancho - 2, alto - 2)
    pygame.draw.rect(surf, (0, 0, 0, 55), rect, border_radius=8)
    _dibujar_rect_discontinuo(surf, (255, 211, 42, 110), rect.inflate(-4, -4), grosor=2)
    _CACHE_VACIAS[clave] = surf
    return surf


def obtener_sprite_dorso(ancho, alto):
    """Genera y cachea el dorso rojo con degradado interior y ♠ dorado idéntico a PlayingCardWidget."""
    clave = (ancho, alto)
    if clave in _CACHE_DORSOS:
        return _CACHE_DORSOS[clave]

    esc = 2
    w2, h2 = ancho * esc, alto * esc
    surf2 = pygame.Surface((w2, h2), pygame.SRCALPHA)

    pygame.draw.rect(surf2, (0, 0, 0, 110), (4, 4, w2 - 4, h2 - 4), border_radius=8 * esc)

    rect_card = pygame.Rect(0, 0, w2 - 4, h2 - 4)
    pygame.draw.rect(surf2, PALETA["dorso_rojo"], rect_card, border_radius=8 * esc)

    pad = (7 if ancho < 64 else 10) * esc
    inner = pygame.Rect(pad, pad, rect_card.width - pad * 2, rect_card.height - pad * 2)

    if inner.width > 4 and inner.height > 4:
        grad_surf = pygame.Surface((inner.width, inner.height), pygame.SRCALPHA)
        c1 = PALETA["dorso_grad_1"]
        c2 = PALETA["dorso_grad_2"]
        for y in range(inner.height):
            t = y / max(1, inner.height - 1)
            col = (
                int(c1[0] + (c2[0] - c1[0]) * t),
                int(c1[1] + (c2[1] - c1[1]) * t),
                int(c1[2] + (c2[2] - c1[2]) * t),
            )
            pygame.draw.line(grad_surf, col, (0, y), (inner.width, y))
        surf2.blit(grad_surf, inner.topleft)

        _dibujar_rect_discontinuo(surf2, PALETA["dorado"], inner.inflate(-4, -4), grosor=2, largo_trazo=5, hueco=4)

        if ancho >= 36:
            _dibujar_pinta_vectorial(
                surf2,
                "pica",
                rect_card.centerx,
                rect_card.centery,
                PALETA["dorado"],
                radio=min(inner.width, inner.height) * 0.24,
            )

    pygame.draw.rect(surf2, PALETA["blanco"], rect_card, 2 * esc, border_radius=8 * esc)

    final = pygame.transform.smoothscale(surf2, (ancho, alto))
    _CACHE_DORSOS[clave] = final
    return final


def obtener_sprite_carta(texto_valor, pinta, ancho, alto, compacta=False):
    """Genera y cachea una carta boca arriba con anti-aliasing (2x supersampling)."""
    pinta_norm = _normalizar_pinta(pinta)
    clave = (str(texto_valor), pinta_norm, ancho, alto, compacta)
    if clave in _CACHE_CARTAS:
        return _CACHE_CARTAS[clave]

    esc = 2
    w2, h2 = ancho * esc, alto * esc
    surf2 = pygame.Surface((w2, h2), pygame.SRCALPHA)

    pygame.draw.rect(surf2, (0, 0, 0, 110), (4, 4, w2 - 4, h2 - 4), border_radius=8 * esc)

    rect_card = pygame.Rect(0, 0, w2 - 4, h2 - 4)
    fondo_carta = (255, 249, 242) if pinta_norm == "joker" else PALETA["blanco"]
    pygame.draw.rect(surf2, fondo_carta, rect_card, border_radius=8 * esc)

    borde_col = PALETA["rosa_chancho"] if pinta_norm == "joker" else PALETA["panel_oscuro"]
    pygame.draw.rect(surf2, borde_col, rect_card, 2 * esc, border_radius=8 * esc)

    if pinta_norm in ("corazon", "diamante"):
        col_pinta = PALETA["rojo_carta"]
    elif pinta_norm == "joker":
        col_pinta = PALETA["rosa_chancho"]
    else:
        col_pinta = PALETA["panel_oscuro"]

    tam_fuente = (11 if compacta else 14) * esc
    fuente = pygame.font.SysFont("Arial", tam_fuente, bold=True)
    lbl = fuente.render(str(texto_valor), True, col_pinta)

    surf2.blit(lbl, (6 * esc, 4 * esc))
    _dibujar_pinta_vectorial(
        surf2,
        pinta_norm,
        6 * esc + lbl.get_width() // 2,
        4 * esc + lbl.get_height() + (6 * esc),
        col_pinta,
        radio=(4.2 if compacta else 5.0) * esc,
    )

    radio_centro = min(rect_card.width, rect_card.height) * (0.22 if compacta else 0.25)
    _dibujar_pinta_vectorial(
        surf2,
        pinta_norm,
        rect_card.centerx,
        rect_card.centery + (2 * esc),
        col_pinta,
        radio=radio_centro,
    )

    if not compacta:
        surf2.blit(
            lbl,
            (rect_card.right - lbl.get_width() - 6 * esc, rect_card.bottom - lbl.get_height() - 4 * esc),
        )

    final = pygame.transform.smoothscale(surf2, (ancho, alto))
    _CACHE_CARTAS[clave] = final
    return final


def dibujar_carta_poker(surface, rect, texto_valor="", pinta="pica", boca_abajo=False, vacia=False, resaltada=False, compacta=False, atenuada=False):
    """Dibuja una carta unificada con el estilo exacto de RaspyPoker."""
    if vacia:
        surface.blit(obtener_sprite_carta_vacia(rect.width, rect.height), rect.topleft)
        return

    if boca_abajo:
        sprite = obtener_sprite_dorso(rect.width, rect.height)
    else:
        sprite = obtener_sprite_carta(texto_valor, pinta, rect.width, rect.height, compacta=compacta)

    if atenuada:
        copia = sprite.copy()
        copia.set_alpha(150)
        surface.blit(copia, rect.topleft)
    else:
        surface.blit(sprite, rect.topleft)

    if resaltada:
        pygame.draw.rect(
            surface,
            PALETA["dorado"],
            pygame.Rect(rect.x, rect.y, rect.width - 2, rect.height - 2),
            3,
            border_radius=8,
        )


def dibujar_marco_grupo(surface, rect, titulo, font, activo=False):
    """Dibuja un contenedor estilo QGroupBox de PySide6 con borde dorado o verde activo."""
    bg = PALETA["panel_activo"] if activo else PALETA["panel_grupo"]
    borde = PALETA["verde_activo"] if activo else PALETA["dorado_suave"]
    color_tit = PALETA["verde_activo"] if activo else PALETA["dorado"]

    pygame.draw.rect(surface, bg, rect, border_radius=10)
    pygame.draw.rect(surface, borde, rect, 2 if activo else 1, border_radius=10)

    if titulo:
        lbl = font.render(f" {titulo} ", True, color_tit)
        rect_tit = pygame.Rect(rect.x + 12, rect.y - lbl.get_height() // 2, lbl.get_width(), lbl.get_height())
        pygame.draw.rect(surface, bg, rect_tit, border_radius=4)
        surface.blit(lbl, rect_tit.topleft)


def dibujar_boton_casino(surface, rect, texto, font, pos_mouse, estilo="normal", activo=True):
    """
    Dibuja botones idénticos al QPushButton de RaspyPoker:
    - estilo 'normal': fondo #1e272e, borde #ffd32a (en hover invierte a fondo dorado y texto oscuro)
    - estilo 'verde':  fondo #05c46b, texto oscuro, borde #ffd32a
    - estilo 'rojo':   fondo #c23616, texto blanco, borde #ffd32a
    """
    hover = rect.collidepoint(pos_mouse) and activo

    if not activo:
        bg = PALETA["deshab_bg"]
        borde = PALETA["deshab_borde"]
        txt_col = PALETA["deshab_txt"]
    elif estilo == "verde":
        bg = PALETA["verde_activo"] if hover else PALETA["verde_accion"]
        borde = PALETA["dorado"]
        txt_col = PALETA["panel_oscuro"]
    elif estilo == "rojo":
        bg = PALETA["rojo_hover"] if hover else PALETA["rojo_btn"]
        borde = PALETA["dorado"]
        txt_col = PALETA["blanco"]
    else:
        bg = PALETA["dorado"] if hover else PALETA["panel_oscuro"]
        borde = PALETA["dorado"]
        txt_col = PALETA["panel_oscuro"] if hover else PALETA["blanco"]

    pygame.draw.rect(surface, bg, rect, border_radius=8)
    pygame.draw.rect(surface, borde, rect, 2, border_radius=8)
    lbl = font.render(texto, True, txt_col)
    surface.blit(lbl, lbl.get_rect(center=rect.center))
    
class GestorTextosFlotantes:
    """Maneja números y textos flotantes con sombra y desvanecimiento suave."""

    def __init__(self):
        self.items = []
        self._fuentes = {}

    def _obtener_fuente(self, tamano):
        if tamano not in self._fuentes:
            self._fuentes[tamano] = pygame.font.SysFont("Arial", tamano, bold=True)
        return self._fuentes[tamano]

    def agregar(self, texto, x, y, color=None, duracion_ms=950, subida=38, tamano=18):
        if color is None:
            color = PALETA["verde_activo"]
        fuente = self._obtener_fuente(tamano)
        surf_txt = fuente.render(str(texto), True, color)
        surf_sombra = fuente.render(str(texto), True, (10, 14, 18))

        combinada = pygame.Surface((surf_txt.get_width() + 4, surf_txt.get_height() + 4), pygame.SRCALPHA)
        combinada.blit(surf_sombra, (3, 3))
        combinada.blit(surf_txt, (1, 1))

        self.items.append({
            "surf": combinada,
            "x": x,
            "y": y,
            "subida": subida,
            "t0": pygame.time.get_ticks(),
            "dur": duracion_ms,
        })

    def draw(self, surface):
        if not self.items:
            return
        ahora = pygame.time.get_ticks()
        activos = []
        for it in self.items:
            progreso = (ahora - it["t0"]) / it["dur"]
            if progreso >= 1.0:
                continue

            # Movimiento rápido al salir y frenado suave arriba
            ease = 1 - (1 - progreso) ** 3
            cy = it["y"] - it["subida"] * ease

            # Empieza a transparentarse después del 45% de su duración
            alpha = 255 if progreso < 0.45 else int(255 * (1 - (progreso - 0.45) / 0.55))
            it["surf"].set_alpha(max(0, min(255, alpha)))

            rect = it["surf"].get_rect(center=(int(it["x"]), int(cy)))
            surface.blit(it["surf"], rect)
            activos.append(it)

        self.items = activos