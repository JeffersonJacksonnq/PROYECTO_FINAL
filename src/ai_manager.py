#la ia gemini hola :v
import os
import re
import time
import queue
import random
import threading
from google import genai
from google.genai import types

# Pega aquí tu API Key (o úsala desde variable de entorno)
API_KEY = os.getenv("GEMINI_API_KEY") or "api_de_gemini" #no esta en el codigo por obvias razones
client = genai.Client(api_key=API_KEY)

MODELOS = ["gemini-3.5-flash", "gemini-3.8-flash"]

FRASES_RESPALDO = [
    "Aguántame un cachito que estoy atendiendo otra mesa, háblame de nuevo.",
    "Me pillaste justo contando las fichas, repíteme eso porfa.",
    "Pucha, anda medio lento el sistema del casino hoy, dime de nuevo.",
]


def _limpiar_texto_pygame(texto):
    """Evita que emojis, saltos de línea o palabras sin espacios cuelguen CajaDialogo."""
    if not texto:
        return "..."
    # Reemplaza saltos de línea por espacios
    texto = texto.replace("\n", " ").replace("\r", " ")
    # Deja solo letras, números, signos y tildes/ñ (elimina emojis que trancan SDL_ttf en Mac)
    texto = re.sub(r"[^\w\s.,;:!?¿¡'\"()\-áéíóúÁÉÍÓÚñÑüÜ]", "", texto)
    # Parte palabras de más de 22 letras seguidas para que ningún word-wrap entre en bucle infinito
    palabras = []
    for p in texto.split():
        while len(p) > 22:
            palabras.append(p[:22])
            p = p[22:]
        palabras.append(p)
    limpio = " ".join(palabras).strip()
    return limpio if limpio else "..."


def _instalar_cola_segura(caja_dialogo):
    """Actualiza CajaDialogo únicamente desde el hilo principal de Pygame."""
    if getattr(caja_dialogo, "_cola_ia_instalada", False):
        return

    caja_dialogo._cola_ia = queue.Queue()
    draw_original = caja_dialogo.draw

    def draw_seguro(ventana):
        while not caja_dialogo._cola_ia.empty():
            try:
                nombre, texto = caja_dialogo._cola_ia.get_nowait()
                # Solo muestra la respuesta si el jugador no cerró la caja mientras esperaba
                if getattr(caja_dialogo, "activo", True):
                    caja_dialogo.mostrar_mensaje(nombre, texto)
            except queue.Empty:
                break
        return draw_original(ventana)

    caja_dialogo.draw = draw_seguro
    caja_dialogo._cola_ia_instalada = True


def _llamar_gemini(npc, mensaje_jugador, caja_dialogo, ticket):
    """Corre en un hilo daemon puro sin bloquear nunca el cierre de la ventana."""
    npc.ocupado = True
    inicio = time.perf_counter()

    if not hasattr(npc, "historial_ia"):
        npc.historial_ia = []
    if getattr(npc, "modelo_idx", None) is None:
        npc.modelo_idx = 0

    personalidad = getattr(
        npc,
        "prompt_sistema",
        f"Eres {npc.nombre}, un personaje de un casino en Concepción, Chile. Responde en máximo 2 o 3 oraciones cortas con jerga chilena y sin usar emojis."
    )

    config = types.GenerateContentConfig(
        system_instruction=personalidad,
        temperature=0.8,
        max_output_tokens=140,
        thinking_config=types.ThinkingConfig(thinking_budget=0),
    )

    mensajes_enviar = list(npc.historial_ia[-8:])
    mensajes_enviar.append(
        types.Content(role="user", parts=[types.Part(text=mensaje_jugador)])
    )

    try:
        for intento in range(len(MODELOS)):
            # Si el jugador cerró el diálogo o mandó otro mensaje, abortamos este hilo
            if getattr(npc, "ticket_ia", 0) != ticket or not getattr(caja_dialogo, "activo", True):
                return

            modelo_actual = MODELOS[npc.modelo_idx]
            try:
                response = client.models.generate_content(
                    model=modelo_actual,
                    contents=mensajes_enviar,
                    config=config,
                )

                if getattr(npc, "ticket_ia", 0) != ticket:
                    return

                texto = _limpiar_texto_pygame(response.text)
                demora = time.perf_counter() - inicio
                print(f"[IA - {npc.nombre} | {modelo_actual}] Respondió en {demora:.2f}s")

                npc.historial_ia.append(
                    types.Content(role="user", parts=[types.Part(text=mensaje_jugador)])
                )
                npc.historial_ia.append(
                    types.Content(role="model", parts=[types.Part(text=texto)])
                )

                caja_dialogo._cola_ia.put((npc.nombre, texto))
                return

            except Exception as e:
                print(f"[IA] Falló {modelo_actual}: {e}")
                if intento < len(MODELOS) - 1:
                    npc.modelo_idx = (npc.modelo_idx + 1) % len(MODELOS)

        if getattr(npc, "ticket_ia", 0) == ticket:
            caja_dialogo._cola_ia.put((npc.nombre, random.choice(FRASES_RESPALDO)))

    except Exception as e:
        print(f"[ERROR IA]: {e}")
        if getattr(npc, "ticket_ia", 0) == ticket:
            caja_dialogo._cola_ia.put((npc.nombre, random.choice(FRASES_RESPALDO)))
    finally:
        if getattr(npc, "ticket_ia", 0) == ticket:
            npc.ocupado = False


def hablar_con_npc(npc, mensaje_jugador, caja_dialogo):
    if getattr(npc, "ocupado", False):
        return

    _instalar_cola_segura(caja_dialogo)
    caja_dialogo.mostrar_mensaje(npc.nombre, "Pensando...")

    ticket = getattr(npc, "ticket_ia", 0) + 1
    npc.ticket_ia = ticket

    hilo = threading.Thread(
        target=_llamar_gemini,
        args=(npc, mensaje_jugador, caja_dialogo, ticket),
        daemon=True
    )
    hilo.start()
