import os
import pygame
import constantes
from src.luces import HazVentana


class Jugador():
    def __init__(self, x, y):
        ruta_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        def cargar(nombre_archivo):
            ruta = os.path.join(ruta_base, "assets", nombre_archivo)
            img = pygame.image.load(ruta).convert_alpha()
            return pygame.transform.scale(img, (constantes.ancho_jugador, constantes.alto_jugador))

        frontal_quieto = cargar("personaje_frontal.png")
        frontal_1      = cargar("personaje_frontal_1.png")
        frontal_2      = cargar("personaje_frontal_2.png")

        der_quieto = cargar("personaje_der.png")
        der_1      = cargar("personje_der_1.png")
        der_2      = cargar("personaje_der_2.png")

        izq_quieto = cargar("personaje_izq.png")
        izq_1      = cargar("personje_izq_1.png")
        izq_2      = cargar("personaje_izq_2.png")

        detras_quieto = cargar("personaje_detras.png")
        detras_1      = cargar("personaje_detras_1.png")
        detras_2      = cargar("personaje_detras_2.png")

        self.animaciones = {
            'abajo':     [frontal_quieto, frontal_1, frontal_quieto, frontal_2],
            'derecha':   [der_quieto, der_1, der_quieto, der_2],
            'izquierda': [izq_quieto, izq_1, izq_quieto, izq_2],
            'arriba':    [detras_quieto, detras_1, detras_quieto, detras_2],
        }

        self.direccion_actual = 'abajo'
        self.frame_index = 0
        self.en_movimiento = False
        self.image = self.animaciones[self.direccion_actual][self.frame_index]

        self.shape = self.image.get_rect()
        self.shape.center = (x, y)
        self.hitbox = self.shape.inflate(-40, -40)

    def movimiento(self, delta_x, delta_y, obstaculos):
        self.en_movimiento = delta_x != 0 or delta_y != 0

        if delta_x > 0: self.direccion_actual = 'derecha'
        elif delta_x < 0: self.direccion_actual = 'izquierda'
        elif delta_y > 0: self.direccion_actual = 'abajo'
        elif delta_y < 0: self.direccion_actual = 'arriba'

        if self.en_movimiento:
            self.frame_index += 0.15
            if self.frame_index >= len(self.animaciones[self.direccion_actual]):
                self.frame_index = 0
        else:
            self.frame_index = 0

        self.image = self.animaciones[self.direccion_actual][int(self.frame_index)]

        self.hitbox.x += delta_x
        for obs in obstaculos:
            if self.hitbox.colliderect(obs.hitbox):
                if delta_x > 0: self.hitbox.right = obs.hitbox.left
                if delta_x < 0: self.hitbox.left = obs.hitbox.right

        self.hitbox.y += delta_y
        for obs in obstaculos:
            if self.hitbox.colliderect(obs.hitbox):
                if delta_y > 0: self.hitbox.bottom = obs.hitbox.top
                if delta_y < 0: self.hitbox.top = obs.hitbox.bottom

        if self.hitbox.left < 0: self.hitbox.left = 0
        if self.hitbox.right > constantes.ancho_mapa: self.hitbox.right = constantes.ancho_mapa
        if self.hitbox.top < 0: self.hitbox.top = 0
        if self.hitbox.bottom > constantes.alto_mapa: self.hitbox.bottom = constantes.alto_mapa

        self.shape.center = self.hitbox.center

    def draw(self, interfaz, offset_x, offset_y):
        rebote_paso = 0
        if self.en_movimiento and self.direccion_actual in ('arriba', 'abajo'):
            if int(self.frame_index) % 2 == 1:
                rebote_paso = -2

        pos_pantalla = (self.shape.x - offset_x, self.shape.y - offset_y + rebote_paso)
        interfaz.blit(self.image, pos_pantalla)


class NPC():
    def __init__(self, x, y, nombre, nombre_imagen, prompt_sistema=""):
        ruta_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        ruta_img = os.path.join(ruta_base, "assets", nombre_imagen)
        if not os.path.exists(ruta_img):
            ruta_img = os.path.join(ruta_base, "assets", "personaje_frontal.png")

        self.image = pygame.image.load(ruta_img).convert_alpha()
        self.image = pygame.transform.scale(self.image, (constantes.ancho_jugador, constantes.alto_jugador))

        self.shape = self.image.get_rect()
        self.shape.center = (x, y)
        self.hitbox = self.shape.inflate(-40, -40)
        self.nombre = nombre
        self.prompt_sistema = prompt_sistema
        self.chat = None  # Memoria de conversación de este NPC

    def draw(self, interfaz, offset_x, offset_y):
        pos_pantalla = (self.shape.x - offset_x, self.shape.y - offset_y)
        interfaz.blit(self.image, pos_pantalla)


