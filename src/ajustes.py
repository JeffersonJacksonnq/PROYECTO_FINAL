import json
import math
import os
import pygame
import constantes

RUTA_AJUSTES = "ajustes.json"

RESOLUCIONES_BASE = [
    (800, 600),
    (1024, 768),
    (1280, 720),
    (1366, 768),
    (1600, 900),
    (1920, 1080),
    (2560, 1440),
]

OPCIONES_FPS = [30, 60, 120, 144, 0]  # 0 = Sin límite

_CACHE_FUENTES_AJ = {}


def _cargar_fuente_ui(tamano, bold=True):
    tamano = max(10, int(round(tamano)))
    clave = (tamano, bold)
    if clave in _CACHE_FUENTES_AJ:
        return _CACHE_FUENTES_AJ[clave]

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

    _CACHE_FUENTES_AJ[clave] = fuente
    return fuente


def detectar_resolucion_maxima():
    """Obtiene la resolución nativa máxima del monitor principal en Linux, macOS y Windows."""
    try:
        tamanos = pygame.display.get_desktop_sizes()
        if tamanos and tamanos[0][0] > 0 and tamanos[0][1] > 0:
            return tamanos[0]
    except Exception:
        pass
    try:
        modos = pygame.display.list_modes()
        if modos and modos != -1 and len(modos) > 0:
            return modos[0]
    except Exception:
        pass
    info = pygame.display.Info()
    w = info.current_w if info.current_w > 0 else constantes.ancho_ventana
    h = info.current_h if info.current_h > 0 else constantes.alto_ventana
    return (w, h)


def construir_lista_resoluciones(max_res):
    max_w, max_h = max_res
    lista = []
    for w, h in RESOLUCIONES_BASE:
        if w <= max_w and h <= max_h and (w, h) != (max_w, max_h):
            lista.append((w, h))
    base = (constantes.ancho_ventana, constantes.alto_ventana)
    if base not in lista and base != (max_w, max_h):
        if base[0] <= max_w and base[1] <= max_h:
            lista.append(base)
    lista.sort(key=lambda r: (r[0], r[1]))
    lista.append((max_w, max_h))
    return lista


def crear_ventana_hd(tamano, pantalla_completa=False):
    """Crea la ventana habilitando HighDPI nativo en macOS Retina y Linux Wayland/X11."""
    flags = pygame.FULLSCREEN if pantalla_completa else pygame.RESIZABLE
    try:
        return pygame.display.set_mode(tamano, flags, allow_highdpi=True)
    except TypeError:
        return pygame.display.set_mode(tamano, flags)


