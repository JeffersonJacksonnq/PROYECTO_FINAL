import sys
import os
import random
import time
from itertools import combinations
from collections import Counter
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QSlider, QLCDNumber, QProgressBar,
    QTableWidget, QTableWidgetItem, QDialog, QComboBox, QCheckBox,
    QGroupBox, QMessageBox, QHeaderView
)
from PySide6.QtCore import Qt, QThread, Signal, QRect, QTimer
from PySide6.QtGui import QFont, QPainter, QColor, QPen, QBrush, QLinearGradient

try:
    from src.billetera import obtener_saldo, establecer_saldo
except ImportError:
    from billetera import obtener_saldo, establecer_saldo

# Detectar si estamos REALMENTE en una Raspberry Pi
IS_RASPBERRY_PI = os.path.exists("/sys/firmware/devicetree/base/model")
if IS_RASPBERRY_PI:
    try:
        from gpiozero import Button, DistanceSensor, RotaryEncoder
        RPI_CONNECTED = True
    except ImportError:
        RPI_CONNECTED = False
else:
    RPI_CONNECTED = False

STARTING_BANKROLL = 5000
SMALL_BLIND = 25
BIG_BLIND = 50


# =====================================================================
# 1. COMPONENTES GRÁFICOS DE CASINO (Cartas, Fichas Clickeables y Pilas)
# =====================================================================
class PlayingCardWidget(QWidget):
    """Dibuja una carta de póker real con QPainter (soporta tamaño normal y compacto)"""
    def __init__(self, card_str="--", compact=False, parent=None):
        super().__init__(parent)
        self.card_str = card_str
        self.compact = compact
        if compact:
            self.setFixedSize(58, 86)
        else:
            self.setFixedSize(85, 122)

    def set_card(self, card_str):
        self.card_str = card_str
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRect(3, 3, self.width() - 6, self.height() - 6)

        if self.card_str == "--":
            pen = QPen(QColor(255, 211, 42, 90), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(QColor(0, 0, 0, 45))
            painter.drawRoundedRect(rect, 8, 8)
            return

        # Sombra
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 110))
        painter.drawRoundedRect(QRect(5, 5, self.width() - 6, self.height() - 6), 8, 8)

        # Carta boca abajo
        if self.card_str in ["🂠", "?"]:
            painter.setBrush(QColor("#eb2f06"))
            painter.setPen(QPen(QColor("#ffffff"), 2))
            painter.drawRoundedRect(rect, 8, 8)

            pad = 7 if self.compact else 10
            inner = QRect(pad, pad, self.width() - pad * 2, self.height() - pad * 2)
            grad = QLinearGradient(0, 0, self.width(), self.height())
            grad.setColorAt(0, QColor("#b71540"))
            grad.setColorAt(1, QColor("#0c2461"))
            painter.setBrush(QBrush(grad))
            painter.setPen(QPen(QColor("#ffd32a"), 1, Qt.PenStyle.DotLine))
            painter.drawRoundedRect(inner, 5, 5)

            painter.setPen(QColor("#ffd32a"))
            f_size = 15 if self.compact else 22
            painter.setFont(QFont("Arial", f_size, QFont.Weight.Bold))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "♠")
            return

        # Carta boca arriba
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(QPen(QColor("#1e272e"), 2))
        painter.drawRoundedRect(rect, 8, 8)

        suit = self.card_str[-1]
        rank = self.card_str[:-1]
        is_red = suit in ['♥', '♦']
        color = QColor("#e84118") if is_red else QColor("#1e272e")
        painter.setPen(color)

        rank_font = 10 if self.compact else 13
        center_font = 20 if self.compact else 30

        painter.setFont(QFont("Arial", rank_font, QFont.Weight.Bold))
        painter.drawText(QRect(7, 5, 30, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, rank)

        painter.setFont(QFont("Arial", center_font))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, suit)

        painter.setFont(QFont("Arial", rank_font, QFont.Weight.Bold))
        painter.drawText(QRect(self.width() - 35, self.height() - 22, 28, 18),
                         Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, rank)


class ChipButton(QPushButton):
    """Ficha de casino redonda e interactiva para hacer clic y sumar a la apuesta"""
    def __init__(self, value, color_hex, parent=None):
        super().__init__(parent)
        self.value = value
        self.base_color = QColor(color_hex)
        self.setFixedSize(60, 60)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"Clic para agregar +${value} a tu oferta")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        offset = 2 if self.isDown() else 0

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 120))
        painter.drawEllipse(4, 5, 52, 52)

        chip_rect = QRect(3, 2 + offset, 52, 52)
        painter.setBrush(self.base_color)
        painter.setPen(QPen(QColor("#ffffff"), 2))
        painter.drawEllipse(chip_rect)

        dash_pen = QPen(QColor("#ffffff"), 4, Qt.PenStyle.DashLine)
        painter.setPen(dash_pen)
        painter.drawEllipse(QRect(7, 6 + offset, 44, 44))

        painter.setPen(QPen(QColor("#ffd32a"), 1))
        painter.setBrush(self.base_color.darker(125))
        painter.drawEllipse(QRect(13, 12 + offset, 32, 32))

        painter.setPen(QColor("#ffffff"))
        painter.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        painter.drawText(chip_rect, Qt.AlignmentFlag.AlignCenter, f"${self.value}")


