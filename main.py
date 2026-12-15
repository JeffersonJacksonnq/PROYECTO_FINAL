import math
import os
import random

os.environ["SDL_HINT_MOUSE_FOCUS_CLICKTHROUGH"] = "1"
os.environ["SDL_HINT_RENDER_SCALE_QUALITY"] = "0"  # Píxel nítido sin filtro borroso en Linux/macOS
os.environ["SDL_VIDEO_HIGHDPI_DISABLED"] = "0"

import pygame
import constantes
from src.entities import (
    Jugador,
    NPC,
    NPCJugador,
    ObjetoInteractuable,
    PuertaInteractuable,
    Objeto,
    Pared,
    ParedVertical,
    Ventana,
)
from src.ui import CajaDialogo
from src.ajustes import MenuAjustes, detectar_resolucion_maxima, crear_ventana_hd
from src.prestamos import SistemaPrestamos
from src.efectos_hud import AdministradorFlotantes
from src.logros import SistemaLogros
from src.debug import dibujar_plano_debug, dibujar_menu_juegos_debug, manejar_evento_debug
from src.ai_manager import hablar_con_npc
from src.ajedrez import iniciar_ajedrez
from src.poker import iniciar_poker
from src.backrooms import iniciar_backrooms
from src.sonidos import SistemaSonidoPosicional
from src.luces import SistemaLuces, Luz, ZonaLuz
from src.sombras import SistemaSombras
from src.particulas import SistemaParticulas
from src.maquinatragamonedas import iniciar_tragamonedas
from src.MejorRuletaRusa import iniciar_ruleta_rusa
from src.neon import generar_neones_pared
from src.billetera import (
    obtener_saldo,
    obtener_slot_activo,
    listar_slots,
    seleccionar_slot,
    nueva_partida,
    guardar_partida,
    borrar_slot,
)
from src.truco import MinijuegoTruco
from src.carioca import iniciar_carioca

# =====================================================================
# CONFIGURACIÓN EASTER EGG BACKROOMS (1.0 = 100% | 0.01 = 1%)
# =====================================================================
PROB_PUERTA_BACKROOMS = 1.0

NOMBRES_MINIJUEGOS = {
    "poker": "Mesa de Póker",
    "tragamonedas": "Tragamonedas",
    "ruleta_rusa": "Ruleta Rusa",
    "ajedrez": "Ajedrez",
    "backrooms": "Backrooms",
    "truco": "Mesa de Truco",
    "carioca": "Mesa de Carioca",
}

ETIQUETAS_MINIJUEGOS_NPC = {
    "truco": "Jugar Truco [J]",
    "ajedrez": "Jugar Ajedrez [J]",
    "poker": "Jugar Póker [J]",
    "carioca": "Jugar Carioca [J]",
}

pygame.init()
pygame.key.set_repeat(400, 35)

# Detectar resolución máxima del monitor antes de crear la ventana
resolucion_max_monitor = detectar_resolucion_maxima()
menu_ajustes = MenuAjustes(resolucion_max_monitor)
ventana = menu_ajustes.aplicar_pantalla()
pygame.display.set_caption("Casino")
reloj = pygame.time.Clock()

# Lienzo lógico del mundo pixel-art (se escala con píxel duro manteniendo relación de aspecto)
lienzo = pygame.Surface((constantes.ancho_ventana, constantes.alto_ventana)).convert()
surf_negro = pygame.Surface((constantes.ancho_ventana, constantes.alto_ventana)).convert()
surf_negro.fill((0, 0, 0))

sistema_luces = SistemaLuces(constantes.ancho_ventana, constantes.alto_ventana, oscuridad=(65, 60, 85))
sistema_sombras = SistemaSombras()
sistema_particulas = SistemaParticulas(por_fuente=8)
sistema_sonido = SistemaSonidoPosicional(carpeta_audios="assets/sonidos")

# =====================================================================
# MÚSICA DE FONDO (streaming liviano en hilo separado)
# =====================================================================
RUTA_MUSICA_CASINO = os.path.join("assets", "sonidos", "in_a_silent_way.ogg")
VOL_MUSICA_BASE = 0.28
_musica_cargada = False


def iniciar_musica_fondo():
    global _musica_cargada
    ruta = RUTA_MUSICA_CASINO
    if not os.path.exists(ruta):
        alt_mp3 = os.path.join("assets", "sonidos", "in_a_silent_way.mp3")
        if os.path.exists(alt_mp3):
            ruta = alt_mp3
        else:
            return
    try:
        pygame.mixer.music.load(ruta)
        vol = getattr(menu_ajustes, "vol_musica", VOL_MUSICA_BASE)
        pygame.mixer.music.set_volume(vol)
        pygame.mixer.music.play(loops=-1, fade_ms=1800)
        _musica_cargada = True
    except pygame.error as e:
        print(f"No se pudo cargar la música de fondo: {e}")


def actualizar_volumen_musica(en_sala_oculta=False):
    if not _musica_cargada:
        return
    vol = getattr(menu_ajustes, "vol_musica", VOL_MUSICA_BASE)
    if en_sala_oculta:
        vol *= 0.35
    pygame.mixer.music.set_volume(max(0.0, min(1.0, vol)))


_CACHE_FUENTES_MAIN = {}
_CACHE_HUD_SURFS = {}
_CACHE_HUD_TEXTO = {"clave": None, "surf": None, "ancho": 0}


def iniciar_truco(superficie, volumen_sfx=0.85):
    """Wrapper para ejecutar MinijuegoTruco dentro del flujo estándar de minijuegos."""
    reloj_truco = pygame.time.Clock()
    w, h = superficie.get_size()
    truco = MinijuegoTruco(w, h, volumen_sfx=volumen_sfx)
    truco.abrir()

    corriendo = True
    while corriendo and truco.activo:
        reloj_truco.tick(60)
        superficie.fill((7, 59, 26))
        truco.draw(superficie)
        pygame.display.update()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                corriendo = False
                pygame.event.post(pygame.event.Event(pygame.QUIT))
            else:
                truco.manejar_evento(event)

    if truco.pts_jugador >= truco.puntos_objetivo:
        return "ganaste"
    if truco.pts_bot >= truco.puntos_objetivo:
        return "perdiste"
    return "salio"


def obtener_fuente_hd(tamano, bold=True, mono=True):
    """Carga fuente nítida multiplataforma (Linux, macOS, Windows) escalada a resolución nativa."""
    tamano = max(10, int(round(tamano)))
    clave = (tamano, bold, mono)
    if clave in _CACHE_FUENTES_MAIN:
        return _CACHE_FUENTES_MAIN[clave]

    posibles = [
        os.path.join("assets", "fuentes", "pixel.ttf"),
        os.path.join("assets", "pixel.ttf"),
        os.path.join("assets", "DeterminationMono.ttf"),
    ]
    fuente = None
    for ruta in posibles:
        if os.path.exists(ruta):
            fuente = pygame.font.Font(ruta, tamano)
            break

    if fuente is None:
        familia = (
            "JetBrains Mono,Ubuntu Mono,DejaVu Sans Mono,Liberation Mono,Noto Sans Mono,Menlo,SF Mono,Consolas"
            if mono
            else "Inter,Ubuntu,DejaVu Sans,Liberation Sans,Noto Sans,Helvetica Neue,Arial"
        )
        fuente = pygame.font.SysFont(familia, tamano, bold=bold)

    _CACHE_FUENTES_MAIN[clave] = fuente
    return fuente


def calcular_rect_mundo(tamano_ventana=None):
    """Calcula el área del mundo pixel-art centrada y sin deformación (sin achatar sprites)."""
    win_w, win_h = tamano_ventana if tamano_ventana is not None else ventana.get_size()
    base_w, base_h = constantes.ancho_ventana, constantes.alto_ventana
    if win_w <= 0 or win_h <= 0:
        return pygame.Rect(0, 0, base_w, base_h)

    escala = min(win_w / float(base_w), win_h / float(base_h))
    dst_w = max(1, int(round(base_w * escala)))
    dst_h = max(1, int(round(base_h * escala)))
    dst_x = (win_w - dst_w) // 2
    dst_y = (win_h - dst_h) // 2
    return pygame.Rect(dst_x, dst_y, dst_w, dst_h)


def volcar_mundo_a_ventana():
    """Vuelca el mundo pixel-art nítido a la ventana HD sin estirarlo ni difuminarlo."""
    win_size = ventana.get_size()
    rect_mundo = calcular_rect_mundo(win_size)

    if rect_mundo.size == win_size and rect_mundo.topleft == (0, 0):
        if win_size == lienzo.get_size():
            ventana.blit(lienzo, (0, 0))
        else:
            pygame.transform.scale(lienzo, win_size, ventana)
    else:
        ventana.fill((8, 9, 14))
        sub = ventana.subsurface(rect_mundo)
        pygame.transform.scale(lienzo, rect_mundo.size, sub)
        pygame.draw.rect(ventana, (34, 38, 50), rect_mundo, 1)


