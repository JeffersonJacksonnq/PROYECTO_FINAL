import math
import os
import random
import re
import pygame
import numpy as np
import constantes


_CACHE_FUENTES = {}


def _cargar_fuente_retro(tamano, bold=True):
    """Carga fuente pixel en assets si existe; si no, usa fuentes nítidas nativas de Linux, macOS y Windows."""
    tamano = max(10, int(round(tamano)))
    clave = (tamano, bold)
    if clave in _CACHE_FUENTES:
        return _CACHE_FUENTES[clave]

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
        fuente = pygame.font.SysFont(
            "JetBrains Mono,Ubuntu Mono,DejaVu Sans Mono,Liberation Mono,Noto Sans Mono,Menlo,SF Mono,Consolas",
            tamano,
            bold=bold,
        )

    _CACHE_FUENTES[clave] = fuente
    return fuente


def _sintetizar_voz_undertale(freq_base=260, timbre="calido", glide=0.0):
    """Sintetiza un blip retro con cuerpo, micro-ataque vocal y eco corto de cabina."""
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.init()
        freq, _, canales = pygame.mixer.get_init()

        dur = 0.052
        n = int(freq * dur)
        t = np.arange(n) / freq

        contorno = 0.92 + 0.09 * (1.0 - np.exp(-t * 110.0)) + glide * (t / dur)
        f_inst = freq_base * contorno
        fase = 2.0 * np.pi * np.cumsum(f_inst) / freq

        tri = 2.0 * np.abs(2.0 * ((fase / (2.0 * np.pi)) % 1.0) - 1.0) - 1.0
        pulso_suave = np.tanh(2.1 * np.sin(fase))
        armonico2 = np.sin(2.0 * fase)

        if timbre == "grave":
            onda = tri * 0.45 + pulso_suave * 0.42 + armonico2 * 0.13
            decay_rate = 34.0
        elif timbre == "hueco":
            onda = tri * 0.65 + np.sin(fase) * 0.25 + armonico2 * 0.10
            decay_rate = 30.0
        else:  # "calido"
            onda = tri * 0.52 + pulso_suave * 0.28 + armonico2 * 0.20
            decay_rate = 38.0

        env = (1.0 - np.exp(-t * 750.0)) * np.exp(-t * decay_rate)
        dry = onda * env

        d1 = int(0.011 * freq)
        d2 = int(0.018 * freq)
        wet1 = np.zeros_like(dry)
        wet2 = np.zeros_like(dry)
        if d1 < n:
            wet1[d1:] = dry[:-d1] * 0.28
        if d2 < n:
            wet2[d2:] = dry[:-d2] * 0.16

        canal_l = dry + wet1 * 0.9 + wet2 * 0.5
        canal_r = dry * 0.95 + wet1 * 0.6 + wet2 * 0.95

        pico = max(1.0, float(np.max(np.abs(canal_l))), float(np.max(np.abs(canal_r))))
        canal_l = (canal_l / pico) * 0.20
        canal_r = (canal_r / pico) * 0.20

        if canales >= 2:
            pcm = np.stack([(canal_l * 32767).astype(np.int16), (canal_r * 32767).astype(np.int16)], axis=1)
        else:
            pcm = (canal_l * 32767).astype(np.int16)

        return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))
    except Exception:
        return None


def _sintetizar_ui_tick(freq_base=520, dur=0.035):
    """Sonido suave de confirmación/salto de diálogo."""
    try:
        if not pygame.mixer.get_init():
            return None
        freq, _, canales = pygame.mixer.get_init()
        t = np.arange(int(freq * dur)) / freq
        f = freq_base * (1.0 + 0.18 * (t / dur))
        fase = 2.0 * np.pi * np.cumsum(f) / freq
        s = (np.sin(fase) * 0.7 + np.sin(2.0 * fase) * 0.3) * (1.0 - np.exp(-t * 900.0)) * np.exp(-t * 55.0)
        pcm = (np.clip(s, -1.0, 1.0) * 32767 * 0.12).astype(np.int16)
        if canales >= 2:
            pcm = np.stack([pcm] * canales, axis=1)
        return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))
    except Exception:
        return None


