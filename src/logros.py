import json
import os
import pygame
import numpy as np
import src.billetera as billetera

_RUTA_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_LOGROS = os.path.join(_RUTA_BASE, "logros.json")
SUERTE_POR_EASTER_EGG = 1.0  # +1% por cada easter egg
SUERTE_MAXIMA = 20.0         # Tope máximo de suerte acumulada

_PENDIENTES_NOTIFICACION = []
_CACHE_FUENTES_LOGROS = {}


def _fuente_logro(tamano, bold=True):
    tamano = max(10, int(round(tamano)))
    clave = (tamano, bold)
    if clave not in _CACHE_FUENTES_LOGROS:
        _CACHE_FUENTES_LOGROS[clave] = pygame.font.SysFont(
            "Consolas,DejaVu Sans Mono,Courier New", tamano, bold=bold
        )
    return _CACHE_FUENTES_LOGROS[clave]


def _sintetizar_fanfarria():
    """Sonido retro corto de 3 notas al desbloquear un logro o easter egg."""
    try:
        if not pygame.mixer.get_init():
            return None
        freq, _, canales = pygame.mixer.get_init()
        notas = [(523.25, 0.00, 0.09), (659.25, 0.08, 0.09), (1046.50, 0.16, 0.22)]
        dur_total = 0.40
        t = np.arange(int(freq * dur_total)) / freq
        onda = np.zeros_like(t)
        for f_hz, inicio, largo in notas:
            mascara = (t >= inicio) & (t < inicio + largo)
            t_local = np.maximum(0.0, t - inicio)
            env = (1.0 - np.exp(-t_local * 500)) * np.exp(-t_local * 14)
            onda += np.sin(2 * np.pi * f_hz * t_local) * env * mascara
        pcm = (np.clip(onda, -1.0, 1.0) * 32767 * 0.16).astype(np.int16)
        if canales >= 2:
            pcm = np.stack([pcm] * canales, axis=1)
        return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))
    except Exception:
        return None


# =====================================================================
# CATÁLOGO CENTRAL DE LOGROS Y EASTER EGGS
# =====================================================================
CATALOGO_LOGROS = {
    # --- LOGROS DE DINERO Y PRÉSTAMOS (0% suerte) ---
    "ganar_100": {
        "titulo": "Primeras Chauchas",
        "descripcion": "Gana $100 o más de una sola vez.",
        "tipo": "logro",
        "oculto": False,
        "suerte": 0.0,
    },
    "ganar_1000": {
        "titulo": "GOOD",
        "descripcion": "Gana $1.000 o más de una sola vez.",
        "tipo": "logro",
        "oculto": False,
        "suerte": 0.0,
    },
    "ganar_10000": {
        "titulo": "ASALTO",
        "descripcion": "Gana $10.000 o más de una sola vez.",
        "tipo": "logro",
        "oculto": False,
        "suerte": 0.0,
    },
    "perder_1000": {
        "titulo": "ah?",
        "descripcion": "Pierde $1.000 o más en una sola tirada.",
        "tipo": "logro",
        "oculto": False,
        "suerte": 0.0,
    },
    "perder_10000": {
        "titulo": "te falla?",
        "descripcion": "Pierde $10.000 o más en una sola tirada.",
        "tipo": "logro",
        "oculto": False,
        "suerte": 0.0,
    },
    "deudor": {
        "titulo": "Deudor",
        "descripcion": "Pídele más de $10.000 al prestamista.",
        "tipo": "logro",
        "oculto": False,
        "suerte": 0.0,
    },
    "saldo_50000": {
        "titulo": "Puto amo",
        "descripcion": "Acumula $50.000 en total en tu bolsillo.",
        "tipo": "logro",
        "oculto": False,
        "suerte": 0.0,
    },
    "saldo_100000": {
        "titulo": "????",
        "descripcion": "Acumula $100.000 en total en tu bolsillo.",
        "tipo": "logro",
        "oculto": False,
        "suerte": 0.0,
    },

    # --- EASTER EGGS (+1% de suerte cada uno) ---
    "backrooms": {
        "titulo": "Backrooms",
        "descripcion": "No sabes por qué cambiaste de 2D a pseudo 3D",
        "tipo": "easter_egg",
        "oculto": True,
        "suerte": 1.0,
    },
}