def mouse_a_pantalla(pos):
    """Convierte posición del mouse de puntos lógicos del SO a píxeles físicos reales (Retina / Wayland / X11)."""
    mx, my = pos
    surf_w, surf_h = ventana.get_size()
    win_w, win_h = pygame.display.get_window_size()
    if win_w > 0 and win_h > 0 and (win_w != surf_w or win_h != surf_h):
        mx = int(round(mx * (surf_w / float(win_w))))
        my = int(round(my * (surf_h / float(win_h))))
    return mx, my


def pantalla_a_mundo(pos_hd):
    """Convierte píxeles físicos de ventana a coordenadas del lienzo lógico (800x600)."""
    rect_m = calcular_rect_mundo()
    rx = (pos_hd[0] - rect_m.x) / float(max(1, rect_m.width))
    ry = (pos_hd[1] - rect_m.y) / float(max(1, rect_m.height))
    wx = int(round(max(0.0, min(1.0, rx)) * constantes.ancho_ventana))
    wy = int(round(max(0.0, min(1.0, ry)) * constantes.alto_ventana))
    return wx, wy


# =====================================================================
# MENÚ DE SELECCIÓN DE PARTIDAS (3 RANURAS) — RENDERIZADO 100% HD
# =====================================================================
def pantalla_seleccion_partida():
    """Muestra las 3 ranuras de guardado en resolución HD nativa."""
    global ventana
    t_inicio_menu = pygame.time.get_ticks()
    mapa_teclas_slot = {
        pygame.K_1: 1,
        pygame.K_2: 2,
        pygame.K_3: 3,
        pygame.K_KP1: 1,
        pygame.K_KP2: 2,
        pygame.K_KP3: 3,
    }

    while True:
        reloj.tick(menu_ajustes.fps if menu_ajustes.fps > 0 else 0)
        ancho, alto = ventana.get_size()
        esc = max(0.85, alto / float(constantes.alto_ventana))

        fuente_tit = obtener_fuente_hd(32 * esc, bold=True, mono=False)
        fuente_sub = obtener_fuente_hd(13 * esc, bold=False, mono=True)
        fuente_slot = obtener_fuente_hd(18 * esc, bold=True, mono=True)
        fuente_btn = obtener_fuente_hd(16 * esc, bold=True, mono=False)
        fuente_meta = obtener_fuente_hd(13 * esc, bold=False, mono=True)

        card_w = min(int(round(680 * esc)), ancho - int(round(64 * esc)))
        card_h = int(round(106 * esc))
        start_x = (ancho - card_w) // 2
        start_y = int(round(145 * esc))
        gap = int(round(20 * esc))

        rects_slots = []
        rects_borrar = []
        del_w = int(round(84 * esc))
        del_h = int(round(36 * esc))
        del_margin = int(round(16 * esc))

        for i in range(3):
            y = start_y + i * (card_h + gap)
            rect_card = pygame.Rect(start_x, y, card_w, card_h)
            rect_del = pygame.Rect(rect_card.right - del_w - del_margin, rect_card.centery - del_h // 2, del_w, del_h)
            rects_slots.append(rect_card)
            rects_borrar.append(rect_del)

        ventana.fill((14, 16, 22))
        pos_mouse = mouse_a_pantalla(pygame.mouse.get_pos())
        slots = listar_slots()

        txt_tit = fuente_tit.render("SELECCIONA TU PARTIDA", True, (255, 215, 0))
        ventana.blit(txt_tit, txt_tit.get_rect(center=(ancho // 2, int(round(62 * esc)))))

        txt_sub = fuente_sub.render(
            "Haz clic en una ranura (o presiona 1, 2 o 3)  |  [F5] guarda  |  [F11] Pantalla completa",
            True,
            (175, 180, 195),
        )
        ventana.blit(txt_sub, txt_sub.get_rect(center=(ancho // 2, int(round(104 * esc)))))

        radio_card = max(8, int(round(12 * esc)))
        radio_del = max(6, int(round(8 * esc)))
        borde_card = max(2, int(round(2 * esc)))

        for idx in range(3):
            slot_id = idx + 1
            datos = slots[slot_id]
            rect_c = rects_slots[idx]
            rect_d = rects_borrar[idx]

            hover_del = (datos is not None) and rect_d.collidepoint(pos_mouse)
            hover_card = rect_c.collidepoint(pos_mouse) and not hover_del

            bg_color = (38, 44, 58) if hover_card else (24, 28, 38)
            borde_color = (255, 215, 0) if hover_card else (90, 96, 115)

            pygame.draw.rect(ventana, bg_color, rect_c, border_radius=radio_card)
            pygame.draw.rect(ventana, borde_color, rect_c, borde_card, border_radius=radio_card)

            pad_x = int(round(22 * esc))
            pad_y1 = int(round(18 * esc))
            pad_y2 = int(round(56 * esc))

            lbl_slot = fuente_slot.render(f"RANURA {slot_id}", True, (255, 215, 0))
            ventana.blit(lbl_slot, (rect_c.x + pad_x, rect_c.y + pad_y1))

            if datos is None:
                lbl_estado = fuente_btn.render(
                    "[ RANURA VACÍA — CLIC PARA NUEVA PARTIDA ($5.000) ]", True, (110, 235, 150)
                )
                ventana.blit(lbl_estado, (rect_c.x + pad_x, rect_c.y + pad_y2))
            else:
                saldo_fmt = f"{datos['saldo']:,}".replace(",", ".")
                color_plata = (110, 245, 155) if datos["saldo"] > 0 else (255, 95, 95)
                lbl_plata = fuente_slot.render(f"Dinero: ${saldo_fmt}", True, color_plata)
                ventana.blit(lbl_plata, (rect_c.x + pad_x + lbl_slot.get_width() + int(round(28 * esc)), rect_c.y + pad_y1))

                fecha = datos.get("fecha", "Sin fecha")
                lbl_meta = fuente_meta.render(
                    f"Último guardado: {fecha}   |   Posición: ({datos['pos_x']}, {datos['pos_y']})",
                    True,
                    (190, 195, 210),
                )
                ventana.blit(lbl_meta, (rect_c.x + pad_x, rect_c.y + pad_y2))

                del_color = (210, 60, 60) if hover_del else (145, 42, 42)
                pygame.draw.rect(ventana, del_color, rect_d, border_radius=radio_del)
                pygame.draw.rect(ventana, (255, 200, 200), rect_d, 1, border_radius=radio_del)
                txt_del = fuente_meta.render("Borrar", True, (255, 255, 255))
                ventana.blit(txt_del, txt_del.get_rect(center=rect_d.center))

        pygame.display.update()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None

            if event.type == pygame.VIDEORESIZE and not menu_ajustes.pantalla_completa:
                menu_ajustes.res_actual = (max(640, event.w), max(480, event.h))
                ventana = crear_ventana_hd(menu_ajustes.res_actual, pantalla_completa=False)

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos_clic = mouse_a_pantalla(event.pos)
                for idx in range(3):
                    slot_id = idx + 1
                    if slots[slot_id] is not None and rects_borrar[idx].collidepoint(pos_clic):
                        borrar_slot(slot_id)
                        break
                    if rects_slots[idx].collidepoint(pos_clic):
                        seleccionar_slot(slot_id)
                        return slots[slot_id] if slots[slot_id] is not None else nueva_partida(slot_id)

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11:
                    menu_ajustes.pantalla_completa = not menu_ajustes.pantalla_completa
                    ventana = menu_ajustes.aplicar_pantalla()
                    menu_ajustes.guardar()
                elif event.key == pygame.K_ESCAPE:
                    if pygame.time.get_ticks() - t_inicio_menu > 450:
                        return None
                elif event.key in mapa_teclas_slot:
                    slot_id = mapa_teclas_slot[event.key]
                    seleccionar_slot(slot_id)
                    return slots[slot_id] if slots[slot_id] is not None else nueva_partida(slot_id)


### SECCION DE OBJETOS ###

# Mesas de Póker (cada coordenada genera 1 mesa individual)
coords_mesas_poker = [
    (750, 200),
    (1300, 200),
]

mesas_poker = []
for px, py in coords_mesas_poker:
    mp = ObjetoInteractuable(
        x=px, y=py,
        nombre="Mesa de Póker",
        nombre_imagen="mesa_cartas.png",
        ancho=220, alto=120,
        tipo_minijuego="poker",
    )
    mesas_poker.append(mp)

# Tragamonedas (cada coordenada genera 1 central + 1 a 50px a la izquierda + 1 a 50px a la derecha)
img_traga_raw = pygame.image.load(os.path.join("assets", "tragaPERRAS.png"))
w_traga, h_traga = img_traga_raw.get_size()
alto_traga = 84
ancho_traga = max(1, round(w_traga * (alto_traga / h_traga)))

coords_tragamonedas = [
    (750, 750),
    (750, 850),
]

tragamonedas = []
for idx, (tx, ty) in enumerate(coords_tragamonedas):
    for offset_traga_x in (-50, 0, 50):
        t = ObjetoInteractuable(
            x=tx + offset_traga_x,
            y=ty,
            nombre="Tragamonedas",
            nombre_imagen="tragaPERRAS.png",
            ancho=ancho_traga,
            alto=alto_traga,
            tipo_minijuego="tragamonedas",
        )
        t.agregar_luz(radio=185, color=(245, 248, 255), parpadeo=True)
        # Una sola fuente de sonido centrada evita que las 6 máquinas saturen SDL_mixer
        if idx == 0 and offset_traga_x == 0:
            t.agregar_sonido("tragamonedas_loop.wav", radio=380, vol_max=0.65)
        tragamonedas.append(t)

# Puerta 1: Casino principal (conectada a la Ruleta Rusa)
puerta_baño = PuertaInteractuable(
    x=1000,
    y=-96,
    alto=96,
    nombre="Puerta del Baño",
    nombre_imagen="baño.png",
    tipo_minijuego="ruleta_rusa",
)

# Puerta 2: Sala oculta aparte del casino (~1269, 473, conectada a los Backrooms)
puerta_baño_backrooms = PuertaInteractuable(
    x=1242,
    y=404,
    alto=96,
    nombre="Puerta del Baño",
    nombre_imagen="baño.png",
    tipo_minijuego="backrooms",
)

coords_mesas = [
    (100, 900),
    (100, 800),
    (100, 700),
    (400, 900),
    (400, 800),
    (400, 700),
    (100, 300),
    (100, 200),
    (100, 100),
    (400, 300),
    (400, 200),
    (400, 100),
    (1450,610),
    (1100, 920)
]

mesas_y_sillas = []
for mx, my in coords_mesas:
    m = Objeto(x=mx, y=my, nombre="Mesa", nombre_imagen="mesa.png", ancho=130, alto=130)

    s_izq = Objeto(x=mx, y=my, nombre="Silla", nombre_imagen="silla.png", ancho=130, alto=130)
    dx_izq = (m.hitbox.left - 10) - s_izq.hitbox.right
    s_izq.shape.x += dx_izq
    s_izq.hitbox.x += dx_izq

    s_der = Objeto(x=mx, y=my, nombre="Silla", nombre_imagen="silla.png", ancho=130, alto=130)
    s_der.image = pygame.transform.flip(s_der.image, True, False)
    dx_der = (m.hitbox.right + 10) - s_der.hitbox.left
    s_der.shape.x += dx_der
    s_der.hitbox.x += dx_der

    mesas_y_sillas.extend([m, s_izq, s_der])


#### SECCION DE SUELOS Y PAREDES ####
def cargar_sector(nombre_imagen, ancho_sector=500, alto_sector=500):
    ruta = os.path.join("assets", nombre_imagen)
    imagen = pygame.image.load(ruta).convert()
    return pygame.transform.scale(imagen, (ancho_sector, alto_sector))


piso_madera_500 = cargar_sector("piso_madera.png")
piso_casino_500 = cargar_sector("piso_casino.png")

sectores_mapa = [
    (piso_madera_500, (0, 0)),
    (piso_madera_500, (0, 500)),
    (piso_casino_500, (500, 500)),
    (piso_casino_500, (500, 0)),
    (piso_casino_500, (1000, 0)),
    (piso_madera_500, (1000, 500)),
]

# --- PAREDES Y VENTANAS ---
pared_norte_madera = Pared(0, -110, 500, 110, "pared.png")
pared_norte_casino = Pared(500, -110, 1000, 110, "pared_casino.png")
ventana_madera = Ventana(205, -96, 90, 72, "ventana.png").agregar_haz_luz(
    color=(205, 220, 195)
)

pared_vert_arriba = ParedVertical(484, -110, 16, 530, "pared_vertical.png", alto_colision=420)
pared_vert_abajo = ParedVertical(484, 560, 16, 440, "pared_vertical.png", alto_colision=440)

pared_sala_norte = Pared(1000, 390, 500, 110, "pared.png")
pared_sala_vert_arriba = ParedVertical(984, 390, 16, 260, "pared_vertical.png", alto_colision=150)
pared_sala_vert_abajo = ParedVertical(984, 790, 16, 210, "pared_vertical.png", alto_colision=210)
PAREDES_SALA_OCULTA = (pared_sala_norte, pared_sala_vert_arriba, pared_sala_vert_abajo)

# Evita que pared_sala_norte tape la segunda puerta al empatar ambos en bottom=500
puerta_baño_backrooms.hitbox.bottom = pared_sala_norte.hitbox.bottom + 2

carteles_neon = generar_neones_pared(x_inicio=560, x_fin=1440, y_base=-78, separacion=175, tamano=36)
paredes = [
    pared_norte_madera,
    pared_norte_casino,
    ventana_madera,
    pared_vert_arriba,
    pared_vert_abajo,
    pared_sala_norte,
    pared_sala_vert_arriba,
    pared_sala_vert_abajo,
]

ZONA_SALA_OCULTA = pygame.Rect(992, 500, 508, 500)
RECT_VISUAL_SALA_OCULTA = pygame.Rect(984, 390, 516, 610)

# --- LUCES DEL MAPA ---
luz_salon_casino = ZonaLuz(x=0, y=-120, ancho=500, alto=1120, color=(135, 130, 115), difuminado=45)
luz_sala_oculta = Luz(x=1250, y=750, radio=300, color=(255, 215, 150), parpadeo=False)
luz_baño = Luz(x=1025, y=3, radio=300, color=(255, 215, 150), parpadeo=True)
luces_mapa = [luz_salon_casino, luz_sala_oculta, luz_baño]
sonidos_mapa = []

#### NPCS ####
pelao_qliao = NPC(
    550, 600,
    "Pelao qliao",
    "calvo.png",
    "eres un pelao, bastante, mala persona, un guardia, dentro de un casino, que solamente te responde mal, o muy poco, sin ninguna groseria, pero a veces te responde solo con... nisiquiera te quiere responder, y recordaras todo lo que dice el jugador, a veces podria hablar mucho pero no es tan frecuente, depende de con la amabilidad que le hable",
)
pelao_qliao_gemelo = NPC(
    550, 370,
    "Pelao qliao (Gemelo)",
    "calvo.png",
    "eres un pelao, bastante, mala persona, un guardia, dentro de un casino, que solamente te responde mal, o muy poco, sin ninguna groseria, pero a veces te responde solo con... nisiquiera te quiere responder, y recordaras todo lo que dice el jugador, a veces podria hablar mucho pero no es tan frecuente, depende de con la amabilidad que le hable",
)

don_lucho = NPC(
    750, 130,
    "Don Lucho",
    "Don_Lucho.png",
    "eres don lucho, un crack, jugador de poker, y tambien crupier, que jugara contigo cuando quieras joder, aunque eres amable, educado, y eso crack ",
)
don_gustavo = NPC(
    1300, 130,
    "Don Gustavo",
    "Don_Gustavo.png",
    "Eres don gustavo, una de comienzas todas las frases con, my name is gustavo, but you can call me sus, eres crupier de un casino, y te gusta agarrar pal webeo a la gente .",
)
argentino = NPCJugador(
    1450, 550,
    "Argentino",
    "argentino.png",
    "Eres un argentino fanático a muerte del Truco, bien chamuyero y buena onda. Recuerda todo lo que te dice el jugador y responde en máximo 3 oraciones con jerga argentina.",
    tipo_minijuego="truco",
    texto_invitacion="¿Qué hacés, che? ¿Charlamos un rato o nos echamos un Truco?",
)

ajedrecista = NPCJugador(
    1100, 850,
    "Ajedrecista",
    "ajedrecista.png",
    "Eres un ajedrecista calculador, tranquilo y algo filosófico dentro de un casino. Recuerda todo lo que te dice el jugador y responde en máximo 3 oraciones.",
    tipo_minijuego="ajedrez",
    texto_invitacion="Las piezas ya están listas. ¿Conversamos o jugamos una partida de ajedrez?",
)

prestamista = NPC(
    1450, 300,
    "Prestamista",
    "prestamista.png",
    "Eres un prestamista directo.",
)

gato = NPCJugador(
    50, 850,
    "José Manuel (Campeón de Carioca)",
    "gato.png",
    "Miau.",
    tipo_minijuego="carioca",
    texto_invitacion="Miau. (Tiene un mazo de Carioca entre las patas)",
)

npcs = [pelao_qliao, pelao_qliao_gemelo, don_lucho, don_gustavo, argentino, ajedrecista, prestamista, gato]
objetos = mesas_y_sillas
objetos_interactuables = mesas_poker + tragamonedas + [puerta_baño]
obstaculos = [
    pelao_qliao,
    pelao_qliao_gemelo,
    don_lucho,
    don_gustavo,
    argentino,
    ajedrecista,
    prestamista,
    gato,
] + mesas_poker + tragamonedas + objetos + paredes
entidades_estaticas = npcs + objetos_interactuables + objetos + paredes + carteles_neon
sistema_luces.definir_oclusores(paredes + objetos + objetos_interactuables)
sistema_luces.preparar(luces_mapa, entidades_estaticas)
sistema_sombras.preparar(luces_mapa, entidades_estaticas)
sistema_particulas.preparar(luces_mapa, entidades_estaticas)

datos_partida = pantalla_seleccion_partida()
if datos_partida is None:
    pygame.quit()
    raise SystemExit

jugador = Jugador(datos_partida.get("pos_x", 100), datos_partida.get("pos_y", 100))
sistema_sombras.precalentar(
    entidades=[jugador] + npcs + objetos_interactuables + objetos,
    personajes=[jugador] + npcs,
)
caja_dialogo = CajaDialogo()
sistema_prestamos = SistemaPrestamos(prestamista=prestamista.nombre, duracion_seg=15 * 60)
sistema_prestamos.sincronizar_slot(forzar=True)
sistema_logros = SistemaLogros()
sistema_logros.sincronizar_slot(forzar=True)
ultimo_saldo_verificado = obtener_saldo()
sistema_logros.verificar_dinero(ganancia_neta=0, saldo_total=ultimo_saldo_verificado, volumen_sfx=menu_ajustes.vol_sfx)
flotantes_dinero = AdministradorFlotantes()
flotantes_dinero.reiniciar_seguimiento(ultimo_saldo_verificado)
menu_ajustes.aplicar_audio(sistema_sonido, caja_dialogo, objetos_interactuables)
iniciar_musica_fondo()

npc_actual = None
objeto_actual = None
modo_prestamo = None  # "pedir" | "pagar" | None
texto_monto_prestamo = ""
tiempo_aviso_guardado = 0
ignorar_esc_hasta = 0
progreso_sala = 1.0 if ZONA_SALA_OCULTA.collidepoint(jugador.hitbox.center) else 0.0
acum_mov_x = 0.0
acum_mov_y = 0.0
puerta_backrooms_visible = False

btn_jugar_rect = pygame.Rect(0, 0, 130, 38)
btn_salir_rect = pygame.Rect(0, 0, 130, 38)

btn_npc_hablar_rect = pygame.Rect(0, 0, 145, 38)
btn_npc_jugar_rect = pygame.Rect(0, 0, 165, 38)
btn_npc_salir_rect = pygame.Rect(0, 0, 130, 38)


def jugador_en_sala_oculta():
    return ZONA_SALA_OCULTA.collidepoint(jugador.hitbox.center)


def entidad_pertenece_sala_oculta(entidad):
    if entidad is puerta_baño_backrooms:
        return True
    return ZONA_SALA_OCULTA.collidepoint(entidad.hitbox.center)


def actualizar_puerta_backrooms(visible):
    global puerta_backrooms_visible, entidades_estaticas
    visible = bool(visible)
    if puerta_backrooms_visible == visible:
        return
    puerta_backrooms_visible = visible
    if visible:
        if puerta_baño_backrooms not in objetos_interactuables:
            objetos_interactuables.append(puerta_baño_backrooms)
    else:
        if puerta_baño_backrooms in objetos_interactuables:
            objetos_interactuables.remove(puerta_baño_backrooms)
    entidades_estaticas = npcs + objetos_interactuables + objetos + paredes + carteles_neon


en_sala_previo = jugador_en_sala_oculta()
actualizar_puerta_backrooms(en_sala_previo and (random.random() < PROB_PUERTA_BACKROOMS))


def rellenar_negro_alfa(superficie, rect, alfa):
    a = int(round(alfa))
    if a <= 0:
        return
    recorte = rect.clip(superficie.get_rect())
    if recorte.width <= 0 or recorte.height <= 0:
        return
    if a >= 255:
        superficie.fill((0, 0, 0), recorte)
    else:
        surf_negro.set_alpha(a)
        superficie.blit(surf_negro, recorte.topleft, area=pygame.Rect(0, 0, recorte.width, recorte.height))


def dibujar_oscurecimiento_sala(superficie, offset_x, offset_y, alfa_sala):
    ancho_v, alto_v = superficie.get_size()
    vis = pygame.Rect(
        RECT_VISUAL_SALA_OCULTA.x - offset_x,
        RECT_VISUAL_SALA_OCULTA.y - offset_y,
        RECT_VISUAL_SALA_OCULTA.width,
        RECT_VISUAL_SALA_OCULTA.height,
    )

    alfa_tapa_sala = 255.0 - alfa_sala
    if alfa_tapa_sala > 0.5:
        rellenar_negro_alfa(superficie, vis, alfa_tapa_sala)

    if alfa_sala > 0.5:
        if vis.left > 0:
            rellenar_negro_alfa(superficie, pygame.Rect(0, 0, vis.left, alto_v), alfa_sala)
        if vis.right < ancho_v:
            rellenar_negro_alfa(superficie, pygame.Rect(vis.right, 0, ancho_v - vis.right, alto_v), alfa_sala)
        if vis.top > 0:
            rellenar_negro_alfa(superficie, pygame.Rect(vis.left, 0, vis.width, vis.top), alfa_sala)
        if vis.bottom < alto_v:
            rellenar_negro_alfa(superficie, pygame.Rect(vis.left, vis.bottom, vis.width, alto_v - vis.bottom), alfa_sala)


def guardar_progreso_actual(mostrar_banner=True):
    global tiempo_aviso_guardado
    guardar_partida(
        saldo=obtener_saldo(),
        pos_x=jugador.shape.x,
        pos_y=jugador.shape.y,
    )
    sistema_prestamos.guardar()
    sistema_logros.guardar()
    if mostrar_banner:
        tiempo_aviso_guardado = pygame.time.get_ticks() + 2000


def _obtener_superficies_hud(ancho, alto):
    clave = (ancho, alto)
    if clave not in _CACHE_HUD_SURFS:
        sombra = pygame.Surface((ancho, alto), pygame.SRCALPHA)
        sombra.fill((0, 0, 0, 175))
        fondo = pygame.Surface((ancho, alto), pygame.SRCALPHA)
        fondo.fill((14, 16, 22, 230))
        _CACHE_HUD_SURFS[clave] = (sombra, fondo)
    return _CACHE_HUD_SURFS[clave]


def dibujar_hud_superior_izquierdo(superficie, pos_mouse):
    saldo = obtener_saldo()
    slot_id = obtener_slot_activo()
    esc = max(0.85, superficie.get_height() / float(constantes.alto_ventana))
    margen = int(round(14 * esc))
    alto_caja = max(28, int(round(32 * esc)))

    clave = (saldo, slot_id, alto_caja)
    if _CACHE_HUD_TEXTO["clave"] != clave:
        saldo_fmt = f"${saldo:,}".replace(",", ".")
        f_slot = obtener_fuente_hd(13 * esc, bold=True, mono=True)
        f_plata = obtener_fuente_hd(18 * esc, bold=True, mono=True)

        color_plata = (115, 255, 155) if saldo > 0 else (255, 85, 85)
        color_borde = (245, 245, 245)

        lbl_slot = f_slot.render(f"S{slot_id}", True, (245, 245, 245))
        lbl_plata = f_plata.render(saldo_fmt, True, color_plata)

        pad_x = int(round(10 * esc))
        separacion = int(round(16 * esc))
        ancho_caja = pad_x + lbl_slot.get_width() + separacion + lbl_plata.get_width() + pad_x
        sombra_off = max(2, int(round(3 * esc)))

        surf_hud = pygame.Surface((ancho_caja + sombra_off, alto_caja + sombra_off), pygame.SRCALPHA)
        sombra, fondo = _obtener_superficies_hud(ancho_caja, alto_caja)
        surf_hud.blit(sombra, (sombra_off, sombra_off))
        surf_hud.blit(fondo, (0, 0))
        pygame.draw.rect(surf_hud, color_borde, (0, 0, ancho_caja, alto_caja), max(2, int(round(2 * esc))))

        sep_x = pad_x + lbl_slot.get_width() + (separacion // 2)
        pygame.draw.line(
            surf_hud,
            (180, 180, 180),
            (sep_x, int(round(6 * esc))),
            (sep_x, alto_caja - int(round(7 * esc))),
            1,
        )
        surf_hud.blit(lbl_slot, (pad_x, alto_caja // 2 - lbl_slot.get_height() // 2))
        surf_hud.blit(lbl_plata, (sep_x + (separacion // 2), alto_caja // 2 - lbl_plata.get_height() // 2))

        _CACHE_HUD_TEXTO["clave"] = clave
        _CACHE_HUD_TEXTO["surf"] = surf_hud
        _CACHE_HUD_TEXTO["ancho"] = ancho_caja

    superficie.blit(_CACHE_HUD_TEXTO["surf"], (margen, margen))
    derecha_caja = margen + _CACHE_HUD_TEXTO["ancho"]

    # Ruedita de ajustes y botón de logros escalados a HD
    gap_btn = int(round(8 * esc))
    menu_ajustes.dibujar_boton_hud(superficie, derecha_caja + gap_btn, margen, pos_mouse, alto_boton=alto_caja)
    sistema_logros.dibujar_boton_hud(
        superficie,
        menu_ajustes.boton_rect.right + gap_btn,
        margen,
        pos_mouse,
        alto_boton=alto_caja,
    )

    if pygame.time.get_ticks() < tiempo_aviso_guardado:
        f_aviso = obtener_fuente_hd(13 * esc, bold=True, mono=True)
        aviso = f_aviso.render("GUARDADO [F5]", True, (115, 255, 155))
        superficie.blit(aviso, (margen + 2, margen + alto_caja + int(round(6 * esc))))


def dibujar_indicador_interaccion(superficie, offset_x, offset_y, dentro_sala):
    if caja_dialogo.activo or menu_ajustes.abierto or sistema_logros.abierto:
        return

    objetivo = None
    for entidad in npcs + objetos_interactuables:
        if entidad_pertenece_sala_oculta(entidad) != dentro_sala:
            continue
        if jugador.hitbox.colliderect(entidad.hitbox.inflate(35, 35)):
            objetivo = entidad
            break

    if objetivo is None:
        return

    rebote = int(math.sin(pygame.time.get_ticks() * 0.0032) * 3)
    cx = objetivo.hitbox.centerx - offset_x
    cy = objetivo.shape.top - 18 + rebote - offset_y

    f_tag = obtener_fuente_hd(13, bold=True, mono=True)
    lbl = f_tag.render("X", True, (255, 255, 255))
    lado = max(lbl.get_width(), lbl.get_height()) + 10
    caja = pygame.Rect(0, 0, lado, lado)
    caja.center = (cx, cy)

    superficie.fill((0, 0, 0), caja.move(2, 2))
    superficie.fill((14, 16, 22), caja)
    pygame.draw.rect(superficie, (245, 245, 245), caja, 1)
    superficie.blit(lbl, lbl.get_rect(center=caja.center))


def actualizar_rects_botones_minijuego(superficie):
    esc = max(0.85, superficie.get_height() / float(constantes.alto_ventana))
    bw = int(round(138 * esc))
    bh = int(round(38 * esc))
    gap = int(round(12 * esc))
    y_btn = caja_dialogo.rect.top - bh - int(round(12 * esc))
    btn_salir_rect.size = (bw, bh)
    btn_salir_rect.topright = (caja_dialogo.rect.right, y_btn)
    btn_jugar_rect.size = (bw, bh)
    btn_jugar_rect.topright = (btn_salir_rect.left - gap, y_btn)
    return esc


def dibujar_botones_minijuego(superficie, pos_mouse):
    esc = actualizar_rects_botones_minijuego(superficie)
    f_btn = obtener_fuente_hd(16 * esc, bold=True, mono=False)
    rad = max(6, int(round(8 * esc)))
    borde = max(2, int(round(2 * esc)))

    hover_jugar = btn_jugar_rect.collidepoint(pos_mouse)
    color_jugar = (65, 185, 95) if hover_jugar else (45, 145, 70)
    pygame.draw.rect(superficie, color_jugar, btn_jugar_rect, border_radius=rad)
    pygame.draw.rect(superficie, (220, 255, 225), btn_jugar_rect, borde, border_radius=rad)
    txt_jugar = f_btn.render("Jugar [Enter]", True, (255, 255, 255))
    superficie.blit(txt_jugar, txt_jugar.get_rect(center=btn_jugar_rect.center))

    hover_salir = btn_salir_rect.collidepoint(pos_mouse)
    color_salir = (190, 65, 65) if hover_salir else (140, 45, 45)
    pygame.draw.rect(superficie, color_salir, btn_salir_rect, border_radius=rad)
    pygame.draw.rect(superficie, (255, 210, 210), btn_salir_rect, borde, border_radius=rad)
    txt_salir = f_btn.render("Salir [ESC]", True, (255, 255, 255))
    superficie.blit(txt_salir, txt_salir.get_rect(center=btn_salir_rect.center))


def actualizar_rects_botones_npc_jugador(superficie):
    esc = max(0.85, superficie.get_height() / float(constantes.alto_ventana))
    bh = int(round(38 * esc))
    gap = int(round(10 * esc))
    y_btn = caja_dialogo.rect.top - bh - int(round(12 * esc))

    bw_salir = int(round(128 * esc))
    bw_jugar = int(round(176 * esc))
    bw_hablar = int(round(150 * esc))

    btn_npc_salir_rect.size = (bw_salir, bh)
    btn_npc_salir_rect.topright = (caja_dialogo.rect.right, y_btn)

    btn_npc_jugar_rect.size = (bw_jugar, bh)
    btn_npc_jugar_rect.topright = (btn_npc_salir_rect.left - gap, y_btn)

    btn_npc_hablar_rect.size = (bw_hablar, bh)
    btn_npc_hablar_rect.topright = (btn_npc_jugar_rect.left - gap, y_btn)
    return esc


def dibujar_botones_npc_jugador(superficie, pos_mouse, npc):
    esc = actualizar_rects_botones_npc_jugador(superficie)
    f_btn = obtener_fuente_hd(15 * esc, bold=True, mono=False)
    rad = max(6, int(round(8 * esc)))
    borde = max(2, int(round(2 * esc)))

    if not caja_dialogo.escribiendo:
        hover_hablar = btn_npc_hablar_rect.collidepoint(pos_mouse)
        color_hablar = (60, 130, 215) if hover_hablar else (42, 95, 165)
        pygame.draw.rect(superficie, color_hablar, btn_npc_hablar_rect, border_radius=rad)
        pygame.draw.rect(superficie, (210, 235, 255), btn_npc_hablar_rect, borde, border_radius=rad)
        txt_hablar = f_btn.render("Hablar [Enter]", True, (255, 255, 255))
        superficie.blit(txt_hablar, txt_hablar.get_rect(center=btn_npc_hablar_rect.center))

    etiqueta_jugar = ETIQUETAS_MINIJUEGOS_NPC.get(npc.tipo_minijuego, "Jugar [J]")
    if caja_dialogo.escribiendo:
        etiqueta_jugar = etiqueta_jugar.replace(" [J]", "")
    hover_jugar = btn_npc_jugar_rect.collidepoint(pos_mouse)
    color_jugar = (65, 185, 95) if hover_jugar else (45, 145, 70)
    pygame.draw.rect(superficie, color_jugar, btn_npc_jugar_rect, border_radius=rad)
    pygame.draw.rect(superficie, (220, 255, 225), btn_npc_jugar_rect, borde, border_radius=rad)
    txt_jugar = f_btn.render(etiqueta_jugar, True, (255, 255, 255))
    superficie.blit(txt_jugar, txt_jugar.get_rect(center=btn_npc_jugar_rect.center))

    hover_salir = btn_npc_salir_rect.collidepoint(pos_mouse)
    color_salir = (190, 65, 65) if hover_salir else (140, 45, 45)
    pygame.draw.rect(superficie, color_salir, btn_npc_salir_rect, border_radius=rad)
    pygame.draw.rect(superficie, (255, 210, 210), btn_npc_salir_rect, borde, border_radius=rad)
    txt_salir = f_btn.render("Salir [ESC]", True, (255, 255, 255))
    superficie.blit(txt_salir, txt_salir.get_rect(center=btn_npc_salir_rect.center))


def interactuar_con_npc(npc):
    global npc_actual, objeto_actual, modo_prestamo, texto_monto_prestamo
    global mover_arriba, mover_abajo, mover_derecha, mover_izquierda

    npc_actual = npc
    objeto_actual = None
    mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False

    if npc == prestamista:
        if sistema_prestamos.activo:
            fmt = f"${sistema_prestamos.monto_adeudado:,}".replace(",", ".")
            modo_prestamo = "pagar"
            caja_dialogo.mostrar_mensaje(
                prestamista.nombre,
                f"Me debes {fmt}. ¿Me los devuelves ahora?",
            )
        elif sistema_prestamos.cooldown_seg > 0:
            mins = int(math.ceil(sistema_prestamos.cooldown_seg / 60.0))
            modo_prestamo = None
            caja_dialogo.mostrar_mensaje(
                prestamista.nombre,
                f"Ahora no. Vuelve en {mins} min.",
            )
        else:
            modo_prestamo = "pedir"
            texto_monto_prestamo = ""
            caja_dialogo.mostrar_mensaje(prestamista.nombre, "¿Cuánto quieres?")
    elif isinstance(npc, NPCJugador):
        modo_prestamo = None
        caja_dialogo.mostrar_mensaje(npc.nombre, npc.texto_invitacion)
    else:
        modo_prestamo = None
        caja_dialogo.iniciar_chat(npc.nombre)


def ejecutar_minijuego(obj_o_tipo, desde_debug=False):
    global objeto_actual, npc_actual, ventana, ignorar_esc_hasta, ultimo_saldo_verificado
    objeto_actual = None
    npc_actual = None
    caja_dialogo.ocultar()

    if isinstance(obj_o_tipo, str):
        tipo_minijuego = obj_o_tipo
        nombre_juego = NOMBRES_MINIJUEGOS.get(tipo_minijuego, tipo_minijuego.capitalize())
    else:
        tipo_minijuego = obj_o_tipo.tipo_minijuego
        nombre_juego = obj_o_tipo.nombre

    if not desde_debug and tipo_minijuego in ("poker", "tragamonedas", "ruleta_rusa"):
        if obtener_saldo() <= 0:
            caja_dialogo.mostrar_mensaje(nombre_juego, "No te queda ni un peso ($0). ¡Quedaste en la ruina!")
            return

    saldo_antes = obtener_saldo()
    sistema_sonido.pausar_todo(True)
    if _musica_cargada:
        pygame.mixer.music.pause()
    guardar_progreso_actual(mostrar_banner=False)

    # Póker y Truco usan 800x600; Carioca usa >=1100x740; Backrooms abre en pantalla completa; Ajedrez hereda el modo actual.
    cambio_ventana = False
    if tipo_minijuego in ("poker", "truco"):
        if ventana.get_size() != (constantes.ancho_ventana, constantes.alto_ventana) or menu_ajustes.pantalla_completa:
            ventana = crear_ventana_hd((constantes.ancho_ventana, constantes.alto_ventana), pantalla_completa=False)
            cambio_ventana = True
    elif tipo_minijuego == "carioca":
        w_act, h_act = ventana.get_size()
        if w_act < 1100 or h_act < 740 or menu_ajustes.pantalla_completa:
            w_car = min(max(1100, w_act), resolucion_max_monitor[0])
            h_car = min(max(740, h_act), resolucion_max_monitor[1])
            ventana = crear_ventana_hd((w_car, h_car), pantalla_completa=False)
            cambio_ventana = True
    elif tipo_minijuego == "backrooms":
        if not menu_ajustes.pantalla_completa:
            ventana = crear_ventana_hd(resolucion_max_monitor, pantalla_completa=True)
            cambio_ventana = True

    resultado = None
    if tipo_minijuego == "poker":
        resultado = iniciar_poker(ventana)
    elif tipo_minijuego == "tragamonedas":
        resultado = iniciar_tragamonedas(ventana)
    elif tipo_minijuego == "ruleta_rusa":
        resultado = iniciar_ruleta_rusa(ventana)
    elif tipo_minijuego == "ajedrez":
        resultado = iniciar_ajedrez(ventana, elo=1350)
    elif tipo_minijuego == "backrooms":
        resultado = iniciar_backrooms(ventana)
        sistema_logros.desbloquear("backrooms", volumen_sfx=menu_ajustes.vol_sfx)
    elif tipo_minijuego == "truco":
        resultado = iniciar_truco(ventana, volumen_sfx=menu_ajustes.vol_sfx)
    elif tipo_minijuego == "carioca":
        resultado = iniciar_carioca(ventana)

    if cambio_ventana:
        ventana = menu_ajustes.aplicar_pantalla()
    else:
        ventana = pygame.display.get_surface() or ventana

    # Evita que el ESC/X con el que saliste del minijuego cierre el casino por repetición de tecla
    pygame.key.set_repeat()
    pygame.event.pump()
    pygame.event.clear([
        pygame.QUIT,
        pygame.KEYDOWN,
        pygame.KEYUP,
        pygame.MOUSEBUTTONDOWN,
        pygame.MOUSEBUTTONUP,
    ])
    pygame.key.set_repeat(400, 35)
    ignorar_esc_hasta = pygame.time.get_ticks() + 600

    sistema_sonido.pausar_todo(False)
    if _musica_cargada:
        pygame.mixer.music.unpause()
    menu_ajustes.aplicar_audio(sistema_sonido, caja_dialogo, objetos_interactuables)

    saldo_actual = obtener_saldo()
    diferencia = saldo_actual - saldo_antes
    if diferencia != 0:
        flotantes_dinero.agregar(jugador.hitbox.centerx, jugador.shape.top - 14, diferencia)
        flotantes_dinero.reiniciar_seguimiento(saldo_actual)

    sistema_logros.verificar_dinero(
        ganancia_neta=diferencia,
        saldo_total=saldo_actual,
        volumen_sfx=menu_ajustes.vol_sfx,
    )
    ultimo_saldo_verificado = saldo_actual
    guardar_progreso_actual(mostrar_banner=True)

    saldo_fmt = f"{saldo_actual:,}".replace(",", ".")

    if resultado == "ganaste":
        caja_dialogo.mostrar_mensaje(nombre_juego, f"¡Ganaste! Ahora tienes ${saldo_fmt} en el bolsillo.")
    elif resultado == "perdiste":
        if saldo_actual <= 0:
            caja_dialogo.mostrar_mensaje(nombre_juego, "Perdiste todo... te quedaste en $0.")
        else:
            caja_dialogo.mostrar_mensaje(nombre_juego, f"Perdiste esta vez. Te quedan ${saldo_fmt}.")
    elif resultado == "empate":
        caja_dialogo.mostrar_mensaje(nombre_juego, "Empate.")


mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False
modo_plano = False
run = True

while run:
    dt = min(reloj.tick(menu_ajustes.fps if menu_ajustes.fps > 0 else 0), 50)
    escala_dt = dt / (1000.0 / 60.0)
    lienzo.fill((30, 30, 30))
    pos_mouse_hd = mouse_a_pantalla(pygame.mouse.get_pos())

    modal_abierto = menu_ajustes.abierto or sistema_logros.abierto
    delta_x = delta_y = 0
    if not caja_dialogo.activo and not modal_abierto:
        dir_x = (1 if mover_derecha else 0) - (1 if mover_izquierda else 0)
        dir_y = (1 if mover_abajo else 0) - (1 if mover_arriba else 0)
        acum_mov_x += dir_x * 5.0 * escala_dt
        acum_mov_y += dir_y * 5.0 * escala_dt
        delta_x = int(acum_mov_x)
        delta_y = int(acum_mov_y)
        acum_mov_x -= delta_x
        acum_mov_y -= delta_y
    else:
        acum_mov_x = 0.0
        acum_mov_y = 0.0

    jugador.movimiento(delta_x, delta_y, obstaculos)
    dentro_sala = jugador_en_sala_oculta()
    actualizar_volumen_musica(dentro_sala)

    if dentro_sala and not en_sala_previo:
        actualizar_puerta_backrooms(random.random() < PROB_PUERTA_BACKROOMS)
    elif not dentro_sala and en_sala_previo:
        actualizar_puerta_backrooms(False)
    en_sala_previo = dentro_sala

    objetivo_sala = 1.0 if dentro_sala else 0.0
    paso_fade = dt / 320.0
    if progreso_sala < objetivo_sala:
        progreso_sala = min(objetivo_sala, progreso_sala + paso_fade)
    elif progreso_sala > objetivo_sala:
        progreso_sala = max(objetivo_sala, progreso_sala - paso_fade)
    suave_sala = progreso_sala * progreso_sala * (3.0 - 2.0 * progreso_sala)
    alfa_sala = suave_sala * 255.0

    offset_x = jugador.shape.centerx - (constantes.ancho_ventana // 2)
    offset_y = jugador.shape.centery - (constantes.alto_ventana // 2)
    offset_x = max(-30, min(offset_x, constantes.ancho_mapa - constantes.ancho_ventana + 30))
    offset_y = max(-130, min(offset_y, constantes.alto_mapa - constantes.alto_ventana + 30))

    rect_camara = pygame.Rect(
        offset_x - 80,
        offset_y - 80,
        constantes.ancho_ventana + 160,
        constantes.alto_ventana + 160,
    )

    # 1. DIBUJAR EL SUELO POR SECTORES (solo sectores visibles en cámara)
    for img_sector, (mundo_x, mundo_y) in sectores_mapa:
        if rect_camara.colliderect(pygame.Rect(mundo_x, mundo_y, 500, 500)):
            lienzo.blit(img_sector, (mundo_x - offset_x, mundo_y - offset_y))

    # 2. PREPARAR ENTIDADES VISIBLES (saltando lo que está tapado por negro en sala oculta/casino)
    solo_sala = progreso_sala >= 1.0
    solo_casino = progreso_sala <= 0.0

    entidades_con_sombra = [jugador]
    personajes_visibles = [jugador]
    for npc in npcs:
        if solo_casino and entidad_pertenece_sala_oculta(npc):
            continue
        if solo_sala and not entidad_pertenece_sala_oculta(npc):
            continue
        if rect_camara.colliderect(npc.shape):
            entidades_con_sombra.append(npc)
            personajes_visibles.append(npc)

    for ent in objetos_interactuables + objetos:
        if solo_casino and entidad_pertenece_sala_oculta(ent):
            continue
        if solo_sala and not entidad_pertenece_sala_oculta(ent):
            continue
        if rect_camara.colliderect(ent.shape):
            entidades_con_sombra.append(ent)

    todas_las_entidades = list(entidades_con_sombra)
    for ent in paredes + carteles_neon:
        en_paredes_sala = ent in PAREDES_SALA_OCULTA
        if solo_sala and not en_paredes_sala:
            continue
        if solo_casino and en_paredes_sala:
            continue
        if rect_camara.colliderect(ent.shape):
            todas_las_entidades.append(ent)

    todas_las_entidades.sort(key=lambda entidad: entidad.hitbox.bottom)

    sistema_sombras.renderizar(
        lienzo,
        offset_x,
        offset_y,
        entidades=entidades_con_sombra,
        luces_sueltas=luces_mapa,
        jugadores_o_npcs=personajes_visibles,
    )

    # 3. DIBUJAR ENTIDADES ENCIMA DE SUS SOMBRAS
    for entidad in todas_las_entidades:
        entidad.draw(lienzo, offset_x, offset_y)

    # 4. LUCES, PARTÍCULAS Y AUDIO POSICIONAL
    sistema_luces.renderizar(
        lienzo,
        offset_x,
        offset_y,
        luces_sueltas=luces_mapa,
        entidades=todas_las_entidades,
    )
    if not solo_sala:
        for neon in carteles_neon:
            if rect_camara.colliderect(neon.shape):
                neon.dibujar_bloom(lienzo, offset_x, offset_y)
    sistema_particulas.actualizar_y_dibujar(lienzo, offset_x, offset_y, dt=dt)

    sistema_sonido.actualizar(
        oyente_x=jugador.hitbox.centerx,
        oyente_y=jugador.hitbox.centery,
        sonidos_sueltos=sonidos_mapa,
        entidades=todas_las_entidades,
    )

    # 4.5 FUNDIDO SUAVE ENTRE LA SALA OCULTA Y EL CASINO
    dibujar_oscurecimiento_sala(lienzo, offset_x, offset_y, alfa_sala)

    # 5. INDICADORES DEL MUNDO Y VOLCADO NÍTIDO A VENTANA HD
    dibujar_indicador_interaccion(lienzo, offset_x, offset_y, dentro_sala)
    if modo_plano:
        dibujar_plano_debug(
            lienzo,
            offset_x,
            offset_y,
            [jugador] + obstaculos,
            pos_mouse_mundo=pantalla_a_mundo(pos_mouse_hd),
        )

    saldo_actual_loop = obtener_saldo()
    flotantes_dinero.verificar_cambio_saldo(
        saldo_actual_loop,
        jugador.hitbox.centerx,
        jugador.shape.top - 14,
    )
    flotantes_dinero.update_y_draw(lienzo, dt, offset_x, offset_y)

    # Volcar mundo pixel-art nítido y dibujar TODA la interfaz a resolución nativa HD
    volcar_mundo_a_ventana()

    dibujar_hud_superior_izquierdo(ventana, pos_mouse_hd)

    if modo_plano and not caja_dialogo.activo and not modal_abierto:
        dibujar_menu_juegos_debug(ventana, pos_mouse_hd)

    aviso_vencimiento = sistema_prestamos.update(dt, jugador, pausado=modal_abierto)
    if aviso_vencimiento:
        npc_actual = None
        objeto_actual = None
        modo_prestamo = None
        caja_dialogo.mostrar_mensaje(prestamista.nombre, aviso_vencimiento)

    saldo_post_prestamo = obtener_saldo()
    if saldo_post_prestamo != ultimo_saldo_verificado:
        sistema_logros.verificar_dinero(
            ganancia_neta=0,
            saldo_total=saldo_post_prestamo,
            volumen_sfx=menu_ajustes.vol_sfx,
        )
        ultimo_saldo_verificado = saldo_post_prestamo

    sistema_logros.update(dt, volumen_sfx=menu_ajustes.vol_sfx)

    sistema_prestamos.dibujar_hud_superior(ventana)
    sistema_logros.dibujar_notificacion(ventana)
    caja_dialogo.draw(ventana)

    if caja_dialogo.activo and modo_prestamo is not None:
        sistema_prestamos.dibujar_interfaz_caja(ventana, caja_dialogo.rect, modo_prestamo, texto_monto_prestamo)

    if caja_dialogo.activo and objeto_actual is not None:
        dibujar_botones_minijuego(ventana, pos_mouse_hd)

    if caja_dialogo.activo and isinstance(npc_actual, NPCJugador):
        dibujar_botones_npc_jugador(ventana, pos_mouse_hd, npc_actual)

    menu_ajustes.draw(ventana, pos_mouse_hd)
    sistema_logros.draw(ventana, pos_mouse_hd)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            menu_ajustes.guardar()
            guardar_progreso_actual(mostrar_banner=False)
            run = False
            break

        if event.type == pygame.VIDEORESIZE and not menu_ajustes.pantalla_completa:
            menu_ajustes.res_actual = (max(640, event.w), max(480, event.h))
            ventana = crear_ventana_hd(menu_ajustes.res_actual, pantalla_completa=False)
            continue

        pos_evento_hd = mouse_a_pantalla(event.pos) if hasattr(event, "pos") else pos_mouse_hd

        if not sistema_logros.abierto:
            consumido_aj, cambio_pantalla = menu_ajustes.manejar_evento(
                event, pos_evento_hd, sistema_sonido, caja_dialogo, objetos_interactuables
            )
            if cambio_pantalla:
                ventana = menu_ajustes.aplicar_pantalla()
            if consumido_aj:
                if menu_ajustes.abierto:
                    mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False
                continue

        if not menu_ajustes.abierto:
            if sistema_logros.manejar_evento(event, pos_evento_hd):
                if sistema_logros.abierto:
                    mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False
                continue

        if modo_plano and not caja_dialogo.activo and not modal_abierto:
            juego_debug = manejar_evento_debug(event, pos_evento_hd, ventana.get_width())
            if juego_debug is not None:
                mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False
                ejecutar_minijuego(juego_debug, desde_debug=True)
                continue

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if caja_dialogo.activo and objeto_actual is not None:
                actualizar_rects_botones_minijuego(ventana)
                if btn_jugar_rect.collidepoint(pos_evento_hd):
                    mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False
                    ejecutar_minijuego(objeto_actual)
                elif btn_salir_rect.collidepoint(pos_evento_hd):
                    caja_dialogo.ocultar()
                    objeto_actual = None
            elif caja_dialogo.activo and isinstance(npc_actual, NPCJugador):
                actualizar_rects_botones_npc_jugador(ventana)
                if not caja_dialogo.escribiendo and btn_npc_hablar_rect.collidepoint(pos_evento_hd):
                    if npc_actual == gato:
                        caja_dialogo.mostrar_mensaje(gato.nombre, "Miau.")
                    else:
                        caja_dialogo.iniciar_chat(npc_actual.nombre)
                elif btn_npc_jugar_rect.collidepoint(pos_evento_hd):
                    mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False
                    ejecutar_minijuego(npc_actual)
                elif btn_npc_salir_rect.collidepoint(pos_evento_hd):
                    caja_dialogo.ocultar()
                    npc_actual = None
            elif modo_plano:
                wx, wy = pantalla_a_mundo(pos_evento_hd)
                coord_real = (wx + offset_x, wy + offset_y)
                print(f"Coordenada exacta del mapa: {coord_real}")
            elif not caja_dialogo.activo and not modal_abierto:
                wx, wy = pantalla_a_mundo(pos_evento_hd)
                punto_mapa = (wx + offset_x, wy + offset_y)
                for npc in npcs:
                    if entidad_pertenece_sala_oculta(npc) != dentro_sala:
                        continue
                    if npc.shape.collidepoint(punto_mapa) and jugador.hitbox.colliderect(npc.hitbox.inflate(80, 80)):
                        interactuar_con_npc(npc)
                        break

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F11:
                menu_ajustes.pantalla_completa = not menu_ajustes.pantalla_completa
                ventana = menu_ajustes.aplicar_pantalla()
                menu_ajustes.guardar()
                continue

            # --- MODO PEDIR O PAGAR PRÉSTAMO CON EL PRESTAMISTA ---
            if caja_dialogo.activo and modo_prestamo == "pedir":
                if event.key == pygame.K_RETURN:
                    monto_pedir = int(texto_monto_prestamo) if texto_monto_prestamo else 2000
                    ok_prestamo, resp = sistema_prestamos.solicitar_prestamo(
                        jugador, monto=monto_pedir, volumen_sfx=menu_ajustes.vol_sfx
                    )
                    if ok_prestamo:
                        sistema_logros.verificar_prestamo(monto_pedir, volumen_sfx=menu_ajustes.vol_sfx)
                    modo_prestamo = None
                    texto_monto_prestamo = ""
                    caja_dialogo.mostrar_mensaje(prestamista.nombre, resp)
                elif event.key == pygame.K_BACKSPACE:
                    texto_monto_prestamo = texto_monto_prestamo[:-1]
                elif event.key in (pygame.K_UP, pygame.K_RIGHT):
                    actual = int(texto_monto_prestamo) if texto_monto_prestamo else 2000
                    texto_monto_prestamo = str(min(sistema_prestamos.monto_maximo, actual + 500))
                elif event.key in (pygame.K_DOWN, pygame.K_LEFT):
                    actual = int(texto_monto_prestamo) if texto_monto_prestamo else 2000
                    texto_monto_prestamo = str(max(sistema_prestamos.monto_minimo, actual - 500))
                elif event.key in (pygame.K_ESCAPE, pygame.K_x):
                    modo_prestamo = None
                    texto_monto_prestamo = ""
                    caja_dialogo.ocultar()
                    npc_actual = None
                elif event.unicode.isdigit() and len(texto_monto_prestamo) < 5:
                    nuevo = texto_monto_prestamo + event.unicode
                    if int(nuevo) <= sistema_prestamos.monto_maximo:
                        texto_monto_prestamo = str(int(nuevo))
                    else:
                        texto_monto_prestamo = str(sistema_prestamos.monto_maximo)
                continue

            if caja_dialogo.activo and modo_prestamo == "pagar":
                if event.key == pygame.K_RETURN:
                    if not caja_dialogo.terminado:
                        caja_dialogo.saltar_animacion()
                    else:
                        _, resp = sistema_prestamos.devolver_prestamo(
                            jugador, volumen_sfx=menu_ajustes.vol_sfx
                        )
                        modo_prestamo = None
                        caja_dialogo.mostrar_mensaje(prestamista.nombre, resp)
                elif event.key in (pygame.K_ESCAPE, pygame.K_x):
                    modo_prestamo = None
                    caja_dialogo.ocultar()
                    npc_actual = None
                continue

            # --- CHAT NORMAL CON NPCS IA ---
            if caja_dialogo.escribiendo:
                if event.key == pygame.K_RETURN:
                    mensaje = caja_dialogo.texto_usuario.strip()
                    if mensaje and npc_actual:
                        hablar_con_npc(npc_actual, mensaje, caja_dialogo)
                    else:
                        caja_dialogo.ocultar()
                        npc_actual = None
                elif event.key == pygame.K_BACKSPACE:
                    caja_dialogo.texto_usuario = caja_dialogo.texto_usuario[:-1]
                elif event.key == pygame.K_ESCAPE:
                    caja_dialogo.ocultar()
                    npc_actual = None
                else:
                    if event.unicode.isprintable():
                        caja_dialogo.texto_usuario += event.unicode

            elif caja_dialogo.activo:
                if event.key == pygame.K_RETURN:
                    if not caja_dialogo.terminado:
                        caja_dialogo.saltar_animacion()
                    elif npc_actual == gato:
                        caja_dialogo.mostrar_mensaje(gato.nombre, "Miau.")
                    elif npc_actual and npc_actual != prestamista:
                        caja_dialogo.iniciar_chat(npc_actual.nombre)
                    elif objeto_actual:
                        mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False
                        ejecutar_minijuego(objeto_actual)
                    else:
                        caja_dialogo.ocultar()
                        npc_actual = None
                elif event.key == pygame.K_j and isinstance(npc_actual, NPCJugador):
                    mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False
                    ejecutar_minijuego(npc_actual)
                elif event.key == pygame.K_x:
                    if not caja_dialogo.terminado:
                        caja_dialogo.saltar_animacion()
                    else:
                        caja_dialogo.ocultar()
                        npc_actual = None
                        objeto_actual = None
                        modo_prestamo = None
                elif event.key == pygame.K_ESCAPE:
                    caja_dialogo.ocultar()
                    npc_actual = None
                    objeto_actual = None
                    modo_prestamo = None

            else:
                if event.key == pygame.K_a: mover_izquierda = True
                if event.key == pygame.K_d: mover_derecha = True
                if event.key == pygame.K_w: mover_arriba = True
                if event.key == pygame.K_s: mover_abajo = True
                if event.key == pygame.K_g: modo_plano = not modo_plano
                if event.key == pygame.K_l:
                    sistema_logros.abierto = True
                    mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False

                if event.key == pygame.K_F5:
                    guardar_progreso_actual(mostrar_banner=True)

                if event.key == pygame.K_ESCAPE:
                    if pygame.time.get_ticks() < ignorar_esc_hasta:
                        continue
                    sistema_sonido.pausar_todo(True)
                    if _musica_cargada:
                        pygame.mixer.music.pause()
                    guardar_progreso_actual(mostrar_banner=False)
                    mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False
                    nuevos_datos = pantalla_seleccion_partida()
                    if nuevos_datos is None:
                        run = False
                    else:
                        jugador = Jugador(nuevos_datos.get("pos_x", 100), nuevos_datos.get("pos_y", 100))
                        en_sala_previo = jugador_en_sala_oculta()
                        progreso_sala = 1.0 if en_sala_previo else 0.0
                        actualizar_puerta_backrooms(en_sala_previo and (random.random() < PROB_PUERTA_BACKROOMS))
                        sistema_prestamos.sincronizar_slot(forzar=True)
                        sistema_logros.sincronizar_slot(forzar=True)
                        ultimo_saldo_verificado = obtener_saldo()
                        flotantes_dinero.reiniciar_seguimiento(ultimo_saldo_verificado)
                        sistema_sonido.pausar_todo(False)
                        if _musica_cargada:
                            pygame.mixer.music.unpause()
                        menu_ajustes.aplicar_audio(sistema_sonido, caja_dialogo, objetos_interactuables)

                if event.key == pygame.K_x:
                    interactuo = False
                    for npc in npcs:
                        if entidad_pertenece_sala_oculta(npc) != dentro_sala:
                            continue
                        if jugador.hitbox.colliderect(npc.hitbox.inflate(35, 35)):
                            interactuar_con_npc(npc)
                            interactuo = True
                            break

                    if not interactuo:
                        for obj in objetos_interactuables:
                            if entidad_pertenece_sala_oculta(obj) != dentro_sala:
                                continue
                            if jugador.hitbox.colliderect(obj.hitbox.inflate(35, 35)):
                                mover_arriba = mover_abajo = mover_derecha = mover_izquierda = False
                                npc_actual = None
                                modo_prestamo = None
                                objeto_actual = obj
                                if obj.tipo_minijuego == "poker":
                                    caja_dialogo.mostrar_mensaje(obj.nombre, "¿Quieres sentarte a jugar una mano de póker?")
                                elif obj.tipo_minijuego == "tragamonedas":
                                    caja_dialogo.mostrar_mensaje(obj.nombre, '"Estás pensando en que no es buena idea..." ¿Tirar igual?')
                                elif obj.tipo_minijuego == "ruleta_rusa":
                                    caja_dialogo.mostrar_mensaje(obj.nombre, "Se escuchan murmullos tras la puerta... ¿Entrar a la Ruleta Rusa?")
                                elif obj.tipo_minijuego == "backrooms":
                                    caja_dialogo.mostrar_mensaje(obj.nombre, "Se escucha un zumbido eléctrico al otro lado... ¿Entrar?")
                                break

        if event.type == pygame.KEYUP:
            if event.key == pygame.K_a: mover_izquierda = False
            if event.key == pygame.K_d: mover_derecha = False
            if event.key == pygame.K_w: mover_arriba = False
            if event.key == pygame.K_s: mover_abajo = False

    pygame.display.update()

pygame.quit()