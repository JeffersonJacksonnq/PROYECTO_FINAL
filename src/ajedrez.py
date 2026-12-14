import array
import math
import os
import platform
import random
import shutil
import threading
import pygame
import chess
import chess.engine

try:
    from src.ajustes import crear_ventana_hd
except Exception:
    crear_ventana_hd = None


def _buscar_candidatos_stockfish(ruta_base):
    """Detecta si es Mac o Linux y devuelve las rutas compatibles ordenadas por prioridad."""
    sistema = platform.system()  # "Darwin" en Mac, "Linux" en Linux
    candidatos = []

    en_path = shutil.which("stockfish")
    if en_path:
        candidatos.append(en_path)

    if sistema == "Darwin":
        rutas_sistema = ["/opt/homebrew/bin/stockfish", "/usr/local/bin/stockfish"]
        subcarpeta_os = "mac"
    else:
        rutas_sistema = ["/usr/games/stockfish", "/usr/bin/stockfish", "/usr/local/bin/stockfish"]
        subcarpeta_os = "linux"

    for ruta in rutas_sistema:
        if os.path.isfile(ruta) and ruta not in candidatos:
            candidatos.append(ruta)

    carpetas_locales = [
        os.path.join(ruta_base, "assets", "stockfish", subcarpeta_os),
        os.path.join(ruta_base, "assets", "stockfish"),
    ]
    ignorados = (".tar", ".gz", ".zip", ".txt", ".md", ".cpp", ".h", ".o", ".py", ".png", ".json", ".ds_store")

    for carpeta in carpetas_locales:
        if os.path.isdir(carpeta):
            for raiz, _, archivos in os.walk(carpeta):
                if sistema == "Darwin" and "linux" in raiz.lower():
                    continue
                if sistema == "Linux" and "mac" in raiz.lower():
                    continue
                for archivo in archivos:
                    nombre = archivo.lower()
                    if nombre.startswith("stockfish") and not nombre.endswith(ignorados):
                        ruta_completa = os.path.join(raiz, archivo)
                        try:
                            os.chmod(ruta_completa, 0o755)
                        except Exception:
                            pass
                        if ruta_completa not in candidatos:
                            candidatos.append(ruta_completa)

    return candidatos


def _generar_sonidos_madera():
    """Genera efectos de sonido táctiles de madera (mover, capturar, jaque) sin archivos externos."""
    sonidos = {"mover": None, "captura": None, "jaque": None}
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
        freq_muestreo = 22050

        def _crear_buffer(duracion_seg, fn_onda):
            total = int(freq_muestreo * duracion_seg)
            buf = array.array("h")
            for i in range(total):
                t = i / float(freq_muestreo)
                val = max(-1.0, min(1.0, fn_onda(t)))
                buf.append(int(val * 32767))
            return pygame.mixer.Sound(buffer=buf.tobytes())

        sonidos["mover"] = _crear_buffer(
            0.065,
            lambda t: (
                0.55 * math.sin(2 * math.pi * 175.0 * t * math.exp(-t * 18.0)) * math.exp(-t * 58.0)
                + 0.25 * math.sin(2 * math.pi * 420.0 * t) * math.exp(-t * 95.0)
            ),
        )
        sonidos["captura"] = _crear_buffer(
            0.095,
            lambda t: (
                0.65 * math.sin(2 * math.pi * 230.0 * t) * math.exp(-t * 48.0)
                + (0.55 * math.sin(2 * math.pi * 340.0 * (t - 0.022)) * math.exp(-(t - 0.022) * 55.0) if t > 0.022 else 0.0)
            ),
        )
        sonidos["jaque"] = _crear_buffer(
            0.18,
            lambda t: (
                0.42 * math.sin(2 * math.pi * 587.33 * t) * math.exp(-t * 16.0)
                + 0.24 * math.sin(2 * math.pi * 880.0 * t) * math.exp(-t * 20.0)
            ),
        )
    except Exception:
        pass
    return sonidos


def _obtener_resolucion_monitor():
    try:
        sizes = pygame.display.get_desktop_sizes()
        if sizes:
            return sizes[0]
    except Exception:
        pass
    info = pygame.display.Info()
    return (max(800, info.current_w), max(600, info.current_h))


def _aplicar_modo_ventana(tamano, pantalla_completa):
    if crear_ventana_hd is not None:
        return crear_ventana_hd(tamano, pantalla_completa=pantalla_completa)
    flags = pygame.FULLSCREEN if pantalla_completa else pygame.RESIZABLE
    res = (0, 0) if pantalla_completa else tamano
    return pygame.display.set_mode(res, flags)