def _desbloquear_en_disco(logro_id, slot_id=None):
    """Guarda un logro directamente en JSON y lo encola para mostrar banner al volver al casino."""
    if logro_id not in CATALOGO_LOGROS:
        return False
    sid = str(billetera.obtener_slot_activo() if slot_id is None else slot_id)

    data = {}
    if os.path.exists(RUTA_LOGROS):
        try:
            with open(RUTA_LOGROS, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}

    actuales = set(data.get(sid, []))
    if logro_id in actuales:
        return False

    actuales.add(logro_id)
    data[sid] = sorted(actuales)
    try:
        with open(RUTA_LOGROS, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception:
        pass

    if (sid, logro_id) not in _PENDIENTES_NOTIFICACION:
        _PENDIENTES_NOTIFICACION.append((sid, logro_id))
    return True


def registrar_resultado_jugada(diferencia_neta, saldo_total=None):
    """
    Helper global opcional: puedes llamarlo desde cualquier minijuego al terminar
    una tirada/mano individual (ej. registrar_resultado_jugada(-1500)).
    """
    if saldo_total is None:
        saldo_total = billetera.obtener_saldo()

    if diferencia_neta >= 100:
        _desbloquear_en_disco("ganar_100")
    if diferencia_neta >= 1000:
        _desbloquear_en_disco("ganar_1000")
    if diferencia_neta >= 10000:
        _desbloquear_en_disco("ganar_10000")

    if diferencia_neta <= -1000:
        _desbloquear_en_disco("perder_1000")
    if diferencia_neta <= -10000:
        _desbloquear_en_disco("perder_10000")

    if saldo_total >= 50000:
        _desbloquear_en_disco("saldo_50000")
    if saldo_total >= 100000:
        _desbloquear_en_disco("saldo_100000")


def obtener_suerte(slot_id=None):
    """Devuelve el bono de suerte acumulado en % (ej. 3.0 significa +3% de suerte)."""
    if slot_id is None:
        slot_id = str(billetera.obtener_slot_activo())
    else:
        slot_id = str(slot_id)

    if not os.path.exists(RUTA_LOGROS):
        return 0.0
    try:
        with open(RUTA_LOGROS, "r", encoding="utf-8") as f:
            data = json.load(f)
        desbloqueados = data.get(slot_id, [])
    except Exception:
        return 0.0

    total = 0.0
    for item_id in desbloqueados:
        info = CATALOGO_LOGROS.get(item_id)
        if info and info.get("tipo") == "easter_egg":
            total += float(info.get("suerte", SUERTE_POR_EASTER_EGG))
    return min(SUERTE_MAXIMA, total)


def registrar_easter_egg(ee_id, titulo=None, descripcion=None, oculto=True):
    """Helper rápido para registrar nuevos easter eggs dinámicamente desde cualquier archivo."""
    if ee_id not in CATALOGO_LOGROS:
        CATALOGO_LOGROS[ee_id] = {
            "titulo": titulo or ee_id,
            "descripcion": descripcion or "Descubriste un easter egg oculto.",
            "tipo": "easter_egg",
            "oculto": oculto,
            "suerte": SUERTE_POR_EASTER_EGG,
        }


class SistemaLogros:
    def __init__(self):
        self.abierto = False
        self.pestana = "logros"  # "logros" | "easter_eggs"
        self.boton_rect = pygame.Rect(0, 14, 32, 32)
        self.scroll_y = 0

        self.desbloqueados = set()
        self._slot_cargado = None
        self._cola_notificaciones = []
        self._notificacion_actual = None
        self._tiempo_notif = 0.0
        self._duracion_notif = 3600.0

        self._sfx_logro = _sintetizar_fanfarria()
        self.panel_rect = pygame.Rect(220, 110, 560, 480)
        self._velo = None

    def _calcular_layout(self, tamano_sup=None):
        if tamano_sup is None:
            surf = pygame.display.get_surface()
            tamano_sup = surf.get_size() if surf is not None else (1000, 700)
        w_sup, h_sup = tamano_sup
        esc = max(0.85, h_sup / 600.0)

        w_panel = min(int(round(580 * esc)), w_sup - int(round(40 * esc)))
        h_panel = min(int(round(480 * esc)), h_sup - int(round(40 * esc)))
        self.panel_rect = pygame.Rect(
            (w_sup - w_panel) // 2,
            (h_sup - h_panel) // 2,
            w_panel,
            h_panel,
        )
        p = self.panel_rect
        pad = int(round(24 * esc))
        tab_y = p.y + int(round(58 * esc))
        tab_h = int(round(30 * esc))
        tab_logros = pygame.Rect(p.x + pad, tab_y, int(round(165 * esc)), tab_h)
        tab_ee = pygame.Rect(tab_logros.right + int(round(8 * esc)), tab_y, int(round(195 * esc)), tab_h)

        btn_w = int(round(160 * esc))
        btn_h = int(round(34 * esc))
        btn_cerrar = pygame.Rect(p.centerx - btn_w // 2, p.bottom - btn_h - int(round(14 * esc)), btn_w, btn_h)
        return esc, p, tab_logros, tab_ee, btn_cerrar

    def sincronizar_slot(self, forzar=False):
        slot_id = str(billetera.obtener_slot_activo())
        if not forzar and self._slot_cargado == slot_id:
            return
        self._slot_cargado = slot_id
        self.desbloqueados = set()

        if not os.path.exists(RUTA_LOGROS):
            return
        try:
            with open(RUTA_LOGROS, "r", encoding="utf-8") as f:
                data = json.load(f)
            lista = data.get(slot_id, [])
            self.desbloqueados = {x for x in lista if x in CATALOGO_LOGROS}
        except Exception:
            self.desbloqueados = set()

    def guardar(self):
        slot_id = str(billetera.obtener_slot_activo())
        data = {}
        if os.path.exists(RUTA_LOGROS):
            try:
                with open(RUTA_LOGROS, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = {}

        data[slot_id] = sorted(self.desbloqueados)
        try:
            with open(RUTA_LOGROS, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def desbloquear(self, logro_id, volumen_sfx=1.0):
        """Desbloquea un logro o easter egg si aún no lo tiene la ranura actual."""
        self.sincronizar_slot()
        if logro_id not in CATALOGO_LOGROS or logro_id in self.desbloqueados:
            return False

        self.desbloqueados.add(logro_id)
        self.guardar()

        info = CATALOGO_LOGROS[logro_id]
        if info not in self._cola_notificaciones and self._notificacion_actual != info:
            self._cola_notificaciones.append(info)
        if self._notificacion_actual is None:
            self._activar_siguiente_notificacion(volumen_sfx)
        return True

    def _activar_siguiente_notificacion(self, volumen_sfx=1.0):
        if not self._cola_notificaciones:
            self._notificacion_actual = None
            return
        self._notificacion_actual = self._cola_notificaciones.pop(0)
        self._tiempo_notif = 0.0
        if self._sfx_logro is None:
            self._sfx_logro = _sintetizar_fanfarria()
        if self._sfx_logro is not None:
            self._sfx_logro.stop()
            self._sfx_logro.set_volume(max(0.0, min(1.0, float(volumen_sfx))))
            self._sfx_logro.play()

    def verificar_dinero(self, ganancia_neta=0, saldo_total=None, volumen_sfx=1.0, perdida_neta=0):
        """Evalúa los logros de ganancia, pérdida y saldo."""
        self.sincronizar_slot()
        if saldo_total is None:
            saldo_total = billetera.obtener_saldo()

        if ganancia_neta < 0 and perdida_neta == 0:
            perdida_neta = abs(ganancia_neta)

        if ganancia_neta >= 100:
            self.desbloquear("ganar_100", volumen_sfx)
        if ganancia_neta >= 1000:
            self.desbloquear("ganar_1000", volumen_sfx)
        if ganancia_neta >= 10000:
            self.desbloquear("ganar_10000", volumen_sfx)

        if perdida_neta >= 1000:
            self.desbloquear("perder_1000", volumen_sfx)
        if perdida_neta >= 10000:
            self.desbloquear("perder_10000", volumen_sfx)

        if saldo_total >= 50000:
            self.desbloquear("saldo_50000", volumen_sfx)
        if saldo_total >= 100000:
            self.desbloquear("saldo_100000", volumen_sfx)

    def verificar_prestamo(self, monto_pedido, volumen_sfx=1.0):
        """Evalúa el logro 'Deudor' al pedir más de $10.000 al prestamista."""
        self.sincronizar_slot()
        if monto_pedido > 10000:
            self.desbloquear("deudor", volumen_sfx)

    def suerte_actual(self):
        self.sincronizar_slot()
        total = 0.0
        for item_id in self.desbloqueados:
            info = CATALOGO_LOGROS.get(item_id)
            if info and info.get("tipo") == "easter_egg":
                total += float(info.get("suerte", SUERTE_POR_EASTER_EGG))
        return min(SUERTE_MAXIMA, total)

    def update(self, dt_ms, volumen_sfx=1.0):
        self.sincronizar_slot()
        if _PENDIENTES_NOTIFICACION:
            slot_actual = str(billetera.obtener_slot_activo())
            self.sincronizar_slot(forzar=True)
            pendientes = list(_PENDIENTES_NOTIFICACION)
            _PENDIENTES_NOTIFICACION.clear()
            for sid, logro_id in pendientes:
                if sid == slot_actual and logro_id in CATALOGO_LOGROS:
                    info = CATALOGO_LOGROS[logro_id]
                    if info not in self._cola_notificaciones and self._notificacion_actual != info:
                        self._cola_notificaciones.append(info)
            if self._notificacion_actual is None and self._cola_notificaciones:
                self._activar_siguiente_notificacion(volumen_sfx)

        if self._notificacion_actual is not None:
            self._tiempo_notif += dt_ms
            if self._tiempo_notif >= self._duracion_notif:
                self._activar_siguiente_notificacion(volumen_sfx)

    def dibujar_boton_hud(self, superficie, x_izq, y_top, pos_mouse, alto_boton=None):
        """Botón de trofeo en el HUD superior."""
        esc = max(0.85, superficie.get_height() / 600.0)
        lado = int(alto_boton) if alto_boton is not None else max(28, int(round(32 * esc)))
        self.boton_rect = pygame.Rect(x_izq, y_top, lado, lado)

        hover = self.boton_rect.collidepoint(pos_mouse)
        tiene_notif = self._notificacion_actual is not None
        borde = (255, 215, 0) if (hover or self.abierto or tiene_notif) else (245, 245, 245)

        sombra_off = max(2, int(round(3 * esc)))
        superficie.fill((0, 0, 0), self.boton_rect.move(sombra_off, sombra_off))
        superficie.fill((26, 30, 42) if hover else (14, 16, 22), self.boton_rect)
        pygame.draw.rect(superficie, borde, self.boton_rect, max(2, int(round(2 * esc))))

        cx, cy = self.boton_rect.center
        col = (255, 215, 0) if (hover or self.abierto) else (235, 210, 95)
        u = max(1, int(round(esc)))
        pygame.draw.rect(superficie, col, pygame.Rect(cx - 5 * u, cy - 7 * u, 10 * u, 7 * u))
        pygame.draw.rect(superficie, col, pygame.Rect(cx - 2 * u, cy, 4 * u, 4 * u))
        pygame.draw.rect(superficie, col, pygame.Rect(cx - 5 * u, cy + 4 * u, 10 * u, 2 * u))
        pygame.draw.line(superficie, col, (cx - 7 * u, cy - 6 * u), (cx - 7 * u, cy - 2 * u), u)
        pygame.draw.line(superficie, col, (cx + 6 * u, cy - 6 * u), (cx + 6 * u, cy - 2 * u), u)

    def dibujar_notificacion(self, superficie):
        """Banner en la esquina superior derecha cuando se desbloquea un logro o easter egg."""
        if self._notificacion_actual is None:
            return

        esc = max(0.85, superficie.get_height() / 600.0)
        f_badge = _fuente_logro(12 * esc, bold=True)
        f_item = _fuente_logro(14 * esc, bold=True)

        info = self._notificacion_actual
        es_ee = info.get("tipo") == "easter_egg"
        etiqueta = "EASTER EGG (+1% SUERTE)" if es_ee else "LOGRO DESBLOQUEADO"
        col_borde = (195, 115, 255) if es_ee else (255, 215, 0)

        lbl_tag = f_badge.render(etiqueta, True, col_borde)
        lbl_tit = f_item.render(info["titulo"], True, (255, 255, 255))

        w_box = max(lbl_tag.get_width(), lbl_tit.get_width()) + int(round(36 * esc))
        h_box = int(round(54 * esc))

        t = self._tiempo_notif
        if t < 260:
            despl_x = int((1.0 - (t / 260.0)) * (w_box + int(round(24 * esc))))
        elif t > self._duracion_notif - 260:
            despl_x = int(((t - (self._duracion_notif - 260)) / 260.0) * (w_box + int(round(24 * esc))))
        else:
            despl_x = 0

        margen = int(round(16 * esc))
        x_base = superficie.get_width() - w_box - margen
        caja = pygame.Rect(x_base + despl_x, margen, w_box, h_box)

        sombra_off = max(2, int(round(3 * esc)))
        superficie.fill((0, 0, 0), caja.move(sombra_off, sombra_off))
        superficie.fill((16, 18, 26), caja)
        pygame.draw.rect(superficie, col_borde, caja, max(2, int(round(2 * esc))))

        superficie.blit(lbl_tag, lbl_tag.get_rect(center=(caja.centerx, caja.y + int(round(17 * esc)))))
        superficie.blit(lbl_tit, lbl_tit.get_rect(center=(caja.centerx, caja.y + int(round(37 * esc)))))

    def manejar_evento(self, event, pos_mouse):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.boton_rect.inflate(8, 8).collidepoint(pos_mouse):
                self.abierto = not self.abierto
                self.scroll_y = 0
                return True

        if not self.abierto:
            return False

        esc, p, tab_logros, tab_ee, btn_cerrar = self._calcular_layout()
        paso_scroll = int(round(36 * esc))

        if event.type == pygame.MOUSEWHEEL:
            self.scroll_y = max(0, self.scroll_y - event.y * paso_scroll)
            return True

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_l):
                self.abierto = False
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB):
                self.pestana = "easter_eggs" if self.pestana == "logros" else "logros"
                self.scroll_y = 0
            elif event.key == pygame.K_DOWN:
                self.scroll_y += paso_scroll
            elif event.key == pygame.K_UP:
                self.scroll_y = max(0, self.scroll_y - paso_scroll)
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if tab_logros.collidepoint(pos_mouse):
                self.pestana = "logros"
                self.scroll_y = 0
            elif tab_ee.collidepoint(pos_mouse):
                self.pestana = "easter_eggs"
                self.scroll_y = 0
            elif btn_cerrar.collidepoint(pos_mouse) or not p.collidepoint(pos_mouse):
                self.abierto = False
            return True

        return True

    def draw(self, superficie, pos_mouse):
        if not self.abierto:
            return

        w_sup, h_sup = superficie.get_size()
        if self._velo is None or self._velo.get_size() != (w_sup, h_sup):
            self._velo = pygame.Surface((w_sup, h_sup))
            self._velo.fill((0, 0, 0))
            self._velo.set_alpha(165)
        superficie.blit(self._velo, (0, 0))

        esc, p, tab_logros, tab_ee, btn_cerrar = self._calcular_layout((w_sup, h_sup))
        f_titulo = _fuente_logro(19 * esc, bold=True)
        f_item = _fuente_logro(14 * esc, bold=True)
        f_desc = _fuente_logro(12 * esc, bold=False)
        f_badge = _fuente_logro(12 * esc, bold=True)

        sombra_off = max(4, int(round(6 * esc)))
        superficie.fill((0, 0, 0), p.move(sombra_off, sombra_off))
        superficie.fill((14, 16, 23), p)
        pygame.draw.rect(superficie, (255, 215, 0), p, max(2, int(round(3 * esc))))
        pygame.draw.rect(superficie, (45, 50, 66), p.inflate(-int(round(8 * esc)), -int(round(8 * esc))), 1)

        pad = int(round(24 * esc))
        tit = f_titulo.render("LOGROS Y SECRETOS", True, (255, 215, 0))
        superficie.blit(tit, (p.x + pad, p.y + int(round(20 * esc))))

        suerte = self.suerte_actual()
        col_suerte = (195, 115, 255) if suerte > 0 else (150, 156, 175)
        lbl_suerte = f_badge.render(f"Suerte extra: +{suerte:g}%", True, col_suerte)
        superficie.blit(lbl_suerte, (p.right - pad - lbl_suerte.get_width(), p.y + int(round(25 * esc))))

        for rect_t, clave, texto_t, col_act in (
            (tab_logros, "logros", "Logros", (255, 215, 0)),
            (tab_ee, "easter_eggs", "Easter Eggs (+1%)", (195, 115, 255)),
        ):
            activo = self.pestana == clave
            superficie.fill((34, 39, 54) if activo else (20, 23, 33), rect_t)
            pygame.draw.rect(superficie, col_act if activo else (80, 86, 105), rect_t, 2 if activo else 1)
            lbl_t = f_badge.render(texto_t, True, col_act if activo else (180, 185, 200))
            superficie.blit(lbl_t, lbl_t.get_rect(center=rect_t.center))

        tipo_filtro = "logro" if self.pestana == "logros" else "easter_egg"
        items = [(k, v) for k, v in CATALOGO_LOGROS.items() if v.get("tipo") == tipo_filtro]

        card_h = int(round(52 * esc))
        card_gap = int(round(6 * esc))
        paso_card = card_h + card_gap

        area_lista = pygame.Rect(
            p.x + int(round(20 * esc)),
            tab_logros.bottom + int(round(10 * esc)),
            p.width - int(round(40 * esc)),
            btn_cerrar.top - tab_logros.bottom - int(round(22 * esc)),
        )
        alto_total = len(items) * paso_card
        max_scroll = max(0, alto_total - area_lista.height)
        self.scroll_y = max(0, min(self.scroll_y, max_scroll))

        clip_anterior = superficie.get_clip()
        superficie.set_clip(area_lista)

        y_lista = area_lista.y + int(round(4 * esc)) - self.scroll_y
        if not items:
            vacio = f_item.render("Próximamente... (aún no hay secretos agregados)", True, (150, 156, 175))
            superficie.blit(vacio, vacio.get_rect(center=(p.centerx, area_lista.centery)))
        else:
            ancho_card = area_lista.width - (int(round(14 * esc)) if max_scroll > 0 else int(round(8 * esc)))
            for item_id, info in items:
                completado = item_id in self.desbloqueados
                card = pygame.Rect(area_lista.x + int(round(4 * esc)), y_lista, ancho_card, card_h)
                bg_card = (26, 36, 30) if completado else (20, 23, 33)
                borde_card = (110, 245, 155) if completado else (58, 64, 82)

                superficie.fill(bg_card, card)
                pygame.draw.rect(superficie, borde_card, card, 1)

                if completado:
                    titulo_txt = info["titulo"]
                    desc_txt = info["descripcion"]
                    col_tit = (115, 255, 155) if tipo_filtro == "logro" else (210, 145, 255)
                    estado_txt = "[OK]"
                else:
                    oculto = info.get("oculto", False)
                    titulo_txt = "???" if oculto else info["titulo"]
                    desc_txt = "Secreto oculto por descubrir..." if oculto else info["descripcion"]
                    col_tit = (175, 180, 195)
                    estado_txt = "[--]"

                lbl_t = f_item.render(titulo_txt, True, col_tit)
                lbl_d = f_desc.render(desc_txt, True, (195, 200, 215))
                lbl_e = f_badge.render(estado_txt, True, col_tit)

                pad_card = int(round(12 * esc))
                superficie.blit(lbl_t, (card.x + pad_card, card.y + int(round(7 * esc))))
                superficie.blit(lbl_d, (card.x + pad_card, card.y + int(round(28 * esc))))
                superficie.blit(lbl_e, (card.right - pad_card - lbl_e.get_width(), card.y + int(round(8 * esc))))

                y_lista += paso_card

        superficie.set_clip(clip_anterior)

        if max_scroll > 0:
            bar_w = max(4, int(round(4 * esc)))
            pista_x = area_lista.right - bar_w - 1
            pygame.draw.rect(superficie, (32, 36, 48), (pista_x, area_lista.y + 4, bar_w, area_lista.height - 8))
            thumb_h = max(int(round(24 * esc)), int((area_lista.height / float(alto_total)) * (area_lista.height - 8)))
            thumb_y = area_lista.y + 4 + int((self.scroll_y / float(max_scroll)) * (area_lista.height - 8 - thumb_h))
            pygame.draw.rect(superficie, (255, 215, 0), (pista_x, thumb_y, bar_w, thumb_h), border_radius=2)

        hov_c = btn_cerrar.collidepoint(pos_mouse)
        superficie.fill((65, 175, 95) if hov_c else (42, 130, 68), btn_cerrar)
        pygame.draw.rect(superficie, (220, 255, 225), btn_cerrar, max(2, int(round(2 * esc))), border_radius=6)
        txt_c = f_badge.render("Cerrar [ESC]", True, (255, 255, 255))
        superficie.blit(txt_c, txt_c.get_rect(center=btn_cerrar.center))