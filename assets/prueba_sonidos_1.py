import math
import os
import struct
import wave
import pygame

CARPETA_SALIDA = os.path.join("assets", "sonidos")
SAMPLE_RATE = 44100


def generar_zumbido_loop():
    os.makedirs(CARPETA_SALIDA, exist_ok=True)
    ruta = os.path.join(CARPETA_SALIDA, "tragamonedas_loop.wav")

    dur = 2.0  # Exacto para que los armónicos de 60 Hz cierren sin clic al repetir
    muestras = []
    for i in range(int(SAMPLE_RATE * dur)):
        t = i / SAMPLE_RATE
        # Zumbido eléctrico de transformador/tubo (60 Hz + armónicos suaves)
        hum = (
            math.sin(2 * math.pi * 60.0 * t) * 0.16
            + math.sin(2 * math.pi * 120.0 * t) * 0.09
            + math.sin(2 * math.pi * 180.0 * t) * 0.045
            + math.sin(2 * math.pi * 240.0 * t) * 0.02
        )
        muestras.append(hum)

    with wave.open(ruta, "w") as wav:
        wav.setnchannels(1)  # Mono para que funcione el audio posicional en el mapa
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for m in muestras:
            val = max(-1.0, min(1.0, m))
            frames.extend(struct.pack("<h", int(val * 32767)))
        wav.writeframes(frames)

    return ruta


if __name__ == "__main__":
    ruta_wav = generar_zumbido_loop()

    pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=512)
    pygame.init()

    ancho, alto = 460, 160
    ventana = pygame.display.set_mode((ancho, alto))
    pygame.display.set_caption("Prueba Zumbido Tragamonedas")
    reloj = pygame.time.Clock()
    fuente = pygame.font.SysFont("Consolas,Courier New", 15, bold=True)

    sonido = pygame.mixer.Sound(ruta_wav)
    canal = pygame.mixer.Channel(0)
    canal.play(sonido, loops=-1)

    corriendo = True
    while corriendo:
        reloj.tick(60)
        mx, _ = pygame.mouse.get_pos()

        pan = (mx / ancho) * 2.0 - 1.0
        canal.set_volume(min(1.0, 1.0 - pan * 0.8) * 0.85, min(1.0, 1.0 + pan * 0.8) * 0.85)

        ventana.fill((14, 16, 22))
        t1 = fuente.render("Zumbido listo en assets/sonidos/", True, (115, 255, 155))
        t2 = fuente.render("Mueve el mouse izq/der | ESC para cerrar", True, (220, 220, 220))
        ventana.blit(t1, (24, 48))
        ventana.blit(t2, (24, 86))
        pygame.display.update()

        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                corriendo = False

    pygame.quit()