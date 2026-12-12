import pygame
import constantes

def dibujar_plano_debug(interfaz, offset_x, offset_y, entidades_hitbox=[]):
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
    mouse_x, mouse_y = pygame.mouse.get_pos()
    mundo_x = mouse_x + offset_x
    mundo_y = mouse_y + offset_y

    etiqueta = fuente.render(f"({mundo_x}, {mundo_y})", True, (0, 255, 100))
    fondo = etiqueta.get_rect(topleft=(mouse_x + 15, mouse_y + 10))
    pygame.draw.rect(interfaz, (0, 0, 0), fondo)
    interfaz.blit(etiqueta, fondo)