class NPCJugador(NPC):
    """NPC con el que se puede conversar por IA y también desafiar a un minijuego."""
    def __init__(self, x, y, nombre, nombre_imagen, prompt_sistema="", tipo_minijuego=None, texto_invitacion=None):
        super().__init__(x, y, nombre, nombre_imagen, prompt_sistema)
        self.tipo_minijuego = tipo_minijuego
        self.texto_invitacion = texto_invitacion or f"¿Quieres conversar o jugar una partida de {tipo_minijuego}?"


class Objeto():
    def __init__(self, x, y, nombre, nombre_imagen, ancho, alto, escala_hitbox_y=0.6):
        ruta_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if not os.path.splitext(nombre_imagen)[1]:
            nombre_imagen += ".png"
        ruta_img = os.path.join(ruta_base, "assets", nombre_imagen)

        self.image = pygame.image.load(ruta_img).convert_alpha()
        self.image = pygame.transform.scale(self.image, (ancho, alto))

        self.shape = self.image.get_rect()
        self.shape.center = (x, y)

        # Detecta los píxeles visibles reales (ignora el espacio transparente sobrante)
        bbox = self.image.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            alto_base = max(4, int(bbox.height * escala_hitbox_y))
            self.hitbox = pygame.Rect(0, 0, max(4, bbox.width - 6), alto_base)
            self.hitbox.midbottom = (self.shape.left + bbox.centerx, self.shape.top + bbox.bottom)
        else:
            alto_base = max(4, int(alto * escala_hitbox_y))
            self.hitbox = pygame.Rect(0, 0, max(4, ancho - 10), alto_base)
            self.hitbox.midbottom = self.shape.midbottom

        self.nombre = nombre
        self.luz = None
        self.sonido = None

    def agregar_sonido(self, archivo, radio=320, vol_max=0.65, offset=(0, 0)):
        from src.sonidos import FuenteSonido
        self.sonido = FuenteSonido(archivo=archivo, radio=radio, vol_max=vol_max, offset=offset)
        return self

    def agregar_luz(self, radio=180, color=(255, 220, 150), parpadeo=False, offset=(0, 0)):
        from src.luces import Luz
        self.luz = Luz(radio=radio, color=color, parpadeo=parpadeo, offset=offset)
        return self

    def draw(self, interfaz, offset_x, offset_y):
        pos_pantalla = (self.shape.x - offset_x, self.shape.y - offset_y)
        interfaz.blit(self.image, pos_pantalla)


class ObjetoInteractuable(Objeto):
    def __init__(self, x, y, nombre, nombre_imagen, ancho, alto, tipo_minijuego=None):
        super().__init__(x, y, nombre, nombre_imagen, ancho, alto)
        self.tipo_minijuego = tipo_minijuego


class Pared():
    """Muro horizontal: escala por el alto y repite el patrón hacia el lado."""
    def __init__(self, x, y, ancho, alto, nombre_imagen="pared.png", alto_colision=None):
        ruta_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if not os.path.splitext(nombre_imagen)[1]:
            nombre_imagen += ".png"
        ruta_img = os.path.join(ruta_base, "assets", nombre_imagen)

        img_base = pygame.image.load(ruta_img).convert_alpha()
        bbox = img_base.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            img_base = img_base.subsurface(bbox)

        bw, bh = img_base.get_size()
        ancho_tile = max(1, int(round(bw * (alto / bh))))
        tile_escalado = pygame.transform.scale(img_base, (ancho_tile, alto))

        self.image = pygame.Surface((ancho, alto), pygame.SRCALPHA)
        for tx in range(0, ancho, ancho_tile):
            self.image.blit(tile_escalado, (tx, 0))

        self.shape = pygame.Rect(x, y, ancho, alto)
        h_col = alto_colision if alto_colision is not None else alto
        self.hitbox = pygame.Rect(x, y + alto - h_col, ancho, h_col)
        self.luz = None
        self.haz_luz = None
        self.sonido = None

    def draw(self, interfaz, offset_x, offset_y):
        interfaz.blit(self.image, (self.shape.x - offset_x, self.shape.y - offset_y))


