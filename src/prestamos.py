import json
import math
import os
import pygame
import numpy as np
import src.billetera as billetera

_RUTA_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_PRESTAMOS = os.path.join(_RUTA_BASE, "prestamos.json")
MONTO_DEFAULT = 2000
MONTO_MINIMO = 100
MONTO_MAXIMO = 25000
SEGUNDOS_PRESTAMO = 15 * 60  # 15 minutos

_CACHE_FUENTES_PREST = {}


def _fuente_prest(tamano, bold=True):
    tamano = max(10, int(round(tamano)))
    clave = (tamano, bold)
    if clave not in _CACHE_FUENTES_PREST:
        _CACHE_FUENTES_PREST[clave] = pygame.font.SysFont(
            "Consolas,DejaVu Sans Mono,Courier New", tamano, bold=bold
        )
    return _CACHE_FUENTES_PREST[clave]


def _sintetizar_monedas():
    """Sonido corto de monedas al recibir o devolver plata."""
    try:
        if not pygame.mixer.get_init():
            return None
        freq, _, canales = pygame.mixer.get_init()
        dur = 0.16
        t = np.arange(int(freq * dur)) / freq
        s1 = np.sin(2 * np.pi * 1320 * t) * np.exp(-t * 32)
        t2 = np.maximum(0.0, t - 0.045)
        s2 = np.sin(2 * np.pi * 1760 * t2) * np.exp(-t2 * 28) * (t >= 0.045)
        s = (s1 * 0.5 + s2 * 0.6) * (1.0 - np.exp(-t * 800))
        pcm = (np.clip(s, -1.0, 1.0) * 32767 * 0.16).astype(np.int16)
        if canales >= 2:
            pcm = np.stack([pcm] * canales, axis=1)
        return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))
    except Exception:
        return None


