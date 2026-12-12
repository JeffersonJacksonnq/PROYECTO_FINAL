import math
import os
import random
import struct
import wave
import pygame

CARPETA_SALIDA = os.path.join("assets", "sonidos")
SAMPLE_RATE = 44100


def _suavizar(muestras, pasadas=2):
    res = list(muestras)
    for _ in range(pasadas):
        for i in range(1, len(res) - 1):
            res[i] = (res[i - 1] + res[i] * 2.0 + res[i + 1]) * 0.25
    return res


def guardar_wav(nombre, muestras):
    os.makedirs(CARPETA_SALIDA, exist_ok=True)
    ruta = os.path.join(CARPETA_SALIDA, nombre)
    with wave.open(ruta, "w") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for m in muestras:
            val = max(-1.0, min(1.0, m))
            frames.extend(struct.pack("<h", int(val * 32767)))
        wav.writeframes(frames)
    return ruta


def generar_mejoras():
    # 1. Botón arcade / palanca: clic táctil al presionar + golpe grave al soltar (65 ms después)
    dur = 0.14
    m = []
    for i in range(int(SAMPLE_RATE * dur)):
        t = i / SAMPLE_RATE
        # Primer impacto: micro-switch seco (0 ms)
        env1 = math.exp(-t * 160)
        clic1 = (math.sin(2 * math.pi * 1150 * t) * 0.35 + random.uniform(-0.45, 0.45)) * env1

        # Segundo impacto: resorte / retorno del botón (a los 60 ms)
        clic2 = 0.0
        if t >= 0.06:
            t2 = t - 0.06
            env2 = math.exp(-t2 * 75)
            freq2 = 165 * math.exp(-t2 * 25) + 75
            clic2 = (math.sin(2 * math.pi * freq2 * t2) * 0.55 + random.uniform(-0.2, 0.2)) * env2

        m.append(clic1 + clic2)
    guardar_wav("slot_palanca.wav", _suavizar(m, 1))

    # 2. Freno de rodillo: trinquete mecánico con cuerpo grave
    dur = 0.09
    m = []
    for i in range(int(SAMPLE_RATE * dur)):
        t = i / SAMPLE_RATE
        env_agudo = math.exp(-t * 180)
        env_grave = math.exp(-t * 48)
        freq = 125 * math.exp(-t * 22) + 52
        golpe = (
            math.sin(2 * math.pi * freq * t) * 0.65 * env_grave
            + math.sin(2 * math.pi * 680 * t) * 0.25 * env_agudo
            + random.uniform(-0.3, 0.3) * env_agudo
        )
        m.append(golpe)
    guardar_wav("slot_freno.wav", _suavizar(m, 2))

    # 3. Final sin premio: dos notas suaves de Rhodes/sinte (Mi3 -> Re3)
    notas = [(164.81, 0.13), (146.83, 0.28)]
    m = []
    for idx, (freq, largo) in enumerate(notas):
        for i in range(int(SAMPLE_RATE * largo)):
            t = i / SAMPLE_RATE
            ataque = min(1.0, t * 90)
            caida = math.exp(-t * (11.0 if idx == 0 else 7.5))
            env = ataque * caida
            sig = (
                math.sin(2 * math.pi * freq * t) * 0.48
                + math.sin(2 * math.pi * freq * 2.0 * t) * 0.14
                + math.sin(2 * math.pi * freq * 3.0 * t) * 0.04
            ) * env
            m.append(sig)
    guardar_wav("slot_perder.wav", _suavizar(m, 1))


def main():
    generar_mejoras()
    pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=512)
    pygame.init()

    ancho, alto = 480, 270
    ventana = pygame.display.set_mode((ancho, alto))
    pygame.display.set_caption("Prueba Botón y Final — Slot")
    reloj = pygame.time.Clock()
    fuente = pygame.font.SysFont("Consolas,Courier New", 15, bold=True)

    items = [
        ("[1] Botón / Palanca (slot_palanca.wav)", "slot_palanca.wav"),
        ("[2] Freno Rodillo (slot_freno.wav)", "slot_freno.wav"),
        ("[3] Final Sin Premio (slot_perder.wav)", "slot_perder.wav"),
    ]
    sonidos = [pygame.mixer.Sound(os.path.join(CARPETA_SALIDA, arch)) for _, arch in items]
    botones = [pygame.Rect(30, 28 + i * 74, ancho - 60, 54) for i in range(len(items))]

    corriendo = True
    while corriendo:
        reloj.tick(60)
        mx, my = pygame.mouse.get_pos()
        ventana.fill((14, 16, 22))

        for i, (texto, _) in enumerate(items):
            r = botones[i]
            hover = r.collidepoint((mx, my))
            pygame.draw.rect(ventana, (34, 38, 50) if hover else (22, 25, 34), r)
            pygame.draw.rect(ventana, (245, 245, 245) if hover else (150, 150, 150), r, 2)
            lbl = fuente.render(texto, True, (245, 245, 245))
            ventana.blit(lbl, (r.x + 16, r.centery - lbl.get_height() // 2))

        pygame.display.update()

        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                corriendo = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for i, r in enumerate(botones):
                    if r.collidepoint(event.pos):
                        sonidos[i].play()
            elif event.type == pygame.KEYDOWN and event.unicode in "123":
                sonidos[int(event.unicode) - 1].play()

    pygame.quit()


if __name__ == "__main__":
    main()