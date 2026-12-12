import math
import os
import random
import pygame

try:
    from src.estilo_casino import (
        PALETA,
        GestorTextosFlotantes,
        dibujar_marco_grupo,
        dibujar_boton_casino,
        obtener_sprite_dorso,
        obtener_sprite_carta_vacia,
    )
except ImportError:
    from estilo_casino import (
        PALETA,
        GestorTextosFlotantes,
        dibujar_marco_grupo,
        dibujar_boton_casino,
        obtener_sprite_dorso,
        obtener_sprite_carta_vacia,
    )


class CartaTruco:
    PALOS = ("espadas", "bastos", "oros", "copas")
    VALORES_VALIDOS = (1, 2, 3, 4, 5, 6, 7, 10, 11, 12)

    # Jerarquía oficial del Truco (mayor número = gana)
    JERARQUIA = {
        (1, "espadas"): 14,
        (1, "bastos"): 13,
        (7, "espadas"): 12,
        (7, "oros"): 11,
        (3, "espadas"): 10, (3, "bastos"): 10, (3, "oros"): 10, (3, "copas"): 10,
        (2, "espadas"): 9,  (2, "bastos"): 9,  (2, "oros"): 9,  (2, "copas"): 9,
        (1, "oros"): 8,     (1, "copas"): 8,
        (12, "espadas"): 7, (12, "bastos"): 7, (12, "oros"): 7, (12, "copas"): 7,
        (11, "espadas"): 6, (11, "bastos"): 6, (11, "oros"): 6, (11, "copas"): 6,
        (10, "espadas"): 5, (10, "bastos"): 5, (10, "oros"): 5, (10, "copas"): 5,
        (7, "bastos"): 4,   (7, "copas"): 4,
        (6, "espadas"): 3,  (6, "bastos"): 3,  (6, "oros"): 3,  (6, "copas"): 3,
        (5, "espadas"): 2,  (5, "bastos"): 2,  (5, "oros"): 2,  (5, "copas"): 2,
        (4, "espadas"): 1,  (4, "bastos"): 1,  (4, "oros"): 1,  (4, "copas"): 1,
    }

    def __init__(self, valor, palo):
        self.valor = valor
        self.palo = palo
        self.nombre_archivo = f"{valor:02d}-{palo}.png"
        self.poder = self.JERARQUIA[(valor, palo)]
        self.puntos_envido = 0 if valor >= 10 else valor

    def __repr__(self):
        return f"{self.valor} de {self.palo}"


