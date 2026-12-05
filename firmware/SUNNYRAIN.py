from machine import UART, Pin, I2C, PWM
from micropython import const
import time
import gc
import os
import sys
import framebuf
import sh1106


UART_ID   = 1
UART_TX   = 17
UART_RX   = 18
UART_BAUD = 9600
PROGRESO_MIN_MS = 100
P2_ICONO = None
P2_ICONO_BASE = 8

OLED_SCL  = 4
OLED_SDA  = 5
OLED_FREQ = 400000
OLED_W, OLED_H = 128, 64
OLED_FRAME_MS    = 120
PERIODO_ARENA_MS = 3000
REPOSO_MS        = 60 * 1000
NEXTION_DORMIR   = True

PIN_SERVO_A = 46
PIN_SERVO_B = 3

PIN_NEBULIZADOR = 10
PIN_RELE_UV     = 9
RELE_ACTIVO     = 1

BOMBAS = {
    "agua":  12,
    "sales": 13,
    "quim":  14,
}

LEDS = {
    "led1": 16,
    "led2": 15,
    "led3": 7,
}

PIN_NEBU_F    = 6
NEBU_F_ACTIVO = 1

FLOTADORES = {
    "agua":  (40, 1),
    "sales": (41, 1),
    "quim":  (42, 1),
}
TANQUE_COMUN = (39, 1)
FLOTADOR_PULL = None
BOTE_DEBOUNCE_MS  = 1000
COMUN_DEBOUNCE_MS = 0

SERVO_DREN = (11, {"CERRADO": -90, "ABIERTO": 0}, 800, 25)
SERVO_PUERTA = (8, {"LIBRE": 10, "BLOQUEADA": 90}, 500, 0)

TANQUES_UI = {
    "agua":  ("agua",    "tChkAgua"),
    "sales": ("sales",   "tChkSales"),
    "quim":  ("quimico", "tChkQuim"),
}


MATERIALES = {
    "M1": ("Tela / Ropa",           "UV",       180, None,    0,  False),
    "M2": ("Lentes / Gafas",        "UV",        60, None,    0,  False),
    "M3": ("Audifonos",             "UV",       120, None,    0,  False),
    "M4": ("Ceramica / Utensilios", "SALES",     30, "sales", 5,  True),
    "M5": ("Billetera / Cuero",     "SALES",     30, "sales", 5,  True),
    "M6": ("Cepillos / Plastico",   "SALES",     30, "sales", 5,  True),
    "M7": ("Nebulizacion en frio",  "QUIM",      30, "quim",  10, True),
    "M8": ("Limpieza resistencia",  "LIMPIEZA",  10, "agua",  10, False),
}
CONTACTO_ACTIVO = True

TERMINAL = False
if not TERMINAL:
    def print(*args, **kwargs):
        pass

TEXTOS_P2 = {
    "M1": ("Ropa",      "UV"),
    "M2": ("Lentes",    "UV"),
    "M3": ("Audifono",  "UV"),
    "M4": ("Utensilio", "Sales"),
    "M5": ("Billetera", "Sales"),
    "M6": ("Cepillos",  "Sales"),
    "M7": ("Neb. fria", "Quimico"),
    "M8": ("Limpieza",  "Agua"),
}


TIEMPO_BOOT_MIN_MS          = 30 * 1000
TIEMPO_HOMING_BASE_MS       = 5 * 1000
TIEMPO_ASENTAR_EJE_MS       = 500
TIEMPO_APAGADO_MS           = 10 * 1000
TIEMPO_DRENADO_MS           = 12 * 1000
UV_CALENTAMIENTO_S          = 30
TIEMPO_VALIDACION_MS        = 1500
TIEMPO_LLENADO_MS           = 3200
SENSOR_COMUN_ACTIVO         = False
VERIFICAR_TOQUE_MS          = 60 * 1000
USOS_REVISAR_BOTE           = 2
USOS_PARA_LIMPIEZA          = 3
TIEMPO_AVISO_LIMPIEZA_MS    = 3000
PURGA_ANTES_DE   = ("SALES", "LIMPIEZA")
PURGA_AVISO_MS   = 3000
PURGA_NEBU_S     = 2

TIEMPO_PRECALENTAR_LARGO_MS    = 25000
TIEMPO_PRECALENTAR_ENFRIADA_MS = 18000
TIEMPO_PRECALENTAR_CORTO_MS    = 6750
TIEMPO_PRECALENTAR_CALIENTE_MS = 500
SPRAY_SALES_S = {
    TIEMPO_PRECALENTAR_LARGO_MS:    1.2,
    TIEMPO_PRECALENTAR_ENFRIADA_MS: 1.2,
    TIEMPO_PRECALENTAR_CORTO_MS:    1.5,
    TIEMPO_PRECALENTAR_CALIENTE_MS: 1.5,
}
INTERVALO_RECALENTAR_LARGO_MS = 30 * 60 * 1000
INTERVALO_RECALENTAR_CORTO_MS = 5 * 60 * 1000
INTERVALO_UV_FRIA_MS          = 10 * 60 * 1000

SIN_SENSOR_ES_OK     = True

ANGULO_BASE      = 0
ANGULO_GUARDADO  = -39
ANGULO_ACTIVADO  = 69
SERVO_PASO_MS    = 10

VERDE, ROJO, GRIS, AMBAR = 9771, 59944, 38167, 65161


class Salida:

    def __init__(self, gpio, activo=1):
        self.activo = activo
        self.pin = None
        if gpio is not None:
            self.pin = Pin(gpio, Pin.OUT, value=1 - activo)

    def on(self):
        if self.pin is not None:
            self.pin.value(self.activo)

    def off(self):
        if self.pin is not None:
            self.pin.value(1 - self.activo)


nebulizador = Salida(PIN_NEBULIZADOR, RELE_ACTIVO)
rele_uv     = Salida(PIN_RELE_UV, RELE_ACTIVO)
bombas      = {k: Salida(g, 1) for k, g in BOMBAS.items()}
leds        = {k: Salida(g, 1) for k, g in LEDS.items()}
nebu_f      = Salida(PIN_NEBU_F, NEBU_F_ACTIVO)

_ELECTRICOS = (nebulizador, rele_uv, nebu_f) + tuple(bombas.values())
_LEDS = tuple(leds.values())


def todo_off():
    for s in _ELECTRICOS:
        s.off()


def leds_on():
    for l in _LEDS:
        l.on()


def leds_off():
    for l in _LEDS:
        l.off()


def puerta_bloquear():
    servo_puerta.ir("BLOQUEADA")


def puerta_desbloquear():
    servo_puerta.ir("LIBRE")


class ServoDual:
    MIN_US, MID_US, MAX_US = 500, 1500, 2500
    EJE_MIN = min(ANGULO_ACTIVADO, ANGULO_GUARDADO, ANGULO_BASE)
    EJE_MAX = max(ANGULO_ACTIVADO, ANGULO_GUARDADO, ANGULO_BASE)

    def __init__(self, pin_a, pin_b):
        self.pwm_a = PWM(Pin(pin_a), freq=50)
        self.pwm_b = PWM(Pin(pin_b), freq=50)
        self.angulo = ANGULO_BASE
        self.destino = ANGULO_BASE
        self._t = 0
        self.asentado = True
        self._escribir(ANGULO_BASE)

    @staticmethod
    def _duty(angulo):
        angulo = max(-90, min(90, angulo))
        us = ServoDual.MID_US + angulo * (ServoDual.MAX_US - ServoDual.MID_US) // 90
        return us * 65535 // 20000

    def _escribir(self, ang):
        self.pwm_a.duty_u16(self._duty(ang))
        self.pwm_b.duty_u16(self._duty(-ang))
        self.angulo = ang

    def ir_a(self, angulo):
        self.destino = max(self.EJE_MIN, min(self.EJE_MAX, int(angulo)))
        if self.destino != self.angulo:
            self.asentado = False
        print("[SERVO] destino", self.destino)

    def en_destino(self):
        return self.angulo == self.destino

    def soltar(self):
        self.pwm_a.duty_u16(0)
        self.pwm_b.duty_u16(0)
        print("[SERVO] eje suelto en", self.angulo)

    def tick(self, ahora):
        if self.angulo == self.destino:
            if not self.asentado and time.ticks_diff(
                    ahora, self._t) >= TIEMPO_ASENTAR_EJE_MS:
                self.asentado = True
                if self.destino == ANGULO_GUARDADO:
                    self.soltar()
            return
        if time.ticks_diff(ahora, self._t) >= SERVO_PASO_MS:
            self._t = ahora
            paso = 1 if self.destino > self.angulo else -1
            self._escribir(self.angulo + paso)