class PartidaAjedrez:
    def __init__(self, ventana, elo=1350):
        self.ventana = pygame.display.get_surface() or ventana
        self.board = chess.Board()
        self.board_vista = chess.Board()
        self.elo = elo
        self._lock = threading.Lock()

        self.casilla_seleccionada = None
        self.casilla_arrastre = None
        self.deseleccionar_al_soltar = False
        self.movimientos_validos = []
        self.pensando_ia = False
        self.cerrando = False

        # Estado para elegir pieza al coronar: guarda (origen, destino)
        self.promocion_pendiente = None
        self.opciones_promocion = [
            (chess.QUEEN, "wQ", "Reina"),
            (chess.BISHOP, "wB", "Alfil"),
            (chess.ROOK, "wR", "THE ROOK"),
            (chess.KNIGHT, "wN", "Poni"),
        ]

        # Historial y navegación entre jugadas
        self.historial_san = []
        self.indice_vista = 0
        self.scroll_historial = 0
        self.rects_jugadas_panel = []
        self.rects_botones_historial = []
        self.btn_fullscreen_rect = pygame.Rect(0, 0, 120, 30)

        # Anotaciones tácticas estilo Lichess (clic derecho)
        self.casillas_verdes = set()
        self.flechas_verdes = set()
        self.clic_derecho_inicio = None

        # Sistema de animaciones fluidas y game feel
        self.animaciones = []
        self.efectos_impacto = []
        self.drag_pos = None
        self.drag_vel_x = 0.0
        self._ultimo_tick = pygame.time.get_ticks()

        # Estado de ventana heredado del main para sincronizar pantalla completa
        self._ultimo_tamano_ventana = (-1, -1)
        self._escala_ui = 1.0
        self._tamano_inicial = self.ventana.get_size()
        self._era_fullscreen_inicial = bool(self.ventana.get_flags() & pygame.FULLSCREEN)
        self._res_ventana_previa = (800, 600) if self._era_fullscreen_inicial else self._tamano_inicial
        self._cambio_modo_interno = False

        # Dimensiones base (se recalculan automáticamente en _recalcular_layout)
        self.TAMANO_CASILLA = 60
        self.TAMANO_TABLERO = 480
        self.ORIGEN_X = 40
        self.ORIGEN_Y = 60
        self.PANEL_X = 540
        self.PANEL_Y = 60
        self.PANEL_ANCHO = 235
        self.PANEL_ALTO = 480

        self.ruta_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.raw_tablero = self._cargar_tablero_raw()
        self.raw_piezas = self._cargar_piezas_raw()
        self.img_tablero = None
        self.piezas_imagenes = {}
        self.piezas_arrastre = {}

        self.fuente = pygame.font.SysFont("Arial", 20, bold=True)
        self.fuente_panel = pygame.font.SysFont("Consolas", 16, bold=True)
        self.fuente_chica = pygame.font.SysFont("Arial", 15)

        self._recalcular_layout(*self.ventana.get_size())
        self.sonidos = _generar_sonidos_madera()
        self.motor = self._iniciar_stockfish()

    # --- CARGA DE RECURSOS ORIGINALES Y ESCALADO NATIVO ---
    def _cargar_tablero_raw(self):
        rutas = [
            os.path.join(self.ruta_base, "assets", "ajedrez", "tablero.png"),
            os.path.join(self.ruta_base, "assets", "tablero.png"),
        ]
        for ruta in rutas:
            if os.path.isfile(ruta):
                try:
                    return pygame.image.load(ruta).convert_alpha()
                except Exception as e:
                    print(f"[Ajedrez] Error cargando tablero ({e})")
        return None

    def _cargar_piezas_raw(self):
        raw = {}
        piezas = ["wP", "wR", "wN", "wB", "wQ", "wK", "bP", "bR", "bN", "bB", "bQ", "bK"]
        carpetas = [
            os.path.join(self.ruta_base, "assets", "ajedrez"),
            os.path.join(self.ruta_base, "assets"),
        ]
        archivos_disponibles = {}
        for carpeta in carpetas:
            if os.path.isdir(carpeta):
                for archivo in os.listdir(carpeta):
                    if archivo.lower() not in archivos_disponibles:
                        archivos_disponibles[archivo.lower()] = os.path.join(carpeta, archivo)

        for pieza in piezas:
            ruta = archivos_disponibles.get(f"{pieza.lower()}.png")
            if ruta:
                try:
                    raw[pieza] = pygame.image.load(ruta).convert_alpha()
                    continue
                except Exception as e:
                    print(f"[Ajedrez] Error cargando {ruta}: {e}")
            raw[pieza] = None
        return raw

    def _cargar_fuente_nativa(self, tamano, bold=True, mono=False):
        tamano = max(10, int(round(tamano)))
        familia = (
            "JetBrains Mono,Consolas,Ubuntu Mono,DejaVu Sans Mono,Menlo,monospace"
            if mono
            else "Inter,Ubuntu,DejaVu Sans,Helvetica Neue,Arial,sans-serif"
        )
        return pygame.font.SysFont(familia, tamano, bold=bold)

    def _recalcular_layout(self, ancho_v, alto_v):
        """Recalcula posiciones, fuentes y reescala sprites desde la fuente original a resolución nativa."""
        ancho_v = max(640, int(ancho_v))
        alto_v = max(480, int(alto_v))
        self._ultimo_tamano_ventana = (ancho_v, alto_v)

        esc = min(ancho_v / 800.0, alto_v / 600.0)
        self._escala_ui = esc

        tablero_objetivo = int(min(alto_v * 0.80, ancho_v * 0.62))
        self.TAMANO_CASILLA = max(44, tablero_objetivo // 8)
        self.TAMANO_TABLERO = self.TAMANO_CASILLA * 8

        gap_panel = max(16, int(round(22 * esc)))
        self.PANEL_ANCHO = max(220, int(round(240 * esc)))
        self.PANEL_ALTO = self.TAMANO_TABLERO

        ancho_conjunto = self.TAMANO_TABLERO + gap_panel + self.PANEL_ANCHO
        self.ORIGEN_X = max(20, (ancho_v - ancho_conjunto) // 2)
        self.ORIGEN_Y = max(48, (alto_v - self.TAMANO_TABLERO) // 2)

        self.PANEL_X = self.ORIGEN_X + self.TAMANO_TABLERO + gap_panel
        self.PANEL_Y = self.ORIGEN_Y

        btn_w = max(136, int(round(152 * esc)))
        btn_h = max(26, int(round(28 * esc)))
        self.btn_fullscreen_rect = pygame.Rect(
            self.PANEL_X + self.PANEL_ANCHO - btn_w,
            max(10, self.ORIGEN_Y - btn_h - max(8, int(round(10 * esc)))),
            btn_w,
            btn_h,
        )

        # Reescalar tablero desde la imagen original (cero pérdida de calidad)
        if self.raw_tablero is not None:
            self.img_tablero = pygame.transform.smoothscale(
                self.raw_tablero, (self.TAMANO_TABLERO, self.TAMANO_TABLERO)
            )
        else:
            self.img_tablero = None

        # Reescalar piezas desde las imágenes originales al tamaño nativo exacto
        tam_pieza = max(28, int(round(self.TAMANO_CASILLA * 0.82)))
        tam_arrastre = max(32, int(round(self.TAMANO_CASILLA * 0.94)))
        for clave, img_orig in self.raw_piezas.items():
            if img_orig is not None:
                self.piezas_imagenes[clave] = pygame.transform.smoothscale(img_orig, (tam_pieza, tam_pieza))
                self.piezas_arrastre[clave] = pygame.transform.smoothscale(img_orig, (tam_arrastre, tam_arrastre))
            else:
                self.piezas_imagenes[clave] = None
                self.piezas_arrastre[clave] = None

        self.fuente = self._cargar_fuente_nativa(20 * esc, bold=True, mono=False)
        self.fuente_panel = self._cargar_fuente_nativa(15 * esc, bold=True, mono=True)
        self.fuente_chica = self._cargar_fuente_nativa(14 * esc, bold=False, mono=False)

    def alternar_pantalla_completa(self):
        """Alterna entre pantalla completa nativa y modo ventana sin perder nitidez."""
        try:
            display_surf = pygame.display.get_surface() or self.ventana
            flags = display_surf.get_flags()
            en_fs_actual = bool(flags & pygame.FULLSCREEN)

            if en_fs_actual:
                self.ventana = _aplicar_modo_ventana(self._res_ventana_previa, pantalla_completa=False)
            else:
                self._res_ventana_previa = display_surf.get_size()
                res_fs = _obtener_resolucion_monitor()
                self.ventana = _aplicar_modo_ventana(res_fs, pantalla_completa=True)

            self._cambio_modo_interno = True
            self.ventana = pygame.display.get_surface() or self.ventana
            self._recalcular_layout(*self.ventana.get_size())
        except Exception as e:
            print(f"[Ajedrez] No se pudo alternar pantalla completa: {e}")

    def _reproducir_sonido(self, tipo, volumen=0.45):
        snd = self.sonidos.get(tipo)
        if snd is None:
            return
        try:
            snd.set_volume(volumen)
            snd.play()
        except Exception:
            pass

    def _iniciar_stockfish(self):
        candidatos = _buscar_candidatos_stockfish(self.ruta_base)
        if not candidatos:
            print("[Ajedrez] No se encontró motor UCI. Se usará IA básica.")
            return None

        for ruta_sf in candidatos:
            try:
                motor = chess.engine.SimpleEngine.popen_uci(ruta_sf)
                if self.elo >= 1320:
                    motor.configure({"UCI_LimitStrength": True, "UCI_Elo": min(self.elo, 3190)})
                else:
                    skill = max(0, min(20, int((self.elo - 600) / 40)))
                    motor.configure({"Skill Level": skill})
                return motor
            except Exception as e:
                print(f"[Ajedrez] Descartando {ruta_sf} ({e})")

        return None

    def esta_en_vivo(self):
        return self.indice_vista == len(self.board.move_stack)

    def _filas_visibles_panel(self):
        alto_fila = max(22, int(round(26 * self._escala_ui)))
        margen_v = max(68, int(round(78 * self._escala_ui)))
        return max(1, (self.PANEL_ALTO - margen_v) // alto_fila)

    def _crear_animacion_deslizamiento(self, pieza, origen_sq, destino_sq, duracion_ms=220, pos_inicio_norm=None, pieza_capturada=None, casilla_captura=None):
        col_ini, fila_ini = pos_inicio_norm if pos_inicio_norm is not None else (
            float(chess.square_file(origen_sq)),
            float(chess.square_rank(origen_sq)),
        )
        col_fin = float(chess.square_file(destino_sq))
        fila_fin = float(chess.square_rank(destino_sq))

        self.animaciones.append({
            "pieza": pieza,
            "origen_sq": origen_sq,
            "destino_sq": destino_sq,
            "col_ini": col_ini,
            "fila_ini": fila_ini,
            "col_fin": col_fin,
            "fila_fin": fila_fin,
            "pieza_capturada": pieza_capturada,
            "casilla_captura": casilla_captura,
            "t0": pygame.time.get_ticks(),
            "dur": duracion_ms,
        })

    def _agregar_efecto_impacto(self, casilla, es_captura=False):
        self.efectos_impacto.append({
            "casilla": casilla,
            "es_captura": es_captura,
            "t0": pygame.time.get_ticks(),
            "dur": 340 if es_captura else 250,
        })

    def ir_a_jugada(self, nuevo_indice):
        """Permite viajar a cualquier punto del historial con transición suave si es paso a paso."""
        if self.promocion_pendiente is not None:
            return

        with self._lock:
            total_jugadas = len(self.board.move_stack)
            nuevo_indice = max(0, min(total_jugadas, nuevo_indice))
            delta = nuevo_indice - self.indice_vista
            if delta == 0:
                return

            self.animaciones.clear()
            self.casilla_seleccionada = None
            self.casilla_arrastre = None
            self.drag_pos = None
            self.movimientos_validos = []
            self.casillas_verdes.clear()
            self.flechas_verdes.clear()

            if abs(delta) == 1:
                if delta == 1:
                    jugada = self.board.move_stack[nuevo_indice - 1]
                    pieza_mov = self.board_vista.piece_at(jugada.from_square)
                    es_cap = self.board_vista.is_capture(jugada)
                    cas_cap = (
                        chess.square(chess.square_file(jugada.to_square), chess.square_rank(jugada.from_square))
                        if self.board_vista.is_en_passant(jugada)
                        else jugada.to_square
                    )
                    pieza_cap = self.board_vista.piece_at(cas_cap) if es_cap else None
                    if pieza_mov:
                        self._crear_animacion_deslizamiento(
                            pieza_mov,
                            jugada.from_square,
                            jugada.to_square,
                            duracion_ms=150,
                            pieza_capturada=pieza_cap,
                            casilla_captura=cas_cap if es_cap else None,
                        )
                        self._reproducir_sonido("captura" if es_cap else "mover", volumen=0.32)
                else:
                    jugada = self.board.move_stack[self.indice_vista - 1]
                    pieza_mov = self.board_vista.piece_at(jugada.to_square)
                    if pieza_mov:
                        self._crear_animacion_deslizamiento(
                            pieza_mov,
                            jugada.to_square,
                            jugada.from_square,
                            duracion_ms=150,
                        )
                        self._reproducir_sonido("mover", volumen=0.28)

            self.indice_vista = nuevo_indice
            if nuevo_indice == total_jugadas:
                self.board_vista = self.board.copy(stack=False)
            else:
                tablero_temp = chess.Board()
                for jugada in self.board.move_stack[:nuevo_indice]:
                    tablero_temp.push(jugada)
                self.board_vista = tablero_temp

            filas_visibles = self._filas_visibles_panel()
            if nuevo_indice == 0:
                self.scroll_historial = 0
            else:
                fila_actual = (nuevo_indice - 1) // 2
                if fila_actual < self.scroll_historial:
                    self.scroll_historial = fila_actual
                elif fila_actual >= self.scroll_historial + filas_visibles:
                    self.scroll_historial = fila_actual - filas_visibles + 1

    def _ajustar_pos_mouse(self, pos):
        mx, my = pos
        win_w, win_h = pygame.display.get_window_size()
        surf_w, surf_h = self.ventana.get_size()
        if win_w > 0 and win_h > 0 and (win_w != surf_w or win_h != surf_h):
            mx = int(round(mx * (surf_w / float(win_w))))
            my = int(round(my * (surf_h / float(win_h))))
        return mx, my

    def obtener_casilla_desde_mouse(self, pos):
        mx, my = self._ajustar_pos_mouse(pos)
        if not (
            self.ORIGEN_X <= mx < self.ORIGEN_X + self.TAMANO_TABLERO
            and self.ORIGEN_Y <= my < self.ORIGEN_Y + self.TAMANO_TABLERO
        ):
            return None

        col = (mx - self.ORIGEN_X) // self.TAMANO_CASILLA
        fila = 7 - ((my - self.ORIGEN_Y) // self.TAMANO_CASILLA)
        return chess.square(col, fila)

    def _centro_casilla(self, casilla):
        col = chess.square_file(casilla)
        fila = chess.square_rank(casilla)
        cx = self.ORIGEN_X + col * self.TAMANO_CASILLA + self.TAMANO_CASILLA // 2
        cy = self.ORIGEN_Y + (7 - fila) * self.TAMANO_CASILLA + self.TAMANO_CASILLA // 2
        return cx, cy

    def _pos_px_a_norm(self, px, py):
        col = (px - self.ORIGEN_X - self.TAMANO_CASILLA * 0.5) / float(max(1, self.TAMANO_CASILLA))
        fila = 7.0 - ((py - self.ORIGEN_Y - self.TAMANO_CASILLA * 0.5) / float(max(1, self.TAMANO_CASILLA)))
        return col, fila

    def _norm_a_centro_px(self, col, fila):
        cx = self.ORIGEN_X + (col + 0.5) * self.TAMANO_CASILLA
        cy = self.ORIGEN_Y + (7.5 - fila) * self.TAMANO_CASILLA
        return cx, cy

    def _obtener_rects_promocion(self):
        if not self.promocion_pendiente:
            return []
        _, destino = self.promocion_pendiente
        col = chess.square_file(destino)
        x = self.ORIGEN_X + col * self.TAMANO_CASILLA
        rects = []
        for i, (tipo_pieza, clave_img, etiqueta) in enumerate(self.opciones_promocion):
            y = self.ORIGEN_Y + i * self.TAMANO_CASILLA
            rect = pygame.Rect(x, y, self.TAMANO_CASILLA, self.TAMANO_CASILLA)
            rects.append((rect, tipo_pieza, clave_img, etiqueta))
        return rects

    def _registrar_y_ejecutar_jugada(self, jugada, pos_inicio_norm=None, duracion_anim=220):
        """Registra la jugada, actualiza el tablero y dispara animaciones suaves de deslizamiento."""
        with self._lock:
            estaba_en_vivo = self.esta_en_vivo()
            pieza_movida = self.board.piece_at(jugada.from_square)
            es_captura = self.board.is_capture(jugada)
            es_enroque = self.board.is_castling(jugada)

            casilla_captura = None
            pieza_capturada = None
            if es_captura:
                if self.board.is_en_passant(jugada):
                    casilla_captura = chess.square(
                        chess.square_file(jugada.to_square),
                        chess.square_rank(jugada.from_square),
                    )
                else:
                    casilla_captura = jugada.to_square
                pieza_capturada = self.board.piece_at(casilla_captura)

            torre_enroque = None
            if es_enroque:
                fila_rey = chess.square_rank(jugada.from_square)
                if chess.square_file(jugada.to_square) == 6:
                    t_orig = chess.square(7, fila_rey)
                    t_dest = chess.square(5, fila_rey)
                else:
                    t_orig = chess.square(0, fila_rey)
                    t_dest = chess.square(3, fila_rey)
                torre_enroque = (self.board.piece_at(t_orig), t_orig, t_dest)

            notacion_san = self.board.san(jugada)
            self.board.push(jugada)
            self.historial_san.append(notacion_san)

            if estaba_en_vivo:
                self.indice_vista = len(self.board.move_stack)
                self.board_vista = self.board.copy(stack=False)
                self._auto_scroll_final()

                if pieza_movida is not None:
                    self._crear_animacion_deslizamiento(
                        pieza_movida,
                        jugada.from_square,
                        jugada.to_square,
                        duracion_ms=duracion_anim,
                        pos_inicio_norm=pos_inicio_norm,
                        pieza_capturada=pieza_capturada,
                        casilla_captura=casilla_captura,
                    )
                if torre_enroque and torre_enroque[0] is not None:
                    self._crear_animacion_deslizamiento(
                        torre_enroque[0],
                        torre_enroque[1],
                        torre_enroque[2],
                        duracion_ms=duracion_anim + 30,
                    )

            if self.board.is_check():
                self._reproducir_sonido("jaque", volumen=0.50)
            elif es_captura:
                self._reproducir_sonido("captura", volumen=0.48)
            else:
                self._reproducir_sonido("mover", volumen=0.42)

    def _auto_scroll_final(self):
        total_filas = (len(self.historial_san) + 1) // 2
        filas_visibles = self._filas_visibles_panel()
        self.scroll_historial = max(0, total_filas - filas_visibles)

    def manejar_scroll(self, delta_y):
        total_filas = (len(self.historial_san) + 1) // 2
        filas_visibles = self._filas_visibles_panel()
        max_scroll = max(0, total_filas - filas_visibles)
        self.scroll_historial = max(0, min(max_scroll, self.scroll_historial - delta_y))

    def confirmar_promocion(self, tipo_pieza):
        if not self.promocion_pendiente:
            return
        origen, destino = self.promocion_pendiente
        self.promocion_pendiente = None
        jugada = chess.Move(origen, destino, promotion=tipo_pieza)

        if jugada in self.board.legal_moves:
            self._registrar_y_ejecutar_jugada(jugada, duracion_anim=180)
            if not self.board.is_game_over():
                self.pensando_ia = True
                threading.Thread(target=self._turno_ia, daemon=True).start()

    def _intentar_mover(self, origen, destino, pos_inicio_norm=None, duracion_anim=210):
        pieza_origen = self.board.piece_at(origen)

        if pieza_origen and pieza_origen.piece_type == chess.PAWN and chess.square_rank(destino) == 7:
            jugada_prueba = chess.Move(origen, destino, promotion=chess.QUEEN)
            if jugada_prueba in self.board.legal_moves:
                self.promocion_pendiente = (origen, destino)
                self.casilla_seleccionada = None
                self.casilla_arrastre = None
                self.drag_pos = None
                self.movimientos_validos = []
                return True
            return False

        jugada = chess.Move(origen, destino)
        if jugada in self.board.legal_moves:
            self._registrar_y_ejecutar_jugada(jugada, pos_inicio_norm=pos_inicio_norm, duracion_anim=duracion_anim)
            self.casilla_seleccionada = None
            self.casilla_arrastre = None
            self.drag_pos = None
            self.movimientos_validos = []

            if not self.board.is_game_over():
                self.pensando_ia = True
                threading.Thread(target=self._turno_ia, daemon=True).start()
            return True
        return False

    def iniciar_clic_izquierdo(self, pos):
        mx, my = self._ajustar_pos_mouse(pos)

        if self.btn_fullscreen_rect.collidepoint((mx, my)):
            self.alternar_pantalla_completa()
            return

        if self.promocion_pendiente is not None:
            for rect, tipo_pieza, _, _ in self._obtener_rects_promocion():
                if rect.collidepoint((mx, my)):
                    self.confirmar_promocion(tipo_pieza)
                    return
            self.promocion_pendiente = None
            return

        for rect_btn, accion in self.rects_botones_historial:
            if rect_btn.collidepoint((mx, my)):
                if accion == "inicio":
                    self.ir_a_jugada(0)
                elif accion == "anterior":
                    self.ir_a_jugada(self.indice_vista - 1)
                elif accion == "siguiente":
                    self.ir_a_jugada(self.indice_vista + 1)
                elif accion == "final":
                    self.ir_a_jugada(len(self.board.move_stack))
                return

        for rect_jugada, idx_jugada in self.rects_jugadas_panel:
            if rect_jugada.collidepoint((mx, my)):
                self.ir_a_jugada(idx_jugada)
                return

        self.casillas_verdes.clear()
        self.flechas_verdes.clear()

        if not self.esta_en_vivo():
            return

        if self.board.is_game_over() or self.board.turn == chess.BLACK or self.pensando_ia:
            return

        casilla = self.obtener_casilla_desde_mouse(pos)
        if casilla is None:
            self.casilla_seleccionada = None
            self.casilla_arrastre = None
            self.drag_pos = None
            self.movimientos_validos = []
            return

        if self.casilla_seleccionada is not None and casilla in self.movimientos_validos:
            self._intentar_mover(self.casilla_seleccionada, casilla, duracion_anim=215)
            return

        pieza = self.board.piece_at(casilla)
        if pieza and pieza.color == chess.WHITE:
            self.deseleccionar_al_soltar = casilla == self.casilla_seleccionada
            self.casilla_seleccionada = casilla
            self.casilla_arrastre = casilla
            self.drag_pos = [float(mx), float(my)]
            self.drag_vel_x = 0.0
            self.movimientos_validos = [
                m.to_square for m in self.board.legal_moves if m.from_square == casilla
            ]
        else:
            self.casilla_seleccionada = None
            self.casilla_arrastre = None
            self.drag_pos = None
            self.movimientos_validos = []

    def finalizar_clic_izquierdo(self, pos):
        if self.promocion_pendiente is not None or self.casilla_arrastre is None:
            return

        origen = self.casilla_arrastre
        pos_norm_actual = (
            self._pos_px_a_norm(self.drag_pos[0], self.drag_pos[1])
            if self.drag_pos is not None
            else None
        )
        self.casilla_arrastre = None
        self.drag_pos = None
        destino = self.obtener_casilla_desde_mouse(pos)

        if destino is None:
            return

        if destino == origen:
            if self.deseleccionar_al_soltar:
                self.casilla_seleccionada = None
                self.movimientos_validos = []
            self.deseleccionar_al_soltar = False
            return

        self.deseleccionar_al_soltar = False
        self._intentar_mover(origen, destino, pos_inicio_norm=pos_norm_actual, duracion_anim=115)

    def iniciar_clic_derecho(self, pos):
        if self.promocion_pendiente is not None:
            self.promocion_pendiente = None
            return
        if self.casilla_arrastre is not None:
            self.casilla_arrastre = None
            self.drag_pos = None
            return
        self.clic_derecho_inicio = self.obtener_casilla_desde_mouse(pos)

    def finalizar_clic_derecho(self, pos):
        if self.promocion_pendiente is not None:
            return
        casilla_fin = self.obtener_casilla_desde_mouse(pos)
        if self.clic_derecho_inicio is not None and casilla_fin is not None:
            if self.clic_derecho_inicio == casilla_fin:
                if casilla_fin in self.casillas_verdes:
                    self.casillas_verdes.remove(casilla_fin)
                else:
                    self.casillas_verdes.add(casilla_fin)
            else:
                flecha = (self.clic_derecho_inicio, casilla_fin)
                if flecha in self.flechas_verdes:
                    self.flechas_verdes.remove(flecha)
                else:
                    self.flechas_verdes.add(flecha)
        self.clic_derecho_inicio = None

    def reiniciar_partida(self):
        if self.pensando_ia:
            return
        with self._lock:
            self.board.reset()
            self.board_vista.reset()
            self.casilla_seleccionada = None
            self.casilla_arrastre = None
            self.drag_pos = None
            self.promocion_pendiente = None
            self.movimientos_validos = []
            self.historial_san.clear()
            self.indice_vista = 0
            self.casillas_verdes.clear()
            self.flechas_verdes.clear()
            self.animaciones.clear()
            self.efectos_impacto.clear()
            self.scroll_historial = 0

    def _turno_ia(self):
        try:
            if self.cerrando or self.board.is_game_over():
                return

            if self.board.legal_moves.count() == 1:
                jugada = next(iter(self.board.legal_moves))
            elif self.motor:
                resultado = self.motor.play(self.board, chess.engine.Limit(time=0.85))
                jugada = resultado.move
            else:
                jugadas = list(self.board.legal_moves)
                capturas = [m for m in jugadas if self.board.is_capture(m)]
                jugada = random.choice(capturas) if capturas else random.choice(jugadas)

            if not self.cerrando and jugada in self.board.legal_moves:
                self._registrar_y_ejecutar_jugada(jugada, duracion_anim=240)
        except Exception as e:
            print(f"[Ajedrez] Error en turno IA: {e}")
        finally:
            self.pensando_ia = False

    # --- RENDERIZADO DE CAPAS Y ANIMACIONES ---
    def _pintar_overlay_casilla(self, casilla, color_rgba, borde_color=None, grosor_borde=0):
        col = chess.square_file(casilla)
        fila = chess.square_rank(casilla)
        x = self.ORIGEN_X + col * self.TAMANO_CASILLA
        y = self.ORIGEN_Y + (7 - fila) * self.TAMANO_CASILLA

        capa = pygame.Surface((self.TAMANO_CASILLA, self.TAMANO_CASILLA), pygame.SRCALPHA)
        if color_rgba:
            capa.fill(color_rgba)
        if borde_color and grosor_borde > 0:
            pygame.draw.rect(capa, borde_color, (0, 0, self.TAMANO_CASILLA, self.TAMANO_CASILLA), grosor_borde)
        self.ventana.blit(capa, (x, y))

    def _dibujar_pieza_en_centro(self, pieza, cx, cy, arrastre=False, escala=1.0, angulo=0.0):
        color_str = "w" if pieza.color == chess.WHITE else "b"
        tipo_str = pieza.symbol().upper()
        clave = f"{color_str}{tipo_str}"

        dic = self.piezas_arrastre if arrastre else self.piezas_imagenes
        img = dic.get(clave)

        if img is not None:
            surf = img
            if abs(escala - 1.0) > 0.01 or abs(angulo) > 0.35:
                surf = pygame.transform.rotozoom(img, angulo, escala)
            rect = surf.get_rect(center=(int(round(cx)), int(round(cy))))
            self.ventana.blit(surf, rect.topleft)
        else:
            color_txt = (255, 255, 255) if color_str == "w" else (15, 15, 20)
            txt = self.fuente.render(tipo_str, True, color_txt)
            self.ventana.blit(txt, txt.get_rect(center=(int(round(cx)), int(round(cy)))).topleft)

    def _dibujar_flecha_en_capa(self, capa, origen_sq, destino_sq, color=(21, 120, 27, 195)):
        x1, y1 = self._centro_casilla(origen_sq)
        x2, y2 = self._centro_casilla(destino_sq)
        x1 -= self.ORIGEN_X
        y1 -= self.ORIGEN_Y
        x2 -= self.ORIGEN_X
        y2 -= self.ORIGEN_Y

        dx = x2 - x1
        dy = y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 10:
            return

        ux, uy = dx / dist, dy / dist
        px, py = -uy, ux

        sx = x1 + ux * (self.TAMANO_CASILLA * 0.20)
        sy = y1 + uy * (self.TAMANO_CASILLA * 0.20)
        ex = x2 - ux * (self.TAMANO_CASILLA * 0.33)
        ey = y2 - uy * (self.TAMANO_CASILLA * 0.33)

        grosor = max(3, int(round(self.TAMANO_CASILLA * 0.085)))
        p1 = (sx + px * grosor, sy + py * grosor)
        p2 = (sx - px * grosor, sy - py * grosor)
        p3 = (ex - px * grosor, ey - py * grosor)
        p4 = (ex + px * grosor, ey + py * grosor)
        pygame.draw.polygon(capa, color, [p1, p2, p3, p4])

        punta = (x2 - ux * (self.TAMANO_CASILLA * 0.07), y2 - uy * (self.TAMANO_CASILLA * 0.07))
        ala_dist = self.TAMANO_CASILLA * 0.40
        ala_ancho = self.TAMANO_CASILLA * 0.23
        ala_izq = (x2 - ux * ala_dist + px * ala_ancho, y2 - uy * ala_dist + py * ala_ancho)
        ala_der = (x2 - ux * ala_dist - px * ala_ancho, y2 - uy * ala_dist - py * ala_ancho)
        pygame.draw.polygon(capa, color, [punta, ala_izq, ala_der])

    def _dibujar_menu_promocion(self, pos_mouse_ajustada):
        if not self.promocion_pendiente:
            return

        capa_osc = pygame.Surface((self.TAMANO_TABLERO, self.TAMANO_TABLERO), pygame.SRCALPHA)
        capa_osc.fill((0, 0, 0, 115))
        self.ventana.blit(capa_osc, (self.ORIGEN_X, self.ORIGEN_Y))

        rects = self._obtener_rects_promocion()
        if not rects:
            return

        pad_m = max(3, int(round(3 * self._escala_ui)))
        caja_total = pygame.Rect(
            rects[0][0].x - pad_m,
            rects[0][0].y - pad_m,
            self.TAMANO_CASILLA + pad_m * 2,
            self.TAMANO_CASILLA * 4 + pad_m * 2,
        )
        pygame.draw.rect(self.ventana, (25, 25, 30), caja_total, border_radius=max(6, int(round(8 * self._escala_ui))))
        pygame.draw.rect(self.ventana, (255, 215, 0), caja_total, max(2, int(round(3 * self._escala_ui))), border_radius=max(6, int(round(8 * self._escala_ui))))

        for idx, (rect, _, clave_img, etiqueta) in enumerate(rects):
            hover = rect.collidepoint(pos_mouse_ajustada)
            color_fondo = (76, 175, 80) if hover else (46, 48, 56)
            pygame.draw.rect(self.ventana, color_fondo, rect, border_radius=max(4, int(round(5 * self._escala_ui))))
            pygame.draw.rect(self.ventana, (90, 95, 110), rect, 1, border_radius=max(4, int(round(5 * self._escala_ui))))

            img = self.piezas_imagenes.get(clave_img)
            if img:
                self.ventana.blit(img, img.get_rect(center=rect.center).topleft)
            else:
                txt = self.fuente.render(clave_img[1], True, (255, 255, 255))
                self.ventana.blit(txt, txt.get_rect(center=rect.center).topleft)

            num_txt = self.fuente_chica.render(str(idx + 1), True, (220, 220, 220) if hover else (150, 150, 160))
            self.ventana.blit(num_txt, (rect.x + 4, rect.y + 2))

            if hover:
                lbl = self.fuente_panel.render(etiqueta, True, (255, 255, 255))
                pad_x = max(8, int(round(10 * self._escala_ui)))
                lbl_w = lbl.get_width() + pad_x * 2
                lbl_h = lbl.get_height() + max(8, int(round(10 * self._escala_ui)))
                _, destino = self.promocion_pendiente
                if chess.square_file(destino) >= 6:
                    lbl_x = rect.x - lbl_w - 8
                else:
                    lbl_x = rect.right + 8
                lbl_y = rect.centery - lbl_h // 2
                pygame.draw.rect(self.ventana, (25, 25, 30), (lbl_x, lbl_y, lbl_w, lbl_h), border_radius=5)
                pygame.draw.rect(self.ventana, (255, 215, 0), (lbl_x, lbl_y, lbl_w, lbl_h), 2, border_radius=5)
                self.ventana.blit(lbl, lbl.get_rect(center=(lbl_x + lbl_w // 2, lbl_y + lbl_h // 2)).topleft)

    def _dibujar_panel_movimientos(self, pos_mouse_ajustada):
        esc = self._escala_ui
        radio = max(5, int(round(6 * esc)))
        pygame.draw.rect(self.ventana, (30, 30, 36), (self.PANEL_X, self.PANEL_Y, self.PANEL_ANCHO, self.PANEL_ALTO), border_radius=radio)
        pygame.draw.rect(self.ventana, (75, 75, 85), (self.PANEL_X, self.PANEL_Y, self.PANEL_ANCHO, self.PANEL_ALTO), 2, border_radius=radio)

        cab_h = max(30, int(round(36 * esc)))
        titulo = self.fuente_panel.render("MOVIMIENTOS", True, (220, 220, 220))
        self.ventana.blit(titulo, (self.PANEL_X + int(round(14 * esc)), self.PANEL_Y + (cab_h - titulo.get_height()) // 2))
        pygame.draw.line(
            self.ventana,
            (65, 65, 75),
            (self.PANEL_X + 8, self.PANEL_Y + cab_h),
            (self.PANEL_X + self.PANEL_ANCHO - 8, self.PANEL_Y + cab_h),
            1,
        )

        self.rects_jugadas_panel = []
        filas = []
        for i in range(0, len(self.historial_san), 2):
            num_turno = (i // 2) + 1
            blancas = self.historial_san[i]
            negras = self.historial_san[i + 1] if i + 1 < len(self.historial_san) else ""
            filas.append((num_turno, blancas, negras, i))

        alto_fila = max(22, int(round(26 * esc)))
        inicio_y = self.PANEL_Y + cab_h + max(4, int(round(6 * esc)))
        filas_visibles = self._filas_visibles_panel()
        visibles = filas[self.scroll_historial : self.scroll_historial + filas_visibles]

        indice_activo = self.indice_vista - 1
        en_vivo = self.esta_en_vivo()
        color_resaltado = (60, 95, 65) if en_vivo else (48, 92, 130)

        col_num_w = int(round(36 * esc))
        ancho_celda = (self.PANEL_ANCHO - col_num_w - int(round(20 * esc))) // 2

        for idx_visual, (num_turno, blancas, negras, idx_real) in enumerate(visibles):
            y = inicio_y + idx_visual * alto_fila

            if num_turno % 2 == 0:
                pygame.draw.rect(self.ventana, (36, 36, 44), (self.PANEL_X + 4, y - 1, self.PANEL_ANCHO - 8, alto_fila))

            txt_num = self.fuente_panel.render(f"{num_turno}.", True, (140, 140, 150))
            self.ventana.blit(txt_num, (self.PANEL_X + int(round(10 * esc)), y + (alto_fila - txt_num.get_height()) // 2))

            rect_b = pygame.Rect(self.PANEL_X + col_num_w + 8, y, ancho_celda, alto_fila - 2)
            self.rects_jugadas_panel.append((rect_b, idx_real + 1))

            if idx_real == indice_activo:
                pygame.draw.rect(self.ventana, color_resaltado, rect_b, border_radius=4)
            elif rect_b.collidepoint(pos_mouse_ajustada):
                pygame.draw.rect(self.ventana, (52, 54, 66), rect_b, border_radius=4)

            txt_b = self.fuente_panel.render(blancas, True, (245, 245, 245))
            self.ventana.blit(txt_b, (rect_b.x + 6, y + (alto_fila - txt_b.get_height()) // 2))

            if negras:
                rect_n = pygame.Rect(rect_b.right + 4, y, ancho_celda, alto_fila - 2)
                self.rects_jugadas_panel.append((rect_n, idx_real + 2))

                if idx_real + 1 == indice_activo:
                    pygame.draw.rect(self.ventana, color_resaltado, rect_n, border_radius=4)
                elif rect_n.collidepoint(pos_mouse_ajustada):
                    pygame.draw.rect(self.ventana, (52, 54, 66), rect_n, border_radius=4)

                txt_n = self.fuente_panel.render(negras, True, (210, 210, 220))
                self.ventana.blit(txt_n, (rect_n.x + 6, y + (alto_fila - txt_n.get_height()) // 2))

        barra_h = max(24, int(round(26 * esc)))
        barra_y = self.PANEL_Y + self.PANEL_ALTO - barra_h - max(6, int(round(8 * esc)))
        pygame.draw.line(
            self.ventana,
            (65, 65, 75),
            (self.PANEL_X + 8, barra_y - 4),
            (self.PANEL_X + self.PANEL_ANCHO - 8, barra_y - 4),
            1,
        )

        self.rects_botones_historial = []
        botones = [("|<", "inicio"), ("<", "anterior"), (">", "siguiente"), (">|", "final")]
        gap = 6
        ancho_disponible = self.PANEL_ANCHO - 16 - gap * (len(botones) - 1)
        ancho_btn = ancho_disponible // len(botones)

        for idx_b, (simbolo, accion) in enumerate(botones):
            bx = self.PANEL_X + 8 + idx_b * (ancho_btn + gap)
            rect_btn = pygame.Rect(bx, barra_y, ancho_btn, barra_h)
            self.rects_botones_historial.append((rect_btn, accion))

            hover_btn = rect_btn.collidepoint(pos_mouse_ajustada)
            color_btn = (65, 68, 82) if hover_btn else (42, 44, 52)
            pygame.draw.rect(self.ventana, color_btn, rect_btn, border_radius=4)
            pygame.draw.rect(self.ventana, (80, 82, 95), rect_btn, 1, border_radius=4)

            txt_btn = self.fuente_panel.render(simbolo, True, (235, 235, 240))
            self.ventana.blit(txt_btn, txt_btn.get_rect(center=rect_btn.center).topleft)

    def _dibujar_boton_fullscreen(self, pos_mouse_ajustada):
        display_surf = pygame.display.get_surface() or self.ventana
        en_fs = bool(display_surf.get_flags() & pygame.FULLSCREEN)
        texto = "Ventana [F11]" if en_fs else "Pantalla Completa [F11]"
        lbl = self.fuente_chica.render(texto, True, (235, 238, 245))

        pad_x = max(10, int(round(12 * self._escala_ui)))
        self.btn_fullscreen_rect.width = max(int(round(136 * self._escala_ui)), lbl.get_width() + pad_x * 2)
        self.btn_fullscreen_rect.right = self.PANEL_X + self.PANEL_ANCHO

        hover = self.btn_fullscreen_rect.collidepoint(pos_mouse_ajustada)
        bg = (64, 70, 88) if hover else (38, 42, 54)
        borde = (140, 165, 220) if hover else (82, 88, 108)
        pygame.draw.rect(self.ventana, bg, self.btn_fullscreen_rect, border_radius=6)
        pygame.draw.rect(self.ventana, borde, self.btn_fullscreen_rect, 1, border_radius=6)
        self.ventana.blit(lbl, lbl.get_rect(center=self.btn_fullscreen_rect.center).topleft)

    def draw(self):
        self.ventana = pygame.display.get_surface() or self.ventana
        w_act, h_act = self.ventana.get_size()
        if (w_act, h_act) != self._ultimo_tamano_ventana:
            self._recalcular_layout(w_act, h_act)

        ahora = pygame.time.get_ticks()
        dt = max(0.0, min(0.05, (ahora - self._ultimo_tick) / 1000.0))
        self._ultimo_tick = ahora

        self.ventana.fill((20, 20, 24))
        pos_mouse_raw = pygame.mouse.get_pos()
        pos_mouse_ajustada = self._ajustar_pos_mouse(pos_mouse_raw)
        en_vivo = self.esta_en_vivo()

        # Actualizar inercia suave del arrastre
        if en_vivo and self.casilla_arrastre is not None:
            mx, my = float(pos_mouse_ajustada[0]), float(pos_mouse_ajustada[1])
            if self.drag_pos is None:
                self.drag_pos = [mx, my]
            suavizado = 1.0 - math.exp(-dt * 34.0)
            dx = (mx - self.drag_pos[0]) * suavizado
            dy = (my - self.drag_pos[1]) * suavizado
            self.drag_pos[0] += dx
            self.drag_pos[1] += dy
            vel_inst = (dx / dt) if dt > 0.0001 else 0.0
            self.drag_vel_x += (vel_inst - self.drag_vel_x) * min(1.0, dt * 18.0)

        # 1. Dibujar el tablero
        if self.img_tablero:
            self.ventana.blit(self.img_tablero, (self.ORIGEN_X, self.ORIGEN_Y))
        else:
            colores = [(240, 217, 181), (181, 136, 99)]
            for fila in range(8):
                for col in range(8):
                    x = self.ORIGEN_X + col * self.TAMANO_CASILLA
                    y = self.ORIGEN_Y + (7 - fila) * self.TAMANO_CASILLA
                    pygame.draw.rect(
                        self.ventana,
                        colores[(fila + col) % 2],
                        (x, y, self.TAMANO_CASILLA, self.TAMANO_CASILLA),
                    )

        color_marco = (90, 60, 35) if en_vivo else (55, 110, 160)
        grosor_marco = max(3, int(round(4 * self._escala_ui)))
        pygame.draw.rect(
            self.ventana,
            color_marco,
            (
                self.ORIGEN_X - grosor_marco,
                self.ORIGEN_Y - grosor_marco,
                self.TAMANO_TABLERO + grosor_marco * 2,
                self.TAMANO_TABLERO + grosor_marco * 2,
            ),
            grosor_marco,
        )

        # 2. Resaltados del juego
        ultima_vista = self.board.move_stack[self.indice_vista - 1] if self.indice_vista > 0 else None
        if ultima_vista:
            self._pintar_overlay_casilla(ultima_vista.from_square, (255, 235, 59, 75))
            self._pintar_overlay_casilla(ultima_vista.to_square, (255, 235, 59, 95))

        if en_vivo and self.casilla_seleccionada is not None:
            pulso_sel = int(110 + 25 * math.sin(ahora * 0.008))
            self._pintar_overlay_casilla(self.casilla_seleccionada, (76, 175, 80, pulso_sel))

        casilla_bajo_mouse = self.obtener_casilla_desde_mouse(pos_mouse_raw)
        if en_vivo and self.casilla_arrastre is not None and casilla_bajo_mouse in self.movimientos_validos:
            self._pintar_overlay_casilla(
                casilla_bajo_mouse,
                color_rgba=(76, 175, 80, 105),
                borde_color=(140, 245, 150, 210),
                grosor_borde=max(2, int(round(3 * self._escala_ui))),
            )

        for casilla_v in self.casillas_verdes:
            self._pintar_overlay_casilla(
                casilla_v,
                color_rgba=(21, 120, 27, 70),
                borde_color=(21, 150, 30, 230),
                grosor_borde=max(3, int(round(4 * self._escala_ui))),
            )

        if en_vivo:
            pulso_dot = 1.0 + 0.08 * math.sin(ahora * 0.007)
            for destino in self.movimientos_validos:
                cx, cy = self._centro_casilla(destino)
                capa_punto = pygame.Surface((self.TAMANO_CASILLA, self.TAMANO_CASILLA), pygame.SRCALPHA)
                mitad = self.TAMANO_CASILLA // 2
                hover_dest = destino == casilla_bajo_mouse
                if self.board_vista.piece_at(destino):
                    radio_anillo = int(round(self.TAMANO_CASILLA * (0.45 if hover_dest else 0.42)))
                    grosor_anillo = max(3, int(round(self.TAMANO_CASILLA * 0.07)))
                    pygame.draw.circle(capa_punto, (225, 55, 55, 190 if hover_dest else 160), (mitad, mitad), radio_anillo, grosor_anillo)
                else:
                    radio_p = int(round(self.TAMANO_CASILLA * (0.20 if hover_dest else 0.16 * pulso_dot)))
                    pygame.draw.circle(capa_punto, (25, 25, 25, 135 if hover_dest else 105), (mitad, mitad), radio_p)
                self.ventana.blit(capa_punto, (cx - mitad, cy - mitad))

        if self.board_vista.is_check():
            casilla_rey = self.board_vista.king(self.board_vista.turn)
            if casilla_rey is not None:
                pulso_jaque = int(120 + 55 * math.sin(ahora * 0.012))
                self._pintar_overlay_casilla(casilla_rey, (235, 30, 30, pulso_jaque))

        # 2.5 Ondas de impacto al aterrizar o capturar
        if self.efectos_impacto:
            efectos_activos = []
            for ef in self.efectos_impacto:
                t_ef = (ahora - ef["t0"]) / float(ef["dur"])
                if t_ef >= 1.0:
                    continue
                ease_ef = 1.0 - (1.0 - t_ef) ** 3
                cx, cy = self._centro_casilla(ef["casilla"])
                radio_max = self.TAMANO_CASILLA * (0.58 if ef["es_captura"] else 0.46)
                radio_cur = max(4, int(round(radio_max * (0.35 + 0.65 * ease_ef))))
                alfa_ef = int(round((200 if ef["es_captura"] else 145) * (1.0 - t_ef)))
                col_ef = (235, 85, 75, alfa_ef) if ef["es_captura"] else (255, 225, 110, alfa_ef)

                tam_surf = radio_cur * 2 + 8
                surf_ef = pygame.Surface((tam_surf, tam_surf), pygame.SRCALPHA)
                pygame.draw.circle(
                    surf_ef,
                    col_ef,
                    (tam_surf // 2, tam_surf // 2),
                    radio_cur,
                    max(2, int(round(3 * self._escala_ui))),
                )
                self.ventana.blit(surf_ef, (cx - tam_surf // 2, cy - tam_surf // 2))
                efectos_activos.append(ef)
            self.efectos_impacto = efectos_activos

        # 3. Dibujar las piezas fijas
        with self._lock:
            destinos_animando = {a["destino_sq"]: a for a in self.animaciones}
            for casilla in chess.SQUARES:
                if en_vivo and casilla == self.casilla_arrastre:
                    continue

                anim_en_casilla = destinos_animando.get(casilla)
                if anim_en_casilla is not None:
                    pieza_cap = anim_en_casilla.get("pieza_capturada")
                    if pieza_cap is not None and anim_en_casilla.get("casilla_captura") == casilla:
                        cx, cy = self._centro_casilla(casilla)
                        self._dibujar_pieza_en_centro(pieza_cap, cx, cy)
                    continue

                pieza = self.board_vista.piece_at(casilla)
                if pieza:
                    cx, cy = self._centro_casilla(casilla)
                    self._dibujar_pieza_en_centro(pieza, cx, cy)

        # 4. Dibujar flechas verdes encima de las piezas fijas
        capa_flechas = pygame.Surface((self.TAMANO_TABLERO, self.TAMANO_TABLERO), pygame.SRCALPHA)
        for origen_sq, destino_sq in self.flechas_verdes:
            self._dibujar_flecha_en_capa(capa_flechas, origen_sq, destino_sq)

        if self.clic_derecho_inicio is not None:
            if casilla_bajo_mouse is not None and casilla_bajo_mouse != self.clic_derecho_inicio:
                self._dibujar_flecha_en_capa(
                    capa_flechas,
                    self.clic_derecho_inicio,
                    casilla_bajo_mouse,
                    color=(21, 120, 27, 135),
                )

        self.ventana.blit(capa_flechas, (self.ORIGEN_X, self.ORIGEN_Y))

        # 5. Dibujar animaciones de deslizamiento activo (sin sombra)
        with self._lock:
            if self.animaciones:
                anim_restantes = []
                for anim in self.animaciones:
                    t = (ahora - anim["t0"]) / float(anim["dur"])
                    if t >= 1.0:
                        self._agregar_efecto_impacto(
                            anim["destino_sq"],
                            es_captura=(anim.get("pieza_capturada") is not None),
                        )
                        continue

                    ease = 1.0 - (1.0 - t) ** 4
                    arco = math.sin(t * math.pi)
                    col_cur = anim["col_ini"] + (anim["col_fin"] - anim["col_ini"]) * ease
                    fila_cur = anim["fila_ini"] + (anim["fila_fin"] - anim["fila_ini"]) * ease
                    cx, cy = self._norm_a_centro_px(col_cur, fila_cur)
                    cy -= self.TAMANO_CASILLA * 0.12 * arco

                    self._dibujar_pieza_en_centro(
                        anim["pieza"],
                        cx,
                        cy,
                        arrastre=False,
                        escala=1.0 + 0.07 * arco,
                    )
                    anim_restantes.append(anim)
                self.animaciones = anim_restantes

        # 6. Dibujar pieza arrastrada con inercia e inclinación natural (sin sombra)
        if en_vivo and self.casilla_arrastre is not None and self.drag_pos is not None:
            pieza_arrastrada = self.board.piece_at(self.casilla_arrastre)
            if pieza_arrastrada:
                inclinacion = max(-14.0, min(14.0, -self.drag_vel_x * 0.012))
                self._dibujar_pieza_en_centro(
                    pieza_arrastrada,
                    self.drag_pos[0],
                    self.drag_pos[1],
                    arrastre=True,
                    escala=1.04,
                    angulo=inclinacion,
                )

        # 7. Menú de coronación
        self._dibujar_menu_promocion(pos_mouse_ajustada)

        # 8. Panel lateral de movimientos y botón de pantalla completa
        self._dibujar_panel_movimientos(pos_mouse_ajustada)
        self._dibujar_boton_fullscreen(pos_mouse_ajustada)

        # 9. Textos de estado
        if self.promocion_pendiente is not None:
            estado_texto = "¡CORONASTE! Elige pieza (1-4 o clic en el tablero)"
            color_estado = (255, 215, 0)
        elif not en_vivo:
            total = len(self.board.move_stack)
            estado_texto = f"Historial: jugada {self.indice_vista}/{total} (→ o >| para volver)"
            color_estado = (110, 190, 255)
        elif self.board.is_checkmate():
            ganador = "¡GANASTE POR JAQUE MATE!" if self.board.turn == chess.BLACK else "JAQUE MATE. PERDISTE."
            estado_texto = f"{ganador} (R para revancha)"
            color_estado = (255, 215, 0)
        elif self.board.is_game_over():
            estado_texto = "TABLAS / EMPATE (R para revancha)"
            color_estado = (200, 200, 200)
        elif self.pensando_ia:
            estado_texto = "AJEDRECISTA pensando..."
            color_estado = (255, 180, 50)
        else:
            estado_texto = "Tu turno (Blancas) — Rival: AJEDRECISTA"
            color_estado = (100, 255, 140)

        txt_info = self.fuente.render(estado_texto, True, color_estado)
        txt_controles = self.fuente_chica.render(
            "←/→: Historial  |  Clic Der.: Flechas  |  R: Reiniciar  |  F11: Pantalla Completa  |  ESC: Salir",
            True,
            (180, 180, 180),
        )

        y_top = max(8, (self.ORIGEN_Y - txt_info.get_height()) // 2)
        y_bot = self.ORIGEN_Y + self.TAMANO_TABLERO + max(10, int(round(14 * self._escala_ui)))
        self.ventana.blit(txt_info, (self.ORIGEN_X, y_top))
        self.ventana.blit(txt_controles, (self.ORIGEN_X, y_bot))

    def cerrar(self):
        self.cerrando = True
        if self.motor:
            try:
                self.motor.quit()
            except Exception:
                pass
        # Solo restaura modo de ventana si se cambió manualmente dentro del minijuego
        if self._cambio_modo_interno:
            try:
                _aplicar_modo_ventana(self._tamano_inicial, self._era_fullscreen_inicial)
            except Exception:
                pass


def iniciar_ajedrez(ventana, elo=1350):
    """Abre el minijuego reutilizando exactamente la ventana o pantalla completa actual."""
    reloj = pygame.time.Clock()
    partida = PartidaAjedrez(ventana, elo=elo)
    resultado = "salio"

    try:
        corriendo = True
        while corriendo:
            reloj.tick(60)
            partida.draw()
            pygame.display.update()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    corriendo = False
                    pygame.event.post(pygame.event.Event(pygame.QUIT))

                elif event.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED):
                    surf = pygame.display.get_surface()
                    if surf:
                        partida._recalcular_layout(*surf.get_size())

                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_F11 or (
                        event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and (event.mod & pygame.KMOD_ALT)
                    ):
                        partida.alternar_pantalla_completa()
                        continue

                    if partida.promocion_pendiente is not None:
                        if event.key == pygame.K_ESCAPE:
                            partida.promocion_pendiente = None
                        elif event.key in (pygame.K_1, pygame.K_q):
                            partida.confirmar_promocion(chess.QUEEN)
                        elif event.key in (pygame.K_2, pygame.K_b):
                            partida.confirmar_promocion(chess.BISHOP)
                        elif event.key in (pygame.K_3, pygame.K_r):
                            partida.confirmar_promocion(chess.ROOK)
                        elif event.key in (pygame.K_4, pygame.K_n):
                            partida.confirmar_promocion(chess.KNIGHT)
                        continue

                    if event.key == pygame.K_ESCAPE:
                        corriendo = False
                    elif event.key == pygame.K_LEFT:
                        partida.ir_a_jugada(partida.indice_vista - 1)
                    elif event.key == pygame.K_RIGHT:
                        partida.ir_a_jugada(partida.indice_vista + 1)
                    elif event.key in (pygame.K_UP, pygame.K_HOME):
                        partida.ir_a_jugada(0)
                    elif event.key in (pygame.K_DOWN, pygame.K_END):
                        partida.ir_a_jugada(len(partida.board.move_stack))
                    elif event.key == pygame.K_r:
                        partida.reiniciar_partida()

                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        partida.iniciar_clic_izquierdo(event.pos)
                    elif event.button == 3:
                        partida.iniciar_clic_derecho(event.pos)

                elif event.type == pygame.MOUSEBUTTONUP:
                    if event.button == 1:
                        partida.finalizar_clic_izquierdo(event.pos)
                    elif event.button == 3:
                        partida.finalizar_clic_derecho(event.pos)

                elif event.type == pygame.MOUSEWHEEL:
                    partida.manejar_scroll(event.y)

        if partida.board.is_checkmate():
            resultado = "ganaste" if partida.board.turn == chess.BLACK else "perdiste"
        elif partida.board.is_game_over():
            resultado = "empate"
    finally:
        partida.cerrar()

    return resultado


if __name__ == "__main__":
    os.environ.setdefault("SDL_VIDEO_HIGHDPI_DISABLED", "0")
    pygame.init()
    pantalla = pygame.display.set_mode((800, 600), pygame.RESIZABLE)
    pygame.display.set_caption("Ajedrez - Casino")
    iniciar_ajedrez(pantalla, elo=1350)
    pygame.quit()