class MinijuegoTruco:
    def __init__(
        self,
        ancho_pantalla=800,
        alto_pantalla=600,
        carpeta_cartas=None,
        puntos_objetivo=15,
        volumen_sfx=0.85,
    ):
        self.activo = False
        self.ancho_pantalla = ancho_pantalla
        self.alto_pantalla = alto_pantalla
        self.puntos_objetivo = puntos_objetivo
        self.con_flor = True
        self.volumen_sfx = max(0.0, min(1.0, float(volumen_sfx)))
        self.flotantes = GestorTextosFlotantes()

        # Ventana centrada sobre el juego principal (800x600)
        self.ancho = 760
        self.alto = 560
        self.rect_ventana = pygame.Rect(
            (self.ancho_pantalla - self.ancho) // 2,
            (self.alto_pantalla - self.alto) // 2,
            self.ancho,
            self.alto,
        )

        # Tipografías unificadas con RaspyPoker (Arial Bold)
        self.font_titulo = pygame.font.SysFont("Arial", 21, bold=True)
        self.font_sub = pygame.font.SysFont("Arial", 13, bold=True)
        self.font_texto = pygame.font.SysFont("Arial", 14, bold=True)
        self.font_btn = pygame.font.SysFont("Arial", 13, bold=True)
        self.font_globo = pygame.font.SysFont("Arial", 15, bold=True)
        self.font_carta_fb = pygame.font.SysFont("Arial", 18, bold=True)

        # Cargar sprites PNG de las cartas desde assets/cartas_españolas (SIN MODIFICAR)
        self.sprites_mano = {}    # (valor, palo) -> Surface 82x122
        self.sprites_mesa = {}    # (valor, palo) -> Surface 66x98
        self.pngs_cargados = self._cargar_sprites_cartas(carpeta_cartas)

        # Cargar efectos de sonido de cartas (jugar, repartir, barajar)
        self.sonidos = self._cargar_sonidos()

        # Áreas de interacción
        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        self.btn_cerrar = pygame.Rect(vx + self.ancho - 40, vy + 14, 28, 28)
        self.rects_mano_jugador = []
        self.botones_activos = []  # Lista de tuplas (pygame.Rect, etiqueta, accion_id, estilo_boton)
        self.carta_hover_idx = -1

        # Estados de animación (lanzamiento de carta y shuffle/reparto visual)
        self.anim_carta = None
        self.anim_shuffle = None
        self.bot_pensando_hasta = 0

        self.preparar_nueva_partida()

    # --- CARGA DE SONIDOS DE CARTAS ---
    def _cargar_sonidos(self):
        sonidos = {"jugar": None, "repartir": None, "barajar": None}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except Exception as e:
            print(f"[AVISO] No se pudo inicializar pygame.mixer para Truco: {e}")
            return sonidos

        dir_script = os.path.dirname(os.path.abspath(__file__))
        dir_padre = os.path.dirname(dir_script)

        carpetas = [
            os.path.join("assets", "sonidos"),
            os.path.join(dir_padre, "assets", "sonidos"),
            os.path.join(dir_script, "assets", "sonidos"),
            "sonidos",
            ".",
        ]

        alias = {
            "jugar": ("carta_jugar", "jugar_carta", "tirar_carta", "cardPlace", "place", "slap"),
            "repartir": ("carta_repartir", "repartir_carta", "sacar_carta", "deslizar", "cardSlide", "cardTake", "slide"),
            "barajar": ("carta_barajar", "barajar", "revolver", "shuffle", "cardFan", "riffle"),
        }
        extensiones = (".wav", ".ogg", ".mp3")

        for clave, nombres in alias.items():
            encontrado = None
            for carpeta in carpetas:
                if not os.path.isdir(carpeta):
                    continue
                for base in nombres:
                    for ext in extensiones:
                        ruta = os.path.join(carpeta, base + ext)
                        if os.path.exists(ruta):
                            encontrado = ruta
                            break
                    if encontrado:
                        break
                if encontrado:
                    break

            if encontrado:
                try:
                    sonidos[clave] = pygame.mixer.Sound(encontrado)
                    print(f"[OK] Sonido Truco '{clave}' cargado: {encontrado}")
                except Exception as e:
                    print(f"[AVISO] Error cargando '{encontrado}': {e}")
            else:
                print(f"[AVISO] Falta audio '{clave}' -> coloca 'carta_{clave}.wav' en assets/sonidos/")

        return sonidos

    def set_volumen(self, volumen_sfx):
        self.volumen_sfx = max(0.0, min(1.0, float(volumen_sfx)))

    def _reproducir_sonido(self, clave, escala_vol=1.0, jitter=0.08):
        snd = self.sonidos.get(clave)
        if snd is None or self.volumen_sfx <= 0.0:
            return
        try:
            variacion = random.uniform(1.0 - jitter, 1.0 + jitter) if jitter > 0 else 1.0
            vol = max(0.0, min(1.0, self.volumen_sfx * escala_vol * variacion))
            snd.set_volume(vol)
            snd.play()
        except Exception:
            pass

    # --- CARGA AUTOMÁTICA DE LOS PNG EN assets/cartas_españolas ---
    def _buscar_archivo_carta(self, carpeta, valor, palo):
        """Busca el PNG soportando 01-espadas.png, 1-espadas.png, 01_espadas.png, etc."""
        posibles_nombres = [
            f"{valor:02d}-{palo}.png",
            f"{valor}-{palo}.png",
            f"{valor:02d}_{palo}.png",
            f"{valor}_{palo}.png",
        ]
        for nombre in posibles_nombres:
            ruta = os.path.join(carpeta, nombre)
            if os.path.exists(ruta):
                return ruta
        return None

    def _cargar_sprites_cartas(self, carpeta_usuario):
        dir_script = os.path.dirname(os.path.abspath(__file__))
        dir_padre = os.path.dirname(dir_script)

        candidatas = []
        if carpeta_usuario:
            candidatas.append(carpeta_usuario)
            candidatas.append(os.path.join(dir_script, carpeta_usuario))
            candidatas.append(os.path.join(dir_padre, carpeta_usuario))

        candidatas.extend([
            os.path.join("assets", "cartas_españolas"),
            os.path.join(dir_padre, "assets", "cartas_españolas"),
            os.path.join(dir_script, "assets", "cartas_españolas"),
            os.path.join("assets", "cartas"),
            "cartas_españolas",
            "cartas",
        ])

        carpeta_encontrada = None
        for carpeta in candidatas:
            if os.path.isdir(carpeta) and self._buscar_archivo_carta(carpeta, 1, "espadas"):
                carpeta_encontrada = carpeta
                break

        if not carpeta_encontrada:
            print("[AVISO] No se encontró la carpeta 'assets/cartas_españolas' con los PNG. Usando cartas vectoriales de respaldo.")
            return False

        cargadas = 0
        for palo in CartaTruco.PALOS:
            for valor in CartaTruco.VALORES_VALIDOS:
                ruta = self._buscar_archivo_carta(carpeta_encontrada, valor, palo)
                if ruta:
                    img = pygame.image.load(ruta).convert_alpha()
                    self.sprites_mano[(valor, palo)] = pygame.transform.smoothscale(img, (82, 122))
                    self.sprites_mesa[(valor, palo)] = pygame.transform.smoothscale(img, (66, 98))
                    cargadas += 1

        print(f"[OK] Cartas cargadas desde '{carpeta_encontrada}': {cargadas}/40")
        return cargadas == 40

    # --- CONTROL DE VENTANA Y SELECCIÓN DE MODALIDAD ---
    def preparar_nueva_partida(self):
        """Muestra la pregunta de jugar Con Flor o Sin Flor antes de repartir."""
        self.pts_jugador = 0
        self.pts_bot = 0
        self.fase = "SELECCION_FLOR"
        self.mensaje = "Elegí si querés jugar CON FLOR o SIN FLOR."
        self.anim_carta = None
        self.anim_shuffle = None
        self.globo_jugador = ""
        self.globo_bot = ""
        self._reconstruir_botones()

    def abrir(self):
        self.activo = True
        if self.fase == "FIN_PARTIDA":
            self.preparar_nueva_partida()

    def cerrar(self):
        self.activo = False

    def iniciar_partida(self, con_flor=None):
        if con_flor is not None:
            self.con_flor = con_flor
        self.pts_jugador = 0
        self.pts_bot = 0
        self.mano_es = random.choice(["jugador", "bot"])
        self.iniciar_mano()

    def iniciar_mano(self):
        baraja = [
            CartaTruco(v, p)
            for p in CartaTruco.PALOS
            for v in CartaTruco.VALORES_VALIDOS
        ]
        random.shuffle(baraja)

        self._mano_jugador_objetivo = [baraja.pop() for _ in range(3)]
        self._mano_bot_objetivo = [baraja.pop() for _ in range(3)]

        # Se llenan progresivamente durante la animación de reparto
        self.mano_jugador = []
        self.mano_bot = []

        # Historial de las 3 bazas: cada item es {"jugador": Carta|None, "bot": Carta|None, "ganador": str|None}
        self.bazas = [{"jugador": None, "bot": None, "ganador": None} for _ in range(3)]
        self.baza_actual = 0

        # Estados de Flor
        self.flor_resuelta = False
        self.flor_cantada = []           # Ej: ["FLOR", "CONTRAFLOR"]
        self.flor_cantor_actual = None   # Quien lanzó el último desafío de Flor
        self.truco_pendiente_por_flor = False

        # Estados de Envido
        self.envido_disponible = True
        self.envido_cantado = []         # Ej: ["ENVIDO", "REAL ENVIDO"]
        self.envido_cantor_actual = None # Quien lanzó el último desafío de envido

        # Estados de Truco
        self.nivel_truco = 0             # 0=Nada, 1=Truco(2), 2=Retruco(3), 3=Vale4(4)
        self.dueno_truco = None          # Quien tiene la iniciativa para subir ("jugador"|"bot"|None)
        self.truco_pendiente_por_envido = False

        # Globos de diálogo en mesa
        self.globo_jugador = ""
        self.globo_bot = ""
        self.globo_expira = 0

        # Inicia el barajado visual + reparto animado
        self.turno_pendiente = self.mano_es
        self.fase = "BARAJANDO"
        self.mensaje = "Mezclando y repartiendo las cartas..."
        self._iniciar_animacion_shuffle()
        self._reconstruir_botones()

    # --- ANIMACIÓN VISUAL DE SHUFFLE Y REPARTO ---
    def _iniciar_animacion_shuffle(self):
        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        cx = vx + self.ancho // 2
        cy = vy + 244

        # 18 cartas intercaladas en cascada (riffle shuffle)
        riffle_cards = []
        num_riffle = 18
        for i in range(num_riffle):
            lado = -1 if i % 2 == 0 else 1
            riffle_cards.append({
                "lado": lado,
                "t_inicio": 260 + i * 38,
                "dur": 170,
                "rot_ini": lado * random.uniform(11.0, 17.0),
                "rot_fin": random.uniform(-3.5, 3.5),
                "altura_arco": random.uniform(22.0, 34.0),
            })

        # 6 cartas de reparto alternando Crupier y Jugador
        paquetes_reparto = []
        dest_bot = [(vx + 40 + i * 44, vy + 94) for i in range(3)]
        total_w_j = 2 * 98 + 82
        inicio_x_j = vx + (self.ancho - total_w_j) // 2
        dest_jug = [(inicio_x_j + i * 98, vy + 418) for i in range(3)]

        orden_reparto = [
            ("bot", 0, dest_bot[0]),
            ("jugador", 0, dest_jug[0]),
            ("bot", 1, dest_bot[1]),
            ("jugador", 1, dest_jug[1]),
            ("bot", 2, dest_bot[2]),
            ("jugador", 2, dest_jug[2]),
        ]
        for idx_p, (destinatario, idx_carta, pos_fin) in enumerate(orden_reparto):
            paquetes_reparto.append({
                "quien": destinatario,
                "idx": idx_carta,
                "t_inicio": 1220 + idx_p * 115,
                "dur": 185,
                "inicio": (cx - 33, cy - 49),
                "destino": pos_fin,
                "sonido_disparado": False,
                "entregada": False,
            })

        self.anim_shuffle = {
            "t0": pygame.time.get_ticks(),
            "centro": (cx, cy),
            "sonido_shuffle_disparado": False,
            "riffle_cards": riffle_cards,
            "reparto": paquetes_reparto,
            "dur_total": 2030,
        }

    def _finalizar_animacion_shuffle(self):
        self.anim_shuffle = None
        self.mano_jugador = list(self._mano_jugador_objetivo)
        self.mano_bot = list(self._mano_bot_objetivo)
        self.turno_pendiente = self.mano_es

        if self.mano_es == "jugador":
            self.fase = "JUGADOR_TURNO"
            if self.con_flor and self._tiene_flor(self.mano_jugador):
                self.mensaje = "¡Tenés FLOR! Podés cantarla o jugar una carta."
            else:
                self.mensaje = "Sos mano: jugá una carta o cantá Envido / Truco."
        else:
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 700
            self.mensaje = "El Crupier es mano y está evaluando su jugada..."

        self._reconstruir_botones()

    def _actualizar_y_dibujar_shuffle(self, surface):
        if self.fase != "BARAJANDO" or not self.anim_shuffle:
            return

        ahora = pygame.time.get_ticks()
        elapsed = ahora - self.anim_shuffle["t0"]
        if elapsed >= self.anim_shuffle["dur_total"]:
            self._finalizar_animacion_shuffle()
            return

        cx, cy = self.anim_shuffle["centro"]
        w_card, h_card = 66, 98
        dorso_base = obtener_sprite_dorso(w_card, h_card)

        # Dispara el audio de barajado al comenzar la cascada riffle
        if elapsed >= 250 and not self.anim_shuffle["sonido_shuffle_disparado"]:
            self.anim_shuffle["sonido_shuffle_disparado"] = True
            self._reproducir_sonido("barajar", escala_vol=0.95, jitter=0.04)

        def _blit_carta_rotada(surf_carta, x_centro, y_centro, angulo, escala=1.0):
            sombra = pygame.Surface((int(w_card * escala), int(h_card * escala)), pygame.SRCALPHA)
            pygame.draw.rect(sombra, (0, 0, 0, 95), sombra.get_rect(), border_radius=7)
            sombra_rot = pygame.transform.rotozoom(sombra, angulo, 1.0)
            r_som = sombra_rot.get_rect(center=(int(x_centro + 4), int(y_centro + 5)))
            surface.blit(sombra_rot, r_som.topleft)

            rot = pygame.transform.rotozoom(surf_carta, angulo, escala)
            r_c = rot.get_rect(center=(int(x_centro), int(y_centro)))
            surface.blit(rot, r_c.topleft)

        # --- ETAPA 1 & 2: Corte en dos mitades + Riffle Shuffle ---
        if elapsed < 1040:
            if elapsed < 260:
                p_corte = elapsed / 260.0
                ease_c = 1.0 - (1.0 - p_corte) ** 3
                sep = 74.0 * ease_c
                ang_mitad = 11.0 * ease_c
            else:
                sep = 74.0
                ang_mitad = 11.0

            # Cuántas cartas ya cayeron al mazo central
            caidas = sum(1 for c in self.anim_shuffle["riffle_cards"] if elapsed >= c["t_inicio"] + c["dur"])
            restantes_lado = max(1, 9 - caidas // 2)

            # Mitad izquierda y mitad derecha
            for k in range(restantes_lado):
                off_pila = k * 1.6
                _blit_carta_rotada(dorso_base, cx - sep - off_pila, cy - off_pila, ang_mitad)
                _blit_carta_rotada(dorso_base, cx + sep + off_pila, cy - off_pila, -ang_mitad)

            # Pila central que se va formando con las cartas entrelazadas
            for k in range(min(caidas, 14)):
                off_c = k * 1.1
                ang_c = ((k % 3) - 1) * 1.4
                _blit_carta_rotada(dorso_base, cx, cy - off_c, ang_c)

            # Cartas volando en arco durante el riffle
            for c in self.anim_shuffle["riffle_cards"]:
                dt_c = elapsed - c["t_inicio"]
                if 0 <= dt_c < c["dur"]:
                    t = dt_c / float(c["dur"])
                    ease = 1.0 - (1.0 - t) ** 2
                    x_ini = cx + c["lado"] * sep
                    x_act = x_ini + (cx - x_ini) * ease
                    arco_y = math.sin(t * math.pi) * c["altura_arco"]
                    y_act = cy - arco_y - (caidas * 0.8)
                    ang_act = c["rot_ini"] + (c["rot_fin"] - c["rot_ini"]) * ease
                    _blit_carta_rotada(dorso_base, x_act, y_act, ang_act, escala=1.03)

        # --- ETAPA 3: Cuadre / Golpe compacto del mazo ---
        elif elapsed < 1220:
            t_sq = (elapsed - 1040) / 180.0
            rebote_y = -math.sin(t_sq * math.pi) * 8.0
            for k in range(10):
                _blit_carta_rotada(dorso_base, cx + (k % 2) * 0.6, cy + rebote_y - k * 1.2, 0.0)

        # --- ETAPA 4: Mazo central + Reparto de 6 cartas 1 a 1 ---
        else:
            entregadas = sum(1 for p in self.anim_shuffle["reparto"] if p["entregada"])
            cartas_mazo_rest = max(1, 10 - entregadas)
            for k in range(cartas_mazo_rest):
                _blit_carta_rotada(dorso_base, cx, cy - k * 1.2, 0.0)

            for p in self.anim_shuffle["reparto"]:
                dt_p = elapsed - p["t_inicio"]
                if dt_p < 0:
                    continue

                if not p["sonido_disparado"]:
                    p["sonido_disparado"] = True
                    self._reproducir_sonido("repartir", escala_vol=0.82, jitter=0.09)

                if dt_p >= p["dur"]:
                    if not p["entregada"]:
                        p["entregada"] = True
                        if p["quien"] == "jugador":
                            self.mano_jugador.append(self._mano_jugador_objetivo[p["idx"]])
                        else:
                            self.mano_bot.append(self._mano_bot_objetivo[p["idx"]])
                    continue

                t = dt_p / float(p["dur"])
                ease = 1.0 - (1.0 - t) ** 3
                ix, iy = p["inicio"]
                dx, dy = p["destino"]
                cur_x = ix + (dx - ix) * ease + w_card * 0.5
                cur_y = iy + (dy - iy) * ease + h_card * 0.5 - math.sin(t * math.pi) * 16.0

                if p["quien"] == "jugador":
                    # Efecto de giro horizontal (dorso -> frente) en la segunda mitad del vuelo
                    giro = abs(math.cos(t * math.pi))
                    ancho_flip = max(8, int(82 * max(0.18, giro)))
                    alto_flip = int(122 * (0.82 + 0.18 * ease))
                    if t < 0.5:
                        surf_vuelo = obtener_sprite_dorso(ancho_flip, alto_flip)
                    else:
                        carta_obj = self._mano_jugador_objetivo[p["idx"]]
                        spr_real = self.sprites_mano.get((carta_obj.valor, carta_obj.palo))
                        if spr_real:
                            surf_vuelo = pygame.transform.smoothscale(spr_real, (ancho_flip, alto_flip))
                        else:
                            surf_vuelo = obtener_sprite_dorso(ancho_flip, alto_flip)
                    ang = (1.0 - ease) * (-14.0 if p["idx"] == 0 else (14.0 if p["idx"] == 2 else 0.0))
                    rot = pygame.transform.rotozoom(surf_vuelo, ang, 1.0)
                    surface.blit(rot, rot.get_rect(center=(int(cur_x), int(cur_y))).topleft)
                else:
                    ang = (1.0 - ease) * 16.0
                    _blit_carta_rotada(dorso_base, cur_x, cur_y, ang, escala=0.92)

    # --- CÁLCULOS DE FLOR, ENVIDO Y PUNTOS ---
    def _todas_cartas_jugador(self):
        return self.mano_jugador + [b["jugador"] for b in self.bazas if b["jugador"]]

    def _todas_cartas_bot(self):
        return self.mano_bot + [b["bot"] for b in self.bazas if b["bot"]]

    def _tiene_flor(self, cartas):
        if not self.con_flor or len(cartas) < 3:
            return False
        return len({c.palo for c in cartas}) == 1

    def _calcular_flor(self, cartas):
        if not self._tiene_flor(cartas):
            return 0
        return 20 + sum(c.puntos_envido for c in cartas)

    def _calcular_envido(self, cartas):
        por_palo = {}
        for c in cartas:
            por_palo.setdefault(c.palo, []).append(c.puntos_envido)

        mejor = 0
        for pts in por_palo.values():
            if len(pts) >= 2:
                pts_ord = sorted(pts, reverse=True)
                mejor = max(mejor, 20 + pts_ord[0] + pts_ord[1])
            else:
                mejor = max(mejor, pts[0])
        return mejor

    def _valor_canto_envido(self, lista_cantos, aceptado):
        if not lista_cantos:
            return 0
        if not aceptado:
            if len(lista_cantos) == 1:
                return 1
            lista_eval = lista_cantos[:-1]
        else:
            lista_eval = lista_cantos

        if "FALTA ENVIDO" in lista_eval:
            lider = max(self.pts_jugador, self.pts_bot)
            return max(1, self.puntos_objetivo - lider)

        total = 0
        for c in lista_eval:
            if c == "ENVIDO":
                total += 2
            elif c == "REAL ENVIDO":
                total += 3
        return total

    def _puntos_truco_actual(self):
        return [1, 2, 3, 4][self.nivel_truco]

    def _nombre_truco(self, nivel):
        return {1: "TRUCO", 2: "RETRUCO", 3: "VALE CUATRO"}[nivel]

    def _decir(self, quien, texto, duracion_ms=2600):
        if quien == "jugador":
            self.globo_jugador = texto
        else:
            self.globo_bot = texto
        self.globo_expira = pygame.time.get_ticks() + duracion_ms

    def _sumar_puntos(self, quien, pts):
        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        etiqueta = f"+{pts} pt{'s' if pts > 1 else ''}"
        if quien == "jugador":
            self.flotantes.agregar(etiqueta, vx + 305, vy + 28, PALETA["verde_activo"])
            self.pts_jugador = min(self.puntos_objetivo, self.pts_jugador + pts)
        else:
            self.flotantes.agregar(etiqueta, vx + 455, vy + 28, PALETA["rojo_carta"])
            self.pts_bot = min(self.puntos_objetivo, self.pts_bot + pts)

        if self.pts_jugador >= self.puntos_objetivo or self.pts_bot >= self.puntos_objetivo:
            self.fase = "FIN_PARTIDA"
            ganador = "¡GANASTE LA PARTIDA!" if self.pts_jugador >= self.puntos_objetivo else "GANÓ EL CRUPIER"
            self.mensaje = f"{ganador} ({self.pts_jugador} a {self.pts_bot} pts)."
            self._reconstruir_botones()
            return True
        return False

    # --- FLUJO DE BAZAS Y CARTAS ---
    def _lanzar_carta(self, quien, carta):
        vx, vy = self.rect_ventana.x, self.rect_ventana.y
        slot_x = vx + 195 + self.baza_actual * 125
        if quien == "jugador":
            self.mano_jugador.remove(carta)
            self.bazas[self.baza_actual]["jugador"] = carta
            inicio = (vx + 340, vy + 430)
            destino = (slot_x + 14, vy + 216)
            rot_ini = random.uniform(-12.0, 12.0)
        else:
            self.mano_bot.remove(carta)
            self.bazas[self.baza_actual]["bot"] = carta
            inicio = (vx + 130, vy + 82)
            destino = (slot_x, vy + 186)
            rot_ini = random.uniform(-14.0, 14.0)

        # Sonido de golpe seco de carta al caer en la mesa
        self._reproducir_sonido("jugar", escala_vol=0.92, jitter=0.07)

        self.anim_carta = {
            "carta": carta,
            "inicio": inicio,
            "destino": destino,
            "rot_ini": rot_ini,
            "t0": pygame.time.get_ticks(),
            "dur": 210,
        }

        baza = self.bazas[self.baza_actual]
        if baza["jugador"] is not None and baza["bot"] is not None:
            self._resolver_baza()
        else:
            if quien == "jugador":
                self.fase = "BOT_TURNO"
                self.turno_pendiente = "bot"
                self.bot_pensando_hasta = pygame.time.get_ticks() + 650
                self.mensaje = "Turno del Crupier..."
            else:
                self.fase = "JUGADOR_TURNO"
                self.turno_pendiente = "jugador"
                if self.baza_actual == 0 and self.con_flor and not self.flor_resuelta and self._tiene_flor(self._todas_cartas_jugador()):
                    self.mensaje = "¡Tenés FLOR! Cantala o respondé con una carta."
                else:
                    self.mensaje = "Tu turno: elegí una carta para responder."
            self._reconstruir_botones()

    def _resolver_baza(self):
        baza = self.bazas[self.baza_actual]
        cj, cb = baza["jugador"], baza["bot"]

        if cj.poder > cb.poder:
            baza["ganador"] = "jugador"
        elif cb.poder > cj.poder:
            baza["ganador"] = "bot"
        else:
            baza["ganador"] = "empate"

        if self.baza_actual == 0:
            self.envido_disponible = False
            self.flor_resuelta = True

        ganador_mano = self._verificar_ganador_mano()
        if ganador_mano:
            pts = self._puntos_truco_actual()
            if not self._sumar_puntos(ganador_mano, pts):
                self.fase = "FIN_MANO"
                etiqueta = "Ganaste" if ganador_mano == "jugador" else "El Crupier ganó"
                self.mensaje = f"{etiqueta} la mano (+{pts} pt{'s' if pts > 1 else ''})."
                self._reconstruir_botones()
            return

        self.baza_actual += 1
        proximo = self.mano_es if baza["ganador"] == "empate" else baza["ganador"]
        self.turno_pendiente = proximo

        if proximo == "jugador":
            self.fase = "JUGADOR_TURNO"
            self.mensaje = f"Baza {self.baza_actual + 1}: te toca salir."
        else:
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 700
            self.mensaje = f"Baza {self.baza_actual + 1}: sale el Crupier..."
        self._reconstruir_botones()

    def _verificar_ganador_mano(self):
        g = [b["ganador"] for b in self.bazas]
        pts_j = g.count("jugador")
        pts_b = g.count("bot")

        if pts_j == 2:
            return "jugador"
        if pts_b == 2:
            return "bot"

        if self.baza_actual == 1:
            if g[0] == "empate" and g[1] in ("jugador", "bot"):
                return g[1]
            if g[1] == "empate" and g[0] in ("jugador", "bot"):
                return g[0]
        elif self.baza_actual == 2:
            if g[2] in ("jugador", "bot"):
                return g[2]
            if g[0] in ("jugador", "bot"):
                return g[0]
            return self.mano_es
        return None

    # --- ACCIONES DE FLOR (JUGADOR Y BOT) ---
    def _cantar_flor(self, quien, tipo="FLOR"):
        self.envido_disponible = False
        self.envido_cantado.clear()
        self.flor_cantada.append(tipo)
        self.flor_cantor_actual = quien
        self._decir(quien, f"¡{tipo}!")

        rival = "bot" if quien == "jugador" else "jugador"
        cartas_rival = self._todas_cartas_bot() if rival == "bot" else self._todas_cartas_jugador()

        if not self._tiene_flor(cartas_rival):
            self.flor_resuelta = True
            self.flor_cantada.clear()
            if self._sumar_puntos(quien, 3):
                return
            quien_txt = "Cantaste ¡FLOR!" if quien == "jugador" else "El Crupier cantó ¡FLOR!"
            self.mensaje = f"{quien_txt} (+3 pts)."
            self._continuar_tras_flor()
            return

        if quien == "jugador":
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 750
            self.mensaje = f"Cantaste {tipo}. El Crupier también tiene Flor..."
        else:
            self.fase = "RESP_FLOR"
            self.mensaje = f"El Crupier cantó ¡{tipo}! Vos también tenés Flor..."
        self._reconstruir_botones()

    def _resolver_flor(self, quien_responde, accion_resp):
        self.flor_resuelta = True
        self.envido_disponible = False
        quien_canto = "bot" if quien_responde == "jugador" else "jugador"

        if accion_resp == "ACHICO":
            self._decir(quien_responde, "Me achico.")
            pts = 6 if "CONTRAFLOR" in self.flor_cantada else 3
            if self._sumar_puntos(quien_canto, pts):
                return
            quien_txt = "Ganaste la Flor" if quien_canto == "jugador" else "El Crupier ganó la Flor"
            self.mensaje = f"{quien_txt} por achique (+{pts} pts)."
        else:
            self._decir(quien_responde, "¡Quiero!")
            if "CONTRAFLOR AL RESTO" in self.flor_cantada:
                lider = max(self.pts_jugador, self.pts_bot)
                pts = max(6, self.puntos_objetivo - lider)
            elif "CONTRAFLOR" in self.flor_cantada:
                pts = 6
            else:
                pts = 4

            fj = self._calcular_flor(self._todas_cartas_jugador())
            fb = self._calcular_flor(self._todas_cartas_bot())

            if fj > fb or (fj == fb and self.mano_es == "jugador"):
                ganador_flor = "jugador"
            else:
                ganador_flor = "bot"

            if self._sumar_puntos(ganador_flor, pts):
                return

            quien_txt = "Ganaste la Flor" if ganador_flor == "jugador" else "Crupier ganó la Flor"
            self.mensaje = f"{quien_txt} ({fj} vs {fb}) -> +{pts} pts."

        self.flor_cantada.clear()
        self._continuar_tras_flor()

    def _continuar_tras_flor(self):
        if self.truco_pendiente_por_flor:
            self.truco_pendiente_por_flor = False
            if self.dueno_truco == "bot":
                self.fase = "RESP_TRUCO"
                self.mensaje += " | Ahora respondé al TRUCO del Crupier."
            else:
                self.fase = "BOT_TURNO"
                self.bot_pensando_hasta = pygame.time.get_ticks() + 650
                self.mensaje = "Cantaste TRUCO. Esperando al Crupier..."
            self._reconstruir_botones()
            return

        if self.turno_pendiente == "jugador":
            self.fase = "JUGADOR_TURNO"
        else:
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 700
        self._reconstruir_botones()

    # --- ACCIONES DE CANTOS (JUGADOR Y BOT) ---
    def _cantar_envido(self, quien, tipo):
        self.envido_cantado.append(tipo)
        self.envido_cantor_actual = quien
        self._decir(quien, f"¡{tipo}!")

        if quien == "jugador":
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 750
            self.mensaje = f"Cantaste {tipo}. Esperando respuesta del Crupier..."
        else:
            self.fase = "RESP_ENVIDO"
            self.mensaje = f"El Crupier cantó ¡{tipo}! ¿Querés?"
        self._reconstruir_botones()

    def _resolver_envido(self, quien_responde, aceptado):
        self.envido_disponible = False
        quien_canto = "bot" if quien_responde == "jugador" else "jugador"

        if not aceptado:
            self._decir(quien_responde, "No quiero.")
            pts = self._valor_canto_envido(self.envido_cantado, aceptado=False)
            if self._sumar_puntos(quien_canto, pts):
                return
            self.mensaje = f"Envido no querido (+{pts} pt{'s' if pts > 1 else ''} para {'vos' if quien_canto == 'jugador' else 'el Crupier'})."
        else:
            self._decir(quien_responde, "¡Quiero!")
            pts = self._valor_canto_envido(self.envido_cantado, aceptado=True)
            ej = self._calcular_envido(self._todas_cartas_jugador())
            eb = self._calcular_envido(self._todas_cartas_bot())

            if ej > eb or (ej == eb and self.mano_es == "jugador"):
                ganador_env = "jugador"
            else:
                ganador_env = "bot"

            if self._sumar_puntos(ganador_env, pts):
                return

            quien_txt = "Ganaste el Envido" if ganador_env == "jugador" else "Crupier ganó el Envido"
            self.mensaje = f"{quien_txt} ({ej} vs {eb}) -> +{pts} pts."

        self.envido_cantado.clear()

        if self.truco_pendiente_por_envido:
            self.truco_pendiente_por_envido = False
            self.fase = "RESP_TRUCO"
            self.mensaje += " | Ahora respondé al TRUCO del Crupier."
            self._reconstruir_botones()
            return

        if self.turno_pendiente == "jugador":
            self.fase = "JUGADOR_TURNO"
        else:
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 700
        self._reconstruir_botones()

    def _cantar_truco(self, quien):
        self.nivel_truco += 1
        self.dueno_truco = quien
        nombre = self._nombre_truco(self.nivel_truco)
        self._decir(quien, f"¡{nombre}!")

        if quien == "jugador":
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 750
            self.mensaje = f"Cantaste {nombre}. Esperando al Crupier..."
        else:
            self.fase = "RESP_TRUCO"
            self.mensaje = f"El Crupier cantó ¡{nombre}! ¿Querés?"
        self._reconstruir_botones()

    def _resolver_truco(self, quien_responde, aceptado):
        quien_canto = "bot" if quien_responde == "jugador" else "jugador"
        if not aceptado:
            self._decir(quien_responde, "No quiero.")
            pts_ganados = self.nivel_truco
            if not self._sumar_puntos(quien_canto, pts_ganados):
                self.fase = "FIN_MANO"
                etiqueta = "Ganaste" if quien_canto == "jugador" else "El Crupier ganó"
                self.mensaje = f"No querido: {etiqueta} +{pts_ganados} pt{'s' if pts_ganados > 1 else ''}."
                self._reconstruir_botones()
            return

        self._decir(quien_responde, "¡Quiero!")
        self.envido_disponible = False
        nombre = self._nombre_truco(self.nivel_truco)
        self.mensaje = f"¡{nombre} querido! ({self._puntos_truco_actual()} pts en juego)."

        if self.turno_pendiente == "jugador":
            self.fase = "JUGADOR_TURNO"
        else:
            self.fase = "BOT_TURNO"
            self.bot_pensando_hasta = pygame.time.get_ticks() + 650
        self._reconstruir_botones()

    def _irse_al_mazo(self, quien):
        rival = "bot" if quien == "jugador" else "jugador"
        self._reproducir_sonido("repartir", escala_vol=0.85, jitter=0.05)
        self._decir(quien, "Me voy al mazo.")
        pts = self._puntos_truco_actual()
        if self.baza_actual == 0 and self.envido_disponible and self.nivel_truco == 0:
            pts = 2
        if not self._sumar_puntos(rival, pts):
            self.fase = "FIN_MANO"
            quien_txt = "Te fuiste" if quien == "jugador" else "El Crupier se fue"
            self.mensaje = f"{quien_txt} al mazo (+{pts} pts para {'el Crupier' if rival == 'bot' else 'vos'})."
            self._reconstruir_botones()

    # --- INTELIGENCIA DEL CRUPIER (BOT) ---
    def _actualizar_bot(self):
        if self.fase != "BOT_TURNO" or pygame.time.get_ticks() < self.bot_pensando_hasta:
            return

        cartas_bot_totales = self._todas_cartas_bot()

        # 0A. Responder a Flor / Contraflor del jugador
        if self.flor_cantada and self.flor_cantor_actual == "jugador":
            pts_flor = self._calcular_flor(cartas_bot_totales)
            ultimo = self.flor_cantada[-1]
            if pts_flor >= 32 and ultimo != "CONTRAFLOR AL RESTO" and random.random() < 0.55:
                sig = "CONTRAFLOR" if ultimo == "FLOR" else "CONTRAFLOR AL RESTO"
                self._cantar_flor("bot", sig)
            elif pts_flor >= 26 or ultimo == "FLOR":
                self._resolver_flor("bot", "QUIERO")
            else:
                self._resolver_flor("bot", "ACHICO")
            return

        # 0B. Si el bot tiene Flor en 1ª baza, la canta
        if self.con_flor and self.baza_actual == 0 and not self.flor_resuelta and self._tiene_flor(cartas_bot_totales):
            if self.dueno_truco == "jugador" and self.nivel_truco == 1 and self.mensaje.startswith("Cantaste"):
                self.truco_pendiente_por_flor = True
            self._cantar_flor("bot", "FLOR")
            return

        # 1. Responder a Envido del jugador
        if self.envido_cantado and self.envido_cantor_actual == "jugador":
            pts_env = self._calcular_envido(cartas_bot_totales)
            ultimo = self.envido_cantado[-1]

            if pts_env >= 30 and ultimo != "FALTA ENVIDO" and random.random() < 0.55:
                siguiente = "REAL ENVIDO" if ultimo == "ENVIDO" else "FALTA ENVIDO"
                self._cantar_envido("bot", siguiente)
            elif pts_env >= 25 or (pts_env >= 22 and ultimo == "ENVIDO"):
                self._resolver_envido("bot", aceptado=True)
            else:
                self._resolver_envido("bot", aceptado=False)
            return

        # 2. Responder a Truco / Retruco / Vale 4 del jugador
        if self.dueno_truco == "jugador" and self.nivel_truco > 0 and self.mensaje.startswith("Cantaste"):
            fuerza = sum(c.poder for c in self.mano_bot) / max(1, len(self.mano_bot))
            if fuerza >= 10.5 and self.nivel_truco < 3 and random.random() < 0.5:
                self._cantar_truco("bot")
            elif fuerza >= 7.2 or random.random() < 0.22:
                self._resolver_truco("bot", aceptado=True)
            else:
                self._resolver_truco("bot", aceptado=False)
            return

        # 3. Turno normal del bot: evaluar cantar Envido
        if self.baza_actual == 0 and self.envido_disponible and self.nivel_truco == 0:
            pts_env = self._calcular_envido(self.mano_bot)
            if pts_env >= 27 and random.random() < 0.75:
                self._cantar_envido("bot", "ENVIDO")
                return

        # 4. Evaluar cantar Truco / subir apuesta
        if self.nivel_truco < 3 and self.dueno_truco != "bot" and self.mano_bot:
            mejor_poder = max(c.poder for c in self.mano_bot)
            if mejor_poder >= 11 and random.random() < 0.45:
                self._cantar_truco("bot")
                return

        # 5. Elegir carta táctica para jugar
        if self.mano_bot:
            carta_rival = self.bazas[self.baza_actual]["jugador"]
            ordenadas = sorted(self.mano_bot, key=lambda c: c.poder)

            if carta_rival is not None:
                ganadoras = [c for c in ordenadas if c.poder > carta_rival.poder]
                elegida = ganadoras[0] if ganadoras else ordenadas[0]
            else:
                elegida = ordenadas[-1] if len(ordenadas) <= 2 else ordenadas[1]

            self._lanzar_carta("bot", elegida)

    # --- BOTONES CONTEXTUALES CON ESTILO UNIFICADO RASPYPOKER ---
    def _reconstruir_botones(self):
        self.botones_activos = []
        vx, vy = self.rect_ventana.x, self.rect_ventana.y

        if self.fase == "BARAJANDO":
            return

        if self.fase == "SELECCION_FLOR":
            by = vy + 365
            alto_b = 44
            defs = [
                ("JUGAR CON FLOR", "MODO_CON_FLOR", 215, "verde"),
                ("JUGAR SIN FLOR", "MODO_SIN_FLOR", 215, "normal"),
            ]
            total_w = sum(d[2] for d in defs) + 24
            bx = vx + (self.ancho - total_w) // 2
            for texto, accion, ancho_b, estilo in defs:
                self.botones_activos.append((pygame.Rect(bx, by, ancho_b, alto_b), texto, accion, estilo))
                bx += ancho_b + 24
            return

        by = vy + 374
        alto_b = 34

        def agregar_fila(defs):
            total_w = sum(d[2] for d in defs) + (len(defs) - 1) * 10
            bx = vx + (self.ancho - total_w) // 2
            for texto, accion, ancho_b, estilo in defs:
                self.botones_activos.append((pygame.Rect(bx, by, ancho_b, alto_b), texto, accion, estilo))
                bx += ancho_b + 10

        if self.fase == "FIN_MANO":
            agregar_fila([("SIGUIENTE MANO  ▶", "SIGUIENTE_MANO", 215, "verde")])
            return

        if self.fase == "FIN_PARTIDA":
            agregar_fila([
                ("REVANCHA  ↻", "REINICIAR", 175, "verde"),
                ("CAMBIAR CON/SIN FLOR", "CAMBIAR_MODO", 215, "normal"),
            ])
            return

        tiene_flor_j = (
            self.con_flor
            and self.baza_actual == 0
            and not self.flor_resuelta
            and self._tiene_flor(self._todas_cartas_jugador())
        )

        if self.fase == "RESP_FLOR":
            btns = [
                ("FLOR (4 pts)", "FLOR_QUIERO", 125, "verde"),
                ("ME ACHICO", "FLOR_ACHICO", 115, "rojo"),
            ]
            ultimo = self.flor_cantada[-1] if self.flor_cantada else ""
            if ultimo == "FLOR":
                btns.append(("CONTRAFLOR", "FLOR_CONTRA", 130, "normal"))
            if ultimo != "CONTRAFLOR AL RESTO":
                btns.append(("AL RESTO", "FLOR_RESTO", 115, "normal"))
            agregar_fila(btns)
            return

        if self.fase == "RESP_ENVIDO":
            if tiene_flor_j:
                agregar_fila([("¡TENGO FLOR! (Anula Envido)", "FLOR_ANULA_ENVIDO", 245, "verde")])
                return

            btns = [
                ("QUIERO", "ENV_QUIERO", 105, "verde"),
                ("NO QUIERO", "ENV_NO_QUIERO", 115, "rojo"),
            ]
            ultimo = self.envido_cantado[-1] if self.envido_cantado else ""
            if ultimo == "ENVIDO" and len(self.envido_cantado) == 1:
                btns.append(("ENVIDO", "ENV_ENVIDO", 95, "normal"))
            if ultimo != "FALTA ENVIDO" and "REAL ENVIDO" not in self.envido_cantado:
                btns.append(("REAL ENVIDO", "ENV_REAL", 125, "normal"))
            if ultimo != "FALTA ENVIDO":
                btns.append(("FALTA ENVIDO", "ENV_FALTA", 130, "normal"))
            agregar_fila(btns)
            return

        if self.fase == "RESP_TRUCO":
            btns = [
                ("QUIERO", "TRUCO_QUIERO", 110, "verde"),
                ("NO QUIERO", "TRUCO_NO_QUIERO", 115, "rojo"),
            ]
            if self.nivel_truco < 3:
                sig_txt = self._nombre_truco(self.nivel_truco + 1)
                btns.append((sig_txt, "SUBIR_TRUCO", 130, "normal"))
            if tiene_flor_j and self.nivel_truco == 1:
                btns.append(("¡FLOR! PRIMERO", "FLOR_PRIMERO", 145, "verde"))
            elif self.baza_actual == 0 and self.envido_disponible and self.nivel_truco == 1:
                btns.append(("ENVIDO PRIMERO", "ENVIDO_PRIMERO", 145, "normal"))
            agregar_fila(btns)
            return

        if self.fase == "JUGADOR_TURNO":
            btns = []
            if tiene_flor_j:
                btns.append(("¡FLOR!", "CANTAR_FLOR", 105, "verde"))
            elif self.baza_actual == 0 and self.envido_disponible and self.nivel_truco == 0:
                btns.append(("ENVIDO", "CANTAR_ENVIDO", 95, "normal"))
                btns.append(("REAL ENVIDO", "CANTAR_REAL", 120, "normal"))
                btns.append(("FALTA ENVIDO", "CANTAR_FALTA", 125, "normal"))

            if self.nivel_truco < 3 and self.dueno_truco != "jugador":
                sig_txt = self._nombre_truco(self.nivel_truco + 1)
                btns.append((sig_txt, "CANTAR_TRUCO", 120, "normal"))

            btns.append(("IRSE AL MAZO", "MAZO", 125, "rojo"))
            agregar_fila(btns)

    # --- MANEJO DE EVENTOS (CLIC Y TECLADO) ---
    def manejar_evento(self, event):
        if not self.activo:
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.cerrar()
                return
            if self.fase == "BARAJANDO" and event.key in (pygame.K_SPACE, pygame.K_RETURN):
                self._finalizar_animacion_shuffle()
                return

        if event.type == pygame.MOUSEMOTION:
            prev_hover = self.carta_hover_idx
            self.carta_hover_idx = -1
            if self.fase == "JUGADOR_TURNO":
                for i, r in enumerate(self.rects_mano_jugador):
                    if r.collidepoint(event.pos):
                        self.carta_hover_idx = i
                        if i != prev_hover:
                            self._reproducir_sonido("repartir", escala_vol=0.22, jitter=0.10)
                        break

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos

            if self.btn_cerrar.collidepoint(pos):
                self.cerrar()
                return

            if self.fase == "BARAJANDO":
                self._finalizar_animacion_shuffle()
                return

            for rect, _, accion, _ in self.botones_activos:
                if rect.collidepoint(pos):
                    self._ejecutar_accion_boton(accion)
                    return

            if self.fase == "JUGADOR_TURNO":
                for i, r in enumerate(self.rects_mano_jugador):
                    if r.collidepoint(pos):
                        self._lanzar_carta("jugador", self.mano_jugador[i])
                        return

    def _ejecutar_accion_boton(self, accion):
        if accion == "MODO_CON_FLOR":
            self.iniciar_partida(con_flor=True)
        elif accion == "MODO_SIN_FLOR":
            self.iniciar_partida(con_flor=False)
        elif accion == "CAMBIAR_MODO":
            self.preparar_nueva_partida()
        elif accion == "SIGUIENTE_MANO":
            self.mano_es = "bot" if self.mano_es == "jugador" else "jugador"
            self.iniciar_mano()
        elif accion == "REINICIAR":
            self.iniciar_partida()
        elif accion in ("CANTAR_FLOR", "FLOR_ANULA_ENVIDO"):
            self._cantar_flor("jugador", "FLOR")
        elif accion == "FLOR_PRIMERO":
            self.truco_pendiente_por_flor = True
            self._cantar_flor("jugador", "FLOR")
        elif accion == "FLOR_QUIERO":
            self._resolver_flor("jugador", "QUIERO")
        elif accion == "FLOR_ACHICO":
            self._resolver_flor("jugador", "ACHICO")
        elif accion == "FLOR_CONTRA":
            self._cantar_flor("jugador", "CONTRAFLOR")
        elif accion == "FLOR_RESTO":
            self._cantar_flor("jugador", "CONTRAFLOR AL RESTO")
        elif accion == "CANTAR_ENVIDO":
            self._cantar_envido("jugador", "ENVIDO")
        elif accion == "CANTAR_REAL":
            self._cantar_envido("jugador", "REAL ENVIDO")
        elif accion == "CANTAR_FALTA":
            self._cantar_envido("jugador", "FALTA ENVIDO")
        elif accion == "ENV_QUIERO":
            self._resolver_envido("jugador", True)
        elif accion == "ENV_NO_QUIERO":
            self._resolver_envido("jugador", False)
        elif accion == "ENV_ENVIDO":
            self._cantar_envido("jugador", "ENVIDO")
        elif accion == "ENV_REAL":
            self._cantar_envido("jugador", "REAL ENVIDO")
        elif accion == "ENV_FALTA":
            self._cantar_envido("jugador", "FALTA ENVIDO")
        elif accion in ("CANTAR_TRUCO", "SUBIR_TRUCO"):
            self._cantar_truco("jugador")
        elif accion == "TRUCO_QUIERO":
            self._resolver_truco("jugador", True)
        elif accion == "TRUCO_NO_QUIERO":
            self._resolver_truco("jugador", False)
        elif accion == "ENVIDO_PRIMERO":
            self.truco_pendiente_por_envido = True
            self._cantar_envido("jugador", "ENVIDO")
        elif accion == "MAZO":
            self._irse_al_mazo("jugador")

    # --- RENDERIZADO GRÁFICO UNIFICADO ---
    def _dibujar_dorso(self, surface, rect):
        """Usa el dorso oficial rojo y dorado de estilo_casino."""
        surface.blit(obtener_sprite_dorso(rect.width, rect.height), rect.topleft)

    def _dibujar_carta(self, surface, carta, rect, en_mesa=False, resaltada=False, angulo=0.0):
        """Dibuja las imágenes originales de cartas_españolas con sombra, rotación opcional y realce dorado."""
        if abs(angulo) > 0.25:
            w, h = rect.width, rect.height
            temp = pygame.Surface((w, h), pygame.SRCALPHA)
            dic = self.sprites_mesa if en_mesa else self.sprites_mano
            sprite = dic.get((carta.valor, carta.palo))
            if sprite:
                temp.blit(sprite, (0, 0))
            else:
                pygame.draw.rect(temp, PALETA["blanco"], temp.get_rect(), border_radius=7)
            pygame.draw.rect(temp, PALETA["panel_oscuro"], temp.get_rect(), 1, border_radius=7)

            sombra = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(sombra, (0, 0, 0, 110), sombra.get_rect(), border_radius=7)
            sombra_rot = pygame.transform.rotozoom(sombra, angulo, 1.0)
            surface.blit(sombra_rot, sombra_rot.get_rect(center=(rect.centerx + 4, rect.centery + 5)).topleft)

            rot = pygame.transform.rotozoom(temp, angulo, 1.0)
            surface.blit(rot, rot.get_rect(center=rect.center).topleft)
            return

        sombra = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        pygame.draw.rect(sombra, (0, 0, 0, 115), sombra.get_rect(), border_radius=7)
        surface.blit(sombra, (rect.x + 4, rect.y + 5))

        dic = self.sprites_mesa if en_mesa else self.sprites_mano
        sprite = dic.get((carta.valor, carta.palo))

        if sprite:
            surface.blit(sprite, rect.topleft)
        else:
            pygame.draw.rect(surface, PALETA["blanco"], rect, border_radius=7)
            colores = {
                "espadas": PALETA["cian_info"],
                "bastos": PALETA["verde_accion"],
                "oros": PALETA["dorado"],
                "copas": PALETA["rojo_carta"],
            }
            col = colores[carta.palo]
            txt_v = self.font_carta_fb.render(str(carta.valor), True, col)
            txt_p = self.font_sub.render(carta.palo[:3].upper(), True, col)
            surface.blit(txt_v, (rect.x + 7, rect.y + 5))
            surface.blit(txt_p, (rect.x + 7, rect.y + 26))

        if resaltada:
            pygame.draw.rect(surface, PALETA["dorado"], rect, 3, border_radius=7)
        else:
            pygame.draw.rect(surface, PALETA["panel_oscuro"], rect, 1, border_radius=7)

    def _dibujar_globo(self, surface, texto, pos_centro, es_rival=True):
        if not texto or pygame.time.get_ticks() > self.globo_expira:
            return
        lbl = self.font_globo.render(texto, True, PALETA["blanco"])
        pad_x, pad_y = 14, 7
        w, h = lbl.get_width() + pad_x * 2, lbl.get_height() + pad_y * 2
        rect = pygame.Rect(0, 0, w, h)
        rect.center = pos_centro

        pygame.draw.rect(surface, (0, 0, 0, 140), rect.move(3, 3), border_radius=10)
        pygame.draw.rect(surface, PALETA["panel_oscuro"], rect, border_radius=10)
        borde = PALETA["rojo_carta"] if es_rival else PALETA["dorado"]
        pygame.draw.rect(surface, borde, rect, 2, border_radius=10)
        surface.blit(lbl, lbl.get_rect(center=rect.center))

    def _dibujar_pantalla_seleccion_flor(self, surface, pos_mouse):
        vx, vy = self.rect_ventana.x, self.rect_ventana.y

        titulo = self.font_titulo.render("TRUCO — CONFIGURACIÓN", True, PALETA["dorado"])
        surface.blit(titulo, (vx + 24, vy + 18))

        dibujar_boton_casino(
            surface,
            self.btn_cerrar,
            "X",
            self.font_btn,
            pos_mouse,
            estilo="rojo",
            activo=True,
        )

        caja_modal = pygame.Rect(vx + 70, vy + 92, self.ancho - 140, 355)
        dibujar_marco_grupo(
            surface,
            caja_modal,
            "Reglas de la Mesa",
            self.font_sub,
            activo=True,
        )

        pregunta = self.font_titulo.render("¿Querés jugar CON FLOR o SIN FLOR?", True, PALETA["dorado"])
        surface.blit(pregunta, pregunta.get_rect(center=(caja_modal.centerx, caja_modal.y + 46)))

        card_con = pygame.Rect(caja_modal.x + 28, caja_modal.y + 82, caja_modal.width - 56, 72)
        pygame.draw.rect(surface, PALETA["panel_oscuro"], card_con, border_radius=8)
        pygame.draw.rect(surface, PALETA["verde_activo"], card_con, 1, border_radius=8)
        lbl_c1 = self.font_texto.render("CON FLOR (3 cartas del mismo palo)", True, PALETA["verde_activo"])
        lbl_c2 = self.font_sub.render(
            "Permite cantar Flor (3 pts), Contraflor (6 pts) o Contraflor al Resto.",
            True,
            PALETA["texto_sec"],
        )
        surface.blit(lbl_c1, (card_con.x + 16, card_con.y + 13))
        surface.blit(lbl_c2, (card_con.x + 16, card_con.y + 40))

        card_sin = pygame.Rect(caja_modal.x + 28, caja_modal.y + 168, caja_modal.width - 56, 72)
        pygame.draw.rect(surface, PALETA["panel_oscuro"], card_sin, border_radius=8)
        pygame.draw.rect(surface, PALETA["dorado_suave"], card_sin, 1, border_radius=8)
        lbl_s1 = self.font_texto.render("SIN FLOR (Modalidad clásica)", True, PALETA["dorado"])
        lbl_s2 = self.font_sub.render(
            "Se juega únicamente con Envido, Real Envido, Falta Envido y Truco.",
            True,
            PALETA["texto_sec"],
        )
        surface.blit(lbl_s1, (card_sin.x + 16, card_sin.y + 13))
        surface.blit(lbl_s2, (card_sin.x + 16, card_sin.y + 40))

        for rect, texto, _, estilo in self.botones_activos:
            dibujar_boton_casino(
                surface,
                rect,
                texto,
                self.font_btn,
                pos_mouse,
                estilo=estilo,
                activo=True,
            )

    def draw(self, surface):
        if not self.activo:
            return

        pos_mouse = pygame.mouse.get_pos()

        # Fondo atenuado modal
        overlay = pygame.Surface((self.ancho_pantalla, self.alto_pantalla), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 175))
        surface.blit(overlay, (0, 0))

        vx, vy = self.rect_ventana.x, self.rect_ventana.y

        # 1. Gabinete exterior oscuro (#1e272e) con borde oro (#ffd32a) y paño verde (#073b1a)
        pygame.draw.rect(surface, PALETA["panel_oscuro"], self.rect_ventana, border_radius=14)
        pygame.draw.rect(surface, PALETA["dorado"], self.rect_ventana, 3, border_radius=14)

        pano = self.rect_ventana.inflate(-18, -18)
        pygame.draw.rect(surface, PALETA["fondo_pano"], pano, border_radius=10)
        pygame.draw.rect(surface, PALETA["dorado_suave"], pano, 1, border_radius=10)

        if self.fase == "SELECCION_FLOR":
            self._dibujar_pantalla_seleccion_flor(surface, pos_mouse)
            return

        self._actualizar_bot()

        # Zona central estilo QGroupBox de RaspyPoker
        zona_mesa = pygame.Rect(vx + 165, vy + 158, 430, 170)
        dibujar_marco_grupo(
            surface,
            zona_mesa,
            "Mesa de Bazas",
            self.font_sub,
            activo=(self.fase == "JUGADOR_TURNO"),
        )

        # 2. Encabezado y Marcador estilo LCD
        titulo = self.font_titulo.render("TRUCO", True, PALETA["dorado"])
        surface.blit(titulo, (vx + 24, vy + 16))

        caja_pts = pygame.Rect(vx + 245, vy + 14, 280, 30)
        pygame.draw.rect(surface, PALETA["panel_oscuro"], caja_pts, border_radius=7)
        pygame.draw.rect(surface, PALETA["dorado"], caja_pts, 2, border_radius=7)
        txt_pts = self.font_sub.render(
            f"TÚ: {self.pts_jugador}/{self.puntos_objetivo}   |   CRUPIER: {self.pts_bot}/{self.puntos_objetivo}",
            True,
            PALETA["verde_activo"],
        )
        surface.blit(txt_pts, txt_pts.get_rect(center=caja_pts.center))

        mano_txt = "SOS MANO" if self.mano_es == "jugador" else "CRUPIER ES MANO"
        col_mano = PALETA["verde_activo"] if self.mano_es == "jugador" else PALETA["cian_info"]
        surface.blit(self.font_sub.render(mano_txt, True, col_mano), (vx + 540, vy + 21))

        # Indicador de modalidad (CON FLOR / SIN FLOR)
        badge_modo = pygame.Rect(vx + 24, vy + 46, 102, 24)
        pygame.draw.rect(surface, PALETA["panel_oscuro"], badge_modo, border_radius=6)
        borde_modo = PALETA["verde_activo"] if self.con_flor else PALETA["dorado_suave"]
        col_modo = PALETA["verde_activo"] if self.con_flor else PALETA["texto_sec"]
        pygame.draw.rect(surface, borde_modo, badge_modo, 1, border_radius=6)
        lbl_modo = self.font_sub.render("CON FLOR" if self.con_flor else "SIN FLOR", True, col_modo)
        surface.blit(lbl_modo, lbl_modo.get_rect(center=badge_modo.center))

        if self.nivel_truco > 0:
            badge_t = pygame.Rect(vx + 132, vy + 46, 165, 24)
            pygame.draw.rect(surface, PALETA["panel_oscuro"], badge_t, border_radius=6)
            pygame.draw.rect(surface, PALETA["dorado"], badge_t, 2, border_radius=6)
            lbl_t = self.font_sub.render(
                f"{self._nombre_truco(self.nivel_truco)} ({self._puntos_truco_actual()} pts)",
                True,
                PALETA["dorado"],
            )
            surface.blit(lbl_t, lbl_t.get_rect(center=badge_t.center))

        # Botón cerrar unificado
        dibujar_boton_casino(
            surface,
            self.btn_cerrar,
            "X",
            self.font_btn,
            pos_mouse,
            estilo="rojo",
            activo=True,
        )

        # 3. Mano del Crupier
        col_crupier = PALETA["verde_activo"] if self.fase == "BOT_TURNO" else PALETA["dorado"]
        surface.blit(self.font_sub.render("CRUPIER", True, col_crupier), (vx + 42, vy + 74))
        for i in range(len(self.mano_bot)):
            r_bot = pygame.Rect(vx + 40 + i * 44, vy + 94, 56, 82)
            self._dibujar_dorso(surface, r_bot)

        # 4. Las 3 Bazas
        for idx in range(3):
            slot_x = vx + 195 + idx * 125
            baza = self.bazas[idx]

            col_baza = PALETA["texto_sec"]
            if baza["ganador"] == "jugador":
                col_baza = PALETA["verde_activo"]
            elif baza["ganador"] == "bot":
                col_baza = PALETA["rojo_carta"]
            elif baza["ganador"] == "empate":
                col_baza = PALETA["cian_info"]

            lbl_b = self.font_sub.render(f"{idx + 1}ª BAZA", True, col_baza)
            surface.blit(lbl_b, (slot_x + 12, vy + 168))

            guia = pygame.Rect(slot_x, vy + 186, 80, 130)
            surface.blit(obtener_sprite_carta_vacia(guia.width, guia.height), guia.topleft)

            if baza["bot"] is not None:
                self._dibujar_carta(surface, baza["bot"], pygame.Rect(slot_x, vy + 186, 66, 98), en_mesa=True)
            if baza["jugador"] is not None:
                self._dibujar_carta(surface, baza["jugador"], pygame.Rect(slot_x + 14, vy + 218, 66, 98), en_mesa=True)

        # Indicadores de Flor y Envido (solo cuando ya terminó de repartir)
        if self.fase != "BARAJANDO":
            todas_j = self._todas_cartas_jugador()
            if self.con_flor and self._tiene_flor(todas_j):
                pts_flor_j = self._calcular_flor(todas_j)
                caja_flor = pygame.Rect(vx + 608, vy + 264, 128, 28)
                pygame.draw.rect(surface, PALETA["panel_oscuro"], caja_flor, border_radius=7)
                pygame.draw.rect(surface, PALETA["verde_activo"], caja_flor, 1, border_radius=7)
                lbl_flor = self.font_sub.render(f"Tu Flor: {pts_flor_j}", True, PALETA["verde_activo"])
                surface.blit(lbl_flor, lbl_flor.get_rect(center=caja_flor.center))

            pts_env_j = self._calcular_envido(todas_j)
            caja_env = pygame.Rect(vx + 608, vy + 298, 128, 28)
            pygame.draw.rect(surface, PALETA["panel_oscuro"], caja_env, border_radius=7)
            pygame.draw.rect(surface, PALETA["dorado_suave"], caja_env, 1, border_radius=7)
            lbl_env = self.font_sub.render(f"Tu Envido: {pts_env_j}", True, PALETA["dorado"])
            surface.blit(lbl_env, lbl_env.get_rect(center=caja_env.center))

        # 5. Barra de mensajes de estado
        barra = pygame.Rect(vx + 24, vy + 336, self.ancho - 48, 30)
        borde_barra = PALETA["verde_activo"] if self.fase in ("FIN_MANO", "FIN_PARTIDA") else PALETA["dorado_suave"]
        pygame.draw.rect(surface, PALETA["panel_oscuro"], barra, border_radius=7)
        pygame.draw.rect(surface, borde_barra, barra, 1, border_radius=7)
        txt_msg = self.font_texto.render(self.mensaje, True, PALETA["blanco"])
        surface.blit(txt_msg, (barra.x + 12, barra.y + 6))

        # 6. Botones de acción contextuales (estilo RaspyPoker)
        for rect, texto, _, estilo in self.botones_activos:
            dibujar_boton_casino(
                surface,
                rect,
                texto,
                self.font_btn,
                pos_mouse,
                estilo=estilo,
                activo=True,
            )

        # 7. Mano del jugador (con PNGs originales de cartas_españolas)
        self.rects_mano_jugador = []
        n = len(self.mano_jugador)
        if n > 0:
            espacio = 98
            # Anclado al ancho fijo de 3 cartas para que no salte mientras llegan una por una
            total_w = 2 * espacio + 82
            inicio_x = vx + (self.ancho - total_w) // 2
            base_y = vy + 418

            for i, carta in enumerate(self.mano_jugador):
                hover = (i == self.carta_hover_idx and self.fase == "JUGADOR_TURNO")
                offset_y = -14 if hover else 0
                r_carta = pygame.Rect(inicio_x + i * espacio, base_y + offset_y, 82, 122)
                self.rects_mano_jugador.append(r_carta)
                self._dibujar_carta(surface, carta, r_carta, en_mesa=False, resaltada=hover)

        # 8. Animación visual de barajado (riffle shuffle) y reparto 1 a 1
        if self.fase == "BARAJANDO":
            self._actualizar_y_dibujar_shuffle(surface)

        # 9. Animación de carta recién jugada
        if self.anim_carta:
            ahora = pygame.time.get_ticks()
            t = (ahora - self.anim_carta["t0"]) / self.anim_carta["dur"]
            if t >= 1.0:
                self.anim_carta = None
            else:
                ease = 1 - (1 - t) ** 3
                ix, iy = self.anim_carta["inicio"]
                dx, dy = self.anim_carta["destino"]
                cx = int(ix + (dx - ix) * ease)
                cy = int(iy + (dy - iy) * ease)
                ang = self.anim_carta.get("rot_ini", 0.0) * (1.0 - ease)
                self._dibujar_carta(
                    surface,
                    self.anim_carta["carta"],
                    pygame.Rect(cx, cy, 66, 98),
                    en_mesa=True,
                    angulo=ang,
                )

        # 10. Globos de diálogo de cantos
        self._dibujar_globo(surface, self.globo_bot, (vx + 310, vy + 122), es_rival=True)
        self._dibujar_globo(surface, self.globo_jugador, (vx + 635, vy + 455), es_rival=False)

        # 11. Textos flotantes de puntos
        self.flotantes.draw(surface)


# --- PRUEBA INDEPENDIENTE DEL TRUCO ---
if __name__ == "__main__":
    pygame.init()
    pantalla = pygame.display.set_mode((800, 600))
    pygame.display.set_caption("Prueba Independiente - Truco")
    reloj = pygame.time.Clock()

    truco = MinijuegoTruco(800, 600)
    truco.abrir()

    ejecutando = True
    try:
        while ejecutando:
            reloj.tick(60)
            pantalla.fill(PALETA["fondo_pano"])

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    ejecutando = False
                truco.manejar_evento(event)

            if not truco.activo:
                ejecutando = False

            truco.draw(pantalla)
            pygame.display.update()
    finally:
        pygame.quit()