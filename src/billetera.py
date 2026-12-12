import json
import os
from datetime import datetime

SALDO_INICIAL = 5000
POS_INICIAL = (100, 100)
NUM_SLOTS = 3

_RUTA_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CARPETA_SAVES = os.path.join(_RUTA_BASE, "saves")
_ARCHIVO_ESTADO = os.path.join(_CARPETA_SAVES, "slot_activo.json")

# Caché en memoria RAM para evitar lecturas de disco en cada frame
_CARPETA_LISTA = False
_CACHE_SLOT_ACTIVO = None
_CACHE_SLOTS = {}


def _asegurar_carpeta():
    global _CARPETA_LISTA
    if not _CARPETA_LISTA:
        os.makedirs(_CARPETA_SAVES, exist_ok=True)
        _CARPETA_LISTA = True


def _ruta_slot(slot_id):
    _asegurar_carpeta()
    return os.path.join(_CARPETA_SAVES, f"slot_{int(slot_id)}.json")


def obtener_slot_activo():
    global _CACHE_SLOT_ACTIVO
    if _CACHE_SLOT_ACTIVO is not None:
        return _CACHE_SLOT_ACTIVO

    _asegurar_carpeta()
    if not os.path.exists(_ARCHIVO_ESTADO):
        _CACHE_SLOT_ACTIVO = 1
        return 1
    try:
        with open(_ARCHIVO_ESTADO, "r", encoding="utf-8") as f:
            _CACHE_SLOT_ACTIVO = int(json.load(f).get("slot", 1))
    except Exception:
        _CACHE_SLOT_ACTIVO = 1
    return _CACHE_SLOT_ACTIVO


def seleccionar_slot(slot_id):
    global _CACHE_SLOT_ACTIVO
    sid = int(slot_id)
    _CACHE_SLOT_ACTIVO = sid
    _asegurar_carpeta()
    with open(_ARCHIVO_ESTADO, "w", encoding="utf-8") as f:
        json.dump({"slot": sid}, f)


def leer_info_slot(slot_id):
    """Devuelve los datos del slot desde caché o disco (None si está vacía)."""
    sid = int(slot_id)
    if sid in _CACHE_SLOTS:
        datos = _CACHE_SLOTS[sid]
        return dict(datos) if datos is not None else None

    ruta = _ruta_slot(sid)
    if not os.path.exists(ruta):
        _CACHE_SLOTS[sid] = None
        return None
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
        _CACHE_SLOTS[sid] = dict(datos)
        return datos
    except Exception:
        _CACHE_SLOTS[sid] = None
        return None


def listar_slots():
    # Fuerza lectura fresca al abrir el menú de partidas
    _CACHE_SLOTS.clear()
    return {i: leer_info_slot(i) for i in range(1, NUM_SLOTS + 1)}


def guardar_partida(saldo=None, pos_x=None, pos_y=None, slot_id=None):
    sid = obtener_slot_activo() if slot_id is None else int(slot_id)
    actual = leer_info_slot(sid) or {
        "saldo": SALDO_INICIAL,
        "pos_x": POS_INICIAL[0],
        "pos_y": POS_INICIAL[1],
    }

    if saldo is not None:
        actual["saldo"] = max(0, int(saldo))
    if pos_x is not None:
        actual["pos_x"] = int(pos_x)
    if pos_y is not None:
        actual["pos_y"] = int(pos_y)

    actual["fecha"] = datetime.now().strftime("%d/%m/%Y %H:%M")
    _CACHE_SLOTS[sid] = dict(actual)

    with open(_ruta_slot(sid), "w", encoding="utf-8") as f:
        json.dump(actual, f, indent=2)
    return actual


def nueva_partida(slot_id):
    sid = int(slot_id)
    seleccionar_slot(sid)
    return guardar_partida(
        saldo=SALDO_INICIAL,
        pos_x=POS_INICIAL[0],
        pos_y=POS_INICIAL[1],
        slot_id=sid,
    )


def borrar_slot(slot_id):
    sid = int(slot_id)
    _CACHE_SLOTS[sid] = None
    ruta = _ruta_slot(sid)
    if os.path.exists(ruta):
        os.remove(ruta)


# --- FUNCIONES COMPATIBLES CON TODOS TUS MINIJUEGOS ---
def obtener_saldo():
    sid = obtener_slot_activo()
    datos = leer_info_slot(sid)
    if not datos:
        datos = nueva_partida(sid)
    return max(0, int(datos.get("saldo", SALDO_INICIAL)))


def establecer_saldo(nuevo_saldo):
    sid = obtener_slot_activo()
    datos = guardar_partida(saldo=nuevo_saldo, slot_id=sid)
    return datos["saldo"]