class ChipStackWidget(QWidget):
    """Dibuja una pila 3D de fichas de póker en la mesa según el monto apostado"""
    CHIP_SPECS = [
        (500, "#8e44ad"),  # Morada $500
        (100, "#2f3640"),  # Negra $100
        (50,  "#27ae60"),  # Verde $50
        (25,  "#2980b9"),  # Azul $25
        (10,  "#c0392b"),  # Roja $10
        (5,   "#d35400"),  # Naranja $5
    ]

    def __init__(self, title="Apuesta", compact=False, parent=None):
        super().__init__(parent)
        self.title = title
        self.compact = compact
        self.amount = 0
        self.action_badge = ""
        if compact:
            self.setFixedSize(118, 98)
        else:
            self.setFixedSize(160, 122)

    def set_Stack(self, amount, badge_text=""):
        self.amount = amount
        self.action_badge = badge_text
        self.update()

    def _calculate_chips(self, amount):
        rem = amount
        chips = []
        for val, col in self.CHIP_SPECS:
            count = rem // val
            for _ in range(count):
                chips.append((val, col))
            rem %= val
        if rem > 0 and not chips:
            chips.append((rem, "#c0392b"))
        max_c = 10 if self.compact else 14
        return chips[:max_c]

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.setPen(QColor("#ffd32a"))
        painter.setFont(QFont("Arial", 8 if self.compact else 9, QFont.Weight.Bold))
        painter.drawText(QRect(0, 0, self.width(), 16), Qt.AlignmentFlag.AlignCenter, self.title)

        if self.action_badge:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 170))
            painter.drawRoundedRect(QRect(4, 16, self.width() - 8, 18), 5, 5)
            painter.setPen(QColor("#0be881"))
            painter.setFont(QFont("Arial", 7 if self.compact else 8, QFont.Weight.Bold))
            painter.drawText(QRect(4, 16, self.width() - 8, 18), Qt.AlignmentFlag.AlignCenter, self.action_badge)

        chip_w = 46 if self.compact else 58
        chip_h = 17 if self.compact else 21
        base_x = (self.width() - chip_w) // 2
        base_y = 56 if self.compact else 72
        lbl_y = 77 if self.compact else 98

        if self.amount <= 0:
            painter.setPen(QPen(QColor(255, 255, 255, 50), 1, Qt.PenStyle.DashLine))
            painter.setBrush(QColor(0, 0, 0, 30))
            painter.drawEllipse(QRect(base_x, base_y, chip_w, chip_h))
            painter.setPen(QColor(255, 255, 255, 90))
            painter.setFont(QFont("Arial", 8))
            painter.drawText(QRect(0, lbl_y, self.width(), 18), Qt.AlignmentFlag.AlignCenter, "$0")
            return

        chips = self._calculate_chips(self.amount)
        step_y = 3 if self.compact else 4

        for idx, (val, col_hex) in enumerate(chips):
            y = base_y - (idx * step_y)
            color = QColor(col_hex)

            painter.setPen(QPen(color.darker(160), 1))
            painter.setBrush(color.darker(140))
            painter.drawEllipse(QRect(base_x, y + 3, chip_w, chip_h))

            painter.setBrush(color)
            painter.setPen(QPen(QColor("#ffffff"), 1))
            painter.drawEllipse(QRect(base_x, y, chip_w, chip_h))

            dash_pen = QPen(QColor("#ffffff"), 2, Qt.PenStyle.DashLine)
            painter.setPen(dash_pen)
            painter.drawEllipse(QRect(base_x + 4, y + 2, chip_w - 8, chip_h - 4))

        box_w = 78 if self.compact else 94
        box_x = (self.width() - box_w) // 2
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1e272e"))
        painter.drawRoundedRect(QRect(box_x, lbl_y, box_w, 20), 7, 7)
        painter.setPen(QPen(QColor("#ffd32a"), 1))
        painter.drawRoundedRect(QRect(box_x, lbl_y, box_w, 20), 7, 7)

        painter.setPen(QColor("#ffd32a"))
        painter.setFont(QFont("Arial", 9 if self.compact else 10, QFont.Weight.Bold))
        painter.drawText(QRect(box_x, lbl_y, box_w, 20), Qt.AlignmentFlag.AlignCenter, f"${self.amount}")


# =====================================================================
# 2. MOTOR OFICIAL DE TEXAS HOLD'EM (Evaluador exacto de 5 entre 7 cartas)
# =====================================================================
SUITS = ['♠', '♥', '♦', '♣']
RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
RANK_VALUES = {r: i for i, r in enumerate(RANKS, start=2)}

class Card:
    def __init__(self, rank, suit):
        self.rank = rank
        self.suit = suit
        self.value = RANK_VALUES[rank]

    def __str__(self):
        return f"{self.rank}{self.suit}"

class Deck:
    def __init__(self):
        self.cards = [Card(r, s) for s in SUITS for r in RANKS]
        random.shuffle(self.cards)

    def draw(self, n=1):
        return [self.cards.pop() for _ in range(n)]

def _eval_5_cards(five_cards):
    values = sorted([c.value for c in five_cards], reverse=True)
    suits = [c.suit for c in five_cards]
    is_flush = (len(set(suits)) == 1)

    unique_vals = sorted(set(values), reverse=True)
    is_straight = False
    straight_high = 0

    if len(unique_vals) == 5:
        if unique_vals[0] - unique_vals[4] == 4:
            is_straight = True
            straight_high = unique_vals[0]
        elif unique_vals == [14, 5, 4, 3, 2]:
            is_straight = True
            straight_high = 5

    val_counts = Counter(values)
    counts = sorted(val_counts.items(), key=lambda x: (x[1], x[0]), reverse=True)
    freq = [c[1] for c in counts]
    tie_breakers = tuple(c[0] for c in counts)

    if is_straight and is_flush:
        name = "Escalera Real" if straight_high == 14 else "Escalera de Color"
        return (8, (straight_high,), name)
    if freq == [4, 1]:
        return (7, tie_breakers, "Póker")
    if freq == [3, 2]:
        return (6, tie_breakers, "Full House")
    if is_flush:
        return (5, tuple(values), "Color (Flush)")
    if is_straight:
        return (4, (straight_high,), "Escalera")
    if freq == [3, 1, 1]:
        return (3, tie_breakers, "Trío")
    if freq == [2, 2, 1]:
        return (2, tie_breakers, "Doble Pareja")
    if freq == [2, 1, 1, 1]:
        return (1, tie_breakers, "Pareja")
    return (0, tuple(values), "Carta Alta")

def evaluate_hand(cards):
    if not cards:
        return (0, (0,), "Carta Alta")

    if len(cards) < 5:
        values = sorted([c.value for c in cards], reverse=True)
        counts = sorted(Counter(values).items(), key=lambda x: (x[1], x[0]), reverse=True)
        tie_breakers = tuple(c[0] for c in counts)
        if counts[0][1] == 2:
            return (1, tie_breakers, "Pareja")
        return (0, tie_breakers, "Carta Alta")

    best_rank = (-1, (), "")
    for comb in combinations(cards, 5):
        res = _eval_5_cards(comb)
        if (res[0], res[1]) > (best_rank[0], best_rank[1]):
            best_rank = res
    return best_rank


# =====================================================================
# 3. HILOS EN SEGUNDO PLANO (QThreads con Hardware Real de Raspberry Pi)
# =====================================================================
class GPIOHardwareThread(QThread):
    """Lee el Sensor Ultrasónico HC-SR04, el Encoder Rotatorio KY-040 y los botones GPIO"""
    hw_action_signal = Signal(str)
    distance_signal = Signal(float)
    encoder_step_signal = Signal(int)

    def __init__(self):
        super().__init__()
        self.running = True
        self.sim_gesture = False

    def run(self):
        if RPI_CONNECTED:
            btn_fold = Button(17, pull_up=True, bounce_time=0.15)
            btn_call = Button(27, pull_up=True, bounce_time=0.15)
            btn_raise = Button(22, pull_up=True, bounce_time=0.15)

            btn_fold.when_pressed = lambda: self.hw_action_signal.emit("FOLD")
            btn_call.when_pressed = lambda: self.hw_action_signal.emit("CALL")
            btn_raise.when_pressed = lambda: self.hw_action_signal.emit("RAISE")

            encoder = RotaryEncoder(6, 13, max_steps=0)
            btn_encoder_sw = Button(19, pull_up=True, bounce_time=0.15)

            encoder.when_rotated_clockwise = lambda: self.encoder_step_signal.emit(50)
            encoder.when_rotated_counter_clockwise = lambda: self.encoder_step_signal.emit(-50)
            btn_encoder_sw.when_pressed = lambda: self.hw_action_signal.emit("RAISE")

            sensor = DistanceSensor(echo=24, trigger=23, max_distance=1.0)
            all_in_cooldown = False

            while self.running:
                dist_cm = round(sensor.distance * 100, 1)
                self.distance_signal.emit(dist_cm)

                if dist_cm < 5.0 and not all_in_cooldown:
                    self.hw_action_signal.emit("ALL_IN_SENSOR")
                    all_in_cooldown = True
                elif dist_cm >= 10.0:
                    all_in_cooldown = False

                time.sleep(0.15)

            btn_fold.close()
            btn_call.close()
            btn_raise.close()
            encoder.close()
            btn_encoder_sw.close()
            sensor.close()
        else:
            while self.running:
                dist = random.uniform(15.0, 50.0)
                if self.sim_gesture:
                    dist = 4.2
                    self.sim_gesture = False
                    self.hw_action_signal.emit("ALL_IN_SENSOR")
                self.distance_signal.emit(round(dist, 1))
                time.sleep(0.5)

    def stop(self):
        self.running = False


