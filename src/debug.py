import pygame
import constantes

JUEGOS_DEBUG = [
    ("1", "Póker", "poker"),
    ("2", "Tragamonedas", "tragamonedas"),
    ("3", "Ruleta Rusa", "ruleta_rusa"),
    ("4", "Ajedrez", "ajedrez"),
    ("5", "Backrooms", "backrooms"),
    ("6", "Truco", "truco"),
    ("7", "Carioca", "carioca"),
]

_TECLAS_DEBUG = {
    pygame.K_1: "poker", pygame.K_KP1: "poker",
    pygame.K_2: "tragamonedas", pygame.K_KP2: "tragamonedas",
    pygame.K_3: "ruleta_rusa", pygame.K_KP3: "ruleta_rusa",
    pygame.K_4: "ajedrez", pygame.K_KP4: "ajedrez",
    pygame.K_5: "backrooms", pygame.K_KP5: "backrooms",
    pygame.K_6: "truco", pygame.K_KP6: "truco",
    pygame.K_7: "carioca", pygame.K_KP7: "carioca",
}


def _obtener_layout_panel(ancho_superficie):
    ancho_panel = 228
    margen = 12
    x0 = ancho_superficie - ancho_panel - margen
    y0 = 56
    alto_item = 27
    gap = 4
    alto_panel = 34 + len(JUEGOS_DEBUG) * (alto_item + gap) + 6
    rect_panel = pygame.Rect(x0, y0, ancho_panel, alto_panel)

    botones = []
    for idx, (tecla, nombre, tipo) in enumerate(JUEGOS_DEBUG):
        ry = y0 + 30 + idx * (alto_item + gap)
        rect_btn = pygame.Rect(x0 + 8, ry, ancho_panel - 16, alto_item)
        botones.append((rect_btn, tecla, nombre, tipo))

    return rect_panel, botones


def manejar_evento_debug(event, pos_mouse_hd, ancho_ventana=None):
    """Retorna el tipo_minijuego elegido en modo debug (clic o teclas 1-7), o None."""
    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        if ancho_ventana is None:
            surf = pygame.display.get_surface()
            ancho_ventana = surf.get_width() if surf else constantes.ancho_ventana
        _, botones = _obtener_layout_panel(ancho_ventana)
        for rect_btn, _, _, tipo in botones:
            if rect_btn.collidepoint(pos_mouse_hd):
                return tipo

    elif event.type == pygame.KEYDOWN and event.key in _TECLAS_DEBUG:
        return _TECLAS_DEBUG[event.key]

    return None


def dibujar_menu_juegos_debug(superficie, pos_mouse_hd):
    """Dibuja en la ventana HD el selector rápido para abrir cualquier minijuego."""
    fuente_tit = pygame.font.SysFont("Consolas", 13, bold=True)
    fuente_item = pygame.font.SysFont("Consolas", 13, bold=True)

    rect_panel, botones = _obtener_layout_panel(superficie.get_width())

    sombra = pygame.Surface(rect_panel.size, pygame.SRCALPHA)
    sombra.fill((0, 0, 0, 175))
    superficie.blit(sombra, (rect_panel.x + 3, rect_panel.y + 3))

    fondo = pygame.Surface(rect_panel.size, pygame.SRCALPHA)
    fondo.fill((14, 16, 22, 235))
    superficie.blit(fondo, rect_panel.topleft)
    pygame.draw.rect(superficie, (255, 215, 0), rect_panel, 2, border_radius=8)

    titulo = fuente_tit.render("DEBUG — JUEGOS [1-7]", True, (255, 215, 0))
    superficie.blit(titulo, (rect_panel.x + 10, rect_panel.y + 8))

    for rect_btn, tecla, nombre, _ in botones:
        hover = rect_btn.collidepoint(pos_mouse_hd)
        bg = (48, 62, 86) if hover else (26, 31, 44)
        borde = (115, 255, 155) if hover else (85, 95, 120)

        pygame.draw.rect(superficie, bg, rect_btn, border_radius=5)
        pygame.draw.rect(superficie, borde, rect_btn, 1, border_radius=5)

        txt = fuente_item.render(f"[{tecla}] {nombre}", True, (245, 245, 245))
        superficie.blit(txt, (rect_btn.x + 8, rect_btn.centery - txt.get_height() // 2))


def dibujar_plano_debug(interfaz, offset_x, offset_y, entidades_hitbox=[], pos_mouse_mundo=None):
    fuente = pygame.font.SysFont("Consolas", 14, bold=True)
    paso = 50  # Cada cuadro mide 50x50 píxeles

    # 1. Líneas verticales y números en X
    for x in range(0, constantes.ancho_mapa + 1, paso):
        pantalla_x = x - offset_x
        if -paso <= pantalla_x <= constantes.ancho_ventana + paso:
            color = (100, 140, 255) if x % 500 == 0 else (65, 65, 65)
            pygame.draw.line(interfaz, color, (pantalla_x, 0), (pantalla_x, constantes.alto_ventana), 1)
            texto_x = fuente.render(str(x), True, (180, 180, 180))
            interfaz.blit(texto_x, (pantalla_x + 2, 2))

    # 2. Líneas horizontales y números en Y
    for y in range(0, constantes.alto_mapa + 1, paso):
        pantalla_y = y - offset_y
        if -paso <= pantalla_y <= constantes.alto_ventana + paso:
            color = (100, 140, 255) if y % 500 == 0 else (65, 65, 65)
            pygame.draw.line(interfaz, color, (0, pantalla_y), (constantes.ancho_ventana, pantalla_y), 1)
            if y > 0:
                texto_y = fuente.render(str(y), True, (180, 180, 180))
                interfaz.blit(texto_y, (2, pantalla_y + 2))

    # 3. Dibujar hitboxes reales en rojo
    for entidad in entidades_hitbox:
        rect_pantalla = entidad.hitbox.move(-offset_x, -offset_y)
        pygame.draw.rect(interfaz, (255, 50, 50), rect_pantalla, 2)

    # 4. Coordenada exacta del mundo bajo el cursor
    mouse_x, mouse_y = pos_mouse_mundo if pos_mouse_mundo is not None else pygame.mouse.get_pos()
    mundo_x = mouse_x + offset_x
    mundo_y = mouse_y + offset_y

    etiqueta = fuente.render(f"({mundo_x}, {mundo_y})", True, (0, 255, 100))
    fondo = etiqueta.get_rect(topleft=(mouse_x + 15, mouse_y + 10))
    pygame.draw.rect(interfaz, (0, 0, 0), fondo)
    interfaz.blit(etiqueta, fondo)