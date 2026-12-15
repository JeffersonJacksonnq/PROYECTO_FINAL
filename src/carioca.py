import math
import array
import random
import pygame
from itertools import combinations

try:
    from src.estilo_casino import (
        PALETA,
        GestorTextosFlotantes,
        dibujar_carta_poker,
        dibujar_marco_grupo,
        dibujar_boton_casino,
    )
except ImportError:
    from estilo_casino import (
        PALETA,
        GestorTextosFlotantes,
        dibujar_carta_poker,
        dibujar_marco_grupo,
        dibujar_boton_casino,
    )


# =====================================================================
# MOTOR DE EFECTOS DE SONIDO DE CASINO (Procedural, sin archivos externos)
# =====================================================================
class SonidosCasino:
    """Sintetiza efectos realistas de casino (barajado, cartas, fichas, clics y fanfarrias)."""
    def __init__(self):
        self.habilitado = False
        self.sonidos = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
            self.habilitado = True
            self._generar_banco_sonidos()
        except Exception:
            self.habilitado = False

    def _crear_sound(self, muestras):
        buf = array.array("h", [max(-32767, min(32767, int(m))) for m in muestras])
        return pygame.mixer.Sound(buffer=buf)

    def _generar_banco_sonidos(self):
        sr = 44100

        # 1. Deslizar / repartir carta (ruido filtrado + chasquido de cartulina)
        n_card = int(sr * 0.055)
        m_card = []
        prev = 0.0
        for i in range(n_card):
            t = i / sr
            env = math.exp(-t * 68.0)
            ruido = random.uniform(-1.0, 1.0)
            hp = ruido - prev * 0.65
            prev = ruido
            snap = math.sin(2 * math.pi * 210 * t) * math.exp(-t * 140.0) * 0.6
            m_card.append((hp * 0.75 + snap) * env * 15000)
        self.sonidos["carta"] = self._crear_sound(m_card)

        # 2. Riffle Shuffle (cascada de 16 cartas entrelazándose + corte final)
        n_shuf = int(sr * 0.62)
        m_shuf = [0.0] * n_shuf
        tiempos_ticks = [0.03 + (k ** 1.15) * 0.022 for k in range(16)] + [0.50]
        for idx_t, t0 in enumerate(tiempos_ticks):
            inicio = int(t0 * sr)
            dur = int(sr * (0.045 if idx_t == len(tiempos_ticks) - 1 else 0.024))
            prev_r = 0.0
            for j in range(dur):
                if inicio + j >= n_shuf:
                    break
                lt = j / sr
                env = math.exp(-lt * (85.0 if idx_t == len(tiempos_ticks) - 1 else 150.0))
                r = random.uniform(-1.0, 1.0)
                hp = r - prev_r * 0.6
                prev_r = r
                thump = math.sin(2 * math.pi * (145 if idx_t == len(tiempos_ticks) - 1 else 260) * lt) * 0.5
                m_shuf[inicio + j] += (hp * 0.8 + thump) * env * 13500
        self.sonidos["shuffle"] = self._crear_sound(m_shuf)

        # 3. Choque de fichas de casino (doble rebote cerámico)
        n_chip = int(sr * 0.095)
        m_chip = []
        for i in range(n_chip):
            t = i / sr
            env1 = math.exp(-t * 95.0)
            env2 = math.exp(-max(0.0, t - 0.032) * 110.0) if t >= 0.032 else 0.0
            s1 = (
                math.sin(2 * math.pi * 2380 * t) * 0.5
                + math.sin(2 * math.pi * 3710 * t) * 0.35
                + math.sin(2 * math.pi * 5180 * t) * 0.2
            )
            m_chip.append(s1 * (env1 + env2 * 0.65) * 14000)
        self.sonidos["ficha"] = self._crear_sound(m_chip)

        # 4. Clic sutil de interfaz / selección
        n_clk = int(sr * 0.022)
        m_clk = []
        for i in range(n_clk):
            t = i / sr
            freq = 920 - t * 18000
            env = math.exp(-t * 190.0)
            m_clk.append(math.sin(2 * math.pi * max(220, freq) * t) * env * 11000)
        self.sonidos["boton"] = self._crear_sound(m_clk)

        # 5. Fanfarria de victoria / bajada exitosa
        notas_win = [(523.25, 0.00), (659.25, 0.08), (783.99, 0.16), (1046.50, 0.24)]
        n_win = int(sr * 0.58)
        m_win = [0.0] * n_win
        for freq, t0 in notas_win:
            ini = int(t0 * sr)
            dur = int(sr * 0.32)
            for j in range(dur):
                if ini + j >= n_win:
                    break
                lt = j / sr
                env = math.exp(-lt * 8.5)
                onda = math.sin(2 * math.pi * freq * lt) * 0.7 + math.sin(2 * math.pi * freq * 2 * lt) * 0.22
                m_win[ini + j] += onda * env * 11000
        self.sonidos["ganar"] = self._crear_sound(m_win)

        # 6. Tono grave de retiro / pérdida de ronda
        notas_lose = [(246.94, 0.00), (185.00, 0.14)]
        n_lose = int(sr * 0.38)
        m_lose = [0.0] * n_lose
        for freq, t0 in notas_lose:
            ini = int(t0 * sr)
            dur = int(sr * 0.22)
            for j in range(dur):
                if ini + j >= n_lose:
                    break
                lt = j / sr
                env = math.exp(-lt * 11.0)
                onda = math.sin(2 * math.pi * freq * lt) * 0.8 + math.sin(2 * math.pi * freq * 0.5 * lt) * 0.3
                m_lose[ini + j] += onda * env * 11000
        self.sonidos["perder"] = self._crear_sound(m_lose)

    def reproducir(self, nombre):
        if self.habilitado and nombre in self.sonidos:
            try:
                self.sonidos[nombre].play()
            except Exception:
                pass


class Carta:
    def __init__(self, valor, pinta):
        # valor: 0 = JOKER, 1 = A, 2..10, 11 = J, 12 = Q, 13 = K
        # pinta: 'corazon', 'diamante', 'trebol', 'pica', 'joker'
        self.valor = valor
        self.pinta = pinta
        self.seleccionada = False

    def puntos(self):
        if self.valor == 0:
            return 30
        if self.valor == 1:
            return 20
        if self.valor >= 11:
            return 10
        return self.valor

    def texto_valor(self):
        nombres = {0: "JOK", 1: "A", 11: "J", 12: "Q", 13: "K"}
        return nombres.get(self.valor, str(self.valor))

    def color(self):
        if self.pinta in ("corazon", "diamante"):
            return PALETA["rojo_carta"]
        if self.pinta == "joker":
            return PALETA["morado_joker"]
        return PALETA["panel_oscuro"]


class JugadorBot:
    def __init__(self, idx, nombre):
        self.idx = idx
        self.nombre = nombre
        self.mano = []
        self.mesa = []
        self.bajado = False
        self.puntos = 0
        self.ultima_accion = "Esperando turno..."