class MenuAjustes:
    def __init__(self, resolucion_maxima):
        self.res_max = resolucion_maxima
        self.resoluciones = construir_lista_resoluciones(self.res_max)
        self.abierto = False
        self.boton_rect = pygame.Rect(0, 14, 30, 30)

        self.res_actual = (constantes.ancho_ventana, constantes.alto_ventana)
        if self.res_actual not in self.resoluciones:
            self.res_actual = self.resoluciones[0]
        self.pantalla_completa = False
        self.fps = 60
        self.vol_sfx = 0.85
        self.vol_musica = 0.70

        self._cargar()

        self._ultimo_tamano = (0, 0)
        self._escala = 1.0
        self.fuente_titulo = _cargar_fuente_ui(20, bold=True)
        self.fuente_label = _cargar_fuente_ui(15, bold=True)
        self.fuente_valor = _cargar_fuente_ui(14, bold=True)
        self.panel_rect = pygame.Rect(0, 0, 470, 385)
        self._velo = None

        self._arrastrando_slider = None  # "sfx" | "musica" | None
        self._rects_interactivos = {}
        self._calcular_layout(constantes.ancho_ventana, constantes.alto_ventana)

    def _cargar(self):
        if not os.path.exists(RUTA_AJUSTES):
            return
        try:
            with open(RUTA_AJUSTES, "r", encoding="utf-8") as f:
                data = json.load(f)
            res = tuple(data.get("resolucion", self.res_actual))
            if res in self.resoluciones:
                self.res_actual = res
            self.pantalla_completa = bool(data.get("pantalla_completa", self.pantalla_completa))
            fps = int(data.get("fps", self.fps))
            if fps in OPCIONES_FPS:
                self.fps = fps
            self.vol_sfx = max(0.0, min(1.0, float(data.get("vol_sfx", self.vol_sfx))))
            self.vol_musica = max(0.0, min(1.0, float(data.get("vol_musica", self.vol_musica))))
        except Exception:
            pass

    def guardar(self):
        try:
            with open(RUTA_AJUSTES, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "resolucion": list(self.res_actual),
                        "pantalla_completa": self.pantalla_completa,
                        "fps": self.fps,
                        "vol_sfx": round(self.vol_sfx, 2),
                        "vol_musica": round(self.vol_musica, 2),
                    },
                    f,
                    indent=2,
                )
        except Exception:
            pass

    def _calcular_layout(self, ancho, alto):
        if (ancho, alto) == self._ultimo_tamano and self._velo is not None:
            return

        self._ultimo_tamano = (ancho, alto)
        escala = max(0.85, alto / float(constantes.alto_ventana))
        self._escala = escala

        self.fuente_titulo = _cargar_fuente_ui(20 * escala, bold=True)
        self.fuente_label = _cargar_fuente_ui(15 * escala, bold=True)
        self.fuente_valor = _cargar_fuente_ui(14 * escala, bold=True)

        w_panel = min(int(round(490 * escala)), ancho - int(round(32 * escala)))
        h_panel = min(int(round(390 * escala)), alto - int(round(32 * escala)))
        self.panel_rect = pygame.Rect(
            (ancho - w_panel) // 2,
            (alto - h_panel) // 2,
            max(280, w_panel),
            max(260, h_panel),
        )

        self._velo = pygame.Surface((ancho, alto))
        if pygame.display.get_surface() is not None:
            self._velo = self._velo.convert()
        self._velo.fill((0, 0, 0))
        self._velo.set_alpha(165)

        p = self.panel_rect
        x_ctrl = p.x + int(round(p.width * 0.46))
        w_ctrl = p.right - x_ctrl - int(round(24 * escala))
        y0 = p.y + int(round(68 * escala))
        step = int(round(52 * escala))
        btn_sq = max(24, int(round(28 * escala)))
        gap_ctrl = max(4, int(round(4 * escala)))
        bar_h = max(10, int(round(12 * escala)))
        pct_w = int(round(48 * escala))

        self._rects_interactivos = {
            "res_prev": pygame.Rect(x_ctrl, y0, btn_sq, btn_sq),
            "res_next": pygame.Rect(x_ctrl + w_ctrl - btn_sq, y0, btn_sq, btn_sq),
            "res_box": pygame.Rect(x_ctrl + btn_sq + gap_ctrl, y0, max(40, w_ctrl - (btn_sq + gap_ctrl) * 2), btn_sq),
            "full_prev": pygame.Rect(x_ctrl, y0 + step, btn_sq, btn_sq),
            "full_next": pygame.Rect(x_ctrl + w_ctrl - btn_sq, y0 + step, btn_sq, btn_sq),
            "full_box": pygame.Rect(x_ctrl + btn_sq + gap_ctrl, y0 + step, max(40, w_ctrl - (btn_sq + gap_ctrl) * 2), btn_sq),
            "fps_prev": pygame.Rect(x_ctrl, y0 + step * 2, btn_sq, btn_sq),
            "fps_next": pygame.Rect(x_ctrl + w_ctrl - btn_sq, y0 + step * 2, btn_sq, btn_sq),
            "fps_box": pygame.Rect(x_ctrl + btn_sq + gap_ctrl, y0 + step * 2, max(40, w_ctrl - (btn_sq + gap_ctrl) * 2), btn_sq),
            "sfx_bar": pygame.Rect(x_ctrl, y0 + step * 3 + (btn_sq - bar_h) // 2, max(50, w_ctrl - pct_w), bar_h),
            "mus_bar": pygame.Rect(x_ctrl, y0 + step * 4 + (btn_sq - bar_h) // 2, max(50, w_ctrl - pct_w), bar_h),
            "cerrar": pygame.Rect(
                p.centerx - int(round(88 * escala)),
                p.bottom - int(round(48 * escala)),
                int(round(176 * escala)),
                int(round(34 * escala)),
            ),
        }

    def aplicar_pantalla(self):
        tamano = self.res_max if self.pantalla_completa else self.res_actual
        return crear_ventana_hd(tamano, pantalla_completa=self.pantalla_completa)

    def aplicar_audio(self, sistema_sonido=None, caja_dialogo=None, entidades=None):
        try:
            if pygame.mixer.get_init():
                pygame.mixer.music.set_volume(self.vol_musica)
        except Exception:
            pass

        if caja_dialogo is not None:
            for sfx in (getattr(caja_dialogo, "_sfx_saltar", None), getattr(caja_dialogo, "_sfx_enviar", None)):
                if sfx is not None:
                    sfx.set_volume(self.vol_sfx)
            for banco in getattr(caja_dialogo, "_cache_voces", {}).values():
                for v in banco.get("normales", []):
                    v.set_volume(self.vol_sfx)
                if banco.get("pregunta") is not None:
                    banco["pregunta"].set_volume(self.vol_sfx)

        if sistema_sonido is not None:
            if hasattr(sistema_sonido, "volumen_maestro"):
                sistema_sonido.volumen_maestro = self.vol_sfx
            for attr in ("fuentes", "sonidos", "canales"):
                coleccion = getattr(sistema_sonido, attr, None)
                if isinstance(coleccion, (list, tuple)):
                    for item in coleccion:
                        self._escalar_fuente(item)

        if entidades:
            for ent in entidades:
                for attr in ("fuente_sonido", "sonido"):
                    fuente = getattr(ent, attr, None)
                    if fuente is not None:
                        self._escalar_fuente(fuente)

    def _escalar_fuente(self, fuente):
        if isinstance(fuente, pygame.mixer.Sound):
            fuente.set_volume(self.vol_sfx)
            return
        if hasattr(fuente, "vol_max"):
            if not hasattr(fuente, "_vol_base_original"):
                fuente._vol_base_original = fuente.vol_max
            fuente.vol_max = fuente._vol_base_original * self.vol_sfx
        sonido = getattr(fuente, "sonido", None)
        if isinstance(sonido, pygame.mixer.Sound):
            sonido.set_volume(self.vol_sfx)

    def dibujar_boton_hud(self, superficie, x_izq, y_top, pos_mouse, alto_boton=30):
        """Dibuja la ruedita de ajustes escalada a la altura nativa del HUD."""
        lado = max(26, int(round(alto_boton)))
        self.boton_rect = pygame.Rect(x_izq, y_top, lado, lado)
        hover = self.boton_rect.collidepoint(pos_mouse)
        borde = (255, 215, 0) if (hover or self.abierto) else (245, 245, 245)
        esc = lado / 30.0

        sombra_off = max(2, int(round(3 * esc)))
        superficie.fill((0, 0, 0), self.boton_rect.move(sombra_off, sombra_off))
        superficie.fill((26, 30, 42) if hover else (14, 16, 22), self.boton_rect)
        pygame.draw.rect(superficie, borde, self.boton_rect, max(2, int(round(2 * esc))))

        cx, cy = self.boton_rect.center
        color_gear = (255, 215, 0) if (hover or self.abierto) else (235, 238, 245)
        radio_diente = 8.5 * esc
        tam_diente = max(2, int(round(2 * esc)))
        for i in range(8):
            ang = i * (math.pi / 4.0)
            tx = cx + math.cos(ang) * radio_diente
            ty = cy + math.sin(ang) * radio_diente
            pygame.draw.circle(superficie, color_gear, (int(round(tx)), int(round(ty))), tam_diente)
        pygame.draw.circle(superficie, color_gear, (cx, cy), max(4, int(round(6 * esc))), max(2, int(round(2 * esc))))
        pygame.draw.circle(superficie, (14, 16, 22), (cx, cy), max(2, int(round(3 * esc))))

    def manejar_evento(self, event, pos_mouse, sistema_sonido=None, caja_dialogo=None, entidades=None):
        """Devuelve (consumido, cambio_pantalla)."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.boton_rect.collidepoint(pos_mouse):
                self.abierto = not self.abierto
                if not self.abierto:
                    self.guardar()
                return True, False

        if not self.abierto:
            return False, False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.abierto = False
                self._arrastrando_slider = None
                self.guardar()
            return True, False

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self._arrastrando_slider is not None:
                self._arrastrando_slider = None
                self.guardar()
            return True, False

        if event.type == pygame.MOUSEMOTION and self._arrastrando_slider is not None:
            self._actualizar_slider_desde_x(pos_mouse[0], sistema_sonido, caja_dialogo, entidades)
            return True, False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            r = self._rects_interactivos
            cambio_pantalla = False

            if r["res_prev"].collidepoint(pos_mouse):
                idx = (self.resoluciones.index(self.res_actual) - 1) % len(self.resoluciones)
                self.res_actual = self.resoluciones[idx]
                cambio_pantalla = True
            elif r["res_next"].collidepoint(pos_mouse) or r["res_box"].collidepoint(pos_mouse):
                idx = (self.resoluciones.index(self.res_actual) + 1) % len(self.resoluciones)
                self.res_actual = self.resoluciones[idx]
                cambio_pantalla = True
            elif (
                r["full_prev"].collidepoint(pos_mouse)
                or r["full_next"].collidepoint(pos_mouse)
                or r["full_box"].collidepoint(pos_mouse)
            ):
                self.pantalla_completa = not self.pantalla_completa
                cambio_pantalla = True
            elif r["fps_prev"].collidepoint(pos_mouse):
                idx = (OPCIONES_FPS.index(self.fps) - 1) % len(OPCIONES_FPS)
                self.fps = OPCIONES_FPS[idx]
            elif r["fps_next"].collidepoint(pos_mouse) or r["fps_box"].collidepoint(pos_mouse):
                idx = (OPCIONES_FPS.index(self.fps) + 1) % len(OPCIONES_FPS)
                self.fps = OPCIONES_FPS[idx]
            elif r["sfx_bar"].inflate(14, 18).collidepoint(pos_mouse):
                self._arrastrando_slider = "sfx"
                self._actualizar_slider_desde_x(pos_mouse[0], sistema_sonido, caja_dialogo, entidades)
            elif r["mus_bar"].inflate(14, 18).collidepoint(pos_mouse):
                self._arrastrando_slider = "musica"
                self._actualizar_slider_desde_x(pos_mouse[0], sistema_sonido, caja_dialogo, entidades)
            elif r["cerrar"].collidepoint(pos_mouse) or not self.panel_rect.collidepoint(pos_mouse):
                self.abierto = False
                self.guardar()
                return True, False

            self.guardar()
            return True, cambio_pantalla

        return True, False

    def _actualizar_slider_desde_x(self, mx, sistema_sonido, caja_dialogo, entidades):
        bar = self._rects_interactivos["sfx_bar" if self._arrastrando_slider == "sfx" else "mus_bar"]
        ratio = max(0.0, min(1.0, (mx - bar.x) / max(1, bar.width)))
        if self._arrastrando_slider == "sfx":
            self.vol_sfx = ratio
        else:
            self.vol_musica = ratio
        self.aplicar_audio(sistema_sonido, caja_dialogo, entidades)

    def draw(self, superficie, pos_mouse):
        if not self.abierto:
            return

        w_dest, h_dest = superficie.get_size()
        self._calcular_layout(w_dest, h_dest)
        esc = self._escala

        superficie.blit(self._velo, (0, 0))

        p = self.panel_rect
        sombra_off = max(4, int(round(6 * esc)))
        borde_ext = max(2, int(round(3 * esc)))
        inset = int(round(8 * esc))

        superficie.fill((0, 0, 0), p.move(sombra_off, sombra_off))
        superficie.fill((14, 16, 23), p)
        pygame.draw.rect(superficie, (255, 215, 0), p, borde_ext)
        pygame.draw.rect(superficie, (45, 50, 66), p.inflate(-inset, -inset), 1)

        tit = self.fuente_titulo.render("AJUSTES", True, (255, 215, 0))
        superficie.blit(tit, tit.get_rect(center=(p.centerx, p.y + int(round(30 * esc)))))
        sep_y = p.y + int(round(50 * esc))
        sep_m = int(round(24 * esc))
        pygame.draw.line(superficie, (60, 66, 85), (p.x + sep_m, sep_y), (p.right - sep_m, sep_y), 1)

        r = self._rects_interactivos
        etiquetas = [
            ("Resolución", r["res_box"].centery),
            ("Pantalla", r["full_box"].centery),
            ("Límite FPS", r["fps_box"].centery),
            ("Vol. Sonidos", r["sfx_bar"].centery),
            ("Vol. Música", r["mus_bar"].centery),
        ]
        for texto_lbl, yc in etiquetas:
            lbl = self.fuente_label.render(texto_lbl, True, (235, 238, 245))
            superficie.blit(lbl, (p.x + int(round(26 * esc)), yc - lbl.get_height() // 2))

        es_max = self.res_actual == self.res_max
        txt_res = f"{self.res_actual[0]}x{self.res_actual[1]}" + (" (Máx)" if es_max else "")
        txt_full = "Completa" if self.pantalla_completa else "Ventana"
        txt_fps = "Sin límite" if self.fps == 0 else f"{self.fps} FPS"

        selectores = [
            ("res", txt_res, (115, 255, 155) if es_max else (255, 255, 255)),
            ("full", txt_full, (255, 255, 255)),
            ("fps", txt_fps, (255, 255, 255)),
        ]
        for pref, valor, col_val in selectores:
            for suf, signo in (("prev", "<"), ("next", ">")):
                btn = r[f"{pref}_{suf}"]
                hov = btn.collidepoint(pos_mouse)
                superficie.fill((48, 54, 72) if hov else (26, 30, 42), btn)
                pygame.draw.rect(superficie, (255, 215, 0) if hov else (120, 126, 145), btn, 1)
                s_txt = self.fuente_label.render(signo, True, (255, 215, 0) if hov else (230, 230, 230))
                superficie.blit(s_txt, s_txt.get_rect(center=btn.center))

            box = r[f"{pref}_box"]
            superficie.fill((20, 23, 33), box)
            pygame.draw.rect(superficie, (75, 82, 102), box, 1)
            v_txt = self.fuente_valor.render(valor, True, col_val)
            superficie.blit(v_txt, v_txt.get_rect(center=box.center))

        knob_w = max(10, int(round(12 * esc)))
        knob_h = max(18, int(round(20 * esc)))
        for pref, val, col_fill in (
            ("sfx", self.vol_sfx, (115, 255, 155)),
            ("mus", self.vol_musica, (110, 210, 255)),
        ):
            bar = r[f"{pref}_bar"]
            superficie.fill((26, 30, 42), bar)
            pygame.draw.rect(superficie, (95, 102, 122), bar, 1)

            fill_w = int(bar.width * val)
            if fill_w > 0:
                superficie.fill(col_fill, pygame.Rect(bar.x, bar.y, fill_w, bar.height))

            knob_x = bar.x + fill_w
            knob = pygame.Rect(0, 0, knob_w, knob_h)
            knob.center = (knob_x, bar.centery)
            superficie.fill((255, 255, 255), knob)
            pygame.draw.rect(superficie, (20, 22, 30), knob, 2)

            pct = self.fuente_valor.render(f"{int(round(val * 100))}%", True, (235, 238, 245))
            superficie.blit(pct, (bar.right + int(round(10 * esc)), bar.centery - pct.get_height() // 2))

        btn_c = r["cerrar"]
        hov_c = btn_c.collidepoint(pos_mouse)
        superficie.fill((65, 175, 95) if hov_c else (42, 130, 68), btn_c)
        pygame.draw.rect(
            superficie,
            (220, 255, 225),
            btn_c,
            max(2, int(round(2 * esc))),
            border_radius=max(4, int(round(6 * esc))),
        )
        txt_c = self.fuente_label.render("Listo [ESC]", True, (255, 255, 255))
        superficie.blit(txt_c, txt_c.get_rect(center=btn_c.center))