eje_uv = ServoDual(PIN_SERVO_A, PIN_SERVO_B)


class ServoSimple:

    def __init__(self, nombre, cfg):
        gpio, self.pos, self.soltar_ms, self.paso_ms = cfg
        self.nombre = nombre
        self.pwm = PWM(Pin(gpio), freq=50, duty_u16=0) \
            if gpio is not None else None
        self.actual = None
        self._ang = None
        self._dest = None
        self._t_paso = 0
        self._t_soltar = None

    def ir(self, posicion):
        if self.pwm is None or posicion == self.actual:
            return
        self.actual = posicion
        self._dest = self.pos[posicion]
        self._t_soltar = None
        ahora = time.ticks_ms()
        if not self.paso_ms or self._ang is None:
            self._ang = self._dest
            self.pwm.duty_u16(ServoDual._duty(self._ang))
            self._llego(ahora)
        else:
            self._t_paso = ahora
        print("[SERVO %s] %s" % (self.nombre, posicion))

    def recorrido_ms(self, posicion):
        if not self.paso_ms or self._ang is None or self.pwm is None:
            return 0
        return abs(self.pos[posicion] - self._ang) * self.paso_ms

    def _llego(self, ahora):
        if self.soltar_ms:
            self._t_soltar = time.ticks_add(ahora, self.soltar_ms)

    def tick(self, ahora):
        if self._ang != self._dest:
            d = time.ticks_diff(ahora, self._t_paso)
            if d >= self.paso_ms:
                n = d // self.paso_ms
                self._t_paso = time.ticks_add(self._t_paso, n * self.paso_ms)
                falta = self._dest - self._ang
                n = min(n, abs(falta))
                self._ang += n if falta > 0 else -n
                self.pwm.duty_u16(ServoDual._duty(self._ang))
                if self._ang == self._dest:
                    self._llego(ahora)
        if self._t_soltar is not None and \
                time.ticks_diff(ahora, self._t_soltar) >= 0:
            self.pwm.duty_u16(0)
            self._t_soltar = None


servo_dren   = ServoSimple("DREN", SERVO_DREN)
servo_puerta = ServoSimple("PUERTA", SERVO_PUERTA)


def tick_servos(ahora):
    eje_uv.tick(ahora)
    servo_dren.tick(ahora)
    servo_puerta.tick(ahora)


class Flotador:

    def __init__(self, nombre, gpio, nivel_si, debounce_ms):
        self.nombre = nombre
        self.pin = None
        self.nivel = nivel_si
        self.debounce = debounce_ms
        self.estado = None
        self._crudo = None
        self._t_cambio = 0
        if gpio is not None:
            if FLOTADOR_PULL is None:
                self.pin = Pin(gpio, Pin.IN)
            else:
                self.pin = Pin(gpio, Pin.IN, FLOTADOR_PULL)
            self.estado = self._leer()
            self._crudo = self.estado

    def _leer(self):
        return self.pin.value() == self.nivel

    def tick(self, ahora):
        if self.pin is None:
            return False
        crudo = self._leer()
        if crudo != self._crudo:
            self._crudo = crudo
            self._t_cambio = ahora
            return False
        if crudo != self.estado and \
                time.ticks_diff(ahora, self._t_cambio) >= self.debounce:
            self.estado = crudo
            print("[NIVEL]", self.nombre, "HAY" if crudo else "NO HAY")
            return True
        return False

    def ok(self):
        if self.estado is None:
            return SIN_SENSOR_ES_OK
        return self.estado


flotadores = {k: Flotador(k, g, n, BOTE_DEBOUNCE_MS)
              for k, (g, n) in FLOTADORES.items()}
_FLOT = tuple(flotadores.values())
comun = Flotador("comun", TANQUE_COMUN[0], TANQUE_COMUN[1],
                 COMUN_DEBOUNCE_MS)

_comun_pulso = False


def _irq_comun(_p):
    global _comun_pulso
    _comun_pulso = True


def comun_rearmar():
    global _comun_pulso
    _comun_pulso = False


def comun_detecta():
    return _comun_pulso or (comun.pin is not None and comun._leer())


if comun.pin is not None:
    comun.pin.irq(trigger=Pin.IRQ_RISING if TANQUE_COMUN[1]
                  else Pin.IRQ_FALLING, handler=_irq_comun)


def tick_flotadores(ahora):
    cambio = False
    for f in _FLOT:
        if f.tick(ahora):
            cambio = True
    if comun.tick(ahora):
        cambio = True
    return cambio


uart = UART(UART_ID, baudrate=UART_BAUD, tx=UART_TX, rx=UART_RX,
            txbuf=1024, rxbuf=512)

TERM = b'\xff\xff\xff'
_cache = {}
_rx = b''
DESPERTO = b'\x87\xff\xff\xff'
COMANDOS = [b'CANCEL'] + [k.encode() for k in MATERIALES] + [b'W', DESPERTO]
_CMD_TXT = {c: c.decode() for c in COMANDOS if c != DESPERTO}
_CMD_TXT[DESPERTO] = "WAKE"
_nx_dormida = False
_NADA = ()
_t_prog = 0
_P2_ICONO_PIC = P2_ICONO + ".pic" if P2_ICONO else None


def nextion_cmd(cmd):
    uart.write(cmd)
    uart.write(TERM)


def ir_pagina(n):
    global _nx_dormida
    if _nx_dormida:
        nextion_cmd("sleep=0")
        _nx_dormida = False
    _cache.clear()
    nextion_cmd("page %d" % n)


def nextion_dormir():
    global _nx_dormida
    if not NEXTION_DORMIR or _nx_dormida:
        return
    nextion_cmd("thup=1")
    nextion_cmd("sleep=1")
    _nx_dormida = True


def set_texto(comp, txt):
    if _cache.get(comp) != txt:
        _cache[comp] = txt
        nextion_cmd('%s.txt="%s"' % (comp, txt))


def set_num(clave, val):
    if _cache.get(clave) != val:
        _cache[clave] = val
        nextion_cmd("%s=%d" % (clave, val))


def set_segundos(comp, s):
    if _cache.get(comp) != s:
        _cache[comp] = s
        nextion_cmd('%s.txt="%ds"' % (comp, s))


def set_progreso(pct):
    global _t_prog
    ahora = time.ticks_ms()
    if pct <= 0 or pct >= 100 or \
            time.ticks_diff(ahora, _t_prog) >= PROGRESO_MIN_MS:
        _t_prog = ahora
        set_num("jProgreso.val", max(0, min(100, pct)))


def leer_comandos():
    global _rx
    n = uart.any()
    if n:
        _rx += uart.read(n) or b''
    elif not _rx:
        return _NADA
    encontrados = None
    while _rx:
        mejor, pos = None, len(_rx)
        for c in COMANDOS:
            i = _rx.find(c)
            if i != -1 and i < pos:
                mejor, pos = c, i
        if mejor is None:
            break
        if encontrados is None:
            encontrados = []
        encontrados.append(_CMD_TXT[mejor])
        _rx = _rx[pos + len(mejor):]
    if len(_rx) > 32:
        _rx = _rx[-8:]
    return encontrados or _NADA


def flush_uart():
    global _rx
    while uart.any():
        uart.read(uart.any())
    _rx = b''


def nextion_iniciar():
    time.sleep_ms(1500)
    flush_uart()
    nextion_cmd("sleep=0")
    nextion_cmd("bkcmd=0")
    nextion_cmd("thsp=0")