class ParedVertical():
    """Muro vertical: escala por el ancho y repite solo el centro para no deformar el marco de puerta."""
    def __init__(self, x, y, ancho, alto, nombre_imagen="pared_vertical.png", alto_colision=None):
        ruta_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if not os.path.splitext(nombre_imagen)[1]:
            nombre_imagen += ".png"
        ruta_img = os.path.join(ruta_base, "assets", nombre_imagen)

        img_base = pygame.image.load(ruta_img).convert_alpha()
        bbox = img_base.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            img_base = img_base.subsurface(bbox)

        bw, bh = img_base.get_size()
        escala = ancho / bw
        alto_tile = max(1, int(round(bh * escala)))
        tile_escalado = pygame.transform.scale(img_base, (ancho, alto_tile))

        self.image = pygame.Surface((ancho, alto), pygame.SRCALPHA)
        top_h = min(alto_tile // 4, max(1, int(round(2 * escala))))
        bot_h = min(alto_tile // 2, max(1, int(round(5 * escala))))
        mid_h = max(1, alto_tile - top_h - bot_h)

        if alto <= alto_tile:
            self.image.blit(tile_escalado, (0, 0))
        else:
            # Tope superior
            self.image.blit(tile_escalado.subsurface((0, 0, ancho, top_h)), (0, 0))
            # Tramo central repetido
            tramo_medio = tile_escalado.subsurface((0, top_h, ancho, mid_h))
            y_actual = top_h
            y_fin_medio = alto - bot_h
            while y_actual < y_fin_medio:
                recorte_h = min(mid_h, y_fin_medio - y_actual)
                self.image.blit(tramo_medio.subsurface((0, 0, ancho, recorte_h)), (0, y_actual))
                y_actual += recorte_h
            # Marco inferior de la puerta intacto
            self.image.blit(tile_escalado.subsurface((0, alto_tile - bot_h, ancho, bot_h)), (0, alto - bot_h))

        self.shape = pygame.Rect(x, y, ancho, alto)
        h_col = alto_colision if alto_colision is not None else alto
        self.hitbox = pygame.Rect(x, y + alto - h_col, ancho, h_col)
        self.luz = None
        self.haz_luz = None
        self.sonido = None

    def draw(self, interfaz, offset_x, offset_y):
        interfaz.blit(self.image, (self.shape.x - offset_x, self.shape.y - offset_y))


class Ventana(Pared):
    def __init__(self, x, y, ancho, alto, nombre_imagen="ventana.png"):
        ruta_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if not os.path.splitext(nombre_imagen)[1]:
            nombre_imagen += ".png"
        ruta_img = os.path.join(ruta_base, "assets", nombre_imagen)

        img_base = pygame.image.load(ruta_img).convert_alpha()
        bbox = img_base.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            img_base = img_base.subsurface(bbox)

        # Mantiene la proporción original del sprite según el alto para no estirarlo
        bw, bh = img_base.get_size()
        ancho_real = max(1, int(round(bw * (alto / bh))))
        x_centrado = x + (ancho - ancho_real) // 2

        self.image = pygame.transform.scale(img_base, (ancho_real, alto))
        self.shape = pygame.Rect(x_centrado, y, ancho_real, alto)
        self.hitbox = pygame.Rect(x_centrado, y, ancho_real, max(1, 1 - y))
        self.luz = None
        self.haz_luz = None
        self.sonido = None

    def agregar_haz_luz(self, ancho_ventana=None, largo_haz=295, apertura=54, direccion="abajo", color=(205, 220, 195), offset=(0, -78)):
        self.haz_luz = HazVentana(
            ancho_ventana=ancho_ventana if ancho_ventana is not None else int(self.shape.width * 0.78),
            largo_haz=largo_haz,
            apertura=apertura,
            direccion=direccion,
            color=color,
            offset=offset,
        )
        return self


class PuertaInteractuable(ObjetoInteractuable):
    """Puerta en la pared norte: conserva proporción del sprite y se dibuja delante del muro."""
    def __init__(self, x, y, alto, nombre, nombre_imagen, tipo_minijuego):
        super().__init__(
            x=x,
            y=y,
            nombre=nombre,
            nombre_imagen=nombre_imagen,
            ancho=max(1, alto // 2),
            alto=alto,
            tipo_minijuego=tipo_minijuego,
        )
        bw, bh = self.image.get_size()
        self.shape = pygame.Rect(x, y, bw, alto)
        # bottom en 2 para dibujarse siempre encima de la pared (bottom=0) y permitir interactuar de frente
        self.hitbox = pygame.Rect(x, y, bw, max(1, 2 - y))