class SistemaPrestamos:
    def __init__(self, prestamista="Prestamista", duracion_seg=SEGUNDOS_PRESTAMO):
        self.prestamista = prestamista
        self.duracion_base = duracion_seg
        self.monto_minimo = MONTO_MINIMO
        self.monto_maximo = MONTO_MAXIMO

        self.activo = False
        self.monto_adeudado = 0
        self.tiempo_restante = 0.0
        self.tiempo_total = float(duracion_seg)
        self.cooldown_seg = 0.0

        self._sfx_monedas = _sintetizar_monedas()
        self._slot_cargado = None

    def sincronizar_slot(self, forzar=False):
        """Carga el préstamo correspondiente a la ranura activa."""
        slot_id = str(billetera.obtener_slot_activo())
        if not forzar and self._slot_cargado == slot_id:
            return
        self._slot_cargado = slot_id
        self.activo = False
        self.monto_adeudado = 0
        self.tiempo_restante = 0.0
        self.cooldown_seg = 0.0

        if not os.path.exists(RUTA_PRESTAMOS):
            return
        try:
            with open(RUTA_PRESTAMOS, "r", encoding="utf-8") as f:
                data = json.load(f)
            info = data.get(slot_id)
            if info:
                self.cooldown_seg = max(0.0, float(info.get("cooldown_seg", 0.0)))
                if info.get("activo"):
                    self.activo = True
                    self.prestamista = info.get("prestamista", self.prestamista)
                    self.monto_adeudado = int(info.get("monto", MONTO_DEFAULT))
                    self.tiempo_restante = max(0.0, float(info.get("tiempo_restante", 0.0)))
                    self.tiempo_total = max(1.0, float(info.get("tiempo_total", self.duracion_base)))
        except Exception:
            pass

    def guardar(self):
        slot_id = str(billetera.obtener_slot_activo())
        data = {}
        if os.path.exists(RUTA_PRESTAMOS):
            try:
                with open(RUTA_PRESTAMOS, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = {}

        if self.activo or self.cooldown_seg > 0.5:
            data[slot_id] = {
                "activo": self.activo,
                "prestamista": self.prestamista,
                "monto": self.monto_adeudado,
                "tiempo_restante": round(self.tiempo_restante, 2),
                "tiempo_total": self.tiempo_total,
                "cooldown_seg": round(self.cooldown_seg, 2),
            }
        else:
            data.pop(slot_id, None)

        try:
            with open(RUTA_PRESTAMOS, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def _ajustar_saldo(self, nuevo_saldo, jugador):
        nuevo_saldo = max(0, int(nuevo_saldo))
        billetera.guardar_partida(
            saldo=nuevo_saldo,
            pos_x=jugador.shape.x,
            pos_y=jugador.shape.y,
        )

    def solicitar_prestamo(self, jugador, monto=MONTO_DEFAULT, volumen_sfx=1.0):
        """Entrega el monto solicitado y activa el contador de 15 minutos."""
        self.sincronizar_slot()
        if self.activo:
            fmt = f"${self.monto_adeudado:,}".replace(",", ".")
            return False, f"Ya me debes {fmt}. Págame primero."

        if self.cooldown_seg > 0:
            mins = int(math.ceil(self.cooldown_seg / 60.0))
            return False, f"Ahora no. Vuelve en {mins} min."

        monto = int(monto)
        if monto < self.monto_minimo:
            fmt_min = f"${self.monto_minimo:,}".replace(",", ".")
            return False, f"Mínimo {fmt_min}."
        if monto > self.monto_maximo:
            fmt_max = f"${self.monto_maximo:,}".replace(",", ".")
            return False, f"No tengo tanto. Máximo {fmt_max}."

        self.activo = True
        self.monto_adeudado = monto
        self.tiempo_total = float(self.duracion_base)
        self.tiempo_restante = float(self.duracion_base)

        saldo_actual = billetera.obtener_saldo()
        self._ajustar_saldo(saldo_actual + monto, jugador)
        self.guardar()

        if self._sfx_monedas is not None:
            self._sfx_monedas.set_volume(volumen_sfx)
            self._sfx_monedas.play()

        fmt = f"${monto:,}".replace(",", ".")
        mins = self.duracion_base // 60
        return True, f"Toma {fmt}. Tienes {mins} minutos para devolvérmelos."

    def devolver_prestamo(self, jugador, volumen_sfx=1.0):
        """Cobra la deuda si el jugador tiene suficiente dinero."""
        self.sincronizar_slot()
        if not self.activo:
            return False, "No me debes nada."

        saldo_actual = billetera.obtener_saldo()
        fmt_deuda = f"${self.monto_adeudado:,}".replace(",", ".")
        if saldo_actual < self.monto_adeudado:
            fmt_sal = f"${saldo_actual:,}".replace(",", ".")
            return False, f"Te falta plata. Tienes {fmt_sal} y me debes {fmt_deuda}."

        self._ajustar_saldo(saldo_actual - self.monto_adeudado, jugador)
        self.activo = False
        self.monto_adeudado = 0
        self.tiempo_restante = 0.0
        self.guardar()

        if self._sfx_monedas is not None:
            self._sfx_monedas.set_volume(volumen_sfx)
            self._sfx_monedas.play()

        return True, f"Listo, {fmt_deuda} saldados."

    def update(self, dt_ms, jugador, pausado=False):
        """Descuenta el tiempo y cobra automáticamente al llegar a 0."""
        self.sincronizar_slot()
        dt_seg = dt_ms / 1000.0

        if self.cooldown_seg > 0:
            self.cooldown_seg = max(0.0, self.cooldown_seg - dt_seg)

        if not self.activo or pausado:
            return None

        self.tiempo_restante = max(0.0, self.tiempo_restante - dt_seg)
        if self.tiempo_restante > 0:
            return None

        deuda = self.monto_adeudado
        saldo_actual = billetera.obtener_saldo()
        fmt_deuda = f"${deuda:,}".replace(",", ".")

        self.activo = False
        self.monto_adeudado = 0
        self.tiempo_restante = 0.0

        if saldo_actual >= deuda:
            self._ajustar_saldo(saldo_actual - deuda, jugador)
            self.guardar()
            return f"Se acabó el tiempo. Me cobré los {fmt_deuda}."
        elif saldo_actual > 0:
            fmt_quitado = f"${saldo_actual:,}".replace(",", ".")
            self._ajustar_saldo(0, jugador)
            self.cooldown_seg = 120.0
            self.guardar()
            return f"Se acabó el tiempo y no tenías los {fmt_deuda}. Me llevé los {fmt_quitado} que te quedaban."
        else:
            self.cooldown_seg = 180.0
            self.guardar()
            return f"Se acabó el tiempo de los {fmt_deuda} y estás en $0. No te presto más por un rato."

    def dibujar_interfaz_caja(self, superficie, rect_caja, modo, texto_monto):
        """Dibuja el campo numérico o aviso de pago dentro del cuadro de diálogo HD."""
        esc = max(0.85, superficie.get_height() / 600.0)
        f_input = _fuente_prest(18 * esc, bold=True)
        f_hint = _fuente_prest(13 * esc, bold=True)

        pad_x = int(round(26 * esc))
        if modo == "pedir":
            valor_num = int(texto_monto) if texto_monto else MONTO_DEFAULT
            fmt_val = f"${valor_num:,}".replace(",", ".")
            cursor = "▌" if (pygame.time.get_ticks() // 400) % 2 == 0 else " "

            box_w = int(round(270 * esc))
            box_h = int(round(36 * esc))
            caja_num = pygame.Rect(rect_caja.x + pad_x, rect_caja.bottom - box_h - int(round(18 * esc)), box_w, box_h)
            superficie.fill((16, 20, 30), caja_num)
            pygame.draw.rect(superficie, (110, 245, 160), caja_num, max(2, int(round(2 * esc))))

            etiqueta = f"> {fmt_val}{cursor}" if texto_monto else f"> {fmt_val} (default){cursor}"
            color_txt = (110, 245, 160) if texto_monto else (180, 215, 195)
            lbl = f_input.render(etiqueta, True, color_txt)
            superficie.blit(lbl, (caja_num.x + int(round(10 * esc)), caja_num.centery - lbl.get_height() // 2))

            hint = f_hint.render(
                f"Escribe monto (máx ${self.monto_maximo:,})  |  [ENTER] Pedir".replace(",", "."),
                True,
                (175, 185, 195),
            )
            superficie.blit(hint, (caja_num.right + int(round(16 * esc)), caja_num.centery - hint.get_height() // 2))

        elif modo == "pagar":
            fmt_deuda = f"${self.monto_adeudado:,}".replace(",", ".")
            hint = f_hint.render(
                f"[ENTER] Pagar {fmt_deuda} ahora   |   [X] Salir",
                True,
                (110, 245, 160),
            )
            superficie.blit(hint, (rect_caja.x + pad_x, rect_caja.bottom - hint.get_height() - int(round(20 * esc))))

    def dibujar_hud_superior(self, superficie):
        """Muestra el cartel arriba al centro con la deuda y el tiempo restante en HD."""
        if not self.activo:
            return

        esc = max(0.85, superficie.get_height() / 600.0)
        f_hud = _fuente_prest(15 * esc, bold=True)

        segs = int(math.ceil(self.tiempo_restante))
        mins = segs // 60
        rem_s = segs % 60
        tiempo_txt = f"{mins}m {rem_s:02d}s" if mins > 0 else f"{rem_s}s"
        monto_fmt = f"${self.monto_adeudado:,}".replace(",", ".")

        if segs <= 60:
            parpadeo = (pygame.time.get_ticks() // 280) % 2 == 0
            color_borde = (255, 85, 85) if parpadeo else (180, 45, 45)
            color_tiempo = (255, 100, 100)
        elif segs <= 300:
            color_borde = (255, 175, 65)
            color_tiempo = (255, 190, 85)
        else:
            color_borde = (255, 215, 75)
            color_tiempo = (115, 255, 155)

        prefijo = f"{self.prestamista} te prestó {monto_fmt} — quedan "
        lbl_pref = f_hud.render(prefijo, True, (245, 245, 248))
        lbl_t = f_hud.render(tiempo_txt, True, color_tiempo)

        pad_x = int(round(14 * esc))
        ancho_caja = lbl_pref.get_width() + lbl_t.get_width() + pad_x * 2
        alto_caja = max(28, int(round(32 * esc)))
        margen_y = int(round(14 * esc))
        caja = pygame.Rect((superficie.get_width() - ancho_caja) // 2, margen_y, ancho_caja, alto_caja)

        sombra_off = max(2, int(round(3 * esc)))
        superficie.fill((0, 0, 0), caja.move(sombra_off, sombra_off))
        superficie.fill((14, 16, 22), caja)
        pygame.draw.rect(superficie, color_borde, caja, max(2, int(round(2 * esc))))

        x_txt = caja.x + pad_x
        y_txt = caja.y + int(round(5 * esc))
        superficie.blit(lbl_pref, (x_txt, y_txt))
        superficie.blit(lbl_t, (x_txt + lbl_pref.get_width(), y_txt))

        ratio = max(0.0, min(1.0, self.tiempo_restante / self.tiempo_total))
        barra_h = max(3, int(round(3 * esc)))
        barra_pad = int(round(4 * esc))
        barra_bg = pygame.Rect(caja.x + barra_pad, caja.bottom - barra_h - 2, caja.width - barra_pad * 2, barra_h)
        superficie.fill((35, 38, 50), barra_bg)
        if ratio > 0:
            superficie.fill(color_tiempo, pygame.Rect(barra_bg.x, barra_bg.y, int(barra_bg.width * ratio), barra_h))