import os
import math
import random
import threading
import pygame
import chess
import chess.engine
import platform
import shutil 

def _buscar_candidatos_stockfish(ruta_base):
    """Detecta si es Mac o Linux y devuelve las rutas compatibles ordenadas por prioridad."""
    sistema = platform.system()  # "Darwin" en Mac, "Linux" en Linux
    candidatos = []

    # 1. Busca primero el Stockfish instalado en el sistema (brew en Mac / apt en Linux)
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

    # 2. Respaldo: busca primero en assets/stockfish/mac (o linux) y luego en assets/stockfish
    carpetas_locales = [
        os.path.join(ruta_base, "assets", "stockfish", subcarpeta_os),
        os.path.join(ruta_base, "assets", "stockfish"),
    ]
    ignorados = (".tar", ".gz", ".zip", ".txt", ".md", ".cpp", ".h", ".o", ".py", ".png", ".json", ".ds_store")

    for carpeta in carpetas_locales:
        if os.path.isdir(carpeta):
            for raiz, _, archivos in os.walk(carpeta):
                # Evita que Linux lea la carpeta mac y viceversa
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

class PartidaAjedrez:
    def __init__(self, ventana, elo=1350):
        self.ventana = ventana
        self.board = chess.Board()
        self.board_vista = chess.Board()
        self.elo = elo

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

        # Historial y navegación entre jugadas (indice_vista = cantidad de medias jugadas mostradas)
        self.historial_san = []
        self.indice_vista = 0
        self.scroll_historial = 0
        self.rects_jugadas_panel = []
        self.rects_botones_historial = []

        # Anotaciones tácticas estilo Lichess (clic derecho)
        self.casillas_verdes = set()
        self.flechas_verdes = set()
        self.clic_derecho_inicio = None

        # Dimensiones del tablero (480x480 a la izquierda para dejar espacio al historial)
        self.TAMANO_CASILLA = 60
        self.TAMANO_TABLERO = self.TAMANO_CASILLA * 8
        self.ORIGEN_X = 40
        self.ORIGEN_Y = (self.ventana.get_height() - self.TAMANO_TABLERO) // 2

        # Dimensiones del panel lateral de movimientos
        self.PANEL_X = self.ORIGEN_X + self.TAMANO_TABLERO + 20
        self.PANEL_Y = self.ORIGEN_Y
        self.PANEL_ANCHO = max(210, self.ventana.get_width() - self.PANEL_X - 25)
        self.PANEL_ALTO = self.TAMANO_TABLERO

        self.fuente = pygame.font.SysFont("Arial", 20, bold=True)
        self.fuente_panel = pygame.font.SysFont("Consolas", 16, bold=True)
        self.fuente_chica = pygame.font.SysFont("Arial", 15)

        self.ruta_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.img_tablero = self._cargar_tablero()
        self.piezas_imagenes, self.piezas_arrastre = self._cargar_imagenes_piezas()
        self.motor = self._iniciar_stockfish()

    def _cargar_tablero(self):
        rutas = [
            os.path.join(self.ruta_base, "assets", "ajedrez", "tablero.png"),
            os.path.join(self.ruta_base, "assets", "tablero.png"),
        ]
        for ruta in rutas:
            if os.path.isfile(ruta):
                try:
                    img = pygame.image.load(ruta).convert_alpha()
                    return pygame.transform.scale(img, (self.TAMANO_TABLERO, self.TAMANO_TABLERO))
                except Exception as e:
                    print(f"[Ajedrez] Error cargando tablero ({e})")
        return None

    def _cargar_imagenes_piezas(self):
        imagenes = {}
        imagenes_arrastre = {}
        piezas = ['wP', 'wR', 'wN', 'wB', 'wQ', 'wK', 'bP', 'bR', 'bN', 'bB', 'bQ', 'bK']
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
                    img = pygame.image.load(ruta).convert_alpha()
                    imagenes[pieza] = pygame.transform.scale(img, (48, 48))
                    imagenes_arrastre[pieza] = pygame.transform.scale(img, (54, 54))
                    continue
                except Exception as e:
                    print(f"[Ajedrez] Error cargando {ruta}: {e}")

            imagenes[pieza] = None
            imagenes_arrastre[pieza] = None
        return imagenes, imagenes_arrastre

    def _iniciar_stockfish(self):
        candidatos = _buscar_candidatos_stockfish(self.ruta_base)
        if not candidatos:
            print("[Ajedrez] No se encontró Stockfish en el sistema ni en assets/stockfish/. Se usará IA básica.")
            return None

        for ruta_sf in candidatos:
            try:
                motor = chess.engine.SimpleEngine.popen_uci(ruta_sf)
                if self.elo >= 1320:
                    motor.configure({"UCI_LimitStrength": True, "UCI_Elo": min(self.elo, 3190)})
                else:
                    skill = max(0, min(20, int((self.elo - 600) / 40)))
                    motor.configure({"Skill Level": skill})
                print(f"[Ajedrez] Stockfish cargado OK ({ruta_sf}) | Elo objetivo: {self.elo}")
                return motor
            except Exception as e:
                print(f"[Ajedrez] Descartando {ruta_sf} ({e})")

        print("[Ajedrez] Ningún binario de Stockfish funcionó. Se usará IA básica.")
        return None

    def esta_en_vivo(self):
        return self.indice_vista == len(self.board.move_stack)

    def _filas_visibles_panel(self):
        # 40px cabecera arriba + 38px barra de botones abajo
        return max(1, (self.PANEL_ALTO - 78) // 26)

    def ir_a_jugada(self, nuevo_indice):
        """Permite viajar a cualquier punto del historial de la partida."""
        if self.promocion_pendiente is not None:
            return

        total_jugadas = len(self.board.move_stack)
        nuevo_indice = max(0, min(total_jugadas, nuevo_indice))
        self.indice_vista = nuevo_indice

        # Limpia selecciones y flechas al cambiar de momento en el tiempo
        self.casilla_seleccionada = None
        self.casilla_arrastre = None
        self.movimientos_validos = []
        self.casillas_verdes.clear()
        self.flechas_verdes.clear()

        if nuevo_indice == total_jugadas:
            self.board_vista = self.board.copy(stack=False)
        else:
            tablero_temp = chess.Board()
            for jugada in self.board.move_stack[:nuevo_indice]:
                tablero_temp.push(jugada)
            self.board_vista = tablero_temp

        # Ajusta automáticamente el scroll del panel para mantener visible la jugada activa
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
            mx = int(mx * (surf_w / win_w))
            my = int(my * (surf_h / win_h))
        return mx, my

    def obtener_casilla_desde_mouse(self, pos):
        mx, my = self._ajustar_pos_mouse(pos)
        if not (self.ORIGEN_X <= mx < self.ORIGEN_X + self.TAMANO_TABLERO and
                self.ORIGEN_Y <= my < self.ORIGEN_Y + self.TAMANO_TABLERO):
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

    def _registrar_y_ejecutar_jugada(self, jugada):
        estaba_en_vivo = self.esta_en_vivo()
        notacion_san = self.board.san(jugada)
        self.board.push(jugada)
        self.historial_san.append(notacion_san)

        if estaba_en_vivo:
            self.indice_vista = len(self.board.move_stack)
            self.board_vista = self.board.copy(stack=False)
            self._auto_scroll_final()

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
            self._registrar_y_ejecutar_jugada(jugada)
            if not self.board.is_game_over():
                self.pensando_ia = True
                threading.Thread(target=self._turno_ia, daemon=True).start()

    def _intentar_mover(self, origen, destino):
        pieza_origen = self.board.piece_at(origen)

        if pieza_origen and pieza_origen.piece_type == chess.PAWN and chess.square_rank(destino) == 7:
            jugada_prueba = chess.Move(origen, destino, promotion=chess.QUEEN)
            if jugada_prueba in self.board.legal_moves:
                self.promocion_pendiente = (origen, destino)
                self.casilla_seleccionada = None
                self.casilla_arrastre = None
                self.movimientos_validos = []
                return True
            return False

        jugada = chess.Move(origen, destino)
        if jugada in self.board.legal_moves:
            self._registrar_y_ejecutar_jugada(jugada)
            self.casilla_seleccionada = None
            self.casilla_arrastre = None
            self.movimientos_validos = []

            if not self.board.is_game_over():
                self.pensando_ia = True
                threading.Thread(target=self._turno_ia, daemon=True).start()
            return True
        return False

    def iniciar_clic_izquierdo(self, pos):
        mx, my = self._ajustar_pos_mouse(pos)

        # 1. Si está abierto el menú de coronación
        if self.promocion_pendiente is not None:
            for rect, tipo_pieza, _, _ in self._obtener_rects_promocion():
                if rect.collidepoint((mx, my)):
                    self.confirmar_promocion(tipo_pieza)
                    return
            self.promocion_pendiente = None
            return

        # 2. Revisar clics en los botones inferiores del historial (|<, <, >, >|)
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

        # 3. Revisar clics directos sobre una jugada del panel lateral
        for rect_jugada, idx_jugada in self.rects_jugadas_panel:
            if rect_jugada.collidepoint((mx, my)):
                self.ir_a_jugada(idx_jugada)
                return

        # Limpia marcas verdes tácticas
        self.casillas_verdes.clear()
        self.flechas_verdes.clear()

        # Si estás viendo una jugada pasada del historial, no permite mover hasta volver al final
        if not self.esta_en_vivo():
            return

        if self.board.is_game_over() or self.board.turn == chess.BLACK or self.pensando_ia:
            return

        casilla = self.obtener_casilla_desde_mouse(pos)
        if casilla is None:
            self.casilla_seleccionada = None
            self.casilla_arrastre = None
            self.movimientos_validos = []
            return

        if self.casilla_seleccionada is not None and casilla in self.movimientos_validos:
            self._intentar_mover(self.casilla_seleccionada, casilla)
            return

        pieza = self.board.piece_at(casilla)
        if pieza and pieza.color == chess.WHITE:
            self.deseleccionar_al_soltar = (casilla == self.casilla_seleccionada)
            self.casilla_seleccionada = casilla
            self.casilla_arrastre = casilla
            self.movimientos_validos = [
                m.to_square for m in self.board.legal_moves if m.from_square == casilla
            ]
        else:
            self.casilla_seleccionada = None
            self.casilla_arrastre = None
            self.movimientos_validos = []

    def finalizar_clic_izquierdo(self, pos):
        if self.promocion_pendiente is not None or self.casilla_arrastre is None:
            return

        origen = self.casilla_arrastre
        self.casilla_arrastre = None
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
        self._intentar_mover(origen, destino)

    def iniciar_clic_derecho(self, pos):
        if self.promocion_pendiente is not None:
            self.promocion_pendiente = None
            return
        if self.casilla_arrastre is not None:
            self.casilla_arrastre = None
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

    def _turno_ia(self):
        try:
            if self.cerrando or self.board.is_game_over():
                return

            if self.board.legal_moves.count() == 1:
                jugada = next(iter(self.board.legal_moves))
            elif self.motor:
                resultado = self.motor.play(self.board, chess.engine.Limit(time=1))
                jugada = resultado.move
            else:
                jugadas = list(self.board.legal_moves)
                capturas = [m for m in jugadas if self.board.is_capture(m)]
                jugada = random.choice(capturas) if capturas else random.choice(jugadas)

            if not self.cerrando and jugada in self.board.legal_moves:
                self._registrar_y_ejecutar_jugada(jugada)
        except Exception as e:
            print(f"[Ajedrez] Error en turno IA: {e}")
        finally:
            self.pensando_ia = False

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

        sx = x1 + ux * 12
        sy = y1 + uy * 12
        ex = x2 - ux * 20
        ey = y2 - uy * 20

        grosor = 5
        p1 = (sx + px * grosor, sy + py * grosor)
        p2 = (sx - px * grosor, sy - py * grosor)
        p3 = (ex - px * grosor, ey - py * grosor)
        p4 = (ex + px * grosor, ey + py * grosor)
        pygame.draw.polygon(capa, color, [p1, p2, p3, p4])

        punta = (x2 - ux * 4, y2 - uy * 4)
        ala_izq = (x2 - ux * 24 + px * 14, y2 - uy * 24 + py * 14)
        ala_der = (x2 - ux * 24 - px * 14, y2 - uy * 24 - py * 14)
        pygame.draw.polygon(capa, color, [punta, ala_izq, ala_der])

    def _dibujar_menu_promocion(self, pos_mouse_ajustada):
        if not self.promocion_pendiente:
            return

        sombra = pygame.Surface((self.TAMANO_TABLERO, self.TAMANO_TABLERO), pygame.SRCALPHA)
        sombra.fill((0, 0, 0, 115))
        self.ventana.blit(sombra, (self.ORIGEN_X, self.ORIGEN_Y))

        rects = self._obtener_rects_promocion()
        if not rects:
            return

        caja_total = pygame.Rect(
            rects[0][0].x - 3,
            rects[0][0].y - 3,
            self.TAMANO_CASILLA + 6,
            self.TAMANO_CASILLA * 4 + 6
        )
        pygame.draw.rect(self.ventana, (25, 25, 30), caja_total, border_radius=8)
        pygame.draw.rect(self.ventana, (255, 215, 0), caja_total, 3, border_radius=8)

        for idx, (rect, _, clave_img, etiqueta) in enumerate(rects):
            hover = rect.collidepoint(pos_mouse_ajustada)
            color_fondo = (76, 175, 80) if hover else (46, 48, 56)
            pygame.draw.rect(self.ventana, color_fondo, rect, border_radius=5)
            pygame.draw.rect(self.ventana, (90, 95, 110), rect, 1, border_radius=5)

            img = self.piezas_imagenes.get(clave_img)
            if img:
                self.ventana.blit(img, (rect.x + 6, rect.y + 6))
            else:
                txt = self.fuente.render(clave_img[1], True, (255, 255, 255))
                self.ventana.blit(txt, (rect.x + 22, rect.y + 18))

            num_txt = self.fuente_chica.render(str(idx + 1), True, (220, 220, 220) if hover else (150, 150, 160))
            self.ventana.blit(num_txt, (rect.x + 4, rect.y + 2))

            if hover:
                lbl = self.fuente_panel.render(etiqueta, True, (255, 255, 255))
                pad_x = 10
                lbl_w = lbl.get_width() + pad_x * 2
                _, destino = self.promocion_pendiente
                if chess.square_file(destino) >= 6:
                    lbl_x = rect.x - lbl_w - 8
                else:
                    lbl_x = rect.right + 8
                lbl_y = rect.centery - 14
                pygame.draw.rect(self.ventana, (25, 25, 30), (lbl_x, lbl_y, lbl_w, 28), border_radius=5)
                pygame.draw.rect(self.ventana, (255, 215, 0), (lbl_x, lbl_y, lbl_w, 28), 2, border_radius=5)
                self.ventana.blit(lbl, (lbl_x + pad_x, lbl_y + 5))

    def _dibujar_panel_movimientos(self, pos_mouse_ajustada):
        pygame.draw.rect(self.ventana, (30, 30, 36), (self.PANEL_X, self.PANEL_Y, self.PANEL_ANCHO, self.PANEL_ALTO), border_radius=6)
        pygame.draw.rect(self.ventana, (75, 75, 85), (self.PANEL_X, self.PANEL_Y, self.PANEL_ANCHO, self.PANEL_ALTO), 2, border_radius=6)

        titulo = self.fuente_panel.render("MOVIMIENTOS", True, (220, 220, 220))
        self.ventana.blit(titulo, (self.PANEL_X + 14, self.PANEL_Y + 10))
        pygame.draw.line(
            self.ventana,
            (65, 65, 75),
            (self.PANEL_X + 8, self.PANEL_Y + 36),
            (self.PANEL_X + self.PANEL_ANCHO - 8, self.PANEL_Y + 36),
            1
        )

        self.rects_jugadas_panel = []
        filas = []
        for i in range(0, len(self.historial_san), 2):
            num_turno = (i // 2) + 1
            blancas = self.historial_san[i]
            negras = self.historial_san[i + 1] if i + 1 < len(self.historial_san) else ""
            filas.append((num_turno, blancas, negras, i))

        alto_fila = 26
        inicio_y = self.PANEL_Y + 42
        filas_visibles = self._filas_visibles_panel()
        visibles = filas[self.scroll_historial:self.scroll_historial + filas_visibles]

        indice_activo = self.indice_vista - 1  # -1 si estamos en la posición inicial (0)
        en_vivo = self.esta_en_vivo()
        color_resaltado = (60, 95, 65) if en_vivo else (48, 92, 130)

        for idx_visual, (num_turno, blancas, negras, idx_real) in enumerate(visibles):
            y = inicio_y + idx_visual * alto_fila

            if num_turno % 2 == 0:
                pygame.draw.rect(self.ventana, (36, 36, 44), (self.PANEL_X + 4, y - 2, self.PANEL_ANCHO - 8, alto_fila))

            txt_num = self.fuente_panel.render(f"{num_turno}.", True, (140, 140, 150))
            self.ventana.blit(txt_num, (self.PANEL_X + 10, y + 2))

            # Celda jugada de blancas (clic para ir a idx_real + 1)
            rect_b = pygame.Rect(self.PANEL_X + 46, y, 76, alto_fila - 3)
            self.rects_jugadas_panel.append((rect_b, idx_real + 1))

            if idx_real == indice_activo:
                pygame.draw.rect(self.ventana, color_resaltado, rect_b, border_radius=4)
            elif rect_b.collidepoint(pos_mouse_ajustada):
                pygame.draw.rect(self.ventana, (52, 54, 66), rect_b, border_radius=4)

            txt_b = self.fuente_panel.render(blancas, True, (245, 245, 245))
            self.ventana.blit(txt_b, (rect_b.x + 6, y + 2))

            # Celda jugada de negras (clic para ir a idx_real + 2)
            if negras:
                rect_n = pygame.Rect(self.PANEL_X + 128, y, 76, alto_fila - 3)
                self.rects_jugadas_panel.append((rect_n, idx_real + 2))

                if idx_real + 1 == indice_activo:
                    pygame.draw.rect(self.ventana, color_resaltado, rect_n, border_radius=4)
                elif rect_n.collidepoint(pos_mouse_ajustada):
                    pygame.draw.rect(self.ventana, (52, 54, 66), rect_n, border_radius=4)

                txt_n = self.fuente_panel.render(negras, True, (210, 210, 220))
                self.ventana.blit(txt_n, (rect_n.x + 6, y + 2))

        # Barra inferior con botones de navegación |<  <  >  >|
        barra_y = self.PANEL_Y + self.PANEL_ALTO - 34
        pygame.draw.line(
            self.ventana,
            (65, 65, 75),
            (self.PANEL_X + 8, barra_y - 4),
            (self.PANEL_X + self.PANEL_ANCHO - 8, barra_y - 4),
            1
        )

        self.rects_botones_historial = []
        botones = [("|<", "inicio"), ("<", "anterior"), (">", "siguiente"), (">|", "final")]
        gap = 6
        ancho_disponible = self.PANEL_ANCHO - 16 - gap * (len(botones) - 1)
        ancho_btn = ancho_disponible // len(botones)

        for idx_b, (simbolo, accion) in enumerate(botones):
            bx = self.PANEL_X + 8 + idx_b * (ancho_btn + gap)
            rect_btn = pygame.Rect(bx, barra_y, ancho_btn, 26)
            self.rects_botones_historial.append((rect_btn, accion))

            hover_btn = rect_btn.collidepoint(pos_mouse_ajustada)
            color_btn = (65, 68, 82) if hover_btn else (42, 44, 52)
            pygame.draw.rect(self.ventana, color_btn, rect_btn, border_radius=4)
            pygame.draw.rect(self.ventana, (80, 82, 95), rect_btn, 1, border_radius=4)

            txt_btn = self.fuente_panel.render(simbolo, True, (235, 235, 240))
            txt_rect = txt_btn.get_rect(center=rect_btn.center)
            self.ventana.blit(txt_btn, txt_rect)

    def draw(self):
        self.ventana.fill((20, 20, 24))
        pos_mouse_raw = pygame.mouse.get_pos()
        pos_mouse_ajustada = self._ajustar_pos_mouse(pos_mouse_raw)
        en_vivo = self.esta_en_vivo()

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
                        (x, y, self.TAMANO_CASILLA, self.TAMANO_CASILLA)
                    )

        color_marco = (90, 60, 35) if en_vivo else (55, 110, 160)
        pygame.draw.rect(
            self.ventana,
            color_marco,
            (self.ORIGEN_X - 4, self.ORIGEN_Y - 4, self.TAMANO_TABLERO + 8, self.TAMANO_TABLERO + 8),
            4
        )

        # 2. Resaltados del juego según el momento que se está viendo
        ultima_vista = self.board.move_stack[self.indice_vista - 1] if self.indice_vista > 0 else None
        if ultima_vista:
            self._pintar_overlay_casilla(ultima_vista.from_square, (255, 235, 59, 75))
            self._pintar_overlay_casilla(ultima_vista.to_square, (255, 235, 59, 95))

        if en_vivo and self.casilla_seleccionada is not None:
            self._pintar_overlay_casilla(self.casilla_seleccionada, (76, 175, 80, 120))

        if en_vivo and self.casilla_arrastre is not None:
            casilla_bajo_mouse = self.obtener_casilla_desde_mouse(pos_mouse_raw)
            if casilla_bajo_mouse in self.movimientos_validos:
                self._pintar_overlay_casilla(casilla_bajo_mouse, (76, 175, 80, 95))

        for casilla_v in self.casillas_verdes:
            self._pintar_overlay_casilla(
                casilla_v,
                color_rgba=(21, 120, 27, 70),
                borde_color=(21, 150, 30, 230),
                grosor_borde=4
            )

        if en_vivo:
            for destino in self.movimientos_validos:
                col = chess.square_file(destino)
                fila = chess.square_rank(destino)
                cx = self.ORIGEN_X + col * self.TAMANO_CASILLA + self.TAMANO_CASILLA // 2
                cy = self.ORIGEN_Y + (7 - fila) * self.TAMANO_CASILLA + self.TAMANO_CASILLA // 2

                capa_punto = pygame.Surface((self.TAMANO_CASILLA, self.TAMANO_CASILLA), pygame.SRCALPHA)
                if self.board_vista.piece_at(destino):
                    pygame.draw.circle(capa_punto, (220, 50, 50, 170), (30, 30), 26, 4)
                else:
                    pygame.draw.circle(capa_punto, (30, 30, 30, 110), (30, 30), 10)
                self.ventana.blit(capa_punto, (cx - 30, cy - 30))

        if self.board_vista.is_check():
            casilla_rey = self.board_vista.king(self.board_vista.turn)
            if casilla_rey is not None:
                self._pintar_overlay_casilla(casilla_rey, (230, 30, 30, 140))

        # 3. Dibujar las piezas correspondientes al momento seleccionado (board_vista)
        for casilla in chess.SQUARES:
            if en_vivo and casilla == self.casilla_arrastre:
                continue

            pieza = self.board_vista.piece_at(casilla)
            if pieza:
                col = chess.square_file(casilla)
                fila = chess.square_rank(casilla)
                x = self.ORIGEN_X + col * self.TAMANO_CASILLA + 6
                y = self.ORIGEN_Y + (7 - fila) * self.TAMANO_CASILLA + 6

                color_str = 'w' if pieza.color == chess.WHITE else 'b'
                tipo_str = pieza.symbol().upper()
                clave = f"{color_str}{tipo_str}"

                img = self.piezas_imagenes.get(clave)
                if img:
                    self.ventana.blit(img, (x, y))
                else:
                    color_txt = (255, 255, 255) if color_str == 'w' else (10, 10, 10)
                    txt = self.fuente.render(tipo_str, True, color_txt)
                    self.ventana.blit(txt, (x + 16, y + 12))

        # 4. Dibujar flechas verdes encima de las piezas fijas
        capa_flechas = pygame.Surface((self.TAMANO_TABLERO, self.TAMANO_TABLERO), pygame.SRCALPHA)
        for origen_sq, destino_sq in self.flechas_verdes:
            self._dibujar_flecha_en_capa(capa_flechas, origen_sq, destino_sq)

        if self.clic_derecho_inicio is not None:
            casilla_hover = self.obtener_casilla_desde_mouse(pos_mouse_raw)
            if casilla_hover is not None and casilla_hover != self.clic_derecho_inicio:
                self._dibujar_flecha_en_capa(capa_flechas, self.clic_derecho_inicio, casilla_hover, color=(21, 120, 27, 135))

        self.ventana.blit(capa_flechas, (self.ORIGEN_X, self.ORIGEN_Y))

        # 5. Dibujar pieza arrastrada
        if en_vivo and self.casilla_arrastre is not None:
            pieza_arrastrada = self.board.piece_at(self.casilla_arrastre)
            if pieza_arrastrada:
                mx, my = pos_mouse_ajustada
                color_str = 'w' if pieza_arrastrada.color == chess.WHITE else 'b'
                tipo_str = pieza_arrastrada.symbol().upper()
                clave = f"{color_str}{tipo_str}"

                img = self.piezas_arrastre.get(clave)
                if img:
                    rect_pieza = img.get_rect(center=(mx, my))
                    self.ventana.blit(img, rect_pieza.topleft)
                else:
                    txt = self.fuente.render(tipo_str, True, (255, 255, 255))
                    rect_txt = txt.get_rect(center=(mx, my))
                    self.ventana.blit(txt, rect_txt.topleft)

        # 6. Menú de coronación
        self._dibujar_menu_promocion(pos_mouse_ajustada)

        # 7. Panel lateral de movimientos y textos de estado
        self._dibujar_panel_movimientos(pos_mouse_ajustada)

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
            estado_texto = f"Stockfish ({self.elo} Elo) pensando..."
            color_estado = (255, 180, 50)
        else:
            estado_texto = f"Tu turno (Blancas) — Rival: {self.elo} Elo"
            color_estado = (100, 255, 140)

        txt_info = self.fuente.render(estado_texto, True, color_estado)
        txt_controles = self.fuente_chica.render(
            "←/→: Historial  |  Clic Der.: Flechas  |  R: Reiniciar  |  ESC: Salir",
            True,
            (180, 180, 180)
        )

        self.ventana.blit(txt_info, (self.ORIGEN_X, 18))
        self.ventana.blit(txt_controles, (self.ORIGEN_X, self.ORIGEN_Y + self.TAMANO_TABLERO + 18))

    def cerrar(self):
        self.cerrando = True
        if self.motor:
            try:
                self.motor.quit()
            except Exception:
                pass


def iniciar_ajedrez(ventana, elo=1350):
    """Abre el minijuego reutilizando la ventana principal del casino."""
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

                elif event.type == pygame.KEYDOWN:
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
                        if not partida.pensando_ia:
                            partida.board.reset()
                            partida.board_vista.reset()
                            partida.casilla_seleccionada = None
                            partida.casilla_arrastre = None
                            partida.promocion_pendiente = None
                            partida.movimientos_validos = []
                            partida.historial_san.clear()
                            partida.indice_vista = 0
                            partida.casillas_verdes.clear()
                            partida.flechas_verdes.clear()
                            partida.scroll_historial = 0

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