class BotAIThread(QThread):
    """Hilo de IA individual: cada Bot evalúa su mano según su propia personalidad"""
    progress_signal = Signal(int, int)
    decision_signal = Signal(int, str, int)

    def __init__(self, bot_idx, style, to_call, pot, bot_chips, max_opp_chips, bot_cards, community_cards, raises_this_round):
        super().__init__()
        self.bot_idx = bot_idx
        self.style = style
        self.to_call = to_call
        self.pot = pot
        self.bot_chips = bot_chips
        self.max_opp_chips = max_opp_chips
        self.bot_cards = bot_cards
        self.community_cards = community_cards
        self.raises_this_round = raises_this_round

    def run(self):
        for i in range(25, 101, 25):
            self.progress_signal.emit(self.bot_idx, i)
            time.sleep(0.11)

        score, tie_breakers, _ = evaluate_hand(self.bot_cards + self.community_cards)
        high_card = tie_breakers[0] if tie_breakers else 10
        can_raise = (self.bot_chips > self.to_call) and (self.max_opp_chips > 0) and (self.raises_this_round < 3)

        if self.style == "AGGRESSIVE":
            open_prob = 0.55
            reraise_prob = 0.35
            call_tolerance = 0.50
        elif self.style == "CONSERVATIVE":
            open_prob = 0.20
            reraise_prob = 0.10
            call_tolerance = 0.22
        elif self.style == "CALCULATOR":
            open_prob = 0.35
            reraise_prob = 0.22
            call_tolerance = 0.35
        else:
            open_prob = 0.38
            reraise_prob = 0.18
            call_tolerance = 0.32

        if self.to_call == 0:
            should_bet = (score >= 2) or (score == 1 and random.random() < open_prob + 0.25) or (random.random() < open_prob)
            if self.style == "CONSERVATIVE" and score == 0 and high_card < 13:
                should_bet = False

            if can_raise and should_bet:
                if score >= 3:
                    raw_bet = random.choice([250, 400, 600])
                elif score >= 1:
                    raw_bet = random.choice([100, 150, 250])
                else:
                    raw_bet = random.choice([50, 100, 150])
                bet_amt = min(raw_bet, self.bot_chips, self.max_opp_chips)
                if bet_amt >= SMALL_BLIND:
                    self.decision_signal.emit(self.bot_idx, "RAISE", bet_amt)
                    return

            self.decision_signal.emit(self.bot_idx, "CALL", 0)
            return

        pot_odds = self.to_call / max(1, self.pot)

        if can_raise and (score >= 2 or (score == 1 and high_card >= 12 and random.random() < reraise_prob) or (self.style == "AGGRESSIVE" and random.random() < 0.22)):
            extra = random.choice([100, 200, 350, 500])
            max_extra = min(self.bot_chips - self.to_call, self.max_opp_chips)
            extra = min(extra, max_extra)
            if extra >= BIG_BLIND:
                self.decision_signal.emit(self.bot_idx, "RAISE", extra)
                return

        if score >= 2:
            self.decision_signal.emit(self.bot_idx, "CALL", self.to_call)
            return
        if score == 1 and (pot_odds <= call_tolerance + 0.25 or self.to_call <= BIG_BLIND * 3):
            self.decision_signal.emit(self.bot_idx, "CALL", self.to_call)
            return
        if self.to_call <= BIG_BLIND or (high_card >= 13 and pot_odds <= call_tolerance) or (random.random() < call_tolerance * 0.6):
            self.decision_signal.emit(self.bot_idx, "CALL", self.to_call)
            return

        self.decision_signal.emit(self.bot_idx, "FOLD", 0)


class TelemetryThread(QThread):
    telemetry_signal = Signal(float, int)

    def __init__(self):
        super().__init__()
        self.running = True

    def run(self):
        while self.running:
            temp = 46.0 + random.uniform(-1.5, 3.5)
            try:
                with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
                    temp = int(f.read()) / 1000.0
            except FileNotFoundError:
                pass
            ping = random.randint(9, 24)
            self.telemetry_signal.emit(round(temp, 1), ping)
            time.sleep(2.0)

    def stop(self):
        self.running = False


# =====================================================================
# 4. VENTANAS SECUNDARIAS
# =====================================================================
class HistoryWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Historial de Manos y Telemetría SFTP/Logs")
        self.resize(650, 360)
        self.setStyleSheet("background-color: #1e272e; color: white;")
        
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Mano #", "Ganador(es)", "Jugada Ganadora", "Bote Total ($)"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setStyleSheet("background-color: #2f3640; color: #f5f6fa; gridline-color: #718093;")
        layout.addWidget(self.table)

    def add_record(self, hand_num, winner, hand_name, pot):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(str(hand_num)))
        self.table.setItem(row, 1, QTableWidgetItem(winner))
        self.table.setItem(row, 2, QTableWidgetItem(hand_name))
        self.table.setItem(row, 3, QTableWidgetItem(f"${pot}"))