COLORES_TAG = {
    "blanco": (255, 255, 255),
    "dorado": (255, 215, 75),
    "amarillo": (255, 215, 75),
    "rojo": (255, 95, 95),
    "verde": (110, 245, 160),
    "cian": (110, 225, 255),
    "gris": (165, 170, 185),
}


class CajaDialogo:
    def __init__(self):
        self.activo = False
        self.escribiendo = False
        self.texto_usuario = ""
        self.texto_npc = ""
        self.nombre_npc = ""

        # Métricas dinámicas (se recalculan automáticamente según el tamaño real de pantalla)
        self._ultimo_tamano = (0, 0)
        self._escala = 1.0
        self.rect = pygame.Rect(0, 0, 100, 100)
        self.fuente = _cargar_fuente_retro(19, bold=True)
        self.fuente_nombre = _cargar_fuente_retro(14, bold=True)
        self.fuente_ayuda = _cargar_fuente_retro(12, bold=True)
        self._surf_scanlines = None

        self._actualizar_layout(constantes.ancho_ventana, constantes.alto_ventana)

        # Animación de apertura y máquina de escribir
        self._t_apertura = 0
        self._lineas_tokens = []
        self._total_chars = 0
        self._chars_mostrados = 0
        self._ultimo_tick_letra = 0
        self._espera_actual = 25
        self._es_pregunta = False
        self._contador_silaba = 0

        # Cachés de audio
        self._cache_voces = {}
        self._sfx_saltar = _sintetizar_ui_tick(560, 0.032)
        self._sfx_enviar = _sintetizar_ui_tick(660, 0.045)

    def _actualizar_layout(self, ancho, alto):
        """Adapta caja, márgenes y fuentes a resolución nativa sin estirar píxeles."""
        if (ancho, alto) == self._ultimo_tamano and self._surf_scanlines is not None:
            return

        self._ultimo_tamano = (ancho, alto)
        base_h = max(360.0, float(getattr(constantes, "alto_ventana", 540)))
        escala = max(0.85, alto / base_h)
        self._escala = escala

        self.fuente = _cargar_fuente_retro(19 * escala, bold=True)
        self.fuente_nombre = _cargar_fuente_retro(14 * escala, bold=True)
        self.fuente_ayuda = _cargar_fuente_retro(12 * escala, bold=True)

        margen_x = int(round(36 * escala))
        margen_inf = int(round(18 * escala))
        alto_caja = int(round(148 * escala))
        ancho_max = int(round(1080 * escala))
        ancho_caja = min(ancho - margen_x * 2, ancho_max)
        x_caja = (ancho - ancho_caja) // 2

        self.rect = pygame.Rect(
            x_caja,
            alto - alto_caja - margen_inf,
            max(240, ancho_caja),
            alto_caja,
        )
        self._surf_scanlines = self._crear_scanlines(self.rect.width, self.rect.height, escala)

    def _crear_scanlines(self, w, h, escala=1.0):
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        paso = max(2, int(round(3 * escala)))
        margen = max(3, int(round(4 * escala)))
        for y in range(0, h, paso):
            pygame.draw.line(surf, (255, 255, 255, 7), (margen, y), (w - margen - 1, y), 1)
        return surf

    @property
    def terminado(self):
        return self._chars_mostrados >= self._total_chars

    def saltar_animacion(self):
        """Completa al instante el texto que se está escribiendo."""
        if not self.terminado and self._sfx_saltar is not None:
            self._sfx_saltar.play()
        self._chars_mostrados = self._total_chars

    def _obtener_banco_voz(self, nombre):
        clave = (nombre or "").strip().lower()
        if clave not in self._cache_voces:
            if "pelao" in clave:
                base, timbre = 162, "grave"
            elif "lucho" in clave:
                base, timbre = 232, "calido"
            elif "baño" in clave or "ruleta" in clave:
                base, timbre = 132, "hueco"
            elif "póker" in clave or "poker" in clave:
                base, timbre = 285, "calido"
            elif "tragamonedas" in clave:
                base, timbre = 340, "calido"
            else:
                base, timbre = 295, "calido"

            variantes = [
                _sintetizar_voz_undertale(base * mult, timbre=timbre, glide=0.0)
                for mult in (0.95, 0.985, 1.0, 1.03, 1.065)
            ]
            variantes = [v for v in variantes if v is not None]
            pregunta = _sintetizar_voz_undertale(base * 1.04, timbre=timbre, glide=0.16)
            self._cache_voces[clave] = {"normales": variantes, "pregunta": pregunta}
        return self._cache_voces[clave]

    def _parsear_tokens(self, texto):
        """Convierte texto con etiquetas opcionales ({dorado}, {temblor}, etc.) y resalta montos $."""
        texto_proc = re.sub(r"(?<!\{)(\$\d[\d\.]*)", r"{dorado}\1{/}", texto)

        tokens = []
        color_actual = (255, 255, 255)
        efecto_actual = None

        partes = re.split(r"(\{[a-zA-Z/]+\})", texto_proc)
        for parte in partes:
            if not parte:
                continue
            if parte.startswith("{") and parte.endswith("}"):
                tag = parte[1:-1].lower()
                if tag == "/":
                    color_actual = (255, 255, 255)
                    efecto_actual = None
                elif tag in COLORES_TAG:
                    color_actual = COLORES_TAG[tag]
                elif tag in ("temblor", "onda"):
                    efecto_actual = tag
            else:
                for ch in parte:
                    tokens.append((ch, color_actual, efecto_actual))
        return tokens

    def _envolver_tokens_px(self, texto, max_ancho, prefijo_primera="* ", sangria_siguiente="  "):
        """Envuelve el texto por ancho real en píxeles conservando colores y efectos por letra."""
        if not texto:
            return []

        lineas_finales = []
        parrafos = texto.split("\n")

        for p_idx, parrafo in enumerate(parrafos):
            prefijo_str = prefijo_primera if p_idx == 0 else sangria_siguiente
            prefijo_tok = [(c, (255, 215, 75) if c == "*" else (255, 255, 255), None) for c in prefijo_str]
            sangria_tok = [(c, (255, 255, 255), None) for c in sangria_siguiente]

            tokens_parrafo = self._parsear_tokens(parrafo)

            palabras = []
            actual = []
            for tok in tokens_parrafo:
                if tok[0] == " ":
                    if actual:
                        palabras.append(actual)
                        actual = []
                else:
                    actual.append(tok)
            if actual:
                palabras.append(actual)

            linea_tok = list(prefijo_tok)
            espacio_tok = [(" ", (255, 255, 255), None)]

            for pal_tok in palabras:
                es_inicio_linea = (len(linea_tok) == len(prefijo_tok)) or (len(linea_tok) == len(sangria_tok))
                candidato = linea_tok + ([] if es_inicio_linea else espacio_tok) + pal_tok
                str_cand = "".join(t[0] for t in candidato)

                if self.fuente.size(str_cand)[0] <= max_ancho:
                    linea_tok = candidato
                else:
                    if not es_inicio_linea:
                        lineas_finales.append(linea_tok)
                        linea_tok = list(sangria_tok) + pal_tok
                    else:
                        for tok in pal_tok:
                            str_test = "".join(t[0] for t in (linea_tok + [tok]))
                            if self.fuente.size(str_test)[0] <= max_ancho:
                                linea_tok.append(tok)
                            else:
                                lineas_finales.append(linea_tok)
                                linea_tok = list(sangria_tok) + [tok]

            if linea_tok:
                lineas_finales.append(linea_tok)

        return lineas_finales

    def iniciar_chat(self, nombre):
        self.nombre_npc = nombre
        self.texto_usuario = ""
        self.texto_npc = ""
        self.escribiendo = True
        self.activo = True
        self._t_apertura = pygame.time.get_ticks()
        self._lineas_tokens = []
        self._total_chars = 0
        self._chars_mostrados = 0
        if self._sfx_saltar is not None:
            self._sfx_saltar.play()

    def mostrar_mensaje(self, nombre, texto):
        self.nombre_npc = nombre
        self.texto_npc = texto
        self.escribiendo = False
        self.activo = True
        self._t_apertura = pygame.time.get_ticks()
        self._es_pregunta = texto.strip().endswith("?")

        max_ancho = self._ancho_disponible_texto()
        self._lineas_tokens = self._envolver_tokens_px(texto, max_ancho)
        self._total_chars = sum(len(l) for l in self._lineas_tokens)
        self._chars_mostrados = min(2, self._total_chars)
        self._ultimo_tick_letra = pygame.time.get_ticks()
        self._espera_actual = 25
        self._contador_silaba = 0

    def ocultar(self):
        self.activo = False
        self.escribiendo = False
        self.texto_usuario = ""
        self._lineas_tokens = []
        self._total_chars = 0
        self._chars_mostrados = 0

    def _ancho_disponible_texto(self):
        return max(120, self.rect.width - int(round(48 * self._escala)))

    def _actualizar_typewriter(self):
        if self.escribiendo or self._chars_mostrados >= self._total_chars:
            return

        ahora = pygame.time.get_ticks()
        if ahora - self._ultimo_tick_letra < self._espera_actual:
            return

        self._ultimo_tick_letra = ahora
        self._chars_mostrados += 1

        ch_actual = self._caracter_en(self._chars_mostrados - 1)
        if ch_actual and ch_actual not in (" ", "*", "\n"):
            self._contador_silaba += 1
            if self._contador_silaba % 2 == 1:
                banco = self._obtener_banco_voz(self.nombre_npc)
                cerca_final = self._es_pregunta and (self._chars_mostrados >= self._total_chars - 3)
                if cerca_final and banco["pregunta"] is not None:
                    banco["pregunta"].play()
                elif banco["normales"]:
                    random.choice(banco["normales"]).play()

        if ch_actual in (".", "!", "?"):
            self._espera_actual = 165
        elif ch_actual in (",", ";", ":"):
            self._espera_actual = 95
        else:
            self._espera_actual = 23

    def _caracter_en(self, indice_global):
        acum = 0
        for linea in self._lineas_tokens:
            if indice_global < acum + len(linea):
                return linea[indice_global - acum][0]
            acum += len(linea)
        return ""

    def _dibujar_tecla_mini(self, interfaz, tecla, desc, x_der, y_centro, color_tecla=(255, 215, 75)):
        """Dibuja una mini insignia estilo tecla + etiqueta alineada a la derecha."""
        esc = self._escala
        lbl_desc = self.fuente_ayuda.render(desc, True, (175, 180, 195))
        lbl_key = self.fuente_ayuda.render(tecla, True, color_tecla)

        pad_x = max(6, int(round(10 * esc)))
        pad_y = max(3, int(round(4 * esc)))
        gap = max(4, int(round(6 * esc)))

        kw = lbl_key.get_width() + pad_x
        kh = lbl_key.get_height() + pad_y
        total_w = kw + gap + lbl_desc.get_width()
        x_ini = x_der - total_w

        key_rect = pygame.Rect(x_ini, y_centro - kh // 2, kw, kh)
        interfaz.fill((0, 0, 0), key_rect.move(1, max(1, int(round(2 * esc)))))
        interfaz.fill((22, 25, 34), key_rect)
        pygame.draw.rect(
            interfaz,
            color_tecla,
            key_rect,
            max(1, int(round(esc))),
            border_radius=max(2, int(round(3 * esc))),
        )
        interfaz.blit(lbl_key, lbl_key.get_rect(center=key_rect.center))
        interfaz.blit(lbl_desc, (key_rect.right + gap, y_centro - lbl_desc.get_height() // 2))
        return x_ini - int(round(14 * esc))

    def _dibujar_marco_undertale(self, interfaz, r, color_borde, progreso_ap):
        esc = self._escala
        sombra_off = max(4, int(round(6 * esc)))
        borde_ext = max(2, int(round(3 * esc)))
        borde_int = max(1, int(round(esc)))

        interfaz.fill((0, 0, 0), r.move(sombra_off, sombra_off))
        interfaz.fill((7, 8, 13), r)
        if progreso_ap >= 0.95 and self._surf_scanlines is not None:
            interfaz.blit(self._surf_scanlines, r.topleft)

        pygame.draw.rect(interfaz, color_borde, r, borde_ext)
        inset = int(round(8 * esc))
        if r.height > inset * 2 + 6:
            pygame.draw.rect(interfaz, (42, 46, 60), r.inflate(-inset, -inset), borde_int)

        for cx, cy in (
            (r.left, r.top),
            (r.right - borde_ext, r.top),
            (r.left, r.bottom - borde_ext),
            (r.right - borde_ext, r.bottom - borde_ext),
        ):
            interfaz.fill((0, 0, 0), pygame.Rect(cx, cy, borde_ext, borde_ext))

        remache_off = int(round(6 * esc))
        remache_tam = max(2, int(round(2 * esc)))
        if r.height > remache_off * 4:
            for rx, ry in (
                (r.left + remache_off, r.top + remache_off),
                (r.right - remache_off - remache_tam, r.top + remache_off),
                (r.left + remache_off, r.bottom - remache_off - remache_tam),
                (r.right - remache_off - remache_tam, r.bottom - remache_off - remache_tam),
            ):
                interfaz.fill(color_borde, pygame.Rect(rx, ry, remache_tam, remache_tam))

        if progreso_ap < 0.75:
            return

        if self.nombre_npc:
            etiqueta = f" {self.nombre_npc.upper()} "
            color_nombre = (110, 245, 160) if self.escribiendo else (255, 215, 75)
            txt_nom = self.fuente_nombre.render(etiqueta, True, color_nombre)
            tab_w = txt_nom.get_width() + int(round(14 * esc))
            tab_h = txt_nom.get_height() + int(round(6 * esc))
            tab = pygame.Rect(r.x + int(round(18 * esc)), r.y - tab_h // 2 - 2, tab_w, tab_h)

            interfaz.fill((7, 8, 13), tab)
            pygame.draw.rect(interfaz, color_borde, tab, max(2, int(round(2 * esc))))
            interfaz.blit(txt_nom, txt_nom.get_rect(center=tab.center))

    def draw(self, interfaz):
        if not self.activo:
            return

        # Reajustar al tamaño real de la superficie destino si cambió la ventana
        w_dest, h_dest = interfaz.get_size()
        if (w_dest, h_dest) != self._ultimo_tamano:
            era_terminado = self.terminado
            self._actualizar_layout(w_dest, h_dest)
            if not self.escribiendo and self.texto_npc:
                self._lineas_tokens = self._envolver_tokens_px(self.texto_npc, self._ancho_disponible_texto())
                self._total_chars = sum(len(l) for l in self._lineas_tokens)
                if era_terminado:
                    self._chars_mostrados = self._total_chars
                else:
                    self._chars_mostrados = min(self._chars_mostrados, self._total_chars)

        self._actualizar_typewriter()

        dt_ap = pygame.time.get_ticks() - self._t_apertura
        prog = min(1.0, dt_ap / 110.0)
        suave = prog * prog * (3.0 - 2.0 * prog)

        alto_actual = max(18, int(self.rect.height * suave))
        r_anim = pygame.Rect(
            self.rect.x,
            self.rect.centery - alto_actual // 2,
            self.rect.width,
            alto_actual,
        )

        color_borde = (110, 245, 160) if self.escribiendo else (245, 245, 248)
        self._dibujar_marco_undertale(interfaz, r_anim, color_borde, prog)

        if prog < 0.85:
            return

        esc = self._escala
        sombra_off = max(1, int(round(2 * esc)))
        x_texto = self.rect.x + int(round(24 * esc))
        y_texto = self.rect.y + int(round(18 * esc))
        interlineado = self.fuente.get_height() + int(round(4 * esc))
        max_ancho = self._ancho_disponible_texto()
        y_footer = self.rect.bottom - int(round(16 * esc))

        if self.escribiendo:
            cursor = "▌" if (pygame.time.get_ticks() // 400) % 2 == 0 else " "
            lineas_tok = self._envolver_tokens_px(
                self.texto_usuario + cursor,
                max_ancho,
                prefijo_primera="> ",
                sangria_siguiente="  ",
            )
            for i, linea_tok in enumerate(lineas_tok[-3:]):
                str_linea = "".join(t[0] for t in linea_tok)
                sombra = self.fuente.render(str_linea, True, (0, 0, 0))
                txt = self.fuente.render(str_linea, True, (235, 255, 242))
                interfaz.blit(sombra, (x_texto + sombra_off, y_texto + i * interlineado + sombra_off))
                interfaz.blit(txt, (x_texto, y_texto + i * interlineado))

            lbl_cnt = self.fuente_ayuda.render(f"{len(self.texto_usuario)} chars", True, (115, 135, 125))
            interfaz.blit(lbl_cnt, (x_texto, y_footer - lbl_cnt.get_height() // 2))

            x_cursor = self.rect.right - int(round(18 * esc))
            x_cursor = self._dibujar_tecla_mini(interfaz, "ESC", "Cancelar", x_cursor, y_footer, (255, 110, 110))
            self._dibujar_tecla_mini(interfaz, "ENTER", "Enviar", x_cursor, y_footer, (110, 245, 160))
        else:
            ahora = pygame.time.get_ticks()
            restantes = self._chars_mostrados
            for i, linea_tok in enumerate(self._lineas_tokens[:4]):
                if restantes <= 0:
                    break
                sub_tok = linea_tok[:restantes]
                restantes -= len(linea_tok)

                cx_letra = x_texto
                cy_base = y_texto + i * interlineado
                idx_c = 0
                while idx_c < len(sub_tok):
                    ch, col, efecto = sub_tok[idx_c]
                    if efecto is None:
                        j = idx_c + 1
                        while j < len(sub_tok) and sub_tok[j][2] is None and sub_tok[j][1] == col:
                            j += 1
                        tramo = "".join(t[0] for t in sub_tok[idx_c:j])
                        sombra = self.fuente.render(tramo, True, (0, 0, 0))
                        texto_surf = self.fuente.render(tramo, True, col)
                        interfaz.blit(sombra, (cx_letra + sombra_off, cy_base + sombra_off))
                        interfaz.blit(texto_surf, (cx_letra, cy_base))
                        cx_letra += texto_surf.get_width()
                        idx_c = j
                    else:
                        ox = oy = 0
                        amp = max(1, int(round(esc)))
                        if efecto == "temblor":
                            ox = random.randint(-amp, amp)
                            oy = random.randint(-amp, amp)
                        elif efecto == "onda":
                            oy = int(round(math.sin(ahora * 0.012 + idx_c * 0.6) * (2 * esc)))

                        if ch != " ":
                            sombra = self.fuente.render(ch, True, (0, 0, 0))
                            letra = self.fuente.render(ch, True, col)
                            interfaz.blit(sombra, (cx_letra + ox + sombra_off, cy_base + oy + sombra_off))
                            interfaz.blit(letra, (cx_letra + ox, cy_base + oy))
                        cx_letra += self.fuente.size(ch)[0]
                        idx_c += 1

            if self.terminado:
                bob = int(round(math.sin(ahora * 0.008) * (2.5 * esc)))
                tx = self.rect.right - int(round(22 * esc))
                ty = y_footer + bob
                tri_w = max(5, int(round(6 * esc)))
                tri_h = max(4, int(round(4 * esc)))
                pygame.draw.polygon(
                    interfaz,
                    (255, 215, 75),
                    [(tx - tri_w, ty - tri_h), (tx + tri_w, ty - tri_h), (tx, ty + tri_h)],
                )

                x_cursor = tx - int(round(18 * esc))
                x_cursor = self._dibujar_tecla_mini(interfaz, "X", "Cerrar", x_cursor, y_footer, (255, 110, 110))
                self._dibujar_tecla_mini(interfaz, "ENTER", "Responder", x_cursor, y_footer, (255, 215, 75))
            else:
                self._dibujar_tecla_mini(interfaz, "X", "Saltar", self.rect.right - int(round(18 * esc)), y_footer, (180, 185, 200))