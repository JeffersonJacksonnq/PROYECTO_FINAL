import pygame

_USA_SDL2 = pygame.version.vernum[0] >= 2


class TextoDineroFlotante:
    def __init__(self, x, y, delta, fuente):
        self.x = float(x)
        self.y = float(y)
        self.delta = int(round(delta))
        self.tiempo_vida = 0.0
        self.duracion = 1550.0  # 1.55 segundos

        monto_fmt = f"{abs(self.delta):,}".replace(",", ".")
        if self.delta > 0:
            texto = f"+${monto_fmt}"
            color = (110, 255, 150)
        elif self.delta < 0:
            texto = f"-${monto_fmt}"
            color = (255, 85, 85)
        else:
            texto = "$0"
            color = (200, 205, 215)

        txt_main = fuente.render(texto, True, color)
        txt_borde = fuente.render(texto, True, (10, 12, 18))

        w, h = txt_main.get_size()
        self.surf = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)

        # Contorno negro de 1-2 px para que resalte sobre cualquier luz o piso
        for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            self.surf.blit(txt_borde, (2 + ox, 2 + oy))
        self.surf.blit(txt_main, (2, 2))

    def update(self, dt_ms):
        self.tiempo_vida += dt_ms
        progreso = min(1.0, self.tiempo_vida / self.duracion)
        velocidad = 0.042 * (1.0 - progreso * 0.65)
        self.y -= velocidad * dt_ms
        return self.tiempo_vida < self.duracion

    def draw(self, superficie, offset_x=0, offset_y=0):
        progreso = min(1.0, self.tiempo_vida / self.duracion)
        if progreso > 0.55:
            alfa = max(0, int(255 * (1.0 - (progreso - 0.55) / 0.45)))
        else:
            alfa = 255

        if alfa <= 0:
            return

        rect = self.surf.get_rect(center=(int(round(self.x - offset_x)), int(round(self.y - offset_y))))
        if _USA_SDL2 or alfa >= 255:
            self.surf.set_alpha(alfa)
            superficie.blit(self.surf, rect.topleft)
        else:
            copia = self.surf.copy()
            copia.fill((255, 255, 255, alfa), special_flags=pygame.BLEND_RGBA_MULT)
            superficie.blit(copia, rect.topleft)


class AdministradorFlotantes:
    def __init__(self):
        self.items = []
        self._fuente = None
        self._ultimo_saldo = None

    def _obtener_fuente(self):
        if self._fuente is None:
            if not pygame.font.get_init():
                pygame.font.init()
            self._fuente = pygame.font.SysFont("Consolas,DejaVu Sans Mono,Courier New", 15, bold=True)
        return self._fuente

    def reiniciar_seguimiento(self, saldo_actual):
        """Sincroniza el saldo base sin disparar animación (ej. al cargar partida)."""
        self._ultimo_saldo = int(saldo_actual)

    def agregar(self, x, y, delta):
        delta = int(round(delta))
        if delta == 0:
            return

        # Empuja hacia arriba los flotantes activos que aún estén cerca de 'y' para que nunca se pisen
        separacion_min = 20.0
        for item in reversed(self.items):
            if abs(item.x - x) < 60 and item.y > y - separacion_min:
                empuje = item.y - (y - separacion_min)
                item.y -= empuje
                y = item.y + separacion_min

        self.items.append(TextoDineroFlotante(x, y, delta, self._obtener_fuente()))

    def verificar_cambio_saldo(self, saldo_actual, x, y):
        """Detecta automáticamente cualquier ganancia o pérdida de plata y lanza el texto."""
        saldo_actual = int(saldo_actual)
        if self._ultimo_saldo is None:
            self._ultimo_saldo = saldo_actual
            return
        diff = saldo_actual - self._ultimo_saldo
        if diff != 0:
            self.agregar(x, y, diff)
            self._ultimo_saldo = saldo_actual

    def update_y_draw(self, superficie, dt_ms, offset_x=0, offset_y=0):
        vivos = []
        for item in self.items:
            if item.update(dt_ms):
                item.draw(superficie, offset_x, offset_y)
                vivos.append(item)
        self.items = vivos