class HardwareConfigWindow(QDialog):
    def __init__(self, gpio_thread, parent=None):
        super().__init__(parent)
        self.gpio_thread = gpio_thread
        self.setWindowTitle("Diagnóstico Hardware Raspberry Pi & Protocolos")
        self.resize(490, 350)
        self.setStyleSheet("background-color: #1e272e; color: white;")

        layout = QVBoxLayout(self)
        status_text = "CONECTADO (Raspberry Pi GPIO Activo)" if RPI_CONNECTED else "MODO SIMULACIÓN (Mac / PC)"
        lbl_status = QLabel(f"Estado Hardware: {status_text}")
        lbl_status.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        lbl_status.setStyleSheet("color: #0be881;")
        layout.addWidget(lbl_status)

        self.lbl_dist = QLabel("Sensor Ultrasónico HC-SR04 (Trig 23 / Echo 24): -- cm")
        layout.addWidget(self.lbl_dist)

        lbl_enc = QLabel("Encoder Rotatorio KY-040: CLK=GPIO 6 | DT=GPIO 13 | SW=GPIO 19 (±$50)")
        lbl_enc.setStyleSheet("color: #0fbcf9;")
        layout.addWidget(lbl_enc)

        self.combo_proto = QComboBox()
        self.combo_proto.addItems([
            "Protocolo Socket TCP/IP (Puerto 5000)",
            "Sincronización SFTP Logs",
            "Bus I2C (Display LCD 16x2 Activo)"
        ])
        self.combo_proto.setStyleSheet("background-color: #353b48; padding: 6px;")
        layout.addWidget(QLabel("Protocolo de Comunicación Activo:"))
        layout.addWidget(self.combo_proto)

        self.chk_leds = QCheckBox("Activar lectura continua de GPIO (Botones 17, 27, 22 + Encoder + HC-SR04)")
        self.chk_leds.setChecked(True)
        layout.addWidget(self.chk_leds)

        enc_sim_row = QHBoxLayout()
        btn_enc_minus = QPushButton("↺ Simular Encoder -50")
        btn_enc_plus = QPushButton("↻ Simular Encoder +50")
        btn_enc_minus.clicked.connect(lambda: self.gpio_thread.encoder_step_signal.emit(-50))
        btn_enc_plus.clicked.connect(lambda: self.gpio_thread.encoder_step_signal.emit(50))
        enc_sim_row.addWidget(btn_enc_minus)
        enc_sim_row.addWidget(btn_enc_plus)
        layout.addLayout(enc_sim_row)

        btn_sim_sensor = QPushButton("🖐️ Simular Mano en Sensor Ultrasónico (< 5cm = ALL-IN)")
        btn_sim_sensor.setStyleSheet("background-color: #e84118; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        btn_sim_sensor.clicked.connect(self.trigger_sim)
        layout.addWidget(btn_sim_sensor)

    def trigger_sim(self):
        self.gpio_thread.sim_gesture = True
        QMessageBox.information(self, "Sensor HC-SR04", "¡Gesto detectado a 4.2 cm! Lanzando todas las fichas a la mesa (ALL-IN).")


# =====================================================================
# 5. INTERFAZ PRINCIPAL ESTILO CASINO (CON 4 RIVALES + TÚ = 5 JUGADORES)
# =====================================================================
class Ui_PokerMainWindow(object):
    def setupUi(self, MainWindow, saldo_inicial_jugador):
        MainWindow.setWindowTitle("RaspyPoker Casino Deluxe (Mesa de 5 Jugadores) - Taller TIC II UdeC")
        MainWindow.resize(1180, 790)
        MainWindow.setStyleSheet("""
            QMainWindow {
                background-color: #073b1a;
            }
            QLabel { color: #ffffff; font-family: Arial; }
            QGroupBox {
                color: #ffd32a; font-weight: bold;
                border: 2px solid rgba(255, 211, 42, 0.5);
                border-radius: 10px; margin-top: 6px; padding-top: 8px;
                background-color: rgba(0, 0, 0, 0.24);
            }
            QPushButton {
                background-color: #1e272e; color: white;
                border: 2px solid #ffd32a; border-radius: 8px;
                padding: 7px 12px; font-weight: bold; font-size: 13px;
            }
            QPushButton:hover { background-color: #ffd32a; color: #1e272e; }
            QPushButton:disabled { background-color: #485460; border-color: #808e9b; color: #95a5a6; }
        """)

        self.central_widget = QWidget(MainWindow)
        MainWindow.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        self.main_layout.setSpacing(6)

        # --- BARRA SUPERIOR ---
        top_bar = QHBoxLayout()
        self.lbl_telemetry = QLabel("CPU Raspy: -- °C | Ping: -- ms | Fase: PRE-FLOP")
        self.lbl_telemetry.setStyleSheet("background-color: #1e272e; padding: 6px 12px; border-radius: 6px; color: #0be881; font-weight: bold;")
        top_bar.addWidget(self.lbl_telemetry)

        top_bar.addStretch()
        self.btn_history = QPushButton("📊 Historial de Manos (Ventana 2)")
        self.btn_hw = QPushButton("🔌 Hardware GPIO / Sensor (Ventana 3)")
        self.btn_exit_casino = QPushButton("🚪 Volver al Casino [ESC]")
        self.btn_exit_casino.setStyleSheet("""
            QPushButton {
                background-color: #c23616; color: white;
                border: 2px solid #ffd32a; border-radius: 8px;
                padding: 7px 14px; font-weight: bold; font-size: 13px;
            }
            QPushButton:hover { background-color: #e84118; color: #ffffff; }
        """)
        top_bar.addWidget(self.btn_history)
        top_bar.addWidget(self.btn_hw)
        top_bar.addWidget(self.btn_exit_casino)
        self.main_layout.addLayout(top_bar)

        # --- ZONA DE LOS 4 RIVALES ---
        opponents_row = QHBoxLayout()
        opponents_row.setSpacing(8)
        self.bot_panels = []

        bot_specs = [
            ("🤖 Bot 1: Raspy", "Equilibrado"),
            ("🐂 Bot 2: El Toro", "Agresivo"),
            ("🪨 Bot 3: La Roca", "Conservador"),
            ("🦊 Bot 4: Maverick", "Calculador")
        ]

        for name, style_desc in bot_specs:
            b_group = QGroupBox(f"{name} ({style_desc})")
            b_vbox = QVBoxLayout(b_group)
            b_vbox.setContentsMargins(6, 8, 6, 6)
            b_vbox.setSpacing(4)

            top_row = QHBoxLayout()
            cards = [PlayingCardWidget("🂠", compact=True) for _ in range(2)]
            for c_w in cards:
                top_row.addWidget(c_w)

            bet_stack = ChipStackWidget("Oferta en Mesa", compact=True)
            top_row.addWidget(bet_stack)
            b_vbox.addLayout(top_row)

            lbl_chips = QLabel(f"💰 Banca: ${STARTING_BANKROLL}")
            lbl_chips.setFont(QFont("Arial", 11, QFont.Weight.Bold))
            lbl_chips.setStyleSheet("color: #ffd32a;")

            lbl_status = QLabel("Esperando turno...")
            lbl_status.setFont(QFont("Arial", 10))
            lbl_status.setStyleSheet("color: #dcdde1;")

            progress = QProgressBar()
            progress.setValue(0)
            progress.setFixedHeight(10)
            progress.setStyleSheet("""
                QProgressBar { border: 1px solid #ffd32a; border-radius: 4px; background: #1e272e; text-align: center; }
                QProgressBar::chunk { background-color: #0fbcf9; }
            """)

            b_vbox.addWidget(lbl_chips)
            b_vbox.addWidget(lbl_status)
            b_vbox.addWidget(progress)

            opponents_row.addWidget(b_group)
            self.bot_panels.append({
                "group": b_group,
                "cards": cards,
                "stack": bet_stack,
                "lbl_chips": lbl_chips,
                "lbl_status": lbl_status,
                "progress": progress
            })

        self.main_layout.addLayout(opponents_row)

        # --- ZONA CENTRAL ---
        center_group = QGroupBox("🃏 Paño Central - Cartas Comunitarias y Pozo Acumulado")
        center_layout = QHBoxLayout(center_group)

        self.community_widgets = [PlayingCardWidget("--") for _ in range(5)]
        for w in self.community_widgets:
            center_layout.addWidget(w)

        self.pot_chip_stack = ChipStackWidget("Pozo de Fichas")
        center_layout.addWidget(self.pot_chip_stack)

        pot_layout = QVBoxLayout()
        lbl_pot_title = QLabel("POZO TOTAL ($)")
        lbl_pot_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_pot_title.setStyleSheet("color: #ffd32a; font-weight: bold;")
        self.lcd_pot = QLCDNumber()
        self.lcd_pot.setDigitCount(6)
        self.lcd_pot.setSegmentStyle(QLCDNumber.SegmentStyle.Flat)
        self.lcd_pot.setFixedSize(135, 52)
        self.lcd_pot.setStyleSheet("background-color: #1e272e; color: #0be881; border: 2px solid #ffd32a; border-radius: 6px;")

        self.lbl_table_info = QLabel("Mesa lista...")
        self.lbl_table_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_table_info.setStyleSheet("color: #0fbcf9; font-size: 11px; font-weight: bold;")

        pot_layout.addWidget(lbl_pot_title)
        pot_layout.addWidget(self.lcd_pot, alignment=Qt.AlignmentFlag.AlignCenter)
        pot_layout.addWidget(self.lbl_table_info)
        center_layout.addLayout(pot_layout)
        self.main_layout.addWidget(center_group)

        # --- ZONA DEL JUGADOR (TÚ) ---
        self.player_group = QGroupBox("😎 Tu Mano y Tus Fichas en la Mesa (Asiento 0)")
        player_layout = QHBoxLayout(self.player_group)

        self.player_cards_widgets = [PlayingCardWidget("?") for _ in range(2)]
        for w in self.player_cards_widgets:
            player_layout.addWidget(w)

        self.player_bet_stack = ChipStackWidget("Tu Oferta en Mesa")
        player_layout.addWidget(self.player_bet_stack)

        self.staged_bet_stack = ChipStackWidget("Fichas a Subir")
        player_layout.addWidget(self.staged_bet_stack)

        player_info = QVBoxLayout()
        self.lbl_player_chips = QLabel(f"💰 Tu Banca: ${saldo_inicial_jugador}")
        self.lbl_player_chips.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        self.lbl_player_chips.setStyleSheet("color: #ffd32a;")
        self.lbl_hand_eval = QLabel("Tu Jugada: --")
        self.lbl_hand_eval.setStyleSheet("color: #0be881; font-size: 14px; font-weight: bold;")
        self.lbl_to_call = QLabel("Para igualar oferta: $0")
        self.lbl_to_call.setStyleSheet("color: #ffdd59; font-size: 13px;")
        player_info.addWidget(self.lbl_player_chips)
        player_info.addWidget(self.lbl_hand_eval)
        player_info.addWidget(self.lbl_to_call)
        player_layout.addLayout(player_info)
        self.main_layout.addWidget(self.player_group)

        # --- BANDEJA INTERACTIVA DE FICHAS ---
        controls_group = QGroupBox("🎰 Bandeja de Fichas Interactiva (Mouse, Encoder KY-040 o Ultrasonido HC-SR04)")
        controls_layout = QVBoxLayout(controls_group)

        chip_tray_layout = QHBoxLayout()
        chip_tray_layout.addWidget(QLabel("Clic en fichas:"))

        self.chip_buttons = []
        chip_defs = [(10, "#c0392b"), (25, "#2980b9"), (50, "#27ae60"), (100, "#2f3640"), (500, "#8e44ad")]
        for val, col in chip_defs:
            c_btn = ChipButton(val, col)
            self.chip_buttons.append(c_btn)
            chip_tray_layout.addWidget(c_btn)

        self.btn_clear_chips = QPushButton("🧹 Limpiar ($50)")
        self.btn_all_in_chip = QPushButton("🚀 ALL-IN")
        self.btn_all_in_chip.setStyleSheet("background-color: #e84118; color: white; border: 2px solid white;")
        chip_tray_layout.addWidget(self.btn_clear_chips)
        chip_tray_layout.addWidget(self.btn_all_in_chip)

        chip_tray_layout.addSpacing(15)
        self.lbl_raise_amount = QLabel("Subir: $50")
        self.lbl_raise_amount.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        self.slider_bet = QSlider(Qt.Orientation.Horizontal)
        self.slider_bet.setMinimum(25)
        self.slider_bet.setMaximum(max(25, saldo_inicial_jugador))
        self.slider_bet.setValue(min(50, max(25, saldo_inicial_jugador)))
        chip_tray_layout.addWidget(self.lbl_raise_amount)
        chip_tray_layout.addWidget(self.slider_bet)
        controls_layout.addLayout(chip_tray_layout)

        btn_layout = QHBoxLayout()
        self.btn_fold = QPushButton("❌ Retirarse (Fold) [GPIO 17]")
        self.btn_call = QPushButton("✅ Pasar / Igualar Oferta [GPIO 27]")
        self.btn_raise = QPushButton("🔥 Lanzar Fichas (Subir) [GPIO 22 / Encoder SW]")
        self.btn_new_hand = QPushButton("🔄 Repartir Nueva Mano")
        self.btn_new_hand.setStyleSheet("background-color: #05c46b; color: #1e272e; font-size: 14px;")

        btn_layout.addWidget(self.btn_fold)
        btn_layout.addWidget(self.btn_call)
        btn_layout.addWidget(self.btn_raise)
        btn_layout.addWidget(self.btn_new_hand)
        controls_layout.addLayout(btn_layout)

        self.main_layout.addWidget(controls_group)


# =====================================================================
# 6. CONTROLADOR DE MESA DE 5 JUGADORES
# =====================================================================
class PlayerState:
    def __init__(self, idx, name, chips, is_human=False, style="BALANCED"):
        self.idx = idx
        self.name = name
        self.is_human = is_human
        self.style = style
        self.chips = chips
        self.cards = []
        self.round_bet = 0
        self.folded = False
        self.acted = False


class PokerGameController(QMainWindow):
    def __init__(self):
        super().__init__()
        self.saldo_inicial = obtener_saldo()
        self.ui = Ui_PokerMainWindow()
        self.ui.setupUi(self, self.saldo_inicial)

        self.players = [
            PlayerState(0, "Jugador Local (Tú)", self.saldo_inicial, is_human=True),
            PlayerState(1, "Bot 1 (Raspy)", STARTING_BANKROLL, is_human=False, style="BALANCED"),
            PlayerState(2, "Bot 2 (El Toro)", STARTING_BANKROLL, is_human=False, style="AGGRESSIVE"),
            PlayerState(3, "Bot 3 (La Roca)", STARTING_BANKROLL, is_human=False, style="CONSERVATIVE"),
            PlayerState(4, "Bot 4 (Maverick)", STARTING_BANKROLL, is_human=False, style="CALCULATOR"),
        ]

        self.pot = 0
        self.dealer_idx = 4
        self.current_turn_idx = 0
        self.raises_this_round = 0
        self.hand_count = 0
        self.stage = 0
        self.hand_over = False

        # Hilos
        self.gpio_thread = GPIOHardwareThread()
        self.telemetry_thread = TelemetryThread()
        self.bot_thread = None

        # Ventanas Secundarias
        self.history_win = HistoryWindow(self)
        self.hw_win = HardwareConfigWindow(self.gpio_thread, self)

        # Conexiones de botones
        self.ui.btn_history.clicked.connect(self.history_win.show)
        self.ui.btn_hw.clicked.connect(self.hw_win.show)
        self.ui.btn_exit_casino.clicked.connect(self.return_to_casino)
        self.ui.slider_bet.valueChanged.connect(self.update_slider_label)
        self.ui.btn_fold.clicked.connect(self.player_fold)
        self.ui.btn_call.clicked.connect(self.player_call)
        self.ui.btn_raise.clicked.connect(self.player_raise)
        self.ui.btn_new_hand.clicked.connect(self.start_new_hand)

        for c_btn in self.ui.chip_buttons:
            c_btn.clicked.connect(lambda checked=False, v=c_btn.value: self.add_chip_to_bet(v))
        self.ui.btn_clear_chips.clicked.connect(lambda: self.ui.slider_bet.setValue(min(BIG_BLIND, max(10, self.max_raise_available()))))
        self.ui.btn_all_in_chip.clicked.connect(lambda: self.ui.slider_bet.setValue(max(10, self.max_raise_available())))

        # Conexiones de Hilos
        self.telemetry_thread.telemetry_signal.connect(self.update_telemetry)
        self.gpio_thread.distance_signal.connect(self.update_distance)
        self.gpio_thread.hw_action_signal.connect(self.handle_hw_action)
        self.gpio_thread.encoder_step_signal.connect(self.handle_encoder_step)

        self.telemetry_thread.start()
        self.gpio_thread.start()

        self.start_new_hand()

    def _sincronizar_billetera(self):
        establecer_saldo(self.players[0].chips)

    def return_to_casino(self):
        """Guarda las fichas actuales en la billetera y regresa al casino principal."""
        self._sincronizar_billetera()
        self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.return_to_casino()
            return
        super().keyPressEvent(event)

    # --- UTILIDADES DE MESA Y APUESTAS ---
    def current_high_bet(self):
        return max(p.round_bet for p in self.players)

    def to_call_for(self, player_idx):
        p = self.players[player_idx]
        return max(0, self.current_high_bet() - p.round_bet)

    def max_raise_available(self):
        human = self.players[0]
        return max(0, human.chips - self.to_call_for(0))

    def max_opponent_chips(self, current_idx):
        opp_chips = [
            p.chips + p.round_bet - self.players[current_idx].round_bet
            for p in self.players if p.idx != current_idx and not p.folded
        ]
        return max(0, max(opp_chips)) if opp_chips else 0

    def unfolded_players(self):
        return [p for p in self.players if not p.folded]

    def highlight_active_seat(self, active_idx):
        default_style = "QGroupBox { color: #ffd32a; border: 2px solid rgba(255, 211, 42, 0.45); background-color: rgba(0, 0, 0, 0.24); }"
        active_style = "QGroupBox { color: #0be881; border: 3px solid #0be881; background-color: rgba(11, 232, 129, 0.14); }"

        self.ui.player_group.setStyleSheet(active_style if active_idx == 0 else default_style)
        for i in range(1, 5):
            panel = self.ui.bot_panels[i - 1]
            panel["group"].setStyleSheet(active_style if active_idx == i else default_style)

    def add_chip_to_bet(self, chip_value):
        max_r = max(10, self.max_raise_available())
        new_val = min(self.ui.slider_bet.value() + chip_value, max_r)
        self.ui.slider_bet.setValue(new_val)

    def next_alive_seat(self, start_idx):
        for offset in range(1, 6):
            idx = (start_idx + offset) % 5
            if self.players[idx].chips > 0:
                return idx
        return start_idx

    # --- INICIO DE MANO Y CIEGAS ---
    def start_new_hand(self):
        alive_players = [p for p in self.players if p.chips > 0]

        if self.players[0].chips <= 0:
            self._sincronizar_billetera()
            QMessageBox.information(self, "Fin del Juego", "💀 Te quedaste sin fichas ($0). ¡Has sido eliminado de la mesa!")
            self.ui.btn_new_hand.setEnabled(False)
            self.enable_player_buttons(False)
            return

        if len(alive_players) == 1:
            winner = alive_players[0]
            self._sincronizar_billetera()
            QMessageBox.information(self, "🏆 ¡Campeón de la Mesa!", f"¡{winner.name} eliminó a todos y ganó el torneo!")
            self.ui.btn_new_hand.setEnabled(False)
            self.enable_player_buttons(False)
            return

        self.hand_count += 1
        self.hand_over = False
        self.deck = Deck()
        self.community_cards = []
        self.stage = 0
        self.pot = 0
        self.raises_this_round = 0

        for p in self.players:
            p.round_bet = 0
            if p.chips <= 0:
                p.cards = []
                p.folded = True
                p.acted = True
            else:
                p.cards = self.deck.draw(2)
                p.folded = False
                p.acted = False

        self.dealer_idx = self.next_alive_seat(self.dealer_idx)
        if len(alive_players) == 2:
            sb_idx = self.dealer_idx
            bb_idx = self.next_alive_seat(sb_idx)
            utg_idx = sb_idx
        else:
            sb_idx = self.next_alive_seat(self.dealer_idx)
            bb_idx = self.next_alive_seat(sb_idx)
            utg_idx = self.next_alive_seat(bb_idx)

        sb_player = self.players[sb_idx]
        bb_player = self.players[bb_idx]
        sb_amt = min(SMALL_BLIND, sb_player.chips)
        bb_amt = min(BIG_BLIND, bb_player.chips)

        sb_player.chips -= sb_amt
        sb_player.round_bet = sb_amt
        bb_player.chips -= bb_amt
        bb_player.round_bet = bb_amt
        self.pot = sb_amt + bb_amt
        self._sincronizar_billetera()

        for i in range(2):
            self.ui.player_cards_widgets[i].set_card(str(self.players[0].cards[i]))
        for b_idx in range(1, 5):
            panel = self.ui.bot_panels[b_idx - 1]
            card_face = "--" if self.players[b_idx].folded else "🂠"
            for i in range(2):
                panel["cards"][i].set_card(card_face)

        for i in range(5):
            self.ui.community_widgets[i].set_card("--")

        for p in self.players:
            if p.chips <= 0 and p.folded:
                if not p.is_human:
                    panel = self.ui.bot_panels[p.idx - 1]
                    panel["stack"].set_Stack(0, "💀 ELIMINADO")
                    panel["lbl_status"].setText("💀 Sin fichas")
                    panel["progress"].setValue(0)
                continue

            role_badge = ""
            if p.idx == self.dealer_idx:
                role_badge = "🔵 DEALER (D)"
            if p.idx == sb_idx:
                role_badge = f"SB (${sb_amt})"
            elif p.idx == bb_idx:
                role_badge = f"BB (${bb_amt})"

            if p.is_human:
                self.ui.player_bet_stack.set_Stack(p.round_bet, role_badge)
            else:
                panel = self.ui.bot_panels[p.idx - 1]
                panel["stack"].set_Stack(p.round_bet, role_badge)
                panel["lbl_status"].setText(role_badge if role_badge else "En espera...")
                panel["progress"].setValue(0)

        self.ui.btn_new_hand.setEnabled(False)
        self.update_ui_counters()

        self.current_turn_idx = utg_idx
        self.process_next_turn()

    # --- FLUJO DE TURNOS DE LOS 5 JUGADORES ---
    def is_betting_round_complete(self):
        unfolded = self.unfolded_players()
        if len(unfolded) <= 1:
            return True

        high_bet = self.current_high_bet()
        for p in unfolded:
            if p.chips > 0:
                if not p.acted or p.round_bet < high_bet:
                    return False
        return True

    def process_next_turn(self):
        if self.hand_over:
            return

        unfolded = self.unfolded_players()
        if len(unfolded) == 1:
            winner = unfolded[0]
            self.award_pot_by_fold(winner)
            return

        if self.is_betting_round_complete():
            self.advance_stage()
            return

        p = self.players[self.current_turn_idx]
        high_bet = self.current_high_bet()
        if p.folded or p.chips == 0 or (p.acted and p.round_bet == high_bet):
            self.current_turn_idx = (self.current_turn_idx + 1) % 5
            QTimer.singleShot(50, self.process_next_turn)
            return

        self.highlight_active_seat(self.current_turn_idx)
        self.ui.lbl_table_info.setText(f"Turno de: {p.name}")

        if p.is_human:
            self.update_ui_counters()
            self.enable_player_buttons(True)
        else:
            self.enable_player_buttons(False)
            QTimer.singleShot(300, lambda idx=p.idx: self.trigger_bot_turn(idx))

    # --- ACCIONES DEL JUGADOR HUMANO Y HARDWARE ---
    def handle_encoder_step(self, delta):
        if not self.ui.slider_bet.isEnabled():
            return
        min_v = self.ui.slider_bet.minimum()
        max_v = self.ui.slider_bet.maximum()
        new_val = max(min_v, min(max_v, self.ui.slider_bet.value() + delta))
        self.ui.slider_bet.setValue(new_val)

    def handle_hw_action(self, action):
        if self.hand_over or self.current_turn_idx != 0:
            return

        if action == "FOLD" and self.ui.btn_fold.isEnabled():
            self.player_fold()
        elif action == "CALL" and self.ui.btn_call.isEnabled():
            self.player_call()
        elif action == "RAISE" and self.ui.btn_raise.isEnabled():
            self.player_raise()
        elif action == "ALL_IN_SENSOR":
            if self.ui.btn_raise.isEnabled():
                self.ui.slider_bet.setValue(self.max_raise_available())
                self.player_raise()
            elif self.ui.btn_call.isEnabled():
                self.player_call()

    def player_fold(self):
        human = self.players[0]
        human.folded = True
        human.acted = True
        self.ui.player_bet_stack.set_Stack(human.round_bet, "❌ RETIRADO")
        self.enable_player_buttons(False)
        self.current_turn_idx = (self.current_turn_idx + 1) % 5
        self.process_next_turn()

    def player_call(self):
        human = self.players[0]
        to_call = self.to_call_for(0)
        call_amt = min(to_call, human.chips)
        human.chips -= call_amt
        human.round_bet += call_amt
        self.pot += call_amt
        human.acted = True
        self._sincronizar_billetera()

        badge = f"IGUALA +${call_amt}" if call_amt > 0 else "PASA (CHECK)"
        self.ui.player_bet_stack.set_Stack(human.round_bet, badge)
        self.update_ui_counters()
        self.enable_player_buttons(False)

        self.current_turn_idx = (self.current_turn_idx + 1) % 5
        self.process_next_turn()

    def player_raise(self):
        human = self.players[0]
        to_call = self.to_call_for(0)
        extra_raise = self.ui.slider_bet.value()
        total_put = min(to_call + extra_raise, human.chips)

        if total_put <= to_call:
            self.player_call()
            return

        human.chips -= total_put
        human.round_bet += total_put
        self.pot += total_put
        human.acted = True
        self.raises_this_round += 1
        self._sincronizar_billetera()

        for other in self.players:
            if other.idx != 0 and not other.folded and other.chips > 0:
                other.acted = False

        badge = "🚀 ¡ALL-IN!" if human.chips == 0 else f"🔥 SUBE a ${human.round_bet}"
        self.ui.player_bet_stack.set_Stack(human.round_bet, badge)
        self.update_ui_counters()
        self.enable_player_buttons(False)

        self.current_turn_idx = (self.current_turn_idx + 1) % 5
        self.process_next_turn()

    # --- TURNO DE CADA UNO DE LOS 4 BOTS POR SEPARADO ---
    def trigger_bot_turn(self, bot_idx):
        bot = self.players[bot_idx]
        panel = self.ui.bot_panels[bot_idx - 1]
        panel["lbl_status"].setText("🤔 Pensando jugada...")

        to_call = self.to_call_for(bot_idx)
        max_opp = self.max_opponent_chips(bot_idx)

        self.bot_thread = BotAIThread(
            bot_idx, bot.style, to_call, self.pot, bot.chips, max_opp,
            bot.cards, self.community_cards, self.raises_this_round
        )
        self.bot_thread.progress_signal.connect(self.update_bot_progress)
        self.bot_thread.decision_signal.connect(self.process_bot_decision)
        self.bot_thread.start()

    def update_bot_progress(self, bot_idx, val):
        self.ui.bot_panels[bot_idx - 1]["progress"].setValue(val)

    def process_bot_decision(self, bot_idx, action, amount):
        bot = self.players[bot_idx]
        panel = self.ui.bot_panels[bot_idx - 1]
        panel["progress"].setValue(0)
        to_call = self.to_call_for(bot_idx)

        if action == "FOLD":
            bot.folded = True
            bot.acted = True
            panel["stack"].set_Stack(bot.round_bet, "❌ SE RETIRA")
            panel["lbl_status"].setText("❌ Retirado (Fold)")
            for c_w in panel["cards"]:
                c_w.set_card("--")

        elif action == "CALL":
            amt = min(to_call, bot.chips)
            bot.chips -= amt
            bot.round_bet += amt
            self.pot += amt
            bot.acted = True
            badge = f"IGUALA (${bot.round_bet})" if amt > 0 else "PASA (CHECK)"
            panel["stack"].set_Stack(bot.round_bet, badge)
            panel["lbl_status"].setText(f"✅ {badge}")

        elif action == "RAISE":
            total_put = min(to_call + amount, bot.chips)
            if total_put <= to_call:
                self.process_bot_decision(bot_idx, "CALL", 0)
                return

            bot.chips -= total_put
            bot.round_bet += total_put
            self.pot += total_put
            bot.acted = True
            self.raises_this_round += 1

            for other in self.players:
                if other.idx != bot_idx and not other.folded and other.chips > 0:
                    other.acted = False

            badge = "🚀 ¡ALL-IN!" if bot.chips == 0 else f"🔥 SUBE a ${bot.round_bet}"
            panel["stack"].set_Stack(bot.round_bet, badge)
            panel["lbl_status"].setText(f"{badge}")

        self.update_ui_counters()
        self.current_turn_idx = (bot_idx + 1) % 5
        self.process_next_turn()

    # --- AVANCE DE ETAPAS ---
    def advance_stage(self):
        self.stage += 1
        self.raises_this_round = 0
        for p in self.players:
            p.round_bet = 0
            p.acted = False

        if self.stage == 1:
            self.community_cards.extend(self.deck.draw(3))
        elif self.stage in [2, 3]:
            self.community_cards.extend(self.deck.draw(1))
        elif self.stage >= 4:
            self.resolve_showdown()
            return

        for i, card in enumerate(self.community_cards):
            self.ui.community_widgets[i].set_card(str(card))

        if not self.players[0].folded:
            self.ui.player_bet_stack.set_Stack(0, "NUEVA RONDA")
        for i in range(1, 5):
            if not self.players[i].folded:
                self.ui.bot_panels[i - 1]["stack"].set_Stack(0, "NUEVA RONDA")

        self.update_ui_counters()

        players_with_chips = [p for p in self.unfolded_players() if p.chips > 0]
        if len(players_with_chips) <= 1:
            self.ui.lbl_table_info.setText("¡Jugadores All-In! Revelando cartas comunitarias...")
            self.enable_player_buttons(False)
            QTimer.singleShot(900, self.advance_stage)
            return

        self.current_turn_idx = (self.dealer_idx + 1) % 5
        self.process_next_turn()

    def award_pot_by_fold(self, winner):
        winner.chips += self.pot
        self.highlight_active_seat(winner.idx)
        self.ui.lbl_table_info.setText(f"🏆 ¡{winner.name} gana ${self.pot} por retiro de los demás!")

        if winner.is_human:
            self.ui.player_bet_stack.set_Stack(self.pot, "🏆 ¡GANADOR!")
        else:
            panel = self.ui.bot_panels[winner.idx - 1]
            panel["stack"].set_Stack(self.pot, "🏆 ¡GANADOR!")
            panel["lbl_status"].setText(f"🏆 Gana ${self.pot} (Todos Fold)")

        self.history_win.add_record(self.hand_count, winner.name, "Retiro de Rivales", self.pot)
        self.end_hand()

    def resolve_showdown(self):
        unfolded = self.unfolded_players()
        results = []

        for p in unfolded:
            score, tie, h_name = evaluate_hand(p.cards + self.community_cards)
            results.append((score, tie, h_name, p))
            if not p.is_human:
                panel = self.ui.bot_panels[p.idx - 1]
                for i in range(2):
                    panel["cards"][i].set_card(str(p.cards[i]))
                panel["lbl_status"].setText(f"🃏 Muestra: {h_name}")

        results.sort(key=lambda x: (x[0], x[1]), reverse=True)
        best_score, best_tie, best_hand_name, _ = results[0]

        winners = [r[3] for r in results if (r[0], r[1]) == (best_score, best_tie)]
        share = self.pot // len(winners)
        remainder = self.pot % len(winners)

        for idx, w in enumerate(winners):
            gain = share + (remainder if idx == 0 else 0)
            w.chips += gain
            if w.is_human:
                self.ui.player_bet_stack.set_Stack(gain, f"🏆 GANA: {best_hand_name}")
            else:
                panel = self.ui.bot_panels[w.idx - 1]
                panel["stack"].set_Stack(gain, f"🏆 GANA: {best_hand_name}")
                panel["lbl_status"].setText(f"🏆 Gana ${gain} ({best_hand_name})")

        winner_names = ", ".join(w.name for w in winners)
        self.highlight_active_seat(winners[0].idx)
        self.ui.lbl_table_info.setText(f"🎉 Showdown: {winner_names} gana(n) ${self.pot} con {best_hand_name}")
        self.history_win.add_record(self.hand_count, winner_names, best_hand_name, self.pot)
        self.end_hand()

    def end_hand(self):
        self.hand_over = True
        self.pot = 0
        self._sincronizar_billetera()
        self.update_ui_counters()
        self.ui.lcd_pot.display(0)
        self.ui.pot_chip_stack.set_Stack(0, "FIN DE MANO")
        self.enable_player_buttons(False)
        self.ui.btn_new_hand.setEnabled(self.players[0].chips > 0)

    # --- ACTUALIZACIÓN DE CONTADORES Y UI ---
    def update_ui_counters(self):
        self.ui.lcd_pot.display(self.pot)
        self.ui.pot_chip_stack.set_Stack(self.pot, "POZO EN MESA")

        human = self.players[0]
        self.ui.lbl_player_chips.setText(f"💰 Tu Banca: ${human.chips}")
        for i in range(1, 5):
            self.ui.bot_panels[i - 1]["lbl_chips"].setText(f"💰 Banca: ${self.players[i].chips}")

        to_call = self.to_call_for(0)
        max_raise = self.max_raise_available()

        if max_raise > 0:
            min_r = min(BIG_BLIND, max_raise)
            self.ui.slider_bet.setMinimum(min_r)
            self.ui.slider_bet.setMaximum(max_raise)
            if self.ui.slider_bet.value() < min_r or self.ui.slider_bet.value() > max_raise:
                self.ui.slider_bet.setValue(min_r)
            self.ui.staged_bet_stack.set_Stack(self.ui.slider_bet.value(), "SUBIDA EXTRA")
        else:
            self.ui.slider_bet.setMinimum(0)
            self.ui.slider_bet.setMaximum(0)
            self.ui.staged_bet_stack.set_Stack(0, "SIN SUBIDA")

        if to_call > 0:
            call_cost = min(to_call, human.chips)
            self.ui.lbl_to_call.setText(f"⚠️ Oferta actual en mesa: ${self.current_high_bet()} (Pagas +${call_cost} para igualar)")
            self.ui.btn_call.setText(f"✅ Igualar Oferta (+${call_cost}) [GPIO 27]")
        else:
            self.ui.lbl_to_call.setText("🟢 Nadie ha subido: Puedes Pasar gratis (Check) o Subir")
            self.ui.btn_call.setText("✅ Mantener / Pasar (Check) [GPIO 27]")

        _, _, hand_name = evaluate_hand(human.cards + self.community_cards)
        self.ui.lbl_hand_eval.setText(f"Tu Jugada Actual: {hand_name}")

    def update_slider_label(self, val):
        to_call = self.to_call_for(0)
        if to_call > 0:
            self.ui.lbl_raise_amount.setText(f"Igualar ${to_call} + Subir: ${val}")
        else:
            self.ui.lbl_raise_amount.setText(f"Apostar / Subir: ${val}")
        self.ui.staged_bet_stack.set_Stack(val, "PRE-APUESTA")

    def enable_player_buttons(self, enabled):
        if self.hand_over or self.players[0].folded:
            enabled = False
        can_raise = enabled and (self.max_raise_available() > 0) and (self.max_opponent_chips(0) > 0)
        self.ui.btn_fold.setEnabled(enabled)
        self.ui.btn_call.setEnabled(enabled)
        self.ui.btn_raise.setEnabled(can_raise)
        self.ui.btn_clear_chips.setEnabled(can_raise)
        self.ui.btn_all_in_chip.setEnabled(can_raise)
        self.ui.slider_bet.setEnabled(can_raise)
        for c_btn in self.ui.chip_buttons:
            c_btn.setEnabled(can_raise)

    def update_telemetry(self, temp, ping):
        stages = ["PRE-FLOP", "FLOP", "TURN", "RIVER", "SHOWDOWN"]
        st_name = stages[min(self.stage, 4)]
        dealer_name = self.players[self.dealer_idx].name
        self.ui.lbl_telemetry.setText(
            f"CPU Raspy: {temp} °C | Ping: {ping} ms | Fase: {st_name} | Dealer: {dealer_name}"
        )

    def update_distance(self, dist):
        self.hw_win.lbl_dist.setText(f"Sensor Ultrasónico HC-SR04 (Trig 23 / Echo 24): {dist} cm")

    def closeEvent(self, event):
        self._sincronizar_billetera()
        self.gpio_thread.stop()
        self.telemetry_thread.stop()
        event.accept()


def iniciar_poker(ventana=None):
    """Abre el póker (PySide6) en un proceso separado y sincroniza el saldo con el casino."""
    import subprocess
    saldo_antes = obtener_saldo()
    ruta_script = os.path.abspath(__file__)
    subprocess.run([sys.executable, ruta_script])

    saldo_despues = obtener_saldo()
    if saldo_despues > saldo_antes:
        return "ganaste"
    elif saldo_despues < saldo_antes:
        return "perdiste"
    return "salio"


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = PokerGameController()
    window.show()
    window.raise_()
    window.activateWindow()
    codigo = app.exec()
    sys.exit(codigo)