class MinijuegoCarioca:
    CONTRATOS = [
        {"nombre": "Ronda 1: 2 Tríos", "trios": 2, "escalas": 0},
        {"nombre": "Ronda 2: 1 Trío y 1 Escala", "trios": 1, "escalas": 1},
        {"nombre": "Ronda 3: 2 Escalas", "trios": 0, "escalas": 2},
        {"nombre": "Ronda 4: 3 Tríos", "trios": 3, "escalas": 0},
    ]

    DURACION_SHUFFLE_MS = 1150
    DURACION_REBARAJAR_MS = 680

    def __init__(self, ancho_pantalla=1100, alto_pantalla=740):
        self.activo = False
        self.ancho_pantalla = ancho_pantalla
        self.alto_pantalla = alto_pantalla
        self.flotantes = GestorTextosFlotantes()
        self.sonidos = SonidosCasino()

        self.ancho = min(1076, ancho_pantalla - 16)
        self.alto = min(716, alto_pantalla - 16)
        self.rect_ventana = pygame.Rect(
            (self.ancho_pantalla - self.ancho) // 2,
            (self.alto_pantalla - self.alto) // 2,
            self.ancho,
            self.alto,
        )

        self.font_titulo = pygame.font.SysFont("Arial", 20, bold=True)
        self.font_texto = pygame.font.SysFont("Arial", 14, bold=True)
        self.font_chica = pygame.font.SysFont("Arial", 12, bold=True)
        self.font_mini = pygame.font.SysFont("Arial", 11, bold=True)
        self.font_btn = pygame.font.SysFont("Arial", 13, bold=True)

        vx, vy = self.rect_ventana.x, self.rect_ventana.y

        # Botón arriba a la derecha para volver al casino
        self.btn_volver_casino = pygame.Rect(vx + self.ancho - 216, vy + 12, 200, 36)

        # Mazo y Pozo a la izquierda de la mesa
        self.rect_mazo = pygame.Rect(vx + 22, vy + 206, 70, 100)
        self.rect_pozo = pygame.Rect(vx + 104, vy + 206, 70, 100)

        # Zona de la mesa central y zona de la mano
        by = vy + self.alto - 196
        self.zona_mesa = pygame.Rect(vx + 188, vy + 180, self.ancho - 206, by - (vy + 180) - 38)
        self.zona_mano = pygame.Rect(vx + 18, by + 44, self.ancho - 36, 128)

        # Fila de botones de acción rápida
        gap = 10
        margen_x = 18
        ancho_disponible = self.ancho - margen_x * 2 - gap * 3
        bw = ancho_disponible // 4

        self.btn_ordenar = pygame.Rect(vx + margen_x + (bw + gap) * 0, by, bw, 36)
        self.btn_limpiar = pygame.Rect(vx + margen_x + (bw + gap) * 1, by, bw, 36)
        self.btn_bajarse = pygame.Rect(vx + margen_x + (bw + gap) * 2, by, bw, 36)
        self.btn_botar = pygame.Rect(vx + margen_x + (bw + gap) * 3, by, bw, 36)

        # Estado unificado de Drag & Drop
        self.origen_arrastre = None
        self.idx_arrastre = None
        self.cartas_arrastradas = []
        self.pos_inicio_arrastre = (0, 0)
        self.pos_mouse_actual = (0, 0)
        self.arrastrando_activo = False

        # Estado de animación de barajado
        self.anim_shuffle_inicio = 0
        self.anim_shuffle_duracion = self.DURACION_SHUFFLE_MS
        self.fase_post_shuffle = "ROBAR"
        self.mensaje_post_shuffle = ""
        self._ultimo_tick_reparto = -1

        # Control de turnos (0 = Tú, 1..3 = Bots)
        self.turno_actual = 0
        self.tiempo_proximo_bot = 0

        self.orden_por_pinta = False
        self.ronda_idx = 0
        self.pts_jugador = 0
        self.bots = [
            JugadorBot(1, "Pelao qliao"),
            JugadorBot(2, "Pelao qliao (Gemelo)"),
            JugadorBot(3, "José Manuel"),
        ]
        self.rects_mano = []
        self.rects_grupos_mesa = []
        self.iniciar_partida()

    def abrir(self):
        self.activo = True
        if self.fase == "FIN_PARTIDA":
            self.iniciar_partida()
        else:
            self._iniciar_animacion_shuffle(
                duracion=self.DURACION_SHUFFLE_MS,
                fase_siguiente=self.fase if self.fase != "BARAJANDO" else "ROBAR",
                mensaje_siguiente="Tu turno: arrastra una carta del MAZO o POZO a tu mano (o haz clic).",
            )

    def cerrar(self):
        self.sonidos.reproducir("boton")
        self.activo = False

    def _iniciar_animacion_shuffle(self, duracion, fase_siguiente, mensaje_siguiente):
        self.fase = "BARAJANDO"
        self.anim_shuffle_inicio = pygame.time.get_ticks()
        self.anim_shuffle_duracion = duracion
        self.fase_post_shuffle = fase_siguiente
        self.mensaje_post_shuffle = mensaje_siguiente
        self._ultimo_tick_reparto = -1
        self.mensaje = "Barajando el mazo y repartiendo cartas..."
        self.sonidos.reproducir("shuffle")

    def iniciar_partida(self):
        self.ronda_idx = 0
        self.pts_jugador = 0
        for b in self.bots:
            b.puntos = 0
        self.iniciar_ronda()

    def iniciar_ronda(self):
        self.mazo = self._crear_baraja()
        self.mano_jugador = [self.mazo.pop() for _ in range(12)]
        for b in self.bots:
            b.mano = [self.mazo.pop() for _ in range(12)]
            b.mesa = []
            b.bajado = False
            b.ultima_accion = "Esperando turno..."

        self.pozo = [self.mazo.pop()]
        self.grupos_preparados = []
        self.mesa_jugador = []

        self.jugador_bajado = False
        self._cancelar_arrastre()
        self.turno_actual = 0
        self._iniciar_animacion_shuffle(
            duracion=self.DURACION_SHUFFLE_MS,
            fase_siguiente="ROBAR",
            mensaje_siguiente="Tu turno: arrastra una carta del MAZO o POZO a tu mano (o haz clic).",
        )

    def _cancelar_arrastre(self):
        self.origen_arrastre = None
        self.idx_arrastre = None
        self.cartas_arrastradas = []
        self.arrastrando_activo = False

    def _crear_baraja(self):
        pintas = ["corazon", "diamante", "trebol", "pica"]
        baraja = []
        for _ in range(2):
            for p in pintas:
                for v in range(1, 14):
                    baraja.append(Carta(v, p))
        for _ in range(4):
            baraja.append(Carta(0, "joker"))
        random.shuffle(baraja)
        return baraja

    def _ajustar_pos_mouse(self, pos):
        mx, my = pos
        surf = pygame.display.get_surface()
        win_w, win_h = pygame.display.get_window_size()
        if surf and win_w > 0 and win_h > 0:
            surf_w, surf_h = surf.get_size()
            if win_w != surf_w or win_h != surf_h:
                mx = int(mx * (surf_w / win_w))
                my = int(my * (surf_h / win_h))
        return mx, my

    # =================================================================
    # VALIDACIÓN Y ORDENAMIENTO AUTOMÁTICO DE REGLAS DE CARIOCA
    # =================================================================
    def _es_trio_valido(self, cartas):
        if len(cartas) < 3:
            return False
        jokers = [c for c in cartas if c.valor == 0]
        normales = [c for c in cartas if c.valor != 0]
        if len(jokers) > 1 or len(normales) < 2:
            return False
        valores = {c.valor for c in normales}
        return len(valores) == 1

    def _ordenar_trio(self, cartas):
        normales = sorted([c for c in cartas if c.valor != 0], key=lambda c: c.pinta)
        jokers = [c for c in cartas if c.valor == 0]
        return normales + jokers

    def _es_escala_valida(self, cartas):
        if len(cartas) < 4 or len(cartas) > 14:
            return False
        jokers = [c for c in cartas if c.valor == 0]
        normales = [c for c in cartas if c.valor != 0]
        if len(jokers) > 1 or len(normales) < 3:
            return False
        pintas = {c.pinta for c in normales}
        if len(pintas) != 1:
            return False

        for as_alto in (False, True):
            vals = sorted([14 if (as_alto and c.valor == 1) else c.valor for c in normales])
            if len(set(vals)) != len(vals):
                continue
            rango = vals[-1] - vals[0] + 1
            huecos = rango - len(vals)
            if huecos <= len(jokers):
                return True
        return False

    def _ordenar_escala(self, cartas):
        jokers = [c for c in cartas if c.valor == 0]
        normales = [c for c in cartas if c.valor != 0]
        if not normales:
            return cartas[:]

        mejor_as_alto = False
        for as_alto in (False, True):
            vals = sorted([14 if (as_alto and c.valor == 1) else c.valor for c in normales])
            if len(set(vals)) != len(vals):
                continue
            rango = vals[-1] - vals[0] + 1
            if rango - len(vals) <= len(jokers):
                mejor_as_alto = as_alto
                break

        mapa_vals = {
            (14 if (mejor_as_alto and c.valor == 1) else c.valor): c
            for c in normales
        }
        vals_ord = sorted(mapa_vals.keys())
        resultado = []
        jokers_disp = list(jokers)

        for v in range(vals_ord[0], vals_ord[-1] + 1):
            if v in mapa_vals:
                resultado.append(mapa_vals[v])
            elif jokers_disp:
                resultado.append(jokers_disp.pop(0))

        if jokers_disp:
            if vals_ord[-1] < 14:
                resultado.append(jokers_disp.pop(0))
            else:
                resultado.insert(0, jokers_disp.pop(0))

        return resultado

    def _encontrar_particion_contrato(self, cartas, req_trios, req_escalas, exacto=True):
        min_necesarias = req_trios * 3 + req_escalas * 4
        if len(cartas) < min_necesarias:
            return None
        if req_trios == 0 and req_escalas == 0:
            if exacto:
                return [] if len(cartas) == 0 else None
            return []

        if req_trios > 0:
            max_tam = len(cartas) - (req_trios - 1) * 3 - req_escalas * 4
            for tam in range(3, max_tam + 1):
                for comb in combinations(cartas, tam):
                    if self._es_trio_valido(comb):
                        ids_usados = {id(c) for c in comb}
                        restantes = [c for c in cartas if id(c) not in ids_usados]
                        sub = self._encontrar_particion_contrato(restantes, req_trios - 1, req_escalas, exacto=exacto)
                        if sub is not None:
                            return [("TRIO", self._ordenar_trio(list(comb)))] + sub
            return None

        if req_escalas > 0:
            max_tam = len(cartas) - (req_escalas - 1) * 4
            for tam in range(4, max_tam + 1):
                for comb in combinations(cartas, tam):
                    if self._es_escala_valida(comb):
                        ids_usados = {id(c) for c in comb}
                        restantes = [c for c in cartas if id(c) not in ids_usados]
                        sub = self._encontrar_particion_contrato(restantes, 0, req_escalas - 1, exacto=exacto)
                        if sub is not None:
                            return [("ESCALA", self._ordenar_escala(list(comb)))] + sub
            return None

        return None

    def _todos_juegos_abiertos(self):
        juegos = list(self.mesa_jugador)
        for b in self.bots:
            juegos.extend(b.mesa)
        return juegos

    # =================================================================
    # ACCIONES DEL JUGADOR (POR ARRASTRE Y POR BOTONES)
    # =================================================================
    def _cartas_seleccionadas(self):
        return [c for c in self.mano_jugador if c.seleccionada]

    def _indice_carta_en_x(self, mx):
        n = len(self.mano_jugador)
        if n <= 0:
            return 0
        espacio = min(64, (self.ancho - 100) // max(1, n + 1))
        inicio_x = self.rect_ventana.x + 24
        idx = int((mx - inicio_x) // max(1, espacio))
        return max(0, min(n, idx))

    def _robar_desde_mazo(self, indice_destino=None):
        if self.turno_actual != 0:
            self.mensaje = f"No es tu turno (está jugando {self.bots[self.turno_actual - 1].nombre})."
            return False
        if self.fase != "ROBAR":
            self.mensaje = "Ya robaste en este turno. Ahora bájate o bota 1 carta."
            return False

        if not self.mazo:
            self._reciclar_pozo(animar=False)
        if not self.mazo:
            self.mensaje = "No quedan cartas en el mazo."
            return False

        carta = self.mazo.pop()
        if indice_destino is not None and 0 <= indice_destino <= len(self.mano_jugador):
            self.mano_jugador.insert(indice_destino, carta)
        else:
            self.mano_jugador.append(carta)

        self.sonidos.reproducir("carta")
        self.fase = "BOTAR"
        self.mensaje = "Robaste del mazo. Selecciona y arrastra tus cartas a la mesa o bota 1 al pozo."
        return True

    def _robar_desde_pozo(self, indice_destino=None):
        if self.turno_actual != 0:
            self.mensaje = f"No es tu turno (está jugando {self.bots[self.turno_actual - 1].nombre})."
            return False
        if self.fase != "ROBAR":
            self.mensaje = "Ya robaste en este turno. Ahora bájate o bota 1 carta."
            return False
        if not self.pozo:
            self.mensaje = "El pozo está vacío."
            return False

        carta = self.pozo.pop()
        if indice_destino is not None and 0 <= indice_destino <= len(self.mano_jugador):
            self.mano_jugador.insert(indice_destino, carta)
        else:
            self.mano_jugador.append(carta)

        self.sonidos.reproducir("carta")
        self.fase = "BOTAR"
        self.mensaje = f"Robaste {carta.texto_valor()} del pozo. Arrastra tu juego a la mesa o bota 1."
        return True

    def _ordenar_mano(self):
        if self.turno_actual != 0 or self.fase == "BARAJANDO":
            return
        self.sonidos.reproducir("carta")
        self.orden_por_pinta = not self.orden_por_pinta
        if self.orden_por_pinta:
            self.mano_jugador.sort(key=lambda c: (c.pinta, c.valor))
            self.mensaje = "Mano ordenada por pinta."
        else:
            self.mano_jugador.sort(key=lambda c: (c.valor, c.pinta))
            self.mensaje = "Mano ordenada por número (Jokers a la izquierda)."

    def _limpiar_grupos(self, silencioso=False):
        if self.turno_actual != 0 and not silencioso:
            return
        if not silencioso:
            self.sonidos.reproducir("boton")
        if not self.grupos_preparados:
            for c in self.mano_jugador:
                c.seleccionada = False
            self.mensaje = "Selección limpia."
            return

        for _, grupo in self.grupos_preparados:
            for c in grupo:
                c.seleccionada = False
            self.mano_jugador.extend(grupo)
        self.grupos_preparados.clear()
        self.mensaje = "Cartas devueltas a tu mano."

    def _colocar_en_grupo_especifico(self, carta, tipo, grupo):
        prueba = grupo + [carta]
        if tipo == "TRIO" and self._es_trio_valido(prueba):
            grupo[:] = self._ordenar_trio(prueba)
            carta.seleccionada = False
            if carta in self.mano_jugador:
                self.mano_jugador.remove(carta)
            self.sonidos.reproducir("ficha")
            self.mensaje = f"Colocaste {carta.texto_valor()} en un Trío (ordenado)."
            self._verificar_victoria_ronda()
            return True

        if tipo == "ESCALA" and self._es_escala_valida(prueba):
            grupo[:] = self._ordenar_escala(prueba)
            carta.seleccionada = False
            if carta in self.mano_jugador:
                self.mano_jugador.remove(carta)
            self.sonidos.reproducir("ficha")
            self.mensaje = f"Colocaste {carta.texto_valor()} en una Escala (ordenada)."
            self._verificar_victoria_ronda()
            return True

        if carta.valor != 0:
            jokers_en_grupo = [c for c in grupo if c.valor == 0]
            if jokers_en_grupo:
                joker_obj = jokers_en_grupo[0]
                sin_joker = [c for c in grupo if c is not joker_obj] + [carta]
                valido = (
                    self._es_trio_valido(sin_joker)
                    if tipo == "TRIO"
                    else self._es_escala_valida(sin_joker)
                )
                if valido:
                    grupo[:] = (
                        self._ordenar_trio(sin_joker)
                        if tipo == "TRIO"
                        else self._ordenar_escala(sin_joker)
                    )
                    carta.seleccionada = False
                    if carta in self.mano_jugador:
                        self.mano_jugador.remove(carta)
                    joker_obj.seleccionada = False
                    self.mano_jugador.append(joker_obj)
                    self.sonidos.reproducir("ganar")
                    self.flotantes.agregar(
                        "¡JOKER RESCATADO!",
                        self.zona_mesa.centerx,
                        self.zona_mesa.centery - 15,
                        PALETA["morado_joker"],
                    )
                    self.mensaje = f"¡Rescataste un JOKER cambiando tu {carta.texto_valor()}!"
                    return True

        return False

    def _procesar_bajada_o_colocacion(self, cartas, pos_soltar=None):
        if self.turno_actual != 0:
            self.mensaje = f"No es tu turno (está jugando {self.bots[self.turno_actual - 1].nombre})."
            return False

        if self.fase != "BOTAR":
            self.mensaje = "Primero debes robar una carta del MAZO o del POZO antes de bajarte."
            return False

        if self.jugador_bajado:
            if len(cartas) != 1:
                self.mensaje = "Ya estás bajado. Arrastra de a 1 carta hacia una pila de la mesa."
                return False

            carta = cartas[0]
            if pos_soltar is not None:
                for rect_g, tipo, grupo in self.rects_grupos_mesa:
                    if rect_g.inflate(10, 10).collidepoint(pos_soltar):
                        if self._colocar_en_grupo_especifico(carta, tipo, grupo):
                            return True

            for tipo, grupo in self._todos_juegos_abiertos():
                if self._colocar_en_grupo_especifico(carta, tipo, grupo):
                    return True

            self.mensaje = f"El {carta.texto_valor()} no encaja en ningún juego abierto de la mesa."
            return False

        contrato = self.CONTRATOS[self.ronda_idx]
        trios_armados = sum(1 for tipo, _ in self.grupos_preparados if tipo == "TRIO")
        escalas_armadas = sum(1 for tipo, _ in self.grupos_preparados if tipo == "ESCALA")

        trios_faltan = contrato["trios"] - trios_armados
        escalas_faltan = contrato["escalas"] - escalas_armadas

        if trios_faltan == 0 and escalas_faltan == 0 and len(cartas) == 0:
            self.mesa_jugador.extend(self.grupos_preparados)
            self.grupos_preparados.clear()
            self.jugador_bajado = True
            self.sonidos.reproducir("ganar")
            self.flotantes.agregar(
                "¡BAJADO!",
                self.zona_mesa.centerx,
                self.zona_mesa.centery,
                PALETA["verde_activo"],
            )
            self.mensaje = "¡Te bajaste a la mesa! Ahora bota 1 carta al pozo."
            self._verificar_victoria_ronda()
            return True

        particion = self._encontrar_particion_contrato(cartas, trios_faltan, escalas_faltan, exacto=True)
        if particion is not None:
            for c in cartas:
                c.seleccionada = False
                if c in self.mano_jugador:
                    self.mano_jugador.remove(c)
            self.mesa_jugador.extend(self.grupos_preparados + particion)
            self.grupos_preparados.clear()
            self.jugador_bajado = True
            self.sonidos.reproducir("ganar")
            self.flotantes.agregar(
                "¡BAJADO!",
                self.zona_mesa.centerx,
                self.zona_mesa.centery,
                PALETA["verde_activo"],
            )
            self.mensaje = "¡Cartas ordenadas y bajadas a la mesa! Ahora bota 1 carta al pozo."
            self._verificar_victoria_ronda()
            return True

        if len(cartas) >= 3:
            if trios_faltan > 0 and self._es_trio_valido(cartas):
                grupo_ord = self._ordenar_trio(cartas)
                for c in cartas:
                    c.seleccionada = False
                    if c in self.mano_jugador:
                        self.mano_jugador.remove(c)
                self.grupos_preparados.append(("TRIO", grupo_ord))
                self.sonidos.reproducir("ficha")
                self.mensaje = "Trío ordenado en mesa. Arrastra el siguiente grupo para completar la bajada."
                return True

            if escalas_faltan > 0 and self._es_escala_valida(cartas):
                grupo_ord = self._ordenar_escala(cartas)
                for c in cartas:
                    c.seleccionada = False
                    if c in self.mano_jugador:
                        self.mano_jugador.remove(c)
                self.grupos_preparados.append(("ESCALA", grupo_ord))
                self.sonidos.reproducir("ficha")
                self.mensaje = "Escala ordenada en mesa. Arrastra el siguiente grupo para completar la bajada."
                return True

        req_txt = contrato["nombre"].split(": ")[1]
        self.mensaje = f"No te puedes bajar con esas cartas (Contrato: {req_txt})."
        return False

    def _procesar_botar_cartas(self, cartas):
        if self.turno_actual != 0:
            self.mensaje = f"No es tu turno (está jugando {self.bots[self.turno_actual - 1].nombre})."
            return False

        if self.fase != "BOTAR":
            self.mensaje = "Primero debes robar una carta del MAZO o del POZO antes de botar."
            return False

        if len(cartas) != 1:
            self.mensaje = "Solo puedes botar exactamente 1 carta al pozo."
            return False

        carta = cartas[0]
        carta.seleccionada = False
        if carta in self.mano_jugador:
            self.mano_jugador.remove(carta)
        self.pozo.append(carta)
        self.sonidos.reproducir("carta")

        if self._verificar_victoria_ronda():
            return True

        self.turno_actual = 1
        self.fase = "TURNO_BOTS"
        self.tiempo_proximo_bot = pygame.time.get_ticks() + 450
        self.mensaje = f"Botaste {carta.texto_valor()}. Turno de {self.bots[0].nombre}..."
        return True

    # =================================================================
    # INTELIGENCIA ARTIFICIAL COMPETENTE DE LOS 3 BOTS
    # =================================================================
    def _evaluar_mano_bot(self, mano, req_trios, req_escalas):
        restantes = list(mano)
        protegidas = set()
        puntaje = 0

        if req_trios > 0:
            trios_encontrados = 0
            for val in range(1, 14):
                if trios_encontrados >= req_trios:
                    break
                iguales = [c for c in restantes if c.valor == val]
                if len(iguales) >= 3:
                    usar = iguales[:3]
                    for c in usar:
                        protegidas.add(id(c))
                        restantes.remove(c)
                    trios_encontrados += 1
                    puntaje += 100

            for val in range(1, 14):
                if trios_encontrados >= req_trios:
                    break
                iguales = [c for c in restantes if c.valor == val]
                jokers = [c for c in restantes if c.valor == 0]
                if len(iguales) == 2 and jokers:
                    usar = iguales + [jokers[0]]
                    for c in usar:
                        protegidas.add(id(c))
                        restantes.remove(c)
                    trios_encontrados += 1
                    puntaje += 95

            for val in range(1, 14):
                iguales = [c for c in restantes if c.valor == val]
                if len(iguales) >= 2:
                    for c in iguales[:2]:
                        protegidas.add(id(c))
                    puntaje += 35

        if req_escalas > 0:
            escalas_encontradas = 0
            for pinta in ("corazon", "diamante", "trebol", "pica"):
                if escalas_encontradas >= req_escalas:
                    break
                de_pinta = [c for c in restantes if c.pinta == pinta]
                jokers = [c for c in restantes if c.valor == 0]
                candidatas = de_pinta + jokers[:1]
                if len(candidatas) >= 4:
                    for comb in combinations(candidatas, 4):
                        if self._es_escala_valida(comb):
                            for c in comb:
                                protegidas.add(id(c))
                                if c in restantes:
                                    restantes.remove(c)
                            escalas_encontradas += 1
                            puntaje += 105
                            break

            for pinta in ("corazon", "diamante", "trebol", "pica"):
                de_pinta = [c for c in restantes if c.pinta == pinta]
                for i in range(len(de_pinta)):
                    for j in range(i + 1, len(de_pinta)):
                        v1, v2 = de_pinta[i].valor, de_pinta[j].valor
                        diff = abs(v1 - v2)
                        if diff in (1, 2) or (1 in (v1, v2) and max(v1, v2) in (12, 13)):
                            protegidas.add(id(de_pinta[i]))
                            protegidas.add(id(de_pinta[j]))
                            puntaje += 28

        for c in mano:
            if c.valor == 0:
                protegidas.add(id(c))
                puntaje += 45

        return puntaje, protegidas

    def _bot_quiere_pozo(self, bot):
        if not self.pozo:
            return False
        tope = self.pozo[-1]
        if tope.valor == 0:
            return True

        if not bot.bajado:
            contrato = self.CONTRATOS[self.ronda_idx]
            pts_antes, _ = self._evaluar_mano_bot(bot.mano, contrato["trios"], contrato["escalas"])
            pts_despues, _ = self._evaluar_mano_bot(bot.mano + [tope], contrato["trios"], contrato["escalas"])
            return pts_despues >= pts_antes + 25
        else:
            for tipo, grupo in self._todos_juegos_abiertos():
                prueba = grupo + [tope]
                if tipo == "TRIO" and self._es_trio_valido(prueba):
                    return True
                if tipo == "ESCALA" and self._es_escala_valida(prueba):
                    return True
            return False

    def _ejecutar_turno_un_bot(self, bot):
        contrato = self.CONTRATOS[self.ronda_idx]

        if self._bot_quiere_pozo(bot):
            carta_robada = self.pozo.pop()
            bot.mano.append(carta_robada)
            self.sonidos.reproducir("carta")
            detalle = f"robó {carta_robada.texto_valor()} del pozo"
        else:
            if not self.mazo:
                self._reciclar_pozo(animar=False)
            if self.mazo:
                bot.mano.append(self.mazo.pop())
                self.sonidos.reproducir("carta")
            detalle = "robó del mazo"

        if not bot.bajado:
            particion = self._encontrar_particion_contrato(
                bot.mano, contrato["trios"], contrato["escalas"], exacto=False
            )
            if particion is not None:
                usadas = [c for _, grupo in particion for c in grupo]
                if len(bot.mano) - len(usadas) >= 1 or len(bot.mano) == len(usadas):
                    for c in usadas:
                        if c in bot.mano:
                            bot.mano.remove(c)
                    bot.mesa.extend(particion)
                    bot.bajado = True
                    self.sonidos.reproducir("ficha")
                    detalle = "¡se bajó con su contrato!"

                    vx, vy = self.rect_ventana.x, self.rect_ventana.y
                    gap_bots = 12
                    ancho_bot = (self.ancho - 36 - gap_bots * 2) // 3
                    bx_centro = vx + 18 + (bot.idx - 1) * (ancho_bot + gap_bots) + ancho_bot // 2
                    self.flotantes.agregar("¡SE BAJÓ!", bx_centro, vy + 78, PALETA["cian_info"])

        if bot.bajado and bot.mano:
            todos_juegos = self._todos_juegos_abiertos()
            colocadas = 0
            for c in list(bot.mano):
                if len(bot.mano) <= 1:
                    break
                coloco_esta = False
                for tipo, grupo in todos_juegos:
                    prueba = grupo + [c]
                    if tipo == "TRIO" and self._es_trio_valido(prueba):
                        grupo[:] = self._ordenar_trio(prueba)
                        bot.mano.remove(c)
                        colocadas += 1
                        coloco_esta = True
                        break
                    elif tipo == "ESCALA" and self._es_escala_valida(prueba):
                        grupo[:] = self._ordenar_escala(prueba)
                        bot.mano.remove(c)
                        colocadas += 1
                        coloco_esta = True
                        break

                if not coloco_esta and c.valor != 0:
                    for tipo, grupo in todos_juegos:
                        jokers_en_grupo = [jk for jk in grupo if jk.valor == 0]
                        if jokers_en_grupo:
                            jk_obj = jokers_en_grupo[0]
                            sin_jk = [x for x in grupo if x is not jk_obj] + [c]
                            valido = (
                                self._es_trio_valido(sin_jk)
                                if tipo == "TRIO"
                                else self._es_escala_valida(sin_jk)
                            )
                            if valido:
                                grupo[:] = (
                                    self._ordenar_trio(sin_jk)
                                    if tipo == "TRIO"
                                    else self._ordenar_escala(sin_jk)
                                )
                                bot.mano.remove(c)
                                bot.mano.append(jk_obj)
                                break

            if colocadas > 0 and "bajó" not in detalle:
                detalle += f" y colocó {colocadas} en mesa"

        if not bot.mano:
            bot.ultima_accion = "¡Cortó y ganó la ronda!"
            self._cerrar_ronda(ganador=bot.nombre)
            return True

        _, protegidas = self._evaluar_mano_bot(bot.mano, contrato["trios"], contrato["escalas"])
        no_jokers = [c for c in bot.mano if c.valor != 0] or bot.mano
        descartables = [c for c in no_jokers if id(c) not in protegidas] or no_jokers
        peor = max(descartables, key=lambda c: c.puntos())

        bot.mano.remove(peor)
        self.pozo.append(peor)
        self.sonidos.reproducir("carta")
        bot.ultima_accion = f"{detalle}, botó {peor.texto_valor()}"

        if not bot.mano:
            self._cerrar_ronda(ganador=bot.nombre)
            return True

        if not self.mazo and len(self.pozo) <= 1:
            self._cerrar_ronda(ganador="Empate (sin cartas)")
            return True

        return False

    def _actualizar_turnos_bots(self):
        if self.fase != "TURNO_BOTS" or self.turno_actual == 0:
            return

        ahora = pygame.time.get_ticks()
        if ahora < self.tiempo_proximo_bot:
            return

        bot_actual = self.bots[self.turno_actual - 1]
        termino_ronda = self._ejecutar_turno_un_bot(bot_actual)
        if termino_ronda:
            return

        if self.turno_actual < len(self.bots):
            self.turno_actual += 1
            self.tiempo_proximo_bot = ahora + 480
            siguiente = self.bots[self.turno_actual - 1]
            self.mensaje = f"{bot_actual.nombre} {bot_actual.ultima_accion}. Turno de {siguiente.nombre}..."
        else:
            self.turno_actual = 0
            if not self.mazo and len(self.pozo) > 1:
                self._reciclar_pozo(animar=True)
            else:
                self.fase = "ROBAR"
                self.mensaje = f"{bot_actual.nombre} {bot_actual.ultima_accion}. Tu turno: roba carta."

    def _reciclar_pozo(self, animar=True):
        if len(self.pozo) > 1:
            tope = self.pozo.pop()
            self.mazo = self.pozo[:]
            random.shuffle(self.mazo)
            self.pozo = [tope]
            if animar:
                self._iniciar_animacion_shuffle(
                    duracion=self.DURACION_REBARAJAR_MS,
                    fase_siguiente="ROBAR",
                    mensaje_siguiente="¡Pozo rebarajado en el mazo! Tu turno: roba carta.",
                )
            else:
                self.sonidos.reproducir("shuffle")

    def _verificar_victoria_ronda(self):
        if len(self.mano_jugador) == 0 and len(self.grupos_preparados) == 0:
            self._cerrar_ronda(ganador="Tú")
            return True
        return False

    def _cerrar_ronda(self, ganador):
        self._limpiar_grupos(silencioso=True)
        self._cancelar_arrastre()
        self.turno_actual = 0

        penal_j = sum(c.puntos() for c in self.mano_jugador)
        self.pts_jugador += penal_j
        if penal_j == 0:
            self.sonidos.reproducir("ganar")
            self.flotantes.agregar(
                "¡CORTASTE! (0 pts)",
                self.zona_mano.centerx,
                self.zona_mano.top - 10,
                PALETA["verde_activo"],
            )
        else:
            self.sonidos.reproducir("perder")
            self.flotantes.agregar(
                f"+{penal_j} pts",
                self.zona_mano.centerx,
                self.zona_mano.top - 10,
                PALETA["rojo_carta"],
            )

        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        gap_bots = 12
        ancho_bot = (self.ancho - 36 - gap_bots * 2) // 3
        for i, b in enumerate(self.bots):
            penal_b = sum(c.puntos() for c in b.mano)
            b.puntos += penal_b
            bx_centro = vx + 18 + i * (ancho_bot + gap_bots) + ancho_bot // 2
            if penal_b == 0:
                self.flotantes.agregar("¡CORTÓ! (0 pts)", bx_centro, vy + 78, PALETA["verde_activo"])
            else:
                self.flotantes.agregar(f"+{penal_b} pts", bx_centro, vy + 78, PALETA["rojo_carta"])

        if self.ronda_idx + 1 < len(self.CONTRATOS):
            self.fase = "FIN_RONDA"
            self.mensaje = f"¡{ganador} ganó la ronda! Haz clic en la mesa para pasar a la siguiente ronda."
        else:
            self.fase = "FIN_PARTIDA"
            todos = [("Tú", self.pts_jugador)] + [(b.nombre, b.puntos) for b in self.bots]
            todos.sort(key=lambda x: x[1])
            campeon, pts_min = todos[0]
            self.mensaje = f"Fin del Carioca — Ganador: {campeon} ({pts_min} pts). Clic para jugar de nuevo."

    # =================================================================
    # EVENTOS UNIFICADOS DE ARRASTRAR Y SOLTAR (DRAG & DROP)
    # =================================================================
    def manejar_evento(self, event):
        if not self.activo:
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.cerrar()
                return
            elif event.key == pygame.K_o and self.turno_actual == 0 and self.fase != "BARAJANDO":
                self._ordenar_mano()
                return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self._ajustar_pos_mouse(event.pos)
            self.pos_mouse_actual = pos

            if self.btn_volver_casino.collidepoint(pos):
                self.cerrar()
                return

            if self.fase == "BARAJANDO":
                return

            if self.fase == "FIN_RONDA":
                self.sonidos.reproducir("boton")
                self.ronda_idx += 1
                self.iniciar_ronda()
                return

            if self.fase == "FIN_PARTIDA":
                self.sonidos.reproducir("boton")
                self.iniciar_partida()
                return

            if self.turno_actual != 0:
                if (
                    self.rect_mazo.collidepoint(pos)
                    or self.rect_pozo.collidepoint(pos)
                    or self.zona_mano.collidepoint(pos)
                    or self.zona_mesa.collidepoint(pos)
                ):
                    bot_activo = self.bots[self.turno_actual - 1].nombre
                    self.mensaje = f"Espera tu turno (está jugando {bot_activo})."
                return

            if self.rect_mazo.collidepoint(pos):
                if self.fase != "ROBAR":
                    self.mensaje = "Ya robaste carta en este turno. Bájate o bota 1 carta."
                    return
                self.origen_arrastre = "MAZO"
                self.pos_inicio_arrastre = pos
                self.arrastrando_activo = False
                return

            if self.rect_pozo.collidepoint(pos):
                if self.fase != "ROBAR":
                    self.mensaje = "Ya robaste carta en este turno. Bájate o bota 1 carta."
                    return
                if self.pozo:
                    self.origen_arrastre = "POZO"
                    self.cartas_arrastradas = [self.pozo[-1]]
                    self.pos_inicio_arrastre = pos
                    self.arrastrando_activo = False
                return

            for idx in range(len(self.rects_mano) - 1, -1, -1):
                if self.rects_mano[idx].collidepoint(pos):
                    carta_clic = self.mano_jugador[idx]
                    self.origen_arrastre = "MANO"
                    self.idx_arrastre = idx
                    self.pos_inicio_arrastre = pos
                    self.arrastrando_activo = False
                    if carta_clic.seleccionada:
                        self.cartas_arrastradas = self._cartas_seleccionadas()
                    else:
                        self.cartas_arrastradas = [carta_clic]
                    return

            if self.btn_ordenar.collidepoint(pos):
                self._ordenar_mano()
            elif self.btn_limpiar.collidepoint(pos):
                self._limpiar_grupos()
            elif self.btn_bajarse.collidepoint(pos):
                self._procesar_bajada_o_colocacion(self._cartas_seleccionadas())
            elif self.btn_botar.collidepoint(pos):
                self._procesar_botar_cartas(self._cartas_seleccionadas())

        elif event.type == pygame.MOUSEMOTION:
            pos = self._ajustar_pos_mouse(event.pos)
            self.pos_mouse_actual = pos

            if self.origen_arrastre is not None:
                dx = pos[0] - self.pos_inicio_arrastre[0]
                dy = pos[1] - self.pos_inicio_arrastre[1]
                if abs(dx) > 8 or abs(dy) > 8:
                    self.arrastrando_activo = True

                if (
                    self.origen_arrastre == "MANO"
                    and self.arrastrando_activo
                    and len(self.cartas_arrastradas) == 1
                    and self.zona_mano.inflate(0, 24).collidepoint(pos)
                    and 0 <= self.idx_arrastre < len(self.mano_jugador)
                ):
                    nuevo_idx = min(len(self.mano_jugador) - 1, self._indice_carta_en_x(pos[0]))
                    if nuevo_idx != self.idx_arrastre:
                        carta_movida = self.mano_jugador.pop(self.idx_arrastre)
                        self.mano_jugador.insert(nuevo_idx, carta_movida)
                        self.idx_arrastre = nuevo_idx

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            pos = self._ajustar_pos_mouse(event.pos)
            self.pos_mouse_actual = pos

            if self.origen_arrastre == "MAZO":
                if not self.arrastrando_activo:
                    self._robar_desde_mazo()
                elif self.zona_mano.inflate(20, 30).collidepoint(pos):
                    idx_dest = self._indice_carta_en_x(pos[0])
                    self._robar_desde_mazo(indice_destino=idx_dest)
                else:
                    self.mensaje = "Arrastra la carta del mazo hasta tu mano (o haz clic)."

            elif self.origen_arrastre == "POZO":
                if not self.arrastrando_activo:
                    self._robar_desde_pozo()
                elif self.zona_mano.inflate(20, 30).collidepoint(pos):
                    idx_dest = self._indice_carta_en_x(pos[0])
                    self._robar_desde_pozo(indice_destino=idx_dest)
                else:
                    self.mensaje = "Arrastra la carta del pozo hasta tu mano (o haz clic)."

            elif self.origen_arrastre == "MANO":
                if not self.arrastrando_activo:
                    if 0 <= self.idx_arrastre < len(self.mano_jugador):
                        carta = self.mano_jugador[self.idx_arrastre]
                        carta.seleccionada = not carta.seleccionada
                        self.sonidos.reproducir("boton")
                else:
                    if self.rect_pozo.inflate(22, 22).collidepoint(pos):
                        self._procesar_botar_cartas(list(self.cartas_arrastradas))
                    elif self.zona_mesa.collidepoint(pos):
                        self._procesar_bajada_o_colocacion(list(self.cartas_arrastradas), pos_soltar=pos)

            self._cancelar_arrastre()

    # =================================================================
    # ANIMACIÓN DE BARAJADO RIFFLE + REPARTO EN CASCADA
    # =================================================================
    def _dibujar_animacion_shuffle(self, surface):
        ahora = pygame.time.get_ticks()
        transcurrido = ahora - self.anim_shuffle_inicio
        progreso = min(1.0, transcurrido / max(1, self.anim_shuffle_duracion))

        if progreso >= 1.0:
            self.fase = self.fase_post_shuffle
            self.mensaje = self.mensaje_post_shuffle
            return

        cx, cy = self.zona_mesa.center
        cw, ch = 64, 92

        # Halo dorado pulsante sobre el paño
        aura = pygame.Surface((380, 210), pygame.SRCALPHA)
        alpha_aura = int(55 + 35 * math.sin(progreso * math.pi * 6))
        pygame.draw.ellipse(aura, (255, 211, 42, alpha_aura), aura.get_rect())
        surface.blit(aura, (cx - 190, cy - 105))

        if progreso < 0.65:
            # Fase 1: Riffle Shuffle en arco parabólico + corte final
            p_riffle = progreso / 0.65
            num_cartas = 14
            for i in range(num_cartas):
                lado = -1 if i % 2 == 0 else 1
                retraso = i / num_cartas
                local_t = max(0.0, min(1.0, (p_riffle - retraso * 0.45) / 0.55))

                # Separación inicial -> arco hacia el centro -> apilado
                sep_x = lado * (95 * (1.0 - local_t))
                arco_y = -math.sin(local_t * math.pi) * 44 - (i * 1.4)
                angulo = lado * (18.0 * (1.0 - local_t))

                carta_surf = pygame.Surface((cw, ch), pygame.SRCALPHA)
                dibujar_carta_poker(carta_surf, pygame.Rect(0, 0, cw, ch), boca_abajo=True, resaltada=(i == num_cartas - 1))
                rotada = pygame.transform.rotate(carta_surf, angulo)
                rect_rot = rotada.get_rect(center=(int(cx + sep_x), int(cy + arco_y)))
                surface.blit(rotada, rect_rot)
        else:
            # Fase 2: Mazo central + cartas volando hacia los jugadores
            p_deal = (progreso - 0.65) / 0.35
            dibujar_carta_poker(surface, pygame.Rect(cx - cw // 2, cy - ch // 2, cw, ch), boca_abajo=True, resaltada=True)

            vx, vy = self.rect_ventana.x, self.rect_ventana.y
            destinos = [
                (self.zona_mano.centerx, self.zona_mano.centery),
                (vx + 180, vy + 114),
                (vx + self.ancho // 2, vy + 114),
                (vx + self.ancho - 180, vy + 114),
            ]
            total_vuelos = 8
            paso_tick = int(p_deal * total_vuelos)
            if paso_tick > self._ultimo_tick_reparto and paso_tick < total_vuelos:
                self._ultimo_tick_reparto = paso_tick
                self.sonidos.reproducir("carta")

            for k in range(total_vuelos):
                t_ini = k / total_vuelos
                if p_deal < t_ini:
                    continue
                lt = min(1.0, (p_deal - t_ini) * 3.2)
                ease = 1.0 - (1.0 - lt) ** 3
                dx, dy = destinos[k % len(destinos)]
                px = int(cx + (dx - cx) * ease)
                py = int(cy + (dy - cy) * ease - math.sin(lt * math.pi) * 28)

                carta_surf = pygame.Surface((52, 74), pygame.SRCALPHA)
                dibujar_carta_poker(carta_surf, pygame.Rect(0, 0, 52, 74), boca_abajo=True, resaltada=True)
                rotada = pygame.transform.rotate(carta_surf, (1.0 - ease) * 35 * (-1 if k % 2 else 1))
                surface.blit(rotada, rotada.get_rect(center=(px, py)))

        # Cartel estilizado de barajado
        badge = pygame.Rect(cx - 145, cy + 56, 290, 30)
        pygame.draw.rect(surface, PALETA["panel_oscuro"], badge, border_radius=8)
        pygame.draw.rect(surface, PALETA["dorado"], badge, 2, border_radius=8)
        txt_b = self.font_chica.render("BARAJANDO Y REPARTIENDO...", True, PALETA["dorado"])
        surface.blit(txt_b, txt_b.get_rect(center=badge.center))

    # =================================================================
    # DIBUJO DE INTERFAZ UNIFICADA CON RASPYPOKER
    # =================================================================
    def _dibujar_carta(self, surface, carta, rect, boca_abajo=False, resaltada=False, compacta=False, atenuada=False):
        if boca_abajo:
            dibujar_carta_poker(surface, rect, boca_abajo=True, resaltada=resaltada)
            return

        dibujar_carta_poker(
            surface,
            rect,
            texto_valor=carta.texto_valor(),
            pinta=carta.pinta,
            boca_abajo=False,
            resaltada=(carta.seleccionada or resaltada),
            compacta=compacta,
            atenuada=atenuada,
        )

    def _dibujar_pila_vertical(self, surface, etiqueta, tipo, grupo, x, y, ancho_carta=58, alto_carta=82, paso_y=23):
        alto_total = 17 + alto_carta + max(0, len(grupo) - 1) * paso_y
        rect_total = pygame.Rect(x, y, ancho_carta, alto_total)

        hover_colocar = (
            self.turno_actual == 0
            and self.jugador_bajado
            and self.fase == "BOTAR"
            and rect_total.inflate(8, 8).collidepoint(self.pos_mouse_actual)
            and (
                (self.origen_arrastre == "MANO" and self.arrastrando_activo and len(self.cartas_arrastradas) == 1)
                or (not self.arrastrando_activo and len(self._cartas_seleccionadas()) == 1)
            )
        )
        if hover_colocar:
            pygame.draw.rect(surface, PALETA["verde_activo"], rect_total.inflate(6, 6), 2, border_radius=8)

        lbl = self.font_mini.render(
            etiqueta,
            True,
            PALETA["verde_activo"] if hover_colocar else PALETA["dorado"],
        )
        surface.blit(lbl, (x, y))

        inicio_y = y + 17
        for idx, carta in enumerate(grupo):
            r_carta = pygame.Rect(x, inicio_y + idx * paso_y, ancho_carta, alto_carta)
            es_ultima = (idx == len(grupo) - 1)
            self._dibujar_carta(surface, carta, r_carta, compacta=not es_ultima)

        self.rects_grupos_mesa.append((rect_total, tipo, grupo))

    def draw(self, surface):
        if not self.activo:
            return

        if self.fase != "BARAJANDO":
            self._actualizar_turnos_bots()

        # Fondo oscuro translúcido exterior + Paño principal #073b1a con borde #ffd32a
        sombra = pygame.Surface((self.ancho_pantalla, self.alto_pantalla), pygame.SRCALPHA)
        sombra.fill((0, 0, 0, 165))
        surface.blit(sombra, (0, 0))

        pygame.draw.rect(surface, PALETA["fondo_pano"], self.rect_ventana, border_radius=12)
        pygame.draw.rect(surface, PALETA["dorado"], self.rect_ventana, 3, border_radius=12)

        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        contrato = self.CONTRATOS[self.ronda_idx]["nombre"]

        # Barra superior estilo HUD de RaspyPoker (#1e272e)
        barra_top = pygame.Rect(vx + 18, vy + 12, self.ancho - 246, 36)
        pygame.draw.rect(surface, PALETA["panel_oscuro"], barra_top, border_radius=8)
        pygame.draw.rect(surface, PALETA["dorado_suave"], barra_top, 1, border_radius=8)

        titulo = self.font_texto.render(f"CARIOCA — {contrato}", True, PALETA["dorado"])
        surface.blit(titulo, (barra_top.x + 12, barra_top.centery - titulo.get_height() // 2))

        resumen_bots = " | ".join(f"{b.nombre}: {b.puntos}" for b in self.bots)
        marcador = self.font_chica.render(
            f"Puntos: Tú {self.pts_jugador} | {resumen_bots}",
            True,
            PALETA["verde_activo"],
        )
        surface.blit(
            marcador,
            (barra_top.right - marcador.get_width() - 12, barra_top.centery - marcador.get_height() // 2),
        )

        dibujar_boton_casino(
            surface,
            self.btn_volver_casino,
            "Volver al Casino [ESC]",
            self.font_btn,
            self.pos_mouse_actual,
            estilo="rojo",
            activo=True,
        )

        # --- PANELES DE LOS 3 BOTS (ARRIBA, estilo QGroupBox) ---
        panel_y = vy + 64
        panel_h = 100
        gap_bots = 12
        ancho_bot = (self.ancho - 36 - gap_bots * 2) // 3

        for i, bot in enumerate(self.bots):
            bx = vx + 18 + i * (ancho_bot + gap_bots)
            rect_bot = pygame.Rect(bx, panel_y, ancho_bot, panel_h)
            es_su_turno = (self.turno_actual == bot.idx and self.fase != "BARAJANDO")

            estado_tag = "BAJADO" if bot.bajado else f"{len(bot.mano)} cartas"
            dibujar_marco_grupo(
                surface,
                rect_bot,
                f"{bot.nombre} ({estado_tag})",
                self.font_chica,
                activo=es_su_turno,
            )

            if self.fase != "BARAJANDO":
                esp_mini = min(18, (ancho_bot - 48) // max(1, len(bot.mano)))
                for c_idx in range(len(bot.mano)):
                    r_mini = pygame.Rect(bx + 12 + c_idx * esp_mini, panel_y + 18, 32, 46)
                    self._dibujar_carta(surface, None, r_mini, boca_abajo=True)

            color_acc = PALETA["cian_info"] if es_su_turno else PALETA["texto_sec"]
            lbl_acc = self.font_mini.render(bot.ultima_accion, True, color_acc)
            surface.blit(lbl_acc, (bx + 12, panel_y + 74))

        # --- MAZO Y POZO (IZQUIERDA) ---
        es_turno_robar = (self.turno_actual == 0 and self.fase == "ROBAR")
        self._dibujar_carta(surface, None, self.rect_mazo, boca_abajo=True, resaltada=es_turno_robar)
        lbl_mazo = self.font_chica.render(
            f"MAZO ({len(self.mazo)})",
            True,
            PALETA["verde_activo"] if es_turno_robar else PALETA["dorado"],
        )
        surface.blit(lbl_mazo, lbl_mazo.get_rect(centerx=self.rect_mazo.centerx, top=self.rect_mazo.bottom + 6))

        arrastrando_al_pozo = (
            self.origen_arrastre == "MANO"
            and self.arrastrando_activo
            and self.rect_pozo.inflate(22, 22).collidepoint(self.pos_mouse_actual)
        )
        if self.pozo and self.fase != "BARAJANDO":
            self._dibujar_carta(surface, self.pozo[-1], self.rect_pozo, resaltada=(es_turno_robar or arrastrando_al_pozo))
        else:
            dibujar_carta_poker(surface, self.rect_pozo, vacia=True)

        if arrastrando_al_pozo:
            puede_soltar_pozo = (self.turno_actual == 0 and self.fase == "BOTAR" and len(self.cartas_arrastradas) == 1)
            color_borde_pozo = PALETA["verde_activo"] if puede_soltar_pozo else PALETA["rojo_carta"]
            pygame.draw.rect(surface, color_borde_pozo, self.rect_pozo.inflate(8, 8), 3, border_radius=8)

        lbl_pozo = self.font_chica.render(
            "POZO (Botar)",
            True,
            PALETA["verde_activo"] if (es_turno_robar or arrastrando_al_pozo) else PALETA["dorado"],
        )
        surface.blit(lbl_pozo, lbl_pozo.get_rect(centerx=self.rect_pozo.centerx, top=self.rect_pozo.bottom + 6))

        # --- MESA CENTRAL (ZONA DE BAJADA Y PILAS VERTICALES) ---
        arrastrando_a_mesa = (
            self.origen_arrastre == "MANO"
            and self.arrastrando_activo
            and self.zona_mesa.collidepoint(self.pos_mouse_actual)
        )
        dibujar_marco_grupo(
            surface,
            self.zona_mesa,
            "Paño Central — Arrastra tus cartas aquí para bajarte o colocar",
            self.font_chica,
            activo=(arrastrando_a_mesa or self.fase == "BARAJANDO"),
        )

        pilas_a_dibujar = []
        grupos_jug = self.mesa_jugador if self.jugador_bajado else self.grupos_preparados
        for tipo, grupo in grupos_jug:
            etq = f"Tú ({'Trío' if tipo == 'TRIO' else 'Esc.'})" if self.jugador_bajado else "Prep."
            pilas_a_dibujar.append((etq, tipo, grupo))

        for bot in self.bots:
            for tipo, grupo in bot.mesa:
                pilas_a_dibujar.append((bot.nombre, tipo, grupo))

        self.rects_grupos_mesa = []
        if pilas_a_dibujar:
            ancho_col = min(64, max(48, (self.zona_mesa.width - 24) // max(1, len(pilas_a_dibujar)) - 8))
            alto_c = 82
            max_cartas = max(len(g) for _, _, g in pilas_a_dibujar)
            espacio_v = self.zona_mesa.height - 28 - alto_c - 18
            paso_v = min(23, max(15, espacio_v // max(1, max_cartas - 1))) if max_cartas > 1 else 23

            px = self.zona_mesa.x + 12
            py = self.zona_mesa.y + 18
            for etq, tipo, grupo in pilas_a_dibujar:
                self._dibujar_pila_vertical(
                    surface,
                    etq,
                    tipo,
                    grupo,
                    px,
                    py,
                    ancho_carta=ancho_col,
                    alto_carta=alto_c,
                    paso_y=paso_v,
                )
                px += ancho_col + 8
        elif self.fase != "BARAJANDO":
            vacio_txt = self.font_texto.render(
                "Arrastra aquí tu trío/escala (o todo tu contrato junto) para bajarte.",
                True,
                PALETA["verde_activo"] if arrastrando_a_mesa else PALETA["texto_sec"],
            )
            surface.blit(vacio_txt, vacio_txt.get_rect(center=self.zona_mesa.center))

        # --- BARRA DE MENSAJES ---
        barra_msg = pygame.Rect(vx + 18, self.btn_ordenar.top - 34, self.ancho - 36, 28)
        pygame.draw.rect(surface, PALETA["panel_oscuro"], barra_msg, border_radius=6)
        pygame.draw.rect(surface, PALETA["dorado_suave"], barra_msg, 1, border_radius=6)
        txt_msg = self.font_chica.render(self.mensaje, True, PALETA["blanco"])
        surface.blit(txt_msg, (barra_msg.x + 12, barra_msg.centery - txt_msg.get_height() // 2))

        # --- BOTONES DE ACCIÓN ---
        es_mi_turno = (self.turno_actual == 0 and self.fase != "BARAJANDO")
        sel_count = len(self._cartas_seleccionadas())
        puede_botar = (es_mi_turno and self.fase == "BOTAR" and sel_count == 1)
        puede_bajarse = (es_mi_turno and self.fase == "BOTAR" and not self.jugador_bajado and (len(self.grupos_preparados) > 0 or sel_count >= 6))

        dibujar_boton_casino(
            surface, self.btn_ordenar, "Ordenar Mano [O]", self.font_btn, self.pos_mouse_actual,
            estilo="normal", activo=es_mi_turno,
        )
        dibujar_boton_casino(
            surface, self.btn_limpiar, "Desarmar / Limpiar", self.font_btn, self.pos_mouse_actual,
            estilo="normal", activo=es_mi_turno and (len(self.grupos_preparados) > 0 or sel_count > 0),
        )
        dibujar_boton_casino(
            surface, self.btn_bajarse, "¡Bajarse Ahora!", self.font_btn, self.pos_mouse_actual,
            estilo="verde", activo=puede_bajarse,
        )
        dibujar_boton_casino(
            surface, self.btn_botar, "Botar Seleccionada", self.font_btn, self.pos_mouse_actual,
            estilo="rojo", activo=puede_botar,
        )

        # --- ZONA DE LA MANO DEL JUGADOR ---
        arrastrando_robar = (self.origen_arrastre in ("MAZO", "POZO") and self.arrastrando_activo)
        dibujar_marco_grupo(
            surface,
            self.zona_mano,
            "Tu Mano (Asiento 0)",
            self.font_chica,
            activo=(es_mi_turno or arrastrando_robar),
        )

        self.rects_mano = []
        n = len(self.mano_jugador)
        ids_volando = (
            {id(c) for c in self.cartas_arrastradas}
            if (self.origen_arrastre == "MANO" and self.arrastrando_activo and not self.zona_mano.inflate(0, 24).collidepoint(self.pos_mouse_actual))
            else set()
        )

        if n > 0 and self.fase != "BARAJANDO":
            espacio = min(64, (self.ancho - 100) // max(1, n))
            inicio_x = vx + 26
            base_y = self.zona_mano.y + 22

            for i, carta in enumerate(self.mano_jugador):
                offset_sel = -15 if carta.seleccionada else 0
                r_carta = pygame.Rect(inicio_x + i * espacio, base_y + offset_sel, 70, 100)
                self.rects_mano.append(r_carta)

                if (
                    self.origen_arrastre == "MANO"
                    and self.arrastrando_activo
                    and len(self.cartas_arrastradas) == 1
                    and i == self.idx_arrastre
                    and self.zona_mano.inflate(0, 24).collidepoint(self.pos_mouse_actual)
                ):
                    r_drag_mano = pygame.Rect(self.pos_mouse_actual[0] - 35, base_y - 22, 70, 100)
                    self._dibujar_carta(surface, carta, r_drag_mano, resaltada=True)
                else:
                    self._dibujar_carta(surface, carta, r_carta, atenuada=(id(carta) in ids_volando))

        # --- CARTAS FLOTANDO CON EL CURSOR AL ARRASTRAR ---
        if self.arrastrando_activo:
            mx, my = self.pos_mouse_actual
            if self.origen_arrastre == "MAZO":
                r_flot = pygame.Rect(mx - 35, my - 50, 70, 100)
                self._dibujar_carta(surface, None, r_flot, boca_abajo=True, resaltada=True)
            elif self.origen_arrastre == "POZO" and self.cartas_arrastradas:
                r_flot = pygame.Rect(mx - 35, my - 50, 70, 100)
                self._dibujar_carta(surface, self.cartas_arrastradas[0], r_flot, resaltada=True)
            elif self.origen_arrastre == "MANO" and ids_volando:
                total = len(self.cartas_arrastradas)
                ancho_abanico = 70 + (total - 1) * 26
                start_x = mx - ancho_abanico // 2
                for k, c_vol in enumerate(self.cartas_arrastradas):
                    r_flot = pygame.Rect(start_x + k * 26, my - 50, 70, 100)
                    self._dibujar_carta(surface, c_vol, r_flot, resaltada=True)

        # --- ANIMACIÓN DE BARAJADO SOBRE EL PAÑO ---
        if self.fase == "BARAJANDO":
            self._dibujar_animacion_shuffle(surface)

        ayuda = self.font_mini.render(
            "Arrastra del Mazo/Pozo a tu mano | Selecciona cartas y arrástralas juntas a la Mesa para bajarte | Arrastra 1 al Pozo para botar",
            True,
            PALETA["texto_sec"],
        )
        surface.blit(ayuda, (vx + 20, vy + self.alto - 20))

        # --- TEXTOS FLOTANTES ---
        self.flotantes.draw(surface)


def iniciar_carioca(ventana):
    """Abre el Carioca en ventana ampliada y restaura el tamaño original al volver al casino."""
    reloj = pygame.time.Clock()
    w_orig, h_orig = ventana.get_size()

    w_juego = max(w_orig, 1100)
    h_juego = max(h_orig, 740)
    redimensionada = (w_juego != w_orig or h_juego != h_orig)

    if redimensionada:
        ventana = pygame.display.set_mode((w_juego, h_juego))

    carioca = MinijuegoCarioca(w_juego, h_juego)
    carioca.abrir()

    try:
        corriendo = True
        while corriendo and carioca.activo:
            reloj.tick(60)
            ventana.fill(PALETA["fondo_pano"])
            carioca.draw(ventana)
            pygame.display.update()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    corriendo = False
                    pygame.event.post(pygame.event.Event(pygame.QUIT))
                else:
                    carioca.manejar_evento(event)
    finally:
        if redimensionada and pygame.display.get_surface():
            pygame.display.set_mode((w_orig, h_orig))

    pts_bots_min = min(b.puntos for b in carioca.bots)
    if carioca.pts_jugador < pts_bots_min:
        return "ganaste"
    elif carioca.pts_jugador > pts_bots_min:
        return "perdiste"
    return "salio"


if __name__ == "__main__":
    pygame.init()
    pantalla = pygame.display.set_mode((1100, 740))
    pygame.display.set_caption("Juego de Carioca - 4 Jugadores")
    reloj = pygame.time.Clock()

    carioca = MinijuegoCarioca(1100, 740)
    carioca.abrir()

    ejecutando = True
    try:
        while ejecutando:
            reloj.tick(60)
            pantalla.fill(PALETA["fondo_pano"])

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    ejecutando = False
                carioca.manejar_evento(event)

            if not carioca.activo:
                ejecutando = False

            carioca.draw(pantalla)
            pygame.display.update()
    finally:
        pygame.quit()