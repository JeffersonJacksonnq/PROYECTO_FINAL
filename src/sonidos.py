import math
import os
import pygame


class FuenteSonido:
    """Atributo de audio ambiental que se puede pegar a un objeto/NPC o dejar fijo en el mapa."""
    def __init__(self, archivo, radio=320, vol_max=0.65, offset=(0, 0), x=0, y=0):
        self.archivo = archivo
        self.radio = radio
        self.vol_max = max(0.0, min(1.0, vol_max))
        self.offset = offset
        self.x = x
        self.y = y
        self.canal = None
        self.sonido = None
        self.iniciado = False


class SistemaSonidoPosicional:
    def __init__(self, carpeta_audios="assets/sonidos", max_canales=12):
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        pygame.mixer.set_num_channels(max_canales)

        self.carpeta = carpeta_audios
        self.cache_audios = {}
        self.contador_frames = 0
        self.silenciado_por_minijuego = False

    def _cargar_audio(self, nombre_archivo):
        if nombre_archivo in self.cache_audios:
            return self.cache_audios[nombre_archivo]

        ruta = nombre_archivo if os.path.exists(nombre_archivo) else os.path.join(self.carpeta, nombre_archivo)
        if not os.path.exists(ruta):
            print(f"[AVISO AUDIO] No se encontró '{ruta}'")
            self.cache_audios[nombre_archivo] = None
            return None

        sonido = pygame.mixer.Sound(ruta)
        self.cache_audios[nombre_archivo] = sonido
        return sonido

    def _asegurar_reproduccion(self, fuente):
        if fuente.iniciado:
            return
        fuente.iniciado = True
        sonido = self._cargar_audio(fuente.archivo)
        if sonido is None:
            return

        fuente.sonido = sonido
        canal = pygame.mixer.find_channel(True)
        if canal is not None:
            canal.set_volume(0.0, 0.0)
            canal.play(sonido, loops=-1)
            fuente.canal = canal

    def pausar_todo(self, pausar=True):
        """Útil al entrar/salir de un minijuego para que el ruido del casino no tape el póker o truco."""
        self.silenciado_por_minijuego = pausar
        if pausar:
            for i in range(pygame.mixer.get_num_channels()):
                ch = pygame.mixer.Channel(i)
                if ch.get_busy():
                    ch.set_volume(0.0, 0.0)

    def actualizar(self, oyente_x, oyente_y, sonidos_sueltos=None, entidades=None):
        if self.silenciado_por_minijuego:
            return

        # Actualizar 20 veces por segundo (cada 3 frames) ahorra CPU en la Raspberry Pi 4
        self.contador_frames += 1
        if self.contador_frames % 3 != 0:
            return

        fuentes = []
        if sonidos_sueltos:
            for f in sonidos_sueltos:
                fuentes.append((f.x, f.y, f))

        if entidades:
            for ent in entidades:
                f = getattr(ent, "sonido", None)
                if f is not None:
                    fx = ent.hitbox.centerx + f.offset[0]
                    fy = ent.hitbox.centery + f.offset[1]
                    fuentes.append((fx, fy, f))

        for fx, fy, fuente in fuentes:
            self._asegurar_reproduccion(fuente)
            if fuente.canal is None:
                continue

            dx = fx - oyente_x
            dy = fy - oyente_y
            dist = math.hypot(dx, dy)

            if dist >= fuente.radio:
                fuente.canal.set_volume(0.0, 0.0)
                continue

            # Atenuación cuadrática suave (suena natural al acercarse)
            atenuacion = (1.0 - (dist / fuente.radio)) ** 1.6
            vol_base = fuente.vol_max * atenuacion

            # Paneo estéreo: -1.0 (full izquierda) a +1.0 (full derecha)
            pan = max(-1.0, min(1.0, dx / (fuente.radio * 0.75)))
            vol_izq = vol_base * min(1.0, 1.0 - pan * 0.75)
            vol_der = vol_base * min(1.0, 1.0 + pan * 0.75)

            fuente.canal.set_volume(vol_izq, vol_der)