def formatear_tiempo(s):
    return "%02d:%02d" % (s // 60, s % 60)


_PCO = {c: c + ".pco" for c in ("tChkPuerta", "tChkAgua", "tChkSales",
                                "tChkQuim", "tChkCalor")}
_CHECKS_TANQUES = tuple((flotadores[k], comp)
                        for k, (_, comp) in TANQUES_UI.items())


def _check(comp, ok, txt_ok="OK", txt_mal="VACIO", color_mal=ROJO):
    if ok is None:
        set_texto(comp, "--")
        set_num(_PCO[comp], GRIS)
    else:
        set_texto(comp, txt_ok if ok else txt_mal)
        set_num(_PCO[comp], VERDE if ok else color_mal)


def p4(titulo, detalle, contador="", pct=None):
    set_texto("tTitulo", titulo)
    set_texto("tDetalle", detalle)
    set_texto("tContador", contador)
    if pct is not None:
        set_num("jProgreso.val", max(0, min(100, int(pct))))


def p4_checks():
    _check("tChkPuerta", servo_puerta.actual == "BLOQUEADA", "OK",
           "LIBRE", AMBAR)
    for f, comp in _CHECKS_TANQUES:
        _check(comp, f.estado)
    if estado != "PRECALENTANDO" and \
            (resist_usada or calcular_precalentamiento() == 0):
        _check("tChkCalor", True, "LISTA")
    else:
        _check("tChkCalor", False, txt_mal="FRIA")


def p4_cancelar(visible):
    nextion_cmd("vis btnCancel4,1" if visible else "vis btnCancel4,0")


try:
    i2c = I2C(0, scl=Pin(OLED_SCL), sda=Pin(OLED_SDA), freq=OLED_FREQ)
    oled = sh1106.SH1106_I2C(OLED_W, OLED_H, i2c)
except OSError as e:
    print("[OLED] no responde, se sigue sin ella:", e)
    oled = None

_RX = const(98)
_CX = const(112)
_CY = const(15)
_LLENO = const(10)
_PASOS = const(24)

_MV = None
_fb = oled
try:
    if oled is not None and not oled.rotate90:
        _MV = memoryview(oled.displaybuf)
        _ADDR = oled.addr
        _fb = framebuf.FrameBuffer(oled.displaybuf, OLED_W, OLED_H,
                                   framebuf.MONO_VLSB)
except AttributeError:
    _MV = None
    _fb = oled
if _MV is not None:
    _PAG_CMD = bytearray(4)
    _TX_PAG = tuple((b'\x40', _MV[p * 128:(p + 1) * 128])
                    for p in range(8))
    _TX_RELOJ = tuple((b'\x40', _MV[p * 128 + _RX:(p + 1) * 128])
                      for p in range(4))
_errores_oled = 0


def _error_oled(e):
    global _errores_oled
    _errores_oled += 1
    if _errores_oled == 1 or _errores_oled % 100 == 0:
        print("[OLED] error I2C #%d:" % _errores_oled, e)


def _enviar(p, datos, x0):
    col = x0 + 2
    _PAG_CMD[1] = 0xB0 | p
    _PAG_CMD[2] = col & 0x0F
    _PAG_CMD[3] = 0x10 | (col >> 4)
    i2c.writeto(_ADDR, _PAG_CMD)
    i2c.writevto(_ADDR, datos)


def oled_paginas(p0, p1):
    try:
        if _MV is None:
            oled.show()
            return
        for p in range(p0, p1 + 1):
            _enviar(p, _TX_PAG[p], 0)
    except OSError as e:
        _error_oled(e)


def oled_todo():
    oled_paginas(0, 7)


def _enviar_reloj():
    try:
        if _MV is None:
            oled.show()
            return
        for p in range(4):
            _enviar(p, _TX_RELOJ[p], _RX)
    except OSError as e:
        _error_oled(e)


def _raiz(n):
    r = 0
    while (r + 1) * (r + 1) <= n:
        r += 1
    return r


def _tabla_arena():
    arriba, abajo = bytearray(_PASOS), bytearray(_PASOS)
    total = _LLENO * _LLENO
    for k in range(_PASOS):
        a = _raiz(total * (_PASOS - 1 - k) // (_PASOS - 1))
        arriba[k] = a
        abajo[k] = 12 - _raiz(144 - (total - a * a))
    return arriba, abajo


_ARRIBA, _ABAJO = _tabla_arena()
_VUELTA_MS = PERIODO_ARENA_MS + 2 * OLED_FRAME_MS


def _dibujar_reloj(ahora):
    _fb.fill_rect(_RX, 0, 30, 32, 0)
    _fb.line(_CX - 12, 3, _CX + 12, 27, 1)
    _fb.line(_CX + 12, 3, _CX - 12, 27, 1)
    f = ahora % _VUELTA_MS
    if f >= PERIODO_ARENA_MS:
        _fb.fill_rect(_CX - 14, 2, 2, 27, 1)
        _fb.fill_rect(_CX + 13, 2, 2, 27, 1)
        for d in range(13 - _ABAJO[_PASOS - 1], 13):
            _fb.vline(_CX - d, _CY - d + 1, 2 * d - 1, 1)
        return
    _fb.fill_rect(_CX - 14, 1, 29, 2, 1)
    _fb.fill_rect(_CX - 14, 28, 29, 2, 1)
    k = f * _PASOS // PERIODO_ARENA_MS
    a, h = _ARRIBA[k], _ABAJO[k]
    for d in range(1, a + 1):
        _fb.hline(_CX - d + 1, _CY - d, 2 * d - 1, 1)
    if 1 < a < _LLENO:
        _fb.pixel(_CX, _CY - a, 0)
    for d in range(13 - h, 13):
        _fb.hline(_CX - d + 1, _CY + d, 2 * d - 1, 1)
    if a:
        if h:
            _fb.hline(_CX - 1, _CY + 12 - h, 3, 1)
            fondo = _CY + 11 - h
        else:
            fondo = _CY + 12
        for y in range(_CY + 1, fondo + 1):
            if (y - _cuadro) % 3 == 0:
                _fb.pixel(_CX, y, 1)


_M_PROCESO = const(1)
_M_CICLO   = const(2)
_M_SPLASH  = const(3)
_M_MENU    = const(4)
_M_BLOQUEO = const(5)
_M_FIN     = const(6)
_PUNTOS = ("", ".", "..", "...")

_modo = 0
_intervalo = 0
_t_oled = 0
_cuadro = 0
_ult_seg = -1
_fase = None
_dormida = False


def _centro(txt, y, c=1):
    _fb.text(txt, (OLED_W - 8 * len(txt)) // 2, y, c)


def _pantalla(modo, intervalo):
    global _modo, _intervalo, _cuadro, _ult_seg, _fase, _t_oled, _dormida
    _modo, _intervalo, _cuadro, _ult_seg, _fase = modo, intervalo, 0, -1, None
    _t_oled = time.ticks_ms()
    if _dormida:
        _dormida = False
        try:
            oled.poweron()
        except OSError as e:
            _error_oled(e)
    _fb.fill(0)


def _info(pct, seg):
    _fb.fill_rect(0, 46, 128, 18, 0)
    _fb.text("%d%%" % pct, 0, 46, 1)
    _fb.text(formatear_tiempo(seg), 88, 46, 1)
    _fb.rect(0, 55, 128, 8, 1)
    w = pct * 124 // 100
    if w > 0:
        _fb.fill_rect(2, 57, w, 4, 1)


def _titulo(txt, inv):
    _fb.fill_rect(0, 5, 128, 13, 0)
    if inv:
        ancho = 8 * len(txt) + 16
        _fb.fill_rect((OLED_W - ancho) // 2, 5, ancho, 13, 1)
    _centro(txt, 8, 0 if inv else 1)


def _partir(nombre):
    if len(nombre) <= 12:
        return nombre, ""
    i = nombre.rfind(" ", 0, 13)
    if i <= 0:
        return nombre[:12], nombre[12:24]
    return nombre[:i], nombre[i + 1:i + 13]


def oled_splash():
    if oled is None:
        return
    _pantalla(_M_SPLASH, 200)
    _centro("SUNNYRAIN", 10)
    _centro("Sanitizado", 22)
    _fb.hline(0, 35, 128, 1)
    _fb.text("Esperando", 16, 42, 1)
    oled_todo()


def oled_menu():
    if oled is None:
        return
    _pantalla(_M_MENU, 120)
    _fb.text("Cargando menu", 0, 28, 1)
    oled_todo()


def _menu_fijo():
    _fb.fill(0)
    _centro("SUNNYRAIN", 0)
    _fb.hline(0, 12, 128, 1)
    _centro("Selecciona", 18)
    _centro("material en", 30)
    _centro("la pantalla", 42)
    oled_todo()


def oled_proceso(cab, a, b):
    if oled is None:
        return
    _pantalla(_M_PROCESO, OLED_FRAME_MS)
    _fb.text(cab[:12], 0, 4, 1)
    _fb.hline(0, 15, 94, 1)
    _fb.text(a[:12], 0, 20, 1)
    _fb.text(b[:16], 0, 32, 1)
    _dibujar_reloj(_t_oled)
    oled_todo()


def oled_ciclo(nombre, metodo):
    if oled is None:
        return
    _pantalla(_M_CICLO, OLED_FRAME_MS)
    l1, l2 = _partir(nombre)
    _fb.text(l1, 0, 0, 1)
    _fb.text(l2, 0, 10, 1)
    txt = "Metodo:" + metodo
    _fb.text(txt if len(txt) <= 12 else metodo[:12], 0, 22, 1)
    _fb.hline(0, 33, 96, 1)
    _dibujar_reloj(_t_oled)
    oled_todo()


def oled_fase(txt):
    global _fase
    if oled is None or txt == _fase:
        return
    _fase = txt
    _fb.fill_rect(0, 36, 128, 8, 0)
    _fb.text(txt, 0, 36, 1)
    oled_paginas(4, 5)


def oled_bloqueo(l1, l2, alerta=True):
    if oled is None:
        return
    _pantalla(_M_BLOQUEO, 500 if alerta else 0)
    _titulo("BLOQUEO", 0)
    _fb.hline(0, 20, 128, 1)
    _centro(l1, 28)
    _centro(l2, 40)
    _fb.hline(0, 52, 128, 1)
    _centro("SUNNYRAIN", 56)
    oled_todo()


def oled_completado(titulo="COMPLETADO", l1="Ciclo", l2="terminado"):
    if oled is None:
        return
    _pantalla(_M_FIN, 40)
    _centro(titulo, 8)
    _centro(l1, 28)
    _centro(l2, 40)
    _centro("SUNNYRAIN", 56)
    oled_todo()


def oled_reposo():
    global _dormida, _intervalo
    if oled is None or _dormida:
        return
    _dormida, _intervalo = True, 0
    try:
        oled.poweroff()
    except OSError as e:
        _error_oled(e)
    print("[OLED] reposo")


def oled_tick(ahora, pct=0, seg=0):
    global _t_oled, _cuadro, _ult_seg, _intervalo
    if not _intervalo or time.ticks_diff(ahora, _t_oled) < _intervalo:
        return
    _t_oled = ahora
    _cuadro += 1
    m = _modo
    if m <= _M_CICLO:
        _dibujar_reloj(ahora)
        _enviar_reloj()
        if seg != _ult_seg:
            _ult_seg = seg
            _info(pct, seg)
            oled_paginas(5, 7)
    elif m == _M_SPLASH:
        _fb.fill_rect(0, 33, 128, 5, 0)
        _fb.hline(0, 35, 128, 1)
        _fb.fill_rect((_cuadro * 8) % 160 - 16, 34, 16, 3, 1)
        if _cuadro & 1:
            oled_paginas(4, 4)
        else:
            _fb.fill_rect(88, 42, 24, 8, 0)
            _fb.text(_PUNTOS[(_cuadro >> 1) & 3], 88, 42, 1)
            oled_paginas(4, 6)
    elif m == _M_MENU:
        if _cuadro < 4:
            _fb.fill_rect(104, 28, 24, 8, 0)
            _fb.text(_PUNTOS[_cuadro], 104, 28, 1)
            oled_paginas(3, 4)
        else:
            _intervalo = 0
            _menu_fijo()
    elif m == _M_BLOQUEO:
        _titulo("BLOQUEO", _cuadro & 1)
        oled_paginas(0, 2)
    elif m == _M_FIN:
        w = _cuadro * 8
        _fb.hline(64 - w, 20, 2 * w, 1)
        _fb.hline(64 - w, 52, 2 * w, 1)
        oled_paginas(2, 2)
        oled_paginas(6, 6)
        if w >= 64:
            _intervalo = 0


ARCHIVO_ESTADO      = "/sunnyrain_estado.txt"
ARCHIVO_USOS        = "/sunnyrain_usos.txt"
ARCHIVO_PURGA       = "/sunnyrain_purga.txt"
ARCHIVO_ACTIVO      = "/sunnyrain_activo.txt"
ARCHIVO_CONTADORES  = "/sunnyrain_contadores.txt"
ARCHIVO_COMUN       = "/sunnyrain_comun.txt"
ARCHIVO_BOTES       = "/sunnyrain_botes.txt"
_ARCHIVOS_VIEJOS = (
    ("/parasol_estado.txt", ARCHIVO_ESTADO),
    ("/parasol_usos.txt", ARCHIVO_USOS),
    ("/parasol_purga.txt", ARCHIVO_PURGA),
    ("/parasol_activo.txt", ARCHIVO_ACTIVO),
    ("/parasol_contadores.txt", ARCHIVO_CONTADORES),
)


def migrar_flash():
    for viejo, nuevo in _ARCHIVOS_VIEJOS:
        try:
            os.stat(nuevo)
            continue
        except OSError:
            pass
        try:
            os.rename(viejo, nuevo)
            print("[FLASH] migrado", viejo, "->", nuevo)
        except OSError:
            pass


INTERVALO_BUCKET_MS = 5 * 60 * 1000
MAX_BUCKETS         = INTERVALO_RECALENTAR_LARGO_MS // INTERVALO_BUCKET_MS

control = {
    "ultima_interaccion_ms": None,
    "ultima_uv_ms": None,
    "ciclos_completados": 0,
    "ciclos_cancelados": 0,
    "fallas_llenado": 0,
}
_t_bucket = 0
_bucket_escrito = None


def _leer_bucket():
    try:
        with open(ARCHIVO_ESTADO) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def _escribir_bucket(b):
    global _bucket_escrito
    try:
        with open(ARCHIVO_ESTADO, "w") as f:
            f.write(str(b))
        _bucket_escrito = b
    except OSError as e:
        print("[FLASH]", e)


def _bucket_actual():
    u = control["ultima_interaccion_ms"]
    if u is None:
        return MAX_BUCKETS
    return min(time.ticks_diff(time.ticks_ms(), u) // INTERVALO_BUCKET_MS,
               MAX_BUCKETS)


def tick_persistencia(ahora):
    global _t_bucket
    if time.ticks_diff(ahora, _t_bucket) >= 10000:
        _t_bucket = ahora
        b = _bucket_actual()
        if b != _bucket_escrito:
            _escribir_bucket(b)


def marcar_interaccion():
    control["ultima_interaccion_ms"] = time.ticks_ms()
    _escribir_bucket(0)


usos_sin_limpieza = 0
_activo = False


def _leer_usos():
    try:
        with open(ARCHIVO_USOS) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 0


def set_usos(n):
    global usos_sin_limpieza
    if n == usos_sin_limpieza:
        return
    usos_sin_limpieza = n
    print("[USOS] %d de %d para limpieza" % (n, USOS_PARA_LIMPIEZA))
    try:
        with open(ARCHIVO_USOS, "w") as f:
            f.write(str(n))
    except OSError as e:
        print("[FLASH]", e)


purga_pendiente = False


def _leer_purga():
    try:
        with open(ARCHIVO_PURGA) as f:
            return f.read().strip() == "1"
    except OSError:
        return False


def set_purga(v):
    global purga_pendiente
    if v == purga_pendiente:
        return
    purga_pendiente = v
    print("[PURGA] pendiente" if v else "[PURGA] hecha")
    try:
        with open(ARCHIVO_PURGA, "w") as f:
            f.write("1" if v else "0")
    except OSError as e:
        print("[FLASH]", e)


comun_liq = None


def _leer_comun():
    try:
        with open(ARCHIVO_COMUN) as f:
            v = f.read().strip()
        return v if v in TANQUES_UI else None
    except OSError:
        return None


def set_comun(v):
    global comun_liq
    if v == comun_liq:
        return
    comun_liq = v
    print("[COMUN] tanque comun con", TANQUES_UI[v][0])
    try:
        with open(ARCHIVO_COMUN, "w") as f:
            f.write(v)
    except OSError as e:
        print("[FLASH]", e)


_BOTES = ("agua", "sales", "quim")
bote_usos = {"agua": 0, "sales": 0, "quim": 0}


def _leer_botes():
    try:
        with open(ARCHIVO_BOTES) as f:
            v = f.read().strip().split(",")
        for i in range(len(_BOTES)):
            bote_usos[_BOTES[i]] = int(v[i])
    except (OSError, ValueError, IndexError):
        pass


def set_bote(tanque, n):
    if bote_usos[tanque] == n:
        return
    bote_usos[tanque] = n
    print("[BOTE] %s: %d usos" % (TANQUES_UI[tanque][0], n))
    try:
        with open(ARCHIVO_BOTES, "w") as f:
            f.write("%d,%d,%d" % (bote_usos["agua"], bote_usos["sales"],
                                  bote_usos["quim"]))
    except OSError as e:
        print("[FLASH]", e)


def sumar_bote(tanque):
    set_bote(tanque, bote_usos[tanque] + 1)


def guardar_contadores():
    try:
        with open(ARCHIVO_CONTADORES, "w") as f:
            f.write("%d,%d,%d" % (control["ciclos_completados"],
                                  control["ciclos_cancelados"],
                                  control["fallas_llenado"]))
    except OSError as e:
        print("[FLASH]", e)


def leer_contadores():
    try:
        with open(ARCHIVO_CONTADORES) as f:
            v = f.read().strip().split(",")
        control["ciclos_completados"] = int(v[0])
        control["ciclos_cancelados"] = int(v[1])
        if len(v) > 2:
            control["fallas_llenado"] = int(v[2])
    except (OSError, ValueError, IndexError):
        pass


def marcar_activo():
    global _activo
    if _activo:
        return
    _activo = True
    try:
        with open(ARCHIVO_ACTIVO, "w") as f:
            f.write(sel or "?")
    except OSError as e:
        print("[FLASH]", e)


def hubo_corte():
    try:
        with open(ARCHIVO_ACTIVO) as f:
            return f.read().strip() or "?"
    except OSError:
        return None


def borrar_activo():
    global _activo
    _activo = False
    try:
        os.remove(ARCHIVO_ACTIVO)
    except OSError:
        pass


def calcular_precalentamiento():
    u = control["ultima_interaccion_ms"]
    if u is None:
        return TIEMPO_PRECALENTAR_LARGO_MS
    t = time.ticks_diff(time.ticks_ms(), u)
    if t >= INTERVALO_RECALENTAR_LARGO_MS:
        return TIEMPO_PRECALENTAR_ENFRIADA_MS
    if t >= INTERVALO_RECALENTAR_CORTO_MS:
        return TIEMPO_PRECALENTAR_CORTO_MS
    return TIEMPO_PRECALENTAR_CALIENTE_MS


def calcular_calentamiento_uv():
    u = control["ultima_uv_ms"]
    if u is None:
        return UV_CALENTAMIENTO_S
    if time.ticks_diff(time.ticks_ms(), u) >= INTERVALO_UV_FRIA_MS:
        return UV_CALENTAMIENTO_S
    return 0


estado = "BOOT"
t0 = 0
dur = 0
sel = None
nom_corto = ""
limpieza = False
en_reposo = False
guardado_motivo = None
titulo_guardado = ""
cab_guardado = ""
_errores_seguidos = 0
ciclo_restante = 0
t_seg = 0
nebu_fin = None
ciclo_total = 1
ciclo_calent = 0
drenar_pendiente = False
drenando = False
dren_usado = False
nebu_act = nebulizador
uso_nebu = False
uso_liquido = False
spray_sales = None
resist_usada = False
t_uv_on = None
en_purga = False
purga_auto = False
purga_fase = 0
_corte_al_arrancar = False
_purgado = False
_ver_fn = None
_ver_tarde = False
_bombeo = False
_aviso_bote = None

_ESPERA = ("SPLASH", "MENU", "FINALIZADO")
_PAGE4 = ("VALIDANDO", "DOSIFICANDO", "PRECALENTANDO",
          "GUARDANDO", "PURGA", "AVISO_LIMPIEZA", "VERIFICAR",
          "AVISO_BOTE")
_ACTIVOS = ("VALIDANDO", "DOSIFICANDO", "PRECALENTANDO", "CICLO",
            "PURGA", "VERIFICAR")
_TEXTO_FIN = {
    "FIN": None,
    "CANCEL": "Proceso cancelado",
    "ERROR": "Detenido por error",
    "FALLA": "Llenado fallido",
    "CORTE": "Ciclo interrumpido",
}
_OLED_FIN = {
    "FIN": ("COMPLETADO", "Ciclo", "terminado"),
    "CANCEL": ("CANCELADO", "Proceso", "cancelado"),
    "ERROR": ("ERROR", "Detenido", "por error"),
    "FALLA": ("FALLA", "Llenado", "fallido"),
    "CORTE": ("RECUPERADO", "Ciclo", "interrumpido"),
}


def _entrar(nuevo, duracion=0):
    global estado, t0, dur, en_reposo
    estado, t0, dur = nuevo, time.ticks_ms(), duracion
    en_reposo = False
    print("[ESTADO]", nuevo)


def _transcurrido():
    return time.ticks_diff(time.ticks_ms(), t0)


def _restante_s():
    return max(0, (dur - _transcurrido() + 999) // 1000)


def _pct():
    return min(100, 100 * _transcurrido() // dur) if dur else 100


def comun_lleno():
    return SENSOR_COMUN_ACTIVO and comun_detecta()


def _llenado_tick(tanque):
    if _transcurrido() >= TIEMPO_LLENADO_MS or comun_lleno():
        bombas[tanque].off()
        return 1
    return 0


def iniciar_splash():
    global limpieza, _errores_seguidos, en_reposo
    limpieza = False
    _errores_seguidos = 0
    en_reposo = False
    todo_off()
    leds_on()
    puerta_desbloquear()
    servo_dren.ir("ABIERTO")
    ir_pagina(0)
    nextion_cmd("thsp=0")
    oled_splash()
    flush_uart()
    _entrar("SPLASH")
    gc.collect()


def entrar_reposo():
    global en_reposo
    en_reposo = True
    guardar_contadores()
    _escribir_bucket(_bucket_actual())
    leds_off()
    oled_reposo()
    nextion_dormir()
    print("[REPOSO] LEDs, OLED y Nextion apagados (%d completados, "
          "%d cancelados)" % (control["ciclos_completados"],
                              control["ciclos_cancelados"]))


def iniciar_menu():
    leds_off()
    servo_dren.ir("CERRADO")
    ir_pagina(1)
    if purga_pendiente:
        set_texto("lblAviso", "Se recomienda limpieza")
        set_num("lblAviso.pco", AMBAR)
    elif usos_sin_limpieza >= USOS_PARA_LIMPIEZA:
        set_texto("lblAviso", "Haz la Limpieza manual")
        set_num("lblAviso.pco", AMBAR)
    else:
        for k in _BOTES:
            if flotadores[k].estado is False:
                set_texto("lblAviso", "Bote vacio: " + TANQUES_UI[k][0])
                set_num("lblAviso.pco", AMBAR)
                break
    oled_menu()
    flush_uart()
    _entrar("MENU")
    gc.collect()


def seleccionar(clave):
    global sel, nom_corto, uso_nebu, uso_liquido, t_uv_on, limpieza
    global resist_usada, en_purga, purga_auto, _purgado, dren_usado
    en_purga = purga_auto = dren_usado = False
    ya_purgado, _purgado = _purgado, False
    sel = clave
    uso_nebu = uso_liquido = resist_usada = False
    t_uv_on = None
    nombre, metodo, _, tanque, _, _ = MATERIALES[clave]
    nom_corto = TEXTOS_P2[clave][0]
    limpieza = metodo == "LIMPIEZA"
    if usos_sin_limpieza >= USOS_PARA_LIMPIEZA and \
            metodo in ("SALES", "QUIM"):
        iniciar_aviso_limpieza()
        return
    leds_off()
    puerta_bloquear()
    cambio = tanque is not None and comun_liq in ("sales", "quim") and \
        comun_liq != tanque
    if not ya_purgado and (cambio or
                           (purga_pendiente and metodo in PURGA_ANTES_DE)):
        iniciar_purga()
        return
    if tanque is None:
        iniciar_ciclo()
        return
    ir_pagina(4)
    p4_cancelar(True)
    p4("Validando", nombre, "", 0)
    set_num("tContador.pco", AMBAR)
    p4_checks()
    oled_proceso(nom_corto, "Validando", "niveles...")
    _entrar("VALIDANDO", max(TIEMPO_VALIDACION_MS,
                             servo_dren.recorrido_ms("CERRADO") + 300))


def iniciar_purga(auto=False):
    global en_purga, purga_auto, purga_fase
    en_purga, purga_auto, purga_fase = True, auto, 0
    todo_off()
    leds_off()
    puerta_bloquear()
    servo_dren.ir("CERRADO")
    ir_pagina(4)
    p4_cancelar(True)
    if auto:
        p4("Purga con agua", "Limpiando el cloro del tanque comun", "", 0)
        oled_proceso("PURGA", "Cloro en", "el tanque...")
    else:
        p4("Purga requerida", "Cambio de liquido en el tanque comun", "", 0)
        oled_proceso("PURGA", "Cambio de", "liquido...")
    set_num("tContador.pco", AMBAR)
    _entrar("PURGA", PURGA_AVISO_MS)
    p4_checks()


def purga_siguiente():
    global purga_fase, uso_liquido, en_purga, purga_auto, _purgado
    global dren_usado
    global _bombeo
    purga_fase += 1
    if purga_fase == 1:
        leds_off()
        servo_dren.ir("CERRADO")
        set_num("tContador.pco", AMBAR)
        p4("Purga", "Llenando con agua...", "", 0)
        oled_proceso("PURGA", "Llenando", "con agua...")
        _entrar("PURGA", TIEMPO_LLENADO_MS)
        uso_liquido = True
        _bombeo = False
        comun_rearmar()
        if SENSOR_COMUN_ACTIVO and comun_detecta():
            if comun_liq not in (None, "agua"):
                print("[LLENADO] comun lleno con %s, falta desague "
                      "(PENDIENTE)" % TANQUES_UI[comun_liq][0])
            entrar_verificar(purga_siguiente)
            return
        set_comun("agua")
        bombas["agua"].on()
        _bombeo = True
        marcar_activo()
    elif purga_fase == 2:
        bombas["agua"].off()
        if _bombeo:
            _bombeo = False
            sumar_bote("agua")
        nebu_f.on()
        p4("Purga", "Purgando en frio con agua...", "", 0)
        oled_proceso("PURGA", "Purgando", "en frio...")
        _entrar("PURGA", PURGA_NEBU_S * 1000)
    elif purga_fase == 3:
        nebu_f.off()
        rampa = servo_dren.recorrido_ms("ABIERTO")
        servo_dren.ir("ABIERTO")
        dren_usado = True
        p4("Purga", "Drenando camara...", "", 0)
        oled_proceso("PURGA", "Drenando", "camara...")
        _entrar("PURGA", rampa + TIEMPO_DRENADO_MS)
    else:
        servo_dren.ir("CERRADO")
        set_purga(False)
        en_purga = False
        if purga_auto:
            purga_auto = False
            finalizar()
        else:
            _purgado = True
            seleccionar(sel)


def iniciar_dosificacion():
    global uso_liquido, _bombeo
    tanque = MATERIALES[sel][3]
    leds_off()
    servo_dren.ir("CERRADO")
    uso_liquido = True
    _bombeo = False
    comun_rearmar()
    if SENSOR_COMUN_ACTIVO and comun_detecta():
        if comun_liq in (None, tanque):
            print("[LLENADO] el tanque comun ya estaba lleno")
        else:
            print("[LLENADO] comun lleno con %s, falta desague (PENDIENTE)"
                  % TANQUES_UI[comun_liq][0])
        entrar_verificar(_fin_dosificacion)
        return
    set_comun(tanque)
    if tanque == "quim":
        set_purga(True)
    bombas[tanque].on()
    _bombeo = True
    marcar_activo()
    set_num("tContador.pco", AMBAR)
    p4("Llenando tanque comun", "Bomba del bote de " + TANQUES_UI[tanque][0],
       "", 0)
    oled_proceso(nom_corto, "Llenando", "tanque comun")
    _entrar("DOSIFICANDO", TIEMPO_LLENADO_MS)


def _fin_dosificacion():
    global _bombeo
    bombas[MATERIALES[sel][3]].off()
    if _bombeo:
        _bombeo = False
        sumar_bote(MATERIALES[sel][3])
    if MATERIALES[sel][1] == "QUIM":
        set_purga(True)
    iniciar_precalentamiento_o_ciclo()


def llenado_fallido():
    control["fallas_llenado"] += 1
    guardar_contadores()
    print("[LLENADO] FALLA: el tanque comun no se lleno (revisa bomba, "
          "manguera o sensor NIV_TC)")
    iniciar_guardado("FALLA")


def entrar_verificar(continuar):
    global _ver_fn, _ver_tarde
    _ver_fn, _ver_tarde = continuar, False
    todo_off()
    ir_pagina(4)
    p4_cancelar(True)
    print("[LLENADO] el comun ya decia lleno sin bombear: revision")
    p4("Revisa tanque comun", "Ya marcaba lleno. Toca para continuar",
       "!", 0)
    set_num("tContador.pco", AMBAR)
    oled_bloqueo("Revisa comun", "toca p/ seguir", alerta=False)
    p4_checks()
    _entrar("VERIFICAR")


def verificar_toque():
    global _ver_fn
    if _transcurrido() >= VERIFICAR_TOQUE_MS:
        llenado_fallido()
        return
    print("[LLENADO] tanque comun confirmado por la persona")
    fn, _ver_fn = _ver_fn, None
    fn()


def verificar_tarde():
    global _ver_tarde
    if not _ver_tarde and _transcurrido() >= VERIFICAR_TOQUE_MS:
        _ver_tarde = True
        p4("Revisa tanque comun", "Paso 1 min. Toca para cancelar", "!", 0)
        set_num("tContador.pco", ROJO)
        oled_bloqueo("Revisa comun", "toca p/ cancelar")


def iniciar_precalentamiento_o_ciclo():
    global uso_nebu, spray_sales
    metodo, nebu_s = MATERIALES[sel][1], MATERIALES[sel][4]
    precal = calcular_precalentamiento() \
        if nebu_s and metodo != "QUIM" else 0
    spray_sales = SPRAY_SALES_S.get(precal) if metodo == "SALES" else None
    if precal:
        nebulizador.on()
        uso_nebu = True
        marcar_activo()
        p4("Precalentando", "Calentando resistencia...", "", 0)
        oled_proceso(nom_corto, "Calentando", "resistencia...")
        _entrar("PRECALENTANDO", precal)
        p4_checks()
    else:
        iniciar_ciclo()


def _fase_ciclo():
    if nebu_fin is not None:
        return "Enjuagando" if limpieza else "Aplicando"
    if MATERIALES[sel][1] != "UV":
        return "Actuando"
    if t_uv_on is None:
        return "Abriendo foco"
    if ciclo_total - ciclo_restante < ciclo_calent:
        return "Calentando UV"
    return "En proceso"


def iniciar_ciclo():
    global ciclo_restante, t_seg, nebu_fin, ciclo_total, ciclo_calent
    global t_uv_on, uso_nebu, resist_usada, nebu_act
    nombre, metodo, ciclo_s, _, nebu_s, contacto = MATERIALES[sel]
    if metodo == "SALES" and spray_sales:
        nebu_s = spray_sales
    if metodo != "UV":
        ciclo_s = max(ciclo_s, nebu_s) if CONTACTO_ACTIVO and contacto \
            else nebu_s
    puerta_bloquear()
    servo_dren.ir("CERRADO")
    ciclo_calent = calcular_calentamiento_uv() if metodo == "UV" else 0
    ciclo_restante = ciclo_s + ciclo_calent
    ciclo_total = max(1, ciclo_restante)
    t_seg = time.ticks_ms()
    nebu_fin = None
    if metodo == "UV":
        eje_uv.ir_a(ANGULO_ACTIVADO)
        t_uv_on = None
    elif nebu_s:
        if metodo == "QUIM":
            nebu_act = nebu_f
        else:
            nebu_act = nebulizador
            resist_usada = True
        nebu_act.on()
        uso_nebu = True
        marcar_activo()
        nebu_fin = time.ticks_add(t_seg, int(nebu_s * 1000))
        if metodo in ("SALES", "QUIM"):
            set_usos(usos_sin_limpieza + 1)
    mat_txt, metodo_txt = TEXTOS_P2[sel]
    ir_pagina(2)
    set_texto("lblMaterial", mat_txt)
    set_texto("lblMetodo", metodo_txt)
    set_texto("lblTiempo", formatear_tiempo(ciclo_restante))
    if _P2_ICONO_PIC is not None:
        set_num(_P2_ICONO_PIC, P2_ICONO_BASE + int(sel[1:]))
    oled_ciclo(nombre, metodo_txt)
    oled_fase(_fase_ciclo())
    _entrar("CICLO")


def iniciar_guardado(motivo):
    global guardado_motivo, drenar_pendiente, drenando
    global titulo_guardado, cab_guardado
    guardado_motivo = motivo
    drenando = False
    todo_off()
    leds_off()
    puerta_bloquear()
    eje_uv.ir_a(ANGULO_GUARDADO)
    metodo = MATERIALES[sel][1] if sel else "UV"
    if motivo == "CANCEL":
        titulo_guardado, cab_guardado = "Cancelando", "CANCELADO"
    elif motivo == "ERROR":
        titulo_guardado, cab_guardado = "Error", "ERROR"
    elif motivo == "FALLA":
        titulo_guardado, cab_guardado = "Llenado fallido", "FALLA"
    else:
        titulo_guardado, cab_guardado = "Terminando proceso", nom_corto
    tit, cab = titulo_guardado, cab_guardado
    ir_pagina(4)
    p4_cancelar(False)
    if metodo == "UV":
        ahora = time.ticks_ms()
        if t_uv_on is not None and (
                ciclo_calent == 0 or time.ticks_diff(ahora, t_uv_on)
                >= UV_CALENTAMIENTO_S * 1000):
            control["ultima_uv_ms"] = ahora
        p4(tit, "Guardando foco UV...", "", 0)
        oled_proceso(cab, "Guardando", "foco UV...")
        espera = 0
    else:
        p4(tit, "Revisa bomba, manguera o sensor" if motivo == "FALLA"
           else "Apagando actuadores...", "", 0)
        oled_proceso(cab, "Apagando", "actuadores...")
        espera = TIEMPO_APAGADO_MS
    drenar_pendiente = uso_liquido
    set_num("tContador.pco", AMBAR)
    _entrar("GUARDANDO", espera)
    p4_checks()


def _abrir_drenaje():
    global drenar_pendiente, drenando, dren_usado
    drenar_pendiente = False
    drenando = dren_usado = True
    rampa = servo_dren.recorrido_ms("ABIERTO")
    servo_dren.ir("ABIERTO")
    p4(titulo_guardado, "Drenando camara...", "", 0)
    oled_proceso(cab_guardado, "Drenando", "camara...")
    _entrar("GUARDANDO", rampa + TIEMPO_DRENADO_MS)


def _fin_guardado():
    global drenando
    if drenando:
        servo_dren.ir("CERRADO")
        drenando = False
    if purga_pendiente and not en_purga and sel and \
            MATERIALES[sel][1] == "QUIM" and \
            guardado_motivo in ("FIN", "CANCEL"):
        iniciar_purga(auto=True)
    else:
        finalizar()


def finalizar():
    if resist_usada:
        marcar_interaccion()
    borrar_activo()
    if guardado_motivo == "FIN":
        if limpieza:
            set_usos(0)
            set_purga(False)
        control["ciclos_completados"] += 1
    elif guardado_motivo in ("CANCEL", "ERROR"):
        control["ciclos_cancelados"] += 1
    guardar_contadores()
    final_con_aviso()


def final_con_aviso():
    global _aviso_bote
    for k in _BOTES:
        if bote_usos[k] >= USOS_REVISAR_BOTE:
            _aviso_bote = k
            nom = TANQUES_UI[k][0]
            ir_pagina(4)
            p4_cancelar(False)
            p4("Revisa bote: " + nom,
               "Lleva %d usos. Toca para continuar" % bote_usos[k], "!", 0)
            set_num("tContador.pco", AMBAR)
            oled_bloqueo("Revisa bote", nom, alerta=False)
            p4_checks()
            _entrar("AVISO_BOTE")
            return
    mostrar_final()


def aviso_bote_ok():
    set_bote(_aviso_bote, 0)
    final_con_aviso()


def mostrar_final():
    leds_off()
    ir_pagina(3)
    txt = _TEXTO_FIN.get(guardado_motivo)
    if txt:
        set_texto("lblFin", txt)
    if guardado_motivo == "FIN" and limpieza:
        t, l1, l2 = "COMPLETADO", "Limpieza", "terminada"
    else:
        t, l1, l2 = _OLED_FIN.get(guardado_motivo, _OLED_FIN["FIN"])
    if dren_usado:
        l1, l2 = "Vacia el", "drenaje"
    oled_completado(t, l1, l2)
    flush_uart()
    _entrar("FINALIZADO")
    gc.collect()


def iniciar_aviso_limpieza():
    leds_off()
    ir_pagina(4)
    p4_cancelar(False)
    p4("Limpieza requerida", "Haz la Limpieza manual (M8) para continuar",
       "!", 100)
    set_num("tContador.pco", AMBAR)
    oled_bloqueo("Limpieza", "requerida")
    _entrar("AVISO_LIMPIEZA", TIEMPO_AVISO_LIMPIEZA_MS)
    p4_checks()


def secuencia_segura(titulo, detalle, cab):
    global dren_usado
    todo_off()
    leds_off()
    puerta_bloquear()
    eje_uv.ir_a(ANGULO_GUARDADO)
    rampa = servo_dren.recorrido_ms("ABIERTO")
    servo_dren.ir("ABIERTO")
    dren_usado = True
    ir_pagina(4)
    p4_cancelar(False)
    set_num("tContador.pco", AMBAR)
    p4(titulo, detalle, "", 0)
    oled_proceso(cab, "Drenando", "camara...")
    ms = rampa + TIEMPO_DRENADO_MS
    t = time.ticks_ms()
    while True:
        ahora = time.ticks_ms()
        tr = time.ticks_diff(ahora, t)
        tick_servos(ahora)
        if tr >= ms and eje_uv.en_destino():
            break
        p = min(100, 100 * tr // ms)
        s = max(0, (ms - tr + 999) // 1000)
        set_segundos("tContador", s)
        set_progreso(p)
        oled_tick(ahora, p, s)
        time.sleep_ms(10)
    servo_dren.ir("CERRADO")


def _salir_boot():
    global guardado_motivo
    if _corte_al_arrancar:
        guardado_motivo = "CORTE"
        mostrar_final()
    else:
        iniciar_splash()


def tick_estado(ahora, cmds):
    global ciclo_restante, t_seg, nebu_fin
    global resist_usada, t_uv_on

    if estado in _ESPERA:
        if en_reposo:
            if cmds:
                if estado == "FINALIZADO":
                    mostrar_final()
                else:
                    iniciar_splash()
            return
        if REPOSO_MS and _transcurrido() >= REPOSO_MS:
            entrar_reposo()
            return
        if estado == "SPLASH":
            if "W" in cmds:
                iniciar_menu()
                return
        elif estado == "FINALIZADO":
            if "W" in cmds:
                iniciar_splash()
                return
        else:
            for c in cmds:
                if c in MATERIALES:
                    seleccionar(c)
                    return
        oled_tick(ahora)
        return

    if "CANCEL" in cmds and estado in _ACTIVOS:
        iniciar_guardado("CANCEL")
        return

    if estado == "VALIDANDO":
        p = _pct()
        set_progreso(p)
        oled_tick(ahora, p, _restante_s())
        if _transcurrido() >= dur:
            tanque = MATERIALES[sel][3]
            if not flotadores[tanque].ok():
                print("[NIVEL] el sensor de %s marca vacio (solo aviso)" %
                      TANQUES_UI[tanque][0])
            iniciar_dosificacion()

    elif estado == "DOSIFICANDO":
        p = _pct()
        set_progreso(p)
        oled_tick(ahora, p, _restante_s())
        r = _llenado_tick(MATERIALES[sel][3])
        if r == 1:
            _fin_dosificacion()

    elif estado == "PRECALENTANDO":
        p, s = _pct(), _restante_s()
        set_segundos("tContador", s)
        set_progreso(p)
        oled_tick(ahora, p, s)
        if _transcurrido() >= dur:
            iniciar_ciclo()

    elif estado == "CICLO":
        if t_uv_on is None and MATERIALES[sel][1] == "UV":
            if not eje_uv.asentado:
                return
            rele_uv.on()
            t_uv_on = t_seg = ahora
            print("[CICLO] foco en posicion, UV ON")
            oled_fase(_fase_ciclo())
        if nebu_fin is not None and time.ticks_diff(ahora, nebu_fin) >= 0:
            nebu_act.off()
            nebu_fin = None
            if resist_usada:
                resist_usada = False
                marcar_interaccion()
            if ciclo_restante > 1:
                print("[CICLO] spray terminado, actuando %d s" %
                      (ciclo_restante - 1))
            else:
                print("[CICLO] spray terminado")
            oled_fase(_fase_ciclo())
        if time.ticks_diff(ahora, t_seg) >= 1000:
            t_seg = time.ticks_add(t_seg, 1000)
            ciclo_restante -= 1
            set_texto("lblTiempo", formatear_tiempo(max(0, ciclo_restante)))
            if ciclo_restante <= 0:
                iniciar_guardado("FIN")
                return
            oled_fase(_fase_ciclo())
        oled_tick(ahora, 100 * (ciclo_total - ciclo_restante) // ciclo_total,
                  ciclo_restante)

    elif estado == "GUARDANDO":
        p, s = _pct(), _restante_s()
        set_segundos("tContador", s)
        set_progreso(p)
        oled_tick(ahora, p, s)
        if _transcurrido() >= dur and eje_uv.asentado:
            if drenar_pendiente:
                _abrir_drenaje()
            else:
                _fin_guardado()

    elif estado == "PURGA":
        p, s = _pct(), _restante_s()
        set_segundos("tContador", s)
        set_progreso(p)
        oled_tick(ahora, p, s)
        if purga_fase == 1:
            r = _llenado_tick("agua")
            if r == 1:
                purga_siguiente()
        elif _transcurrido() >= dur:
            purga_siguiente()

    elif estado == "AVISO_LIMPIEZA":
        oled_tick(ahora)
        if _transcurrido() >= dur:
            iniciar_menu()

    elif estado == "VERIFICAR":
        oled_tick(ahora)
        if "W" in cmds:
            verificar_toque()
        else:
            verificar_tarde()

    elif estado == "AVISO_BOTE":
        oled_tick(ahora)
        if "W" in cmds:
            aviso_bote_ok()


print("=== Camara de Sanitizado SUNNYRAIN v1.2 ===")
todo_off()
puerta_bloquear()
servo_dren.ir("CERRADO")
migrar_flash()

_b = _leer_bucket()
if _b is not None and _b < MAX_BUCKETS:
    control["ultima_interaccion_ms"] = time.ticks_add(
        time.ticks_ms(), -INTERVALO_RECALENTAR_CORTO_MS)
    _escribir_bucket(_bucket_actual())
    print("[FLASH] arranque: pistola usada hace poco antes de apagar "
          "-> tibia")
else:
    _escribir_bucket(MAX_BUCKETS)
    print("[FLASH] arranque: resistencia fria (precalentamiento largo)")
leer_contadores()
print("[FLASH] ciclos: %d completados, %d cancelados, %d llenados "
      "fallidos" % (control["ciclos_completados"],
                    control["ciclos_cancelados"],
                    control["fallas_llenado"]))
usos_sin_limpieza = _leer_usos()
purga_pendiente = _leer_purga()
comun_liq = _leer_comun()
_leer_botes()
print("[FLASH] botes (usos): agua %d, sales %d, quim %d" %
      (bote_usos["agua"], bote_usos["sales"], bote_usos["quim"]))
print("[FLASH] tanque comun: %s" %
      (TANQUES_UI[comun_liq][0] if comun_liq else "sin registro"))
if purga_pendiente:
    print("[FLASH] purga pendiente (quedo cloro de un M7)")
print("[FLASH] usos sin limpieza: %d de %d" %
      (usos_sin_limpieza, USOS_PARA_LIMPIEZA))

nextion_iniciar()

_corte = hubo_corte()
if _corte is not None:
    print("[FLASH] ciclo interrumpido (corte de luz o RESET):", _corte)
    if _corte in MATERIALES and MATERIALES[_corte][1] == "QUIM":
        set_purga(True)
    try:
        secuencia_segura("Recuperando",
                         "Ciclo interrumpido, drenando camara...",
                         "SUNNYRAIN")
        borrar_activo()
    except Exception as e:
        todo_off()
        print("[ERROR] al recuperar el corte:", e)
    _corte_al_arrancar = True

leds_off()
ir_pagina(4)
p4_cancelar(False)
set_num("tContador.pco", AMBAR)

_entrar("BOOT", TIEMPO_BOOT_MIN_MS)
eje_uv.ir_a(ANGULO_BASE)
_homing_guardado = False
p4("Inicializando", "Preparando sistema...", "", 0)
p4_checks()
oled_proceso("SUNNYRAIN", "Iniciando", "sistema...")
gc.collect()

while estado == "BOOT":
    ahora = time.ticks_ms()
    tick_servos(ahora)
    if tick_flotadores(ahora):
        p4_checks()
    if not _homing_guardado and _transcurrido() >= TIEMPO_HOMING_BASE_MS:
        eje_uv.ir_a(ANGULO_GUARDADO)
        _homing_guardado = True
    p, s = _pct(), _restante_s()
    set_segundos("tContador", s)
    set_progreso(p)
    oled_tick(ahora, p, s)
    if _transcurrido() >= dur and eje_uv.en_destino():
        _salir_boot()
    time.sleep_ms(10)


while True:
    try:
        ahora = time.ticks_ms()
        cmds = leer_comandos()
        tick_servos(ahora)
        if tick_flotadores(ahora) and estado in _PAGE4:
            p4_checks()
        tick_persistencia(ahora)
        tick_estado(ahora, cmds)
        time.sleep_ms(10)
    except KeyboardInterrupt:
        todo_off()
        leds_off()
        print("[STOP] Detenido desde Thonny, actuadores apagados")
        raise
    except Exception as e:
        todo_off()
        leds_off()
        _errores_seguidos += 1
        print("[ERROR #%d en %s]" % (_errores_seguidos, estado), e)
        if TERMINAL and hasattr(sys, "print_exception"):
            sys.print_exception(e)
        try:
            _activo_err = estado in _ACTIVOS
            if _activo_err and _errores_seguidos < 2:
                if sel and MATERIALES[sel][1] != "UV":
                    uso_nebu = uso_liquido = True
                iniciar_guardado("ERROR")
            elif _activo_err or estado == "GUARDANDO":
                secuencia_segura("Error", "Asegurando camara...", "ERROR")
                guardado_motivo = "ERROR"
                finalizar()
            elif estado == "FINALIZADO":
                mostrar_final()
            else:
                eje_uv.ir_a(ANGULO_GUARDADO)
                servo_dren.ir("CERRADO")
                time.sleep_ms(500)
                iniciar_splash()
        except Exception as e2:
            todo_off()
            print("[ERROR] al recuperar:", e2)
