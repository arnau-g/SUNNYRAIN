# Camara de Sanitizado SUNNYRAIN - firmware v1.2 (MicroPython)
# ESP32-S3-DevKitC-1 (N8R8) + Nextion NX4832K035 + OLED SH1106 1.3"
# Placa de actuadores SunnRain V5 + tarjeta aparte NEBU_F.
#
# Se copia a la flash como main.py junto con sh1106.py (driver de
# robert-hh, no incluido en el repo). Pines, ciclos y flujo completos en
# firmware/README.md; historial de cambios en firmware/CHANGELOG.md.
#
# Dos actuadores distintos, no confundir:
#   UV    -> foco en el eje de 2 servos MG996R en espejo + rele de balastra.
#   SALES -> pistola nebulizadora (resistencia 1200 W) por rele.
#   M7    -> nebulizador en frio NEBU_F (cloro diluido, nunca en caliente).
#
# Componentes de la Nextion que usa este codigo:
#   page0 splash  -> al tocar manda prints "W",0
#   page1 menu    -> btnMat1..6 "M1".."M6", btnQ1 "M7", btnLimpieza "M8";
#                    lblAviso lo escribe el firmware
#   page2 ciclo   -> lblMaterial, lblMetodo, lblTiempo; cancelar "CANCEL";
#                    Picture opcional P2_ICONO (pic = 8 + N)
#   page3 final   -> al tocar manda "W"; lblFin cambia si se cancelo,
#                    hubo error o fallo el llenado
#   page4 pivote  -> tTitulo, tDetalle, tContador, jProgreso, tChkPuerta,
#                    tChkAgua, tChkSales, tChkQuim, tChkCalor;
#                    btnCancel4 "CANCEL"; el fondo manda "W" (VERIFICAR y
#                    AVISO_BOTE)

from machine import UART, Pin, I2C, PWM
from micropython import const
import time
import gc
import os
import sys
import framebuf
import sh1106

# ═════════════════════════════════════════════════════════════════════
# PINES
# ═════════════════════════════════════════════════════════════════════

# Mapa de pines v1.2 (canales CHn y senales del esquematico SunnRain V5).
# Cada salida pasa por un 4N25 (canal CHn) -> MOSFET/rele/servo.
#   CH1 GPIO12 BOM1      CH5 GPIO10 NEBULA    CH9  GPIO8  SECURITY
#   CH2 GPIO13 BOM2      CH6 GPIO9  LUV       CH10 GPIO16 LED1
#   CH3 GPIO14 BOM3      CH7 GPIO46 SERD/R    CH11 GPIO15 LED2
#   CH4 GPIO11 DREN      CH8 GPIO3  SERI/L    CH12 GPIO7  LED3
#   NEX_TX GPIO17  NEX_RX GPIO18  OL_SCL GPIO4  OL_SDA GPIO5
#   NIV_TC GPIO39  NIV_T1 GPIO40  NIV_T2 GPIO41  NIV_T3 GPIO42
#   (los 4 sensores quedan juntos en el header J3: 42-41-40-39)
#   NEBU_F GPIO6 -> 4N25 nuevo (CH13, 180 ohm, igual que CH1-CH12)
# GPIO46 y GPIO3 son de strapping. Al arranque normal no le importan
# (basta GPIO0 en alto); el 46 solo debe estar en BAJO al flashear en
# modo descarga (sin pull-up; el LED del 4N25 a GND lo deja bajo). Los
# servos no reciben pulso hasta la 1a orden.
# Libres: 1, 2, 21, 38, 47, 48. No usar: 0 (BOOT), 45 (strapping),
# 19/20 (USB), 43/44 (Thonny), 35-37 (PSRAM).

# --- Nextion (UART1) ------------------------------------------------
UART_ID   = 1
UART_TX   = 17          # NEX_TX: ESP TX -> RX de la Nextion (cruzado)
UART_RX   = 18          # NEX_RX: ESP RX <- TX de la Nextion
UART_BAUD = 9600        # fija: la del Program.s del HMI
PROGRESO_MIN_MS = 100   # jProgreso maximo 10 veces por segundo
P2_ICONO = None         # objname del Picture opcional de page2 (por
                        # ejemplo "pIcono"). None = no existe en el HMI.
P2_ICONO_BASE = 8       # pic = 8 + N (imagenes 9..16 = iconos M1..M8)

# --- OLED SH1106 (I2C0 por hardware, conector J4) ------------------
OLED_SCL  = 4           # OL_SCL
OLED_SDA  = 5           # OL_SDA
OLED_FREQ = 400000      # si hay glitches con cable largo: 100000
OLED_W, OLED_H = 128, 64
OLED_FRAME_MS    = 120              # cuadro de animacion (~8 por segundo)
PERIODO_ARENA_MS = 3000             # una vuelta del reloj de arena
REPOSO_MS        = 60 * 1000        # splash, menu o fin sin
                                    # tocar -> reposo: LEDs, OLED y Nextion OFF
                                    # (ahorro de energia y los OLED se
                                    # queman con imagen fija)
                                    # 0 = no entrar nunca a reposo
NEXTION_DORMIR   = True             # False = en reposo la Nextion sigue
                                    # prendida (solo LEDs y OLED OFF)

# --- Servos del eje UV (PWM 50 Hz por 4N25, alimentacion 5 V) ------
PIN_SERVO_A = 46        # CH7 SERD/R derecha (recibe +angulo)
PIN_SERVO_B = 3         # CH8 SERI/L izquierda (-angulo, espejo)

# --- Reles SRD-05VDC (K1, K2) por 4N25 + IRLZ44N -------------------
PIN_NEBULIZADOR = 10    # CH5 NEBULA -> K1, pistola Steren
PIN_RELE_UV     = 9     # CH6 LUV    -> K2, balastra UV
RELE_ACTIVO     = 1     # la cadena 4N25 -> IRLZ44N es no inversora:
                        # GPIO en ALTO = rele activado

# --- Bombas BOM1-3 (5 V por 4N25 + IRLZ44N) ------------------------
# Cada bomba pasa su bote de 300 ml al tanque comun.
BOMBAS = {
    "agua":  12,        # CH1 BOM1
    "sales": 13,        # CH2 BOM2
    "quim":  14,        # CH3 BOM3 (cloro diluido)
}

# --- Iluminacion / indicadores 12 V (LED1-3 por IRLZ44N) -----------
# Solo prendidos en el splash (puerta abierta); apagados en el resto
# (ver leds_on / leds_off).
LEDS = {
    "led1": 16,         # CH10
    "led2": 15,         # CH11
    "led3": 7,          # CH12
}

# --- Nebulizador en frio (NEBU_F) ----------------------------------
# Lo usa M7 (y la purga). GPIO6 -> 4N25 (CH13) -> tarjeta aparte NEBU_F
# (IRLZ44N + LD1117V33, carga de 3.3 V).
PIN_NEBU_F    = 6       # -> opto 4N25 nuevo (CH13)
NEBU_F_ACTIVO = 1       # GPIO en ALTO = nebulizador ON

# --- Sensores mecanicos de nivel (conector J8) ----------------------
# Cada linea NIV_x tiene 1 kOhm a GND (pull-down externo).
#   Botes de 300 ml: 1 = hay liquido | 0 = vacio (un cable suelto lee 0).
#   Tanque comun: el flotador sube al llenarse y CIERRA el contacto
#     -> cerrado (1) = lleno | abierto (0) = vacio.
# Solo dicen si hay o no hay liquido: son indicadores, pueden fallar.
FLOTADORES = {               # bote: (gpio, nivel que significa "hay")
    "agua":  (40, 1),        # NIV_T1
    "sales": (41, 1),        # NIV_T2
    "quim":  (42, 1),        # NIV_T3
}
TANQUE_COMUN = (39, 1)       # NIV_TC: (gpio, nivel que significa "lleno")
FLOTADOR_PULL = None         # pull-down externo de 1k: sin pull interno
BOTE_DEBOUNCE_MS  = 1000     # el liquido se mueve: 1 s estable
COMUN_DEBOUNCE_MS = 0        # sin filtro: cualquier pulso cuenta como lleno

# --- Servos de drenaje (MG90S) y puerta (SG90), PWM por 4N25 -------
# (gpio, {posicion: grados}, soltar_ms, paso_ms). soltar_ms > 0 = deja de
# mandar pulso ese tiempo despues de llegar (el servo queda flojo y no
# consume corriente de bloqueo). None = sigue sosteniendo la posicion.
# paso_ms = ms por grado (rampa suave); 0 = va directo.
# Puerta LIBRE 10 = 1.61 ms y BLOQUEADA 90 = 2.5 ms. La puerta suelta el pulso 500 ms
# despues de llegar: el cerrojo se queda en su lugar sin gastar corriente.
# Drenaje (valvula que estrangula la manguera): CERRADO -90 = 500 us
# (aprieta la manguera, el liquido se queda), ABIERTO 0 = 1.5 ms (drena).
# El drenaje se mueve en rampa lenta: 1 grado cada 25 ms (-90 -> 0 en
# ~2.3 s), para no golpear la manguera.
SERVO_DREN = (11, {"CERRADO": -90, "ABIERTO": 0}, 800, 25)   # CH4 DREN
SERVO_PUERTA = (8, {"LIBRE": 10, "BLOQUEADA": 90}, 500, 0)   # CH9 SECURITY

# Texto que se muestra y componente de la page4 para cada bote
TANQUES_UI = {
    "agua":  ("agua",    "tChkAgua"),
    "sales": ("sales",   "tChkSales"),
    "quim":  ("quimico", "tChkQuim"),
}

# ═════════════════════════════════════════════════════════════════════
# MATERIALES / CICLOS
# clave: (nombre, metodo, ciclo_s, tanque, nebu_s, contacto)
#   metodo  : "UV", "SALES", "QUIM" (cloro diluido, en frio) o "LIMPIEZA"
#   ciclo_s : UV -> segundos de exposicion (sin contar calentamiento)
#             liquidos -> duracion TOTAL del ciclo (spray + contacto); si
#             no hay contacto el ciclo dura solo nebu_s
#   tanque  : bote que llena el tanque comun (None = no usa liquido)
#   nebu_s  : segundos de spray (pistola caliente o NEBU_F en frio)
#   contacto: True = despues del spray la camara sigue cerrada hasta
#             ciclo_s para que el producto actue (sin espera de niebla)
#
# UV: M2 60 s, M3 120 s, M1 180 s, mas UV_CALENTAMIENTO_S (30 s) solo
# con la lampara fria. Philips TUV 8W = 2.4 W de UV-C; dosis =
# irradiancia x tiempo. Los tiempos son demostrativos: la dosis real
# depende de la distancia, las sombras y el material (la tela es porosa
# y solo se desinfecta la superficie expuesta).
#
# LIQUIDOS (la bomba llena el tanque comun por tiempo,
# TIEMPO_LLENADO_MS; despues se aplica el spray por tiempo):
#   - Sales cuaternarias (M4-M6), pistola caliente: el spray va segun
#     como esta la pistola, no segun el material (SPRAY_SALES_S):
#     1.2 / 1.5 s despues del precalentamiento. Aqui nebu_s = 5 s es
#     solo la referencia.
#   - M7 cloro diluido en agua: NEBU_F (en frio) 10 s. Nunca alcohol ni
#     cloro en la pistola caliente. Despues de cada M7, purga con agua.
#   - M8 limpieza de la resistencia: agua por la pistola 10 s (si no
#     basta, se repite). Usar agua
#     destilada o desmineralizada (la de la llave deja sarro).
#   - Tiempo de contacto: M4-M7 cerrados hasta 30 s en total, con todo
#     apagado (la niebla se asienta en esa misma fase). M8 no tiene contacto. El tiempo real lo fija la ficha
#     tecnica del producto; aqui solo es configurable. La pieza sale
#     mojada y debe secar al aire.
# ═════════════════════════════════════════════════════════════════════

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
CONTACTO_ACTIVO = True   # False: todos los liquidos terminan con el spray

# TERMINAL = False: el firmware no escribe nada en la consola de Thonny
# (solo habla con la Nextion por UART1). True en el testeo.
TERMINAL = False
if not TERMINAL:
    def print(*args, **kwargs):          # sin mensajes en la terminal
        pass

# Textos de page2: (lblMaterial, lblMetodo). Los dos labels miden 100 px
# con Arial 24; el ancho estimado va en el comentario (verificar en el
# simulador del Nextion Editor). lblMaterial tambien es la cabecera de
# la OLED (max 12 caracteres).
TEXTOS_P2 = {
    "M1": ("Ropa",      "UV"),        # ~51 px
    "M2": ("Lentes",    "UV"),        # ~65 px
    "M3": ("Audifono",  "UV"),        # ~85 px
    "M4": ("Utensilio", "Sales"),     # ~82 px / ~54 px
    "M5": ("Billetera", "Sales"),     # ~78 px
    "M6": ("Cepillos",  "Sales"),     # ~76 px
    "M7": ("Neb. fria", "Quimico"),   # ~81 px / ~79 px
    "M8": ("Limpieza",  "Agua"),      # ~86 px / ~50 px
}

# ═════════════════════════════════════════════════════════════════════
# TIEMPOS Y REGLAS  (PENDIENTE = valor provisional)
# ═════════════════════════════════════════════════════════════════════

TIEMPO_BOOT_MIN_MS          = 30 * 1000   # arranque minimo
TIEMPO_HOMING_BASE_MS       = 5 * 1000    # espera en base (0)
TIEMPO_ASENTAR_EJE_MS       = 500         # margen tras mover el foco UV:
                                          # la lampara prende 0.5 s despues
                                          # de llegar a 69 y el guardado
                                          # espera 0.5 s ya en -39
TIEMPO_APAGADO_MS           = 10 * 1000   # guardado de liquido: todo OFF
                                          # (despues va el drenaje)
TIEMPO_DRENADO_MS           = 12 * 1000   # drenaje abierto al final:
                                          # cuenta DESPUES de que la rampa
                                          # termina de abrir; a los 12 s
                                          # cierra (suelta el pulso en
                                          # ambas)
UV_CALENTAMIENTO_S          = 30          # la lampara de
                                          # mercurio tarda en llegar a su
                                          # salida plena. Solo se suma en
                                          # la primera carga (ver
                                          # calcular_calentamiento_uv)
TIEMPO_VALIDACION_MS        = 1500        # page4 "Validando"
TIEMPO_LLENADO_MS           = 3200        # llenado del comun POR TIEMPO
                                          # (medido 3.5 s; 3.2 s por
                                          # margen), igual para los 3 botes
SENSOR_COMUN_ACTIVO         = False       # False: el sensor del comun se
                                          # ignora (sensor actual danado).
                                          # True: es seguro: corta la bomba
                                          # antes y, si ya marca lleno sin
                                          # bombear, VERIFICAR
VERIFICAR_TOQUE_MS          = 60 * 1000   # VERIFICAR: toque antes = seguir,
                                          # toque despues = cancela
USOS_REVISAR_BOTE           = 2           # cada 2 llenados del comun con
                                          # un bote: aviso al final del
                                          # ciclo (bote 300 ml, comun 100)
USOS_PARA_LIMPIEZA          = 3           # ciclos M4-M7 con spray -> el
                                          # menu pide Limpieza manual (M8)
                                          # y bloquea M4-M7
TIEMPO_AVISO_LIMPIEZA_MS    = 3000        # "Limpieza requerida" -> menu
# --- Purga con agua despues de M7 (cloro) ----------------------------
PURGA_ANTES_DE   = ("SALES", "LIMPIEZA")  # la obligan si quedo pendiente
PURGA_AVISO_MS   = 3000                   # aviso en page4
PURGA_NEBU_S     = 2                      # NEBU_F con agua (PENDIENTE)

# Precalentamiento de la pistola segun cuanto lleva sin uso (medido con
# el rele ON hasta que empieza a escupir). Se precalienta un
# poco menos de lo medido (si escupe antes del spray suelta liquido de
# mas); lo que suelta al apagarse queda en el asentamiento.
TIEMPO_PRECALENTAR_LARGO_MS    = 25000          # fria: primer uso desde
                                                # que se prende la maquina
TIEMPO_PRECALENTAR_ENFRIADA_MS = 18000          # >= 30 min sin uso con la
                                                # maquina prendida
TIEMPO_PRECALENTAR_CORTO_MS    = 6750           # tibia: 5-30 min (la caja
                                                # la mantiene caliente)
TIEMPO_PRECALENTAR_CALIENTE_MS = 500            # caliente: < 5 min
# Spray de sales (M4-M6) segun como esta la pistola: ya no depende del
# material. Clave = precalentamiento que le toco.
SPRAY_SALES_S = {
    TIEMPO_PRECALENTAR_LARGO_MS:    1.2,   # fria:      25 s   + 1.2 s
    TIEMPO_PRECALENTAR_ENFRIADA_MS: 1.2,   # enfriada:  18 s   + 1.2 s
    TIEMPO_PRECALENTAR_CORTO_MS:    1.5,   # tibia:      6.75 s + 1.5 s
    TIEMPO_PRECALENTAR_CALIENTE_MS: 1.5,   # caliente:   0.5 s + 1.5 s
}
INTERVALO_RECALENTAR_LARGO_MS = 30 * 60 * 1000  # >= 30 min sin uso:
                                                # enfriada (18 s)
INTERVALO_RECALENTAR_CORTO_MS = 5 * 60 * 1000   # >= 5 min: tibia (6.75 s);
                                                # < 5 min: caliente (0.5 s)
INTERVALO_UV_FRIA_MS          = 10 * 60 * 1000  # lampara UV: >= 10 min sin
                                                # prender -> calentamiento

SIN_SENSOR_ES_OK     = True     # bote sin sensor = hay liquido

# --- Posiciones del eje (grados, referencia servo A) ---------------
ANGULO_BASE      = 0      # homing al arrancar
ANGULO_GUARDADO  = -39    # cerrado / reposo
ANGULO_ACTIVADO  = 69     # abierto, foco listo (solo ciclos UV)
SERVO_PASO_MS    = 10     # rampa: 1 grado cada 10 ms

# --- Colores RGB565 (los mismos del HMI) ---------------------------
VERDE, ROJO, GRIS, AMBAR = 9771, 59944, 38167, 65161

# ═════════════════════════════════════════════════════════════════════
# HARDWARE — SALIDAS
# ═════════════════════════════════════════════════════════════════════

class Salida:
    """Salida digital con polaridad. Se crea YA en estado apagado para
    que ningun rele haga 'clic' durante el arranque."""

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

# Todo lo electrico en una tupla: recorrer una tupla no crea objetos
# nuevos (recorrer dict.values() crea uno cada vez).
_ELECTRICOS = (nebulizador, rele_uv, nebu_f) + tuple(bombas.values())
_LEDS = tuple(leds.values())


def todo_off():
    """ACCION: paro de todos los actuadores de proceso (rele UV,
    nebulizador, nebulizador en frio y bombas). No mueve los servos ni
    toca los LEDs (los manejan leds_on / leds_off segun la etapa)."""
    for s in _ELECTRICOS:
        s.off()


def leds_on():
    """ACCION: prende LED1-3. Solo en el splash (puerta abierta)."""
    for l in _LEDS:
        l.on()


def leds_off():
    """ACCION: apaga LED1-3 (todo menos el splash)."""
    for l in _LEDS:
        l.off()


def puerta_bloquear():
    """ACCION: servo del seguro a BLOQUEADA (si esta conectado)."""
    servo_puerta.ir("BLOQUEADA")


def puerta_desbloquear():
    """ACCION: servo del seguro a LIBRE (si esta conectado)."""
    servo_puerta.ir("LIBRE")

# ═════════════════════════════════════════════════════════════════════
# HARDWARE — SERVO DUAL EN ESPEJO (MG996R x2)
# 500-2500 us a 50 Hz = mismo mapeo que el script de pruebas (duty 26-128
# de 10 bits) pero con duty_u16 para mas resolucion.
# ═════════════════════════════════════════════════════════════════════

class ServoDual:
    MIN_US, MID_US, MAX_US = 500, 1500, 2500
    EJE_MIN = min(ANGULO_ACTIVADO, ANGULO_GUARDADO, ANGULO_BASE)   # -39
    EJE_MAX = max(ANGULO_ACTIVADO, ANGULO_GUARDADO, ANGULO_BASE)   #  69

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
        """Grados (-90..90) -> duty de 16 bits a 50 Hz (solo enteros)."""
        angulo = max(-90, min(90, angulo))
        us = ServoDual.MID_US + angulo * (ServoDual.MAX_US - ServoDual.MID_US) // 90
        return us * 65535 // 20000

    def _escribir(self, ang):
        """ACCION: servo A a +ang, servo B a -ang (espejo)."""
        self.pwm_a.duty_u16(self._duty(ang))
        self.pwm_b.duty_u16(self._duty(-ang))
        self.angulo = ang

    def ir_a(self, angulo):
        """Pide un destino. El movimiento real lo hace tick() grado por
        grado sin bloquear el loop (asi se sigue leyendo la Nextion)."""
        self.destino = max(self.EJE_MIN, min(self.EJE_MAX, int(angulo)))
        if self.destino != self.angulo:
            self.asentado = False
        print("[SERVO] destino", self.destino)

    def en_destino(self):
        return self.angulo == self.destino

    def soltar(self):
        """ACCION: deja de mandar pulso a los dos servos (no gastan
        corriente ni zumban). En activado (UV) se mantiene el pulso."""
        self.pwm_a.duty_u16(0)
        self.pwm_b.duty_u16(0)
        print("[SERVO] eje suelto en", self.angulo)

    def tick(self, ahora):
        """ACCION: avanza 1 grado hacia el destino cada SERVO_PASO_MS.
        Ya en destino, a los TIEMPO_ASENTAR_EJE_MS del ultimo paso queda
        asentado (margen antes de prender la UV o de dar por guardado); en
        guardado ademas suelta el pulso. El siguiente paso lo recupera."""
        if self.angulo == self.destino:
            if not self.asentado and time.ticks_diff(
                    ahora, self._t) >= TIEMPO_ASENTAR_EJE_MS:
                self.asentado = True
                if self.destino == ANGULO_GUARDADO:
                    self.soltar()          # guardado: sin pulso
            return
        if time.ticks_diff(ahora, self._t) >= SERVO_PASO_MS:
            self._t = ahora
            paso = 1 if self.destino > self.angulo else -1
            self._escribir(self.angulo + paso)


eje_uv = ServoDual(PIN_SERVO_A, PIN_SERVO_B)


class ServoSimple:
    """Servo de posiciones fijas: drenaje (MG90S) y seguro de puerta (SG90).
    Con paso_ms > 0 llega en rampa (1 grado cada paso_ms, sin bloquear el
    loop); con 0 va directo. La primera orden siempre va directo (no se
    sabe donde quedo). Si soltar_ms tiene valor, deja de mandar pulso
    despues de llegar para que no se quede forzando contra el tope
    (corriente de bloqueo ~700 mA)."""

    def __init__(self, nombre, cfg):
        gpio, self.pos, self.soltar_ms, self.paso_ms = cfg
        self.nombre = nombre
        self.pwm = PWM(Pin(gpio), freq=50, duty_u16=0) \
            if gpio is not None else None     # sin pulso hasta el 1er ir()
        self.actual = None
        self._ang = None                  # grados que se estan mandando
        self._dest = None
        self._t_paso = 0
        self._t_soltar = None

    def ir(self, posicion):
        """ACCION: mueve a una posicion con nombre ('ABIERTO', etc.)."""
        if self.pwm is None or posicion == self.actual:
            return
        self.actual = posicion
        self._dest = self.pos[posicion]
        self._t_soltar = None
        ahora = time.ticks_ms()
        if not self.paso_ms or self._ang is None:
            self._ang = self._dest        # directo
            self.pwm.duty_u16(ServoDual._duty(self._ang))
            self._llego(ahora)
        else:
            self._t_paso = ahora          # la rampa la hace tick()
        print("[SERVO %s] %s" % (self.nombre, posicion))

    def recorrido_ms(self, posicion):
        """ms que tarda la rampa desde donde esta hasta 'posicion' (0 si
        va directo). Llamar ANTES de ir()."""
        if not self.paso_ms or self._ang is None or self.pwm is None:
            return 0
        return abs(self.pos[posicion] - self._ang) * self.paso_ms

    def _llego(self, ahora):
        if self.soltar_ms:
            self._t_soltar = time.ticks_add(ahora, self.soltar_ms)

    def tick(self, ahora):
        """Avanza la rampa y suelta el servo cuando ya llego."""
        if self._ang != self._dest:
            d = time.ticks_diff(ahora, self._t_paso)
            if d >= self.paso_ms:
                n = d // self.paso_ms     # grados que tocan desde el ultimo
                self._t_paso = time.ticks_add(self._t_paso, n * self.paso_ms)
                falta = self._dest - self._ang
                n = min(n, abs(falta))
                self._ang += n if falta > 0 else -n
                self.pwm.duty_u16(ServoDual._duty(self._ang))
                if self._ang == self._dest:
                    self._llego(ahora)
        if self._t_soltar is not None and \
                time.ticks_diff(ahora, self._t_soltar) >= 0:
            self.pwm.duty_u16(0)          # sin pulso = servo flojo
            self._t_soltar = None


servo_dren   = ServoSimple("DREN", SERVO_DREN)
servo_puerta = ServoSimple("PUERTA", SERVO_PUERTA)


def tick_servos(ahora):
    eje_uv.tick(ahora)
    servo_dren.tick(ahora)
    servo_puerta.tick(ahora)

# ═════════════════════════════════════════════════════════════════════
# HARDWARE — FLOTADORES DE NIVEL
# ═════════════════════════════════════════════════════════════════════

class Flotador:
    """Sensor mecanico de nivel con antirrebote. estado: True = hay
    liquido (bote) / lleno (tanque comun), False = no, None = sin sensor."""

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
            self.estado = self._leer()   # lectura inicial sin esperar
            self._crudo = self.estado

    def _leer(self):
        return self.pin.value() == self.nivel

    def tick(self, ahora):
        """Lee el pin; solo cambia el estado si la lectura se mantiene
        self.debounce ms. Devuelve True si el estado cambio."""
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
_FLOT = tuple(flotadores.values())       # para recorrer sin crear objetos
comun = Flotador("comun", TANQUE_COMUN[0], TANQUE_COMUN[1],
                 COMUN_DEBOUNCE_MS)

_comun_pulso = False   # IRQ: el flotador del comun marco lleno (aunque sea
                       # un instante) desde el ultimo rearme


def _irq_comun(_p):
    global _comun_pulso
    _comun_pulso = True


def comun_rearmar():
    """Borra el pulso guardado; se llama justo antes de cada llenado."""
    global _comun_pulso
    _comun_pulso = False


def comun_detecta():
    """Super sensible: lleno si el pin marca lleno ahora o si hubo un pulso
    (IRQ) desde el ultimo rearme, por muy corto que haya sido."""
    return _comun_pulso or (comun.pin is not None and comun._leer())


if comun.pin is not None:      # IRQ en el flanco que significa "lleno"
    comun.pin.irq(trigger=Pin.IRQ_RISING if TANQUE_COMUN[1]
                  else Pin.IRQ_FALLING, handler=_irq_comun)


def tick_flotadores(ahora):
    """Lee los 3 botes y el tanque comun. Devuelve True si alguno cambio."""
    cambio = False
    for f in _FLOT:
        if f.tick(ahora):
            cambio = True
    if comun.tick(ahora):
        cambio = True
    return cambio

# ═════════════════════════════════════════════════════════════════════
# COMUNICACION — NEXTION POR UART
# ESP -> Nextion: comandos de texto terminados en FF FF FF
#   page N          cambia de pagina
#   comp.txt="..."  cambia un texto
#   comp.pco=N      cambia color de letra (RGB565)
#   comp.val=N      cambia valor (barra de progreso)
#   comp.pic=N      cambia la imagen de un Picture
# Nextion -> ESP: los botones usan  prints "X",0  que manda SOLO los
# caracteres "X", sin terminador. Por eso se buscan por texto en un
# buffer: "W" (tocar splash/completado), "M1".."M8" (materiales y
# ciclos), "CANCEL" (cancelar).
# Presupuesto: a 9600 baud salen ~960 bytes/s; un comando de ~20 bytes
# tarda ~20 ms. Por eso todo pasa por la cache y nada se manda "por si
# acaso" en cada vuelta.
# ═════════════════════════════════════════════════════════════════════

uart = UART(UART_ID, baudrate=UART_BAUD, tx=UART_TX, rx=UART_RX,
            txbuf=1024, rxbuf=512)   # txbuf grande: write() no espera

TERM = b'\xff\xff\xff'               # fin de comando Nextion
_cache = {}                          # ultimo valor enviado por componente
_rx = b''                            # buffer de recepcion
DESPERTO = b'\x87\xff\xff\xff'     # la Nextion desperto por toque
COMANDOS = [b'CANCEL'] + [k.encode() for k in MATERIALES] + [b'W', DESPERTO]
_CMD_TXT = {c: c.decode() for c in COMANDOS if c != DESPERTO}
_CMD_TXT[DESPERTO] = "WAKE"          # bytes -> str ya hecho
_nx_dormida = False                  # Nextion en sleep=1
_NADA = ()                           # "sin comandos" sin crear nada
_t_prog = 0
_P2_ICONO_PIC = P2_ICONO + ".pic" if P2_ICONO else None   # clave fija


def nextion_cmd(cmd):
    """UART: manda un comando crudo a la Nextion (2 escrituras en lugar
    de concatenar: no crea bytes nuevos)."""
    uart.write(cmd)
    uart.write(TERM)


def ir_pagina(n):
    """UART: cambia de pagina. Al cambiar, la Nextion recarga los valores
    del editor, por eso se borra la cache. Si estaba dormida, primero la
    despierta."""
    global _nx_dormida
    if _nx_dormida:
        nextion_cmd("sleep=0")
        _nx_dormida = False
    _cache.clear()
    nextion_cmd("page %d" % n)


def nextion_dormir():
    """UART: apaga la pantalla (sleep=1). thup=1 = despierta al tocarla y
    manda 0x87 FF FF FF (el toque que la despierta no aprieta botones)."""
    global _nx_dormida
    if not NEXTION_DORMIR or _nx_dormida:
        return
    nextion_cmd("thup=1")
    nextion_cmd("sleep=1")
    _nx_dormida = True


def set_texto(comp, txt):
    """UART: cambia comp.txt solo si es distinto a lo ultimo enviado
    (evita saturar los 9600 baud con textos repetidos)."""
    if _cache.get(comp) != txt:
        _cache[comp] = txt
        nextion_cmd('%s.txt="%s"' % (comp, txt))


def set_num(clave, val):
    """UART: cambia un atributo numerico con cache. La clave ya viene
    armada ("tContador.pco", "jProgreso.val") para no crear un texto
    nuevo en cada llamada."""
    if _cache.get(clave) != val:
        _cache[clave] = val
        nextion_cmd("%s=%d" % (clave, val))


def set_segundos(comp, s):
    """UART: contador 'Ns'. Compara el ENTERO antes de formatear: el texto
    solo se arma cuando cambia el segundo (1 vez/s, no 100 veces/s)."""
    if _cache.get(comp) != s:
        _cache[comp] = s
        nextion_cmd('%s.txt="%ds"' % (comp, s))


def set_progreso(pct):
    """UART: barra jProgreso de la page4. En las etapas cortas el % cambia
    cada ~15 ms y cada comando tarda ~20 ms en salir: mandarlo siempre
    llenaba el buffer. Se manda maximo 1 vez cada PROGRESO_MIN_MS (y el
    0 / 100 siempre, para que la barra cierre completa)."""
    global _t_prog
    ahora = time.ticks_ms()
    if pct <= 0 or pct >= 100 or \
            time.ticks_diff(ahora, _t_prog) >= PROGRESO_MIN_MS:
        _t_prog = ahora
        set_num("jProgreso.val", max(0, min(100, pct)))


def leer_comandos():
    """UART: junta lo recibido y devuelve los comandos conocidos en orden
    de llegada. Si un comando llega partido ("M" y luego "4") se arma en
    el buffer en la siguiente vuelta. Sin datos devuelve una tupla vacia
    fija (el caso de 99 % de las vueltas no crea nada en memoria)."""
    global _rx
    n = uart.any()
    if n:
        _rx += uart.read(n) or b''
    elif not _rx:
        return _NADA
    encontrados = None
    while _rx:
        mejor, pos = None, len(_rx)
        for c in COMANDOS:                 # el que aparezca primero
            i = _rx.find(c)
            if i != -1 and i < pos:
                mejor, pos = c, i
        if mejor is None:
            break
        if encontrados is None:
            encontrados = []
        encontrados.append(_CMD_TXT[mejor])
        _rx = _rx[pos + len(mejor):]       # consumir hasta el comando
    if len(_rx) > 32:
        _rx = _rx[-8:]                     # descartar basura vieja
    return encontrados or _NADA


def flush_uart():
    """UART: descarta todo lo pendiente (toques repetidos, etc.)."""
    global _rx
    while uart.any():
        uart.read(uart.any())
    _rx = b''


def nextion_iniciar():
    """UART: prepara la Nextion al arrancar (9600 baud fijos).
    - sleep=0: por si el RESET la agarro dormida.
    - bkcmd=0: deja de contestar cada comando (menos trafico).
    - thsp=0: el HMI trae thsp=60 en page0; se apaga la auto-suspension
      para que no se duerma a media cuenta. El reposo lo decide el ESP
      (REPOSO_MS) y apaga pantalla, LEDs y OLED juntos."""
    time.sleep_ms(1500)                    # que arranque la Nextion
    flush_uart()
    nextion_cmd("sleep=0")
    nextion_cmd("bkcmd=0")
    nextion_cmd("thsp=0")


def formatear_tiempo(s):
    return "%02d:%02d" % (s // 60, s % 60)

# ── page4: pivote de validacion ──────────────────────────────────────

# "tChkAgua" -> "tChkAgua.pco": las claves se arman una sola vez
_PCO = {c: c + ".pco" for c in ("tChkPuerta", "tChkAgua", "tChkSales",
                                "tChkQuim", "tChkCalor")}
_CHECKS_TANQUES = tuple((flotadores[k], comp)
                        for k, (_, comp) in TANQUES_UI.items())


def _check(comp, ok, txt_ok="OK", txt_mal="VACIO", color_mal=ROJO):
    """UART: un renglon de 'Validaciones'. None = gris '--'."""
    if ok is None:
        set_texto(comp, "--")
        set_num(_PCO[comp], GRIS)
    else:
        set_texto(comp, txt_ok if ok else txt_mal)
        set_num(_PCO[comp], VERDE if ok else color_mal)


def p4(titulo, detalle, contador="", pct=None):
    """UART: llena la cabecera de la page4."""
    set_texto("tTitulo", titulo)
    set_texto("tDetalle", detalle)
    set_texto("tContador", contador)
    if pct is not None:
        set_num("jProgreso.val", max(0, min(100, int(pct))))


def p4_checks():
    """UART: refresca los 5 renglones de 'Validaciones' (con la cache solo
    viaja lo que cambio). Resistencia LISTA si la pistola ya trabajo en
    esta corrida o si la tabla de precalentamiento dice que sigue
    caliente."""
    # Sin sensor de puerta: se muestra lo que se le mando al servo del
    # seguro (no hay retroalimentacion de posicion).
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
    """UART: muestra u oculta btnCancel4 (page4). La Nextion lo vuelve a
    mostrar en cada cambio de pagina: llamar despues de ir_pagina(4)."""
    nextion_cmd("vis btnCancel4,1" if visible else "vis btnCancel4,0")

# ═════════════════════════════════════════════════════════════════════
# COMUNICACION — OLED SH1106 POR I2C
# Pantallas sin sleep y sin basura en memoria:
#  - Lo FIJO de cada pantalla se dibuja una sola vez al entrar.
#  - En cada cuadro solo se redibuja lo que se mueve y solo viaja por
#    I2C esa zona. La SH1106 se escribe por "paginas" de 8 renglones
#    (pagina 0 = y0-7 ... pagina 7 = y56-63):
#      reloj de arena  x98-127, y0-31  -> paginas 0-3, 30 columnas
#      % y tiempo      y46-63          -> paginas 5-7 (1 vez por segundo)
#    Mandar la pantalla entera son ~1080 bytes (~25 ms a 400 kHz); la
#    ventana del reloj son ~150 bytes (~3.5 ms).
#  - Texto a la izquierda del reloj: maximo 12 caracteres (x0-95).
# ═════════════════════════════════════════════════════════════════════

try:
    i2c = I2C(0, scl=Pin(OLED_SCL), sda=Pin(OLED_SDA), freq=OLED_FREQ)
    oled = sh1106.SH1106_I2C(OLED_W, OLED_H, i2c)
except OSError as e:                     # OLED desconectada o sin soldar
    print("[OLED] no responde, se sigue sin ella:", e)
    oled = None

_RX = const(98)       # columna izquierda del reloj
_CX = const(112)      # columna del cuello
_CY = const(15)       # renglon del cuello
_LLENO = const(10)    # renglones de arena arriba recien volteado
_PASOS = const(24)    # cuadros de arena distintos por vuelta

# Dibujo y envio directos usando el buffer del driver de robert-hh:
#  - _fb: un FrameBuffer nativo (C) sobre la MISMA memoria del driver. El
#    driver redefine text/hline/pixel... en Python con super(), y en
#    MicroPython cada super() crea un objeto: dibujar con _fb no crea
#    nada y es varias veces mas rapido.
#  - Los pedazos de memoria a enviar (memoryview, no copia nada) y los
#    comandos se arman UNA vez; despues cada envio no crea objetos.
_MV = None
_fb = oled                               # respaldo: dibujar con el driver
try:
    if oled is not None and not oled.rotate90:
        _MV = memoryview(oled.displaybuf)
        _ADDR = oled.addr
        _fb = framebuf.FrameBuffer(oled.displaybuf, OLED_W, OLED_H,
                                   framebuf.MONO_VLSB)
except AttributeError:                   # otro driver: se usa oled.show()
    _MV = None
    _fb = oled
if _MV is not None:
    _PAG_CMD = bytearray(4)              # 0x00 = siguen comandos
    _TX_PAG = tuple((b'\x40', _MV[p * 128:(p + 1) * 128])    # 0x40 =
                    for p in range(8))                       # pixeles
    _TX_RELOJ = tuple((b'\x40', _MV[p * 128 + _RX:(p + 1) * 128])
                      for p in range(4))
_errores_oled = 0


def _error_oled(e):
    """Un glitch de I2C no debe tumbar el sistema (ni llenar la consola)."""
    global _errores_oled
    _errores_oled += 1
    if _errores_oled == 1 or _errores_oled % 100 == 0:
        print("[OLED] error I2C #%d:" % _errores_oled, e)


def _enviar(p, datos, x0):
    """I2C: posiciona la SH1106 en la pagina p, columna x0 y manda los
    pixeles. +2 porque la SH1106 tiene 132 columnas y el panel de 128
    empieza en la 2. 2 transacciones por pagina (el driver usa 4)."""
    col = x0 + 2
    _PAG_CMD[1] = 0xB0 | p               # pagina
    _PAG_CMD[2] = col & 0x0F             # columna, parte baja
    _PAG_CMD[3] = 0x10 | (col >> 4)      # columna, parte alta
    i2c.writeto(_ADDR, _PAG_CMD)
    i2c.writevto(_ADDR, datos)           # 0x40 + pixeles, sin concatenar


def oled_paginas(p0, p1):
    """I2C: manda las paginas p0..p1 completas."""
    try:
        if _MV is None:
            oled.show()
            return
        for p in range(p0, p1 + 1):
            _enviar(p, _TX_PAG[p], 0)
    except OSError as e:
        _error_oled(e)


def oled_todo():
    """I2C: pantalla completa (solo al cambiar de pantalla)."""
    oled_paginas(0, 7)


def _enviar_reloj():
    """I2C: solo la ventana del reloj de arena (4 paginas x 30 columnas)."""
    try:
        if _MV is None:
            oled.show()
            return
        for p in range(4):
            _enviar(p, _TX_RELOJ[p], _RX)
    except OSError as e:
        _error_oled(e)

# ── Reloj de arena ───────────────────────────────────────────────────
# Geometria (30x30 en x98, y1):
#   tapas de 2 px arriba (y1-2) y abajo (y28-29), un poco mas anchas que
#   el vidrio; vidrio en X de 45 grados con el cuello en (112, 15).
#   A d renglones del cuello el vidrio mide 2d-1 por dentro: n renglones
#   de arena = n*n pixeles, por eso todo sale con enteros.


def _raiz(n):
    """Raiz cuadrada entera (solo se usa al armar la tabla)."""
    r = 0
    while (r + 1) * (r + 1) <= n:
        r += 1
    return r


def _tabla_arena():
    """Renglones de arena arriba/abajo para cada paso de la vuelta. Por
    el cuello pasa la misma arena cada instante, asi que lo que baja
    parejo es el AREA: arriba la superficie baja lento al principio
    (parte ancha) y rapido al final, abajo el monton sube igual. Se
    calcula una sola vez al arrancar (48 bytes)."""
    arriba, abajo = bytearray(_PASOS), bytearray(_PASOS)
    total = _LLENO * _LLENO
    for k in range(_PASOS):
        a = _raiz(total * (_PASOS - 1 - k) // (_PASOS - 1))
        arriba[k] = a
        abajo[k] = 12 - _raiz(144 - (total - a * a))
    return arriba, abajo


_ARRIBA, _ABAJO = _tabla_arena()
_VUELTA_MS = PERIODO_ARENA_MS + 2 * OLED_FRAME_MS    # vuelta + giro


def _dibujar_reloj(ahora):
    """Dibuja el reloj de arena en el buffer (no lo manda)."""
    _fb.fill_rect(_RX, 0, 30, 32, 0)
    _fb.line(_CX - 12, 3, _CX + 12, 27, 1)       # vidrio en X
    _fb.line(_CX + 12, 3, _CX - 12, 27, 1)
    f = ahora % _VUELTA_MS
    if f >= PERIODO_ARENA_MS:
        # GIRO: 2 cuadros de lado (tapas a los lados, la arena se va
        # hacia la izquierda) y la vuelta siguiente empieza llena arriba.
        _fb.fill_rect(_CX - 14, 2, 2, 27, 1)      # tapas a los lados
        _fb.fill_rect(_CX + 13, 2, 2, 27, 1)
        for d in range(13 - _ABAJO[_PASOS - 1], 13):
            _fb.vline(_CX - d, _CY - d + 1, 2 * d - 1, 1)
        return
    _fb.fill_rect(_CX - 14, 1, 29, 2, 1)         # tapa de arriba
    _fb.fill_rect(_CX - 14, 28, 29, 2, 1)        # tapa de abajo
    k = f * _PASOS // PERIODO_ARENA_MS
    a, h = _ARRIBA[k], _ABAJO[k]
    for d in range(1, a + 1):                     # arriba, desde el cuello
        _fb.hline(_CX - d + 1, _CY - d, 2 * d - 1, 1)
    if 1 < a < _LLENO:
        _fb.pixel(_CX, _CY - a, 0)               # se hunde al centro
    for d in range(13 - h, 13):                   # abajo, desde el fondo
        _fb.hline(_CX - d + 1, _CY + d, 2 * d - 1, 1)
    if a:                                         # todavia cae arena
        if h:
            _fb.hline(_CX - 1, _CY + 12 - h, 3, 1)   # montoncito
            fondo = _CY + 11 - h
        else:
            fondo = _CY + 12
        for y in range(_CY + 1, fondo + 1):       # chorro: granos que
            if (y - _cuadro) % 3 == 0:            # bajan 1 px por cuadro
                _fb.pixel(_CX, y, 1)

# ── Pantallas ────────────────────────────────────────────────────────

_M_PROCESO = const(1)    # plantilla de proceso (reloj + % + barra)
_M_CICLO   = const(2)    # ciclo (reloj + % + barra)
_M_SPLASH  = const(3)
_M_MENU    = const(4)
_M_BLOQUEO = const(5)
_M_FIN     = const(6)
_PUNTOS = ("", ".", "..", "...")

_modo = 0            # pantalla actual
_intervalo = 0       # ms entre cuadros (0 = pantalla fija, no anima)
_t_oled = 0
_cuadro = 0          # cuadros dibujados desde que entro la pantalla
_ult_seg = -1        # ultimo segundo dibujado en el renglon de %
_fase = None         # renglon de fase del ciclo dibujado
_dormida = False


def _centro(txt, y, c=1):
    _fb.text(txt, (OLED_W - 8 * len(txt)) // 2, y, c)


def _pantalla(modo, intervalo):
    """Empieza una pantalla nueva: borra y fija su animacion."""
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
    """Renglon de abajo: '45%' a la izquierda, 'mm:ss' que falta a la
    derecha y la barra (x0, y55, 128x8) con margen interior."""
    _fb.fill_rect(0, 46, 128, 18, 0)
    _fb.text("%d%%" % pct, 0, 46, 1)
    _fb.text(formatear_tiempo(seg), 88, 46, 1)
    _fb.rect(0, 55, 128, 8, 1)
    w = pct * 124 // 100
    if w > 0:
        _fb.fill_rect(2, 57, w, 4, 1)


def _titulo(txt, inv):
    """Titulo centrado en y8; inv=1 lo dibuja en negativo (parpadeo)."""
    _fb.fill_rect(0, 5, 128, 13, 0)
    if inv:
        ancho = 8 * len(txt) + 16
        _fb.fill_rect((OLED_W - ancho) // 2, 5, ancho, 13, 1)
    _centro(txt, 8, 0 if inv else 1)


def _partir(nombre):
    """Nombre en 2 renglones de max 12 caracteres, cortando en el ultimo
    espacio que quepa ('Ceramica /' + 'Utensilios')."""
    if len(nombre) <= 12:
        return nombre, ""
    i = nombre.rfind(" ", 0, 13)
    if i <= 0:
        return nombre[:12], nombre[12:24]
    return nombre[:i], nombre[i + 1:i + 13]


def oled_splash():
    """SPLASH: SUNNYRAIN / Sanitizado / linea / Esperando...
    Animacion: puntos de 'Esperando' y un destello que recorre la linea."""
    if oled is None:
        return
    _pantalla(_M_SPLASH, 200)
    _centro("SUNNYRAIN", 10)
    _centro("Sanitizado", 22)
    _fb.hline(0, 35, 128, 1)
    _fb.text("Esperando", 16, 42, 1)
    oled_todo()


def oled_menu():
    """MENU: 'Cargando menu' con puntos 4 cuadros de 120 ms (sin sleep: la
    Nextion se sigue leyendo) y luego el menu fijo."""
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
    """Plantilla de proceso (calentando, asegurando, validando,
    cargando, drenando y arranque): cabecera y linea, 2 renglones de
    accion, % + tiempo, barra y el reloj de arena girando."""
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
    """CICLO: material en 2 renglones, 'Metodo:', linea, fase, %
    + tiempo que falta y barra, con el reloj de arena. Si 'Metodo:xxx'
    pasa de 12 caracteres se tapa con el reloj: se pone solo el metodo."""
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
    """Renglon y36 del ciclo ('En proceso', 'Nebulizando',
    'Calentando UV', 'Enjuagando'). Solo se dibuja y se manda si
    cambio."""
    global _fase
    if oled is None or txt == _fase:
        return
    _fase = txt
    _fb.fill_rect(0, 36, 128, 8, 0)
    _fb.text(txt, 0, 36, 1)
    oled_paginas(4, 5)


def oled_bloqueo(l1, l2, alerta=True):
    """BLOQUEO (marco del final): titulo que
    parpadea en negativo cada 500 ms y el motivo en 2 renglones."""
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
    """FINAL: titulo y 2 renglones; las lineas crecen desde el centro.
    Tambien para cancelado, error, llenado fallido y corte de luz."""
    if oled is None:
        return
    _pantalla(_M_FIN, 40)
    _centro(titulo, 8)
    _centro(l1, 28)
    _centro(l2, 40)
    _centro("SUNNYRAIN", 56)
    oled_todo()


def oled_reposo():
    """Apaga el panel tras mucho tiempo en el splash (anti quemado). La
    siguiente pantalla lo vuelve a prender."""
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
    """I2C: siguiente cuadro de la pantalla actual. Se llama en cada
    vuelta del loop y sale de inmediato si todavia no toca cuadro.
    pct/seg solo se redibujan cuando cambia el segundo."""
    global _t_oled, _cuadro, _ult_seg, _intervalo
    if not _intervalo or time.ticks_diff(ahora, _t_oled) < _intervalo:
        return
    _t_oled = ahora
    _cuadro += 1
    m = _modo
    if m <= _M_CICLO:                          # PROCESO o CICLO
        _dibujar_reloj(ahora)
        _enviar_reloj()
        if seg != _ult_seg:
            _ult_seg = seg
            _info(pct, seg)
            oled_paginas(5, 7)
    elif m == _M_SPLASH:                       # destello + puntos
        _fb.fill_rect(0, 33, 128, 5, 0)
        _fb.hline(0, 35, 128, 1)
        _fb.fill_rect((_cuadro * 8) % 160 - 16, 34, 16, 3, 1)
        if _cuadro & 1:
            oled_paginas(4, 4)
        else:
            _fb.fill_rect(88, 42, 24, 8, 0)
            _fb.text(_PUNTOS[(_cuadro >> 1) & 3], 88, 42, 1)
            oled_paginas(4, 6)
    elif m == _M_MENU:                         # "Cargando menu..."
        if _cuadro < 4:
            _fb.fill_rect(104, 28, 24, 8, 0)
            _fb.text(_PUNTOS[_cuadro], 104, 28, 1)
            oled_paginas(3, 4)
        else:
            _intervalo = 0
            _menu_fijo()
    elif m == _M_BLOQUEO:                      # titulo parpadeando
        _titulo("BLOQUEO", _cuadro & 1)
        oled_paginas(0, 2)
    elif m == _M_FIN:                          # lineas que crecen
        w = _cuadro * 8
        _fb.hline(64 - w, 20, 2 * w, 1)
        _fb.hline(64 - w, 52, 2 * w, 1)
        oled_paginas(2, 2)
        oled_paginas(6, 6)
        if w >= 64:
            _intervalo = 0

# ═════════════════════════════════════════════════════════════════════
# PERSISTENCIA EN FLASH (sobrevivir apagones)
# Guarda un "bucket" 0..6 = multiplos de 5 min desde el ultimo uso de la
# RESISTENCIA (ciclo en el que la pistola de verdad trabajo). Al arrancar
# se usa como piso minimo del tiempo sin uso (no sabe cuanto duro el
# apagon, solo el ultimo multiplo de 5 que alcanzo a escribir).
# Ademas:
#   /sunnyrain_usos.txt   usos del tanque desde la ultima limpieza (M8)
#   /sunnyrain_purga.txt  "1" = quedo quimico de un M7 (purga pendiente)
#   /sunnyrain_activo.txt existe = habia bomba o pistola trabajando (si
#                         se va la luz, al arrancar se asegura la camara)
#   /sunnyrain_contadores.txt "completados,cancelados,fallas_llenado"
# Los archivos del firmware anterior se migran con migrar_flash().
# ═════════════════════════════════════════════════════════════════════

ARCHIVO_ESTADO      = "/sunnyrain_estado.txt"
ARCHIVO_USOS        = "/sunnyrain_usos.txt"
ARCHIVO_PURGA       = "/sunnyrain_purga.txt"
ARCHIVO_ACTIVO      = "/sunnyrain_activo.txt"
ARCHIVO_CONTADORES  = "/sunnyrain_contadores.txt"
ARCHIVO_COMUN       = "/sunnyrain_comun.txt"   # liquido del tanque comun
ARCHIVO_BOTES       = "/sunnyrain_botes.txt"   # usos de cada bote
# Nombres que usaba el firmware anterior
_ARCHIVOS_VIEJOS = (
    ("/parasol_estado.txt", ARCHIVO_ESTADO),
    ("/parasol_usos.txt", ARCHIVO_USOS),
    ("/parasol_purga.txt", ARCHIVO_PURGA),
    ("/parasol_activo.txt", ARCHIVO_ACTIVO),
    ("/parasol_contadores.txt", ARCHIVO_CONTADORES),
)


def migrar_flash():
    """FLASH: renombra los archivos del firmware anterior. Solo
    si existe el viejo y todavia no el nuevo; os.rename no copia datos,
    asi que no se pierde nada. Corre al arrancar antes de leer la flash;
    en los arranques siguientes ya no hace nada."""
    for viejo, nuevo in _ARCHIVOS_VIEJOS:
        try:
            os.stat(nuevo)
            continue                       # ya migrado
        except OSError:
            pass
        try:
            os.rename(viejo, nuevo)
            print("[FLASH] migrado", viejo, "->", nuevo)
        except OSError:
            pass                           # no habia archivo viejo


INTERVALO_BUCKET_MS = 5 * 60 * 1000
MAX_BUCKETS         = INTERVALO_RECALENTAR_LARGO_MS // INTERVALO_BUCKET_MS

control = {
    "ultima_interaccion_ms": None,
    "ultima_uv_ms": None,       # RAM: tras un apagado la lampara esta fria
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
    """Cada 10 s revisa si cambio el bucket; solo entonces escribe flash
    (maximo una escritura cada 5 min = no desgasta la flash)."""
    global _t_bucket
    if time.ticks_diff(ahora, _t_bucket) >= 10000:
        _t_bucket = ahora
        b = _bucket_actual()
        if b != _bucket_escrito:
            _escribir_bucket(b)


def marcar_interaccion():
    """Reinicia el reloj de 'resistencia sin uso'. Solo se llama si la
    pistola de verdad trabajo en el ciclo (resist_usada)."""
    control["ultima_interaccion_ms"] = time.ticks_ms()
    _escribir_bucket(0)


usos_sin_limpieza = 0         # se lee de flash en el arranque
_activo = False               # ya se escribio ARCHIVO_ACTIVO en esta corrida


def _leer_usos():
    try:
        with open(ARCHIVO_USOS) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 0


def set_usos(n):
    """FLASH: usos del tanque desde la ultima limpieza (solo si cambia)."""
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


purga_pendiente = False       # se lee de flash en el arranque


def _leer_purga():
    try:
        with open(ARCHIVO_PURGA) as f:
            return f.read().strip() == "1"
    except OSError:
        return False


def set_purga(v):
    """FLASH: purga pendiente despues de un M7 (solo si cambia)."""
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


comun_liq = None     # ultimo liquido que entro al tanque comun


def _leer_comun():
    """FLASH: liquido del tanque comun ("agua", "sales", "quim" o None si
    no hay registro)."""
    try:
        with open(ARCHIVO_COMUN) as f:
            v = f.read().strip()
        return v if v in TANQUES_UI else None
    except OSError:
        return None


def set_comun(v):
    """FLASH: registra el liquido que entra al tanque comun (solo si
    cambia). Se llama al encender una bomba."""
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


_BOTES = ("agua", "sales", "quim")                # orden en el archivo
bote_usos = {"agua": 0, "sales": 0, "quim": 0}   # se lee de flash


def _leer_botes():
    """FLASH: usos de cada bote desde la ultima revision ("a,s,q")."""
    try:
        with open(ARCHIVO_BOTES) as f:
            v = f.read().strip().split(",")
        for i in range(len(_BOTES)):
            bote_usos[_BOTES[i]] = int(v[i])
    except (OSError, ValueError, IndexError):
        pass


def set_bote(tanque, n):
    """FLASH: usos del bote 'tanque' (solo si cambia)."""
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
    """La bomba de 'tanque' lleno el comun: un uso mas de ese bote."""
    set_bote(tanque, bote_usos[tanque] + 1)


def guardar_contadores():
    """FLASH: ciclos completados, cancelados y llenados fallidos (al final
    de cada ciclo y antes de dormir)."""
    try:
        with open(ARCHIVO_CONTADORES, "w") as f:
            f.write("%d,%d,%d" % (control["ciclos_completados"],
                                  control["ciclos_cancelados"],
                                  control["fallas_llenado"]))
    except OSError as e:
        print("[FLASH]", e)


def leer_contadores():
    """FLASH: recupera los contadores al arrancar (acepta el formato viejo
    de 2 numeros)."""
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
    """FLASH: avisa que hay bomba o nebulizador trabajando (1 escritura por
    corrida). Guarda la clave del ciclo ("M7"...): si se va la luz, el
    arranque lo encuentra, asegura la camara y sabe si quedo quimico."""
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
    """Clave del ciclo que quedo a medias ("M4", ...) si hay
    ARCHIVO_ACTIVO de antes del arranque; None si no hubo corte."""
    try:
        with open(ARCHIVO_ACTIVO) as f:
            return f.read().strip() or "?"
    except OSError:
        return None


def borrar_activo():
    """FLASH: la camara ya quedo segura, borrar el aviso."""
    global _activo
    _activo = False
    try:
        os.remove(ARCHIVO_ACTIVO)
    except OSError:
        pass                               # no existia


def calcular_precalentamiento():
    """Tabla de precalentamiento segun tiempo sin uso:
    primer uso desde que se prendio -> fria (25 s) | >= 30 min -> enfriada
    (18 s) | >= 5 min -> tibia (6.75 s) | < 5 min -> caliente (0.5 s)."""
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
    """Prediccion del calentamiento de la lampara UV (s):
    primera carga despues de arrancar, o >= 10 min sin prender la UV
    -> UV_CALENTAMIENTO_S | si se uso hace poco sigue tibia -> 0.
    No se guarda en flash: si se apago la maquina, la lampara esta fria."""
    u = control["ultima_uv_ms"]
    if u is None:
        return UV_CALENTAMIENTO_S
    if time.ticks_diff(time.ticks_ms(), u) >= INTERVALO_UV_FRIA_MS:
        return UV_CALENTAMIENTO_S
    return 0


# ═════════════════════════════════════════════════════════════════════
# MAQUINA DE ESTADOS
# BOOT -> SPLASH -> MENU -> [VALIDANDO -> DOSIFICANDO -> PRECALENTANDO]
#      -> CICLO -> GUARDANDO [-> PURGA automatica si fue M7]
#      -> FINALIZADO (page3, espera el toque) -> SPLASH (abre el seguro)
# CANCEL / ERROR / FALLA (llenado fallido): ... -> GUARDANDO -> FINALIZADO
#   (page3, lblFin "Proceso cancelado" / "Detenido por error" /
#   "Llenado fallido") -> toque -> SPLASH.
# SEGURO DE PUERTA: abierto en SPLASH y MENU; se cierra al elegir un
#   ciclo y SOLO se abre en el SPLASH, despues del toque en page3.
# Sensores de los botes: solo visuales (checks de page4 y aviso en el
#   menu); no pausan ni bloquean nada.
# AVISO_BOTE: al final del ciclo, cada USOS_REVISAR_BOTE usos de un bote
#   -> page4 "Revisa bote" -> toque (cuenta a 0) -> page3.
# 3 usos sin limpieza + M4-M7: MENU -> AVISO_LIMPIEZA -> MENU (solo M8/UV)
# PURGA: automatica despues de cada M7 (antes de page3) y obligatoria
#   antes de sales/M8 si quedo pendiente.
# REPOSO: SPLASH, MENU o FINALIZADO sin tocar REPOSO_MS -> guarda en
#   flash; LEDs/OLED/Nextion OFF. Un toque despierta: en FINALIZADO
#   regresa a page3 (hace falta otro toque para abrir); si no, al SPLASH.
# LEDs: solo en el SPLASH (puerta abierta); OFF en el menu, los avisos,
#   el proceso, page3 y el reposo.
# Pagina Nextion por estado:
#   SPLASH=page0  MENU=page1  CICLO=page2  FINALIZADO=page3
#   BOOT, VALIDANDO, DOSIFICANDO, PRECALENTANDO, GUARDANDO, PURGA,
#   AVISO_LIMPIEZA, VERIFICAR, AVISO_BOTE=page4
# ═════════════════════════════════════════════════════════════════════

estado = "BOOT"
t0 = 0              # momento en que se entro al estado actual
dur = 0             # duracion objetivo del estado actual (ms)
sel = None          # clave del material seleccionado ("M1".."M8")
nom_corto = ""      # nombre corto del material (cabecera OLED)
limpieza = False    # True = la corrida actual es la limpieza manual (M8)
en_reposo = False   # ahorro de energia (LEDs/OLED/Nextion OFF)
guardado_motivo = None   # "FIN", "CANCEL", "ERROR", "FALLA" o "CORTE"
titulo_guardado = ""     # titulo de page4 durante el guardado
cab_guardado = ""        # cabecera OLED durante el guardado
_errores_seguidos = 0    # errores inesperados desde el ultimo splash
ciclo_restante = 0  # segundos que faltan del ciclo
t_seg = 0           # marca del ultimo segundo descontado
nebu_fin = None     # momento en que se apaga el spray dentro del ciclo
ciclo_total = 1     # segundos totales del ciclo (para el %)
ciclo_calent = 0    # segundos de calentamiento UV dentro del ciclo
drenar_pendiente = False   # al terminar la espera de GUARDANDO, drenar
drenando = False           # drenaje abierto en este momento
dren_usado = False         # el drenaje abrio en este proceso: la OLED final
                           # pide vaciarlo (abajo queda liquido)
nebu_act = nebulizador     # nebulizador del ciclo: pistola o NEBU_F
# Lo que DE VERDAD paso en esta corrida (decide el guardado):
uso_nebu = False     # hubo spray (pistola o NEBU_F)
uso_liquido = False  # se lleno el tanque comun -> drenar al final
spray_sales = None   # s de spray de sales que toca (SPRAY_SALES_S)
resist_usada = False # la pistola trabajo -> reinicia el reloj de
                     # precalentamiento al terminar
t_uv_on = None       # momento en que se prendio la lampara UV
en_purga = False     # corriendo una purga
purga_auto = False   # purga despues del M7 (al terminar va a page3)
purga_fase = 0       # 0 aviso, 1 llenado con agua, 2 NEBU_F, 3 drenaje
_corte_al_arrancar = False   # hubo corte: el BOOT termina en page3
_purgado = False     # recien purgado: no repetir la purga (sin desague)
_ver_fn = None       # VERIFICAR: etapa a la que sigue con el toque
_ver_tarde = False   # VERIFICAR: ya paso VERIFICAR_TOQUE_MS
_bombeo = False      # la bomba trabajo en este llenado (cuenta el bote)
_aviso_bote = None   # AVISO_BOTE: bote que se esta avisando

_ESPERA = ("SPLASH", "MENU", "FINALIZADO")
_PAGE4 = ("VALIDANDO", "DOSIFICANDO", "PRECALENTANDO",
          "GUARDANDO", "PURGA", "AVISO_LIMPIEZA", "VERIFICAR",
          "AVISO_BOTE")
_ACTIVOS = ("VALIDANDO", "DOSIFICANDO", "PRECALENTANDO", "CICLO",
            "PURGA", "VERIFICAR")
# Pantalla final: texto de lblFin (page3; None = el del HMI) y OLED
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
    en_reposo = False                    # cualquier etapa nueva = despierto
    print("[ESTADO]", nuevo)


def _transcurrido():
    return time.ticks_diff(time.ticks_ms(), t0)


def _restante_s():
    return max(0, (dur - _transcurrido() + 999) // 1000)


def _pct():
    return min(100, 100 * _transcurrido() // dur) if dur else 100


def comun_lleno():
    """Seguro del llenado: True si el sensor del comun (NIV_TC) ya marco
    lleno y SENSOR_COMUN_ACTIVO."""
    return SENSOR_COMUN_ACTIVO and comun_detecta()


def _llenado_tick(tanque):
    """Llenado del tanque comun POR TIEMPO desde el bote 'tanque'.
    0 = sigue | 1 = lleno (paso TIEMPO_LLENADO_MS o el seguro del comun
    marco lleno). En 1 ACCION bomba OFF. El sensor del bote no detiene
    nada (solo visual). Solo enteros: no crea nada."""
    if _transcurrido() >= TIEMPO_LLENADO_MS or comun_lleno():
        bombas[tanque].off()
        return 1
    return 0

# ── Etapas (cada una deja actuadores y pantallas en su lugar) ────────

def iniciar_splash():
    """ETAPA SPLASH (page0): todo apagado, espera 'W'. Es el UNICO lugar
    donde se abre el seguro de la puerta. El drenaje queda abierto (se
    cierra al pasar al menu)."""
    global limpieza, _errores_seguidos, en_reposo
    limpieza = False
    _errores_seguidos = 0
    en_reposo = False
    todo_off()
    leds_on()                              # ACCION LEDs: puerta abierta
    puerta_desbloquear()                   # ACCION seguro abierto
    servo_dren.ir("ABIERTO")               # ACCION drenaje abierto: saca
                                           # lo que gotee de las bombas
    ir_pagina(0)
    nextion_cmd("thsp=0")                  # UART: el postinit de page0
                                           # pone thsp=60 otra vez
    oled_splash()
    flush_uart()
    _entrar("SPLASH")
    gc.collect()        # momento tranquilo: limpiar memoria aqui y no
                        # a media rampa de servos


def entrar_reposo():
    """ETAPA REPOSO (dentro de SPLASH, MENU o FINALIZADO): ahorro de
    energia. FLASH guarda contadores y tiempo sin uso; ACCION LEDs OFF
    (siguen a la Nextion); I2C OLED OFF; UART Nextion sleep=1. El ESP32
    sigue despierto para leer el toque que la despierta. El seguro no se
    mueve."""
    global en_reposo
    en_reposo = True
    guardar_contadores()                   # FLASH: cuenta de ciclos
    _escribir_bucket(_bucket_actual())     # FLASH: tiempo sin uso
    leds_off()
    oled_reposo()
    nextion_dormir()
    print("[REPOSO] LEDs, OLED y Nextion apagados (%d completados, "
          "%d cancelados)" % (control["ciclos_completados"],
                              control["ciclos_cancelados"]))


def iniciar_menu():
    """ETAPA MENU (page1): espera 'M1'..'M8'. ACCION LEDs OFF. Si ya toca
    limpieza, UART cambia lblAviso (con 3 usos M4-M7 quedan bloqueados
    hasta el M8)."""
    leds_off()                             # ACCION LEDs: solo en el splash
    servo_dren.ir("CERRADO")               # ACCION drenaje cerrado
    ir_pagina(1)
    if purga_pendiente:                    # quedo cloro de un M7
        set_texto("lblAviso", "Se recomienda limpieza")
        set_num("lblAviso.pco", AMBAR)
    elif usos_sin_limpieza >= USOS_PARA_LIMPIEZA:
        set_texto("lblAviso", "Haz la Limpieza manual")
        set_num("lblAviso.pco", AMBAR)
    else:
        for k in _BOTES:                   # sensores: solo aviso visual
            if flotadores[k].estado is False:
                set_texto("lblAviso", "Bote vacio: " + TANQUES_UI[k][0])
                set_num("lblAviso.pco", AMBAR)
                break
    oled_menu()
    flush_uart()
    _entrar("MENU")
    gc.collect()


def seleccionar(clave):
    """Entrada desde el menu. ACCION seguro cerrado. UV va directo al
    ciclo; los liquidos (y la limpieza M8, que usa el bote de agua) pasan
    primero por VALIDANDO (page4)."""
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
        iniciar_aviso_limpieza()           # 3 usos: primero el M8
        return
    leds_off()                             # ACCION LEDs OFF: proceso
    puerta_bloquear()                      # ACCION seguro cerrado
    cambio = tanque is not None and comun_liq in ("sales", "quim") and \
        comun_liq != tanque               # otro liquido en el comun
    if not ya_purgado and (cambio or
                           (purga_pendiente and metodo in PURGA_ANTES_DE)):
        iniciar_purga()                    # cambio de liquido o cloro
        return
    if tanque is None:
        iniciar_ciclo()
        return
    ir_pagina(4)
    p4_cancelar(True)                      # UART: boton Cancelar visible
    p4("Validando", nombre, "", 0)
    set_num("tContador.pco", AMBAR)
    p4_checks()
    oled_proceso(nom_corto, "Validando", "niveles...")
    _entrar("VALIDANDO", max(TIEMPO_VALIDACION_MS,       # que el drenaje
                             servo_dren.recorrido_ms("CERRADO") + 300))


def iniciar_purga(auto=False):
    """ETAPA PURGA (page4, con Cancelar): agua por NEBU_F para sacar el
    cloro del tanque comun y del nebulizador en frio.
    auto=True : justo despues de un M7 (al terminar va a page3).
    auto=False: obligatoria antes de un ciclo si el comun tiene otro
                liquido (sales o cloro) o quedo pendiente (al terminar
                sigue el ciclo elegido).
    Fase 0: aviso. Las demas las hace purga_siguiente()."""
    global en_purga, purga_auto, purga_fase
    en_purga, purga_auto, purga_fase = True, auto, 0
    todo_off()
    leds_off()
    puerta_bloquear()
    servo_dren.ir("CERRADO")
    ir_pagina(4)
    p4_cancelar(True)                      # UART: boton Cancelar visible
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
    """Avanza la purga:
    1 ACCION BOM1 agua ON hasta que el tanque comun diga lleno
    2 ACCION BOM1 OFF + NEBU_F ON (frio) PURGA_NEBU_S
    3 ACCION NEBU_F OFF + drenaje abierto TIEMPO_DRENADO_MS
    fin: drenaje cerrado, quita la purga pendiente y sigue (page3 si fue
    automatica, el ciclo elegido si no)."""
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
        uso_liquido = True                 # drenar si cancelan
        _bombeo = False
        comun_rearmar()
        if SENSOR_COMUN_ACTIVO and comun_detecta():
            if comun_liq not in (None, "agua"):    # sin desague
                print("[LLENADO] comun lleno con %s, falta desague "
                      "(PENDIENTE)" % TANQUES_UI[comun_liq][0])
            entrar_verificar(purga_siguiente)   # ya decia lleno
            return
        set_comun("agua")                  # FLASH: agua en el comun
        bombas["agua"].on()                # ACCION BOM1 ON
        _bombeo = True
        marcar_activo()                    # FLASH: por si se va la luz
    elif purga_fase == 2:
        bombas["agua"].off()               # ACCION BOM1 OFF
        if _bombeo:
            _bombeo = False
            sumar_bote("agua")             # FLASH: uso del bote de agua
        nebu_f.on()                        # ACCION NEBU_F ON (frio)
        p4("Purga", "Purgando en frio con agua...", "", 0)
        oled_proceso("PURGA", "Purgando", "en frio...")
        _entrar("PURGA", PURGA_NEBU_S * 1000)
    elif purga_fase == 3:
        nebu_f.off()                       # ACCION NEBU_F OFF
        rampa = servo_dren.recorrido_ms("ABIERTO")
        servo_dren.ir("ABIERTO")           # ACCION drenaje abierto (rampa)
        dren_usado = True
        p4("Purga", "Drenando camara...", "", 0)
        oled_proceso("PURGA", "Drenando", "camara...")
        _entrar("PURGA", rampa + TIEMPO_DRENADO_MS)   # cuenta ya abierto
    else:
        servo_dren.ir("CERRADO")           # ACCION drenaje cerrado
        set_purga(False)                   # FLASH: tanque purgado
        en_purga = False
        if purga_auto:
            purga_auto = False
            finalizar()                    # page3 (motivo del M7)
        else:
            _purgado = True                # evita purgar otra vez
            seleccionar(sel)               # sigue el ciclo elegido


def iniciar_dosificacion():
    """ETAPA DOSIFICANDO (page4): ACCION drenaje cerrado + bomba del bote
    ON durante TIEMPO_LLENADO_MS (llenado por tiempo). Con
    SENSOR_COMUN_ACTIVO el sensor del comun corta antes y, si ya marcaba
    lleno antes de bombear, pasa a VERIFICAR (revision humana)."""
    global uso_liquido, _bombeo
    tanque = MATERIALES[sel][3]
    leds_off()
    servo_dren.ir("CERRADO")
    uso_liquido = True                     # drenar al final
    _bombeo = False
    comun_rearmar()
    if SENSOR_COMUN_ACTIVO and comun_detecta():
        if comun_liq in (None, tanque):
            print("[LLENADO] el tanque comun ya estaba lleno")
        else:                              # otro liquido y sin desague
            print("[LLENADO] comun lleno con %s, falta desague (PENDIENTE)"
                  % TANQUES_UI[comun_liq][0])
        entrar_verificar(_fin_dosificacion)   # ya decia lleno
        return
    set_comun(tanque)                      # FLASH: liquido del comun
    if tanque == "quim":
        set_purga(True)                    # FLASH: cloro desde que entra
    bombas[tanque].on()                    # ACCION bomba ON
    _bombeo = True
    marcar_activo()                        # FLASH: por si se va la luz
    set_num("tContador.pco", AMBAR)
    p4("Llenando tanque comun", "Bomba del bote de " + TANQUES_UI[tanque][0],
       "", 0)
    oled_proceso(nom_corto, "Llenando", "tanque comun")
    _entrar("DOSIFICANDO", TIEMPO_LLENADO_MS)


def _fin_dosificacion():
    """Tanque comun lleno: ACCION bomba OFF y sigue a precalentar o al
    ciclo. Si se cargo cloro (M7) queda la purga pendiente en flash.
    Si la bomba trabajo (aunque haya pasado por VERIFICAR), FLASH suma un
    uso a ese bote."""
    global _bombeo
    bombas[MATERIALES[sel][3]].off()
    if _bombeo:
        _bombeo = False
        sumar_bote(MATERIALES[sel][3])     # FLASH: uso del bote
    if MATERIALES[sel][1] == "QUIM":
        set_purga(True)                    # FLASH: cloro en el tanque
    iniciar_precalentamiento_o_ciclo()


def llenado_fallido():
    """VERIFICAR sin confirmar: el toque llego despues de
    VERIFICAR_TOQUE_MS (la bomba ya esta OFF). FLASH cuenta la falla y
    hace el guardado seguro -> page3 'Llenado fallido'. No se aplica
    nada."""
    control["fallas_llenado"] += 1
    guardar_contadores()
    print("[LLENADO] FALLA: el tanque comun no se lleno (revisa bomba, "
          "manguera o sensor NIV_TC)")
    iniciar_guardado("FALLA")


def entrar_verificar(continuar):
    """ETAPA VERIFICAR (page4, con Cancelar), solo con SENSOR_COMUN_ACTIVO:
    el comun ya decia 'lleno' antes de bombear (sensor trabado o sin
    drenar). ACCION todo apagado y espera, sin limite, a que una persona
    revise el tanque comun. Toque antes de VERIFICAR_TOQUE_MS = sigue con
    'continuar' sin bombear; toque despues = llenado_fallido. Decide la
    persona aunque el sensor cambie."""
    global _ver_fn, _ver_tarde
    _ver_fn, _ver_tarde = continuar, False
    todo_off()                             # ACCION bomba OFF
    ir_pagina(4)
    p4_cancelar(True)                      # UART: boton Cancelar visible
    print("[LLENADO] el comun ya decia lleno sin bombear: revision")
    p4("Revisa tanque comun", "Ya marcaba lleno. Toca para continuar",
       "!", 0)
    set_num("tContador.pco", AMBAR)
    oled_bloqueo("Revisa comun", "toca p/ seguir", alerta=False)
    p4_checks()
    _entrar("VERIFICAR")


def verificar_toque():
    """Toque en VERIFICAR: antes de VERIFICAR_TOQUE_MS la persona confirma
    el tanque comun y sigue sin bombear; despues cancela."""
    global _ver_fn
    if _transcurrido() >= VERIFICAR_TOQUE_MS:
        llenado_fallido()
        return
    print("[LLENADO] tanque comun confirmado por la persona")
    fn, _ver_fn = _ver_fn, None
    fn()


def verificar_tarde():
    """VERIFICAR: al pasar VERIFICAR_TOQUE_MS sin toque avisa que el
    siguiente toque cancela."""
    global _ver_tarde
    if not _ver_tarde and _transcurrido() >= VERIFICAR_TOQUE_MS:
        _ver_tarde = True
        p4("Revisa tanque comun", "Paso 1 min. Toca para cancelar", "!", 0)
        set_num("tContador.pco", ROJO)
        oled_bloqueo("Revisa comun", "toca p/ cancelar")


def iniciar_precalentamiento_o_ciclo():
    """ETAPA PRECALENTANDO (page4): ACCION pistola ON segun la tabla de
    precalentamiento. Si no hace falta (o es NEBU_F), salta al ciclo."""
    global uso_nebu, spray_sales
    metodo, nebu_s = MATERIALES[sel][1], MATERIALES[sel][4]
    precal = calcular_precalentamiento() \
        if nebu_s and metodo != "QUIM" else 0      # el frio no calienta
    spray_sales = SPRAY_SALES_S.get(precal) if metodo == "SALES" else None
    if precal:
        nebulizador.on()
        uso_nebu = True
        marcar_activo()                    # FLASH: por si se va la luz
        p4("Precalentando", "Calentando resistencia...", "", 0)
        oled_proceso(nom_corto, "Calentando", "resistencia...")
        _entrar("PRECALENTANDO", precal)
        p4_checks()                     # resistencia: FRIA mientras calienta
    else:
        iniciar_ciclo()


def _fase_ciclo():
    """Texto de la fase del ciclo para la OLED (constantes: no crea nada)."""
    if nebu_fin is not None:
        return "Enjuagando" if limpieza else "Aplicando"
    if MATERIALES[sel][1] != "UV":
        return "Actuando"                  # contacto despues del spray
    if t_uv_on is None:
        return "Abriendo foco"             # el eje aun no llega a listo
    if ciclo_total - ciclo_restante < ciclo_calent:
        return "Calentando UV"
    return "En proceso"                    # UV encendida (sin prometer resultado)


def iniciar_ciclo():
    """ETAPA CICLO (page2), seguro cerrado:
    UV       -> ACCION eje a listo (69); al llegar, rele UV ON
                (exposicion + calentamiento solo si es la primera carga).
    SALES    -> ACCION pistola ON spray_sales (1.2 o 1.5 s segun la
                pistola; spray directo).
    QUIM     -> ACCION NEBU_F ON nebu_s (cloro en frio).
    LIMPIEZA -> ACCION pistola ON nebu_s con agua (enjuague).
    En liquidos con contacto el ciclo dura ciclo_s (spray + contacto con
    todo apagado); sin contacto dura lo mismo que el spray. Los usos
    (M4-M7) se cuentan aqui, al empezar el spray."""
    global ciclo_restante, t_seg, nebu_fin, ciclo_total, ciclo_calent
    global t_uv_on, uso_nebu, resist_usada, nebu_act
    nombre, metodo, ciclo_s, _, nebu_s, contacto = MATERIALES[sel]
    if metodo == "SALES" and spray_sales:  # segun como estaba la pistola
        nebu_s = spray_sales
    if metodo != "UV":                     # nunca corta el spray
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
        eje_uv.ir_a(ANGULO_ACTIVADO)          # ACCION foco a listo; la UV se
                                           # prende al llegar (tick_estado)
        t_uv_on = None
    elif nebu_s:
        if metodo == "QUIM":
            nebu_act = nebu_f              # ACCION NEBU_F ON (frio)
        else:
            nebu_act = nebulizador         # ACCION pistola ON
            resist_usada = True            # ya caliente (precalento o
                                           # se uso hace poco)
        nebu_act.on()
        uso_nebu = True
        marcar_activo()                    # FLASH: por si se va la luz
        nebu_fin = time.ticks_add(t_seg, int(nebu_s * 1000))
        if metodo in ("SALES", "QUIM"):
            set_usos(usos_sin_limpieza + 1)    # FLASH: uso del tanque
    mat_txt, metodo_txt = TEXTOS_P2[sel]
    ir_pagina(2)
    set_texto("lblMaterial", mat_txt)
    set_texto("lblMetodo", metodo_txt)
    set_texto("lblTiempo", formatear_tiempo(ciclo_restante))
    if _P2_ICONO_PIC is not None:           # UART: icono del ciclo
        set_num(_P2_ICONO_PIC, P2_ICONO_BASE + int(sel[1:]))
    oled_ciclo(nombre, metodo_txt)
    oled_fase(_fase_ciclo())
    _entrar("CICLO")


def iniciar_guardado(motivo):
    """ETAPA GUARDANDO (page4): ACCION todo OFF, el seguro SIGUE CERRADO y
    el boton Cancelar oculto. motivo = 'FIN', 'CANCEL', 'ERROR' o 'FALLA'.
    UV      -> foco a guardado (-39); termina con el foco asentado
               (recorrido + TIEMPO_ASENTAR_EJE_MS).
    liquido -> TIEMPO_APAGADO_MS (spray directo: no hay niebla que
               esperar).
    Si se lleno el tanque comun, despues drenaje TIEMPO_DRENADO_MS; luego
    purga automatica si fue M7, y page3."""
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
    p4_cancelar(False)                     # UART: el guardado no se salta
    if metodo == "UV":
        # La lampara queda tibia solo si ya estaba tibia al empezar o si
        # alcanzo a prenderse el tiempo de calentamiento completo.
        ahora = time.ticks_ms()
        if t_uv_on is not None and (
                ciclo_calent == 0 or time.ticks_diff(ahora, t_uv_on)
                >= UV_CALENTAMIENTO_S * 1000):
            control["ultima_uv_ms"] = ahora
        p4(tit, "Guardando foco UV...", "", 0)
        oled_proceso(cab, "Guardando", "foco UV...")
        espera = 0                         # espera al foco asentado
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
    """ACCION drenaje abierto (2a parte del guardado): rampa lenta y,
    ya abierto, TIEMPO_DRENADO_MS drenando la camara."""
    global drenar_pendiente, drenando, dren_usado
    drenar_pendiente = False
    drenando = dren_usado = True
    rampa = servo_dren.recorrido_ms("ABIERTO")
    servo_dren.ir("ABIERTO")               # ACCION drenaje abierto (rampa)
    p4(titulo_guardado, "Drenando camara...", "", 0)
    oled_proceso(cab_guardado, "Drenando", "camara...")
    _entrar("GUARDANDO", rampa + TIEMPO_DRENADO_MS)   # cuenta ya abierto


def _fin_guardado():
    """ACCION drenaje cerrado (si estaba abierto). Si fue un M7 con cloro
    en el tanque: purga automatica; si no, page3."""
    global drenando
    if drenando:
        servo_dren.ir("CERRADO")
        drenando = False
    if purga_pendiente and not en_purga and sel and \
            MATERIALES[sel][1] == "QUIM" and \
            guardado_motivo in ("FIN", "CANCEL"):
        iniciar_purga(auto=True)           # el cloro no se queda
    else:
        finalizar()


def finalizar():
    """Cierre del proceso: FLASH contadores y reloj de precalentamiento
    (solo si la pistola de verdad trabajo) y page3. El seguro SIGUE
    CERRADO: se abre en el splash, despues del toque."""
    if resist_usada:
        marcar_interaccion()
    borrar_activo()                        # FLASH: camara ya segura
    if guardado_motivo == "FIN":
        if limpieza:
            set_usos(0)                    # FLASH: tanque enjuagado
            set_purga(False)
        control["ciclos_completados"] += 1
    elif guardado_motivo in ("CANCEL", "ERROR"):
        control["ciclos_cancelados"] += 1  # FALLA ya se conto aparte
    guardar_contadores()                   # FLASH
    final_con_aviso()                      # AVISO_BOTE o page3


def final_con_aviso():
    """Antes de page3: si un bote ya lleva USOS_REVISAR_BOTE usos, ETAPA
    AVISO_BOTE (page4, sin Cancelar) pide revisarlo y espera el toque, sin
    limite (no bloquea ciclos). Si no, page3."""
    global _aviso_bote
    for k in _BOTES:
        if bote_usos[k] >= USOS_REVISAR_BOTE:
            _aviso_bote = k
            nom = TANQUES_UI[k][0]
            ir_pagina(4)
            p4_cancelar(False)             # UART: sin boton Cancelar
            p4("Revisa bote: " + nom,
               "Lleva %d usos. Toca para continuar" % bote_usos[k], "!", 0)
            set_num("tContador.pco", AMBAR)
            oled_bloqueo("Revisa bote", nom, alerta=False)
            p4_checks()
            _entrar("AVISO_BOTE")
            return
    mostrar_final()


def aviso_bote_ok():
    """Toque en AVISO_BOTE: la persona reviso o relleno el bote; la cuenta
    vuelve a 0. Sigue con otro bote pendiente o con page3."""
    set_bote(_aviso_bote, 0)               # FLASH
    final_con_aviso()


def mostrar_final():
    """ETAPA FINALIZADO (page3): UART texto de lblFin segun el motivo;
    ACCION LEDs OFF; espera el toque ('W') para ir al splash, que abre el
    seguro. Tambien al despertar del reposo en esta pantalla."""
    leds_off()
    ir_pagina(3)
    txt = _TEXTO_FIN.get(guardado_motivo)
    if txt:
        set_texto("lblFin", txt)
    if guardado_motivo == "FIN" and limpieza:
        t, l1, l2 = "COMPLETADO", "Limpieza", "terminada"
    else:
        t, l1, l2 = _OLED_FIN.get(guardado_motivo, _OLED_FIN["FIN"])
    if dren_usado:                         # abajo queda liquido: vaciarlo
        l1, l2 = "Vacia el", "drenaje"
    oled_completado(t, l1, l2)
    flush_uart()
    _entrar("FINALIZADO")
    gc.collect()


def iniciar_aviso_limpieza():
    """ETAPA AVISO_LIMPIEZA (page4, sin boton): ya van USOS_PARA_LIMPIEZA
    ciclos sin limpieza y se eligio M4-M7. No se carga nada y el seguro
    sigue abierto. TIEMPO_AVISO_LIMPIEZA_MS y regresa al menu: solo pasan
    el M8 (Limpieza manual) y los UV."""
    leds_off()                             # ACCION LEDs: solo en el splash
    ir_pagina(4)
    p4_cancelar(False)                     # UART: aviso corto, sin boton
    p4("Limpieza requerida", "Haz la Limpieza manual (M8) para continuar",
       "!", 100)
    set_num("tContador.pco", AMBAR)
    oled_bloqueo("Limpieza", "requerida")
    _entrar("AVISO_LIMPIEZA", TIEMPO_AVISO_LIMPIEZA_MS)
    p4_checks()


def secuencia_segura(titulo, detalle, cab):
    """ACCION BLOQUEANTE (error repetido o recuperar un corte de luz):
    todo OFF, seguro cerrado, foco a guardado y drenaje abierto
    TIEMPO_DRENADO_MS (despues de la rampa). No lee la Nextion (no se
    puede cancelar)."""
    global dren_usado
    todo_off()
    leds_off()
    puerta_bloquear()
    eje_uv.ir_a(ANGULO_GUARDADO)
    rampa = servo_dren.recorrido_ms("ABIERTO")
    servo_dren.ir("ABIERTO")               # ACCION drenaje abierto (rampa)
    dren_usado = True
    ir_pagina(4)
    p4_cancelar(False)
    set_num("tContador.pco", AMBAR)
    p4(titulo, detalle, "", 0)
    oled_proceso(cab, "Drenando", "camara...")
    ms = rampa + TIEMPO_DRENADO_MS        # cuenta ya abierto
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
    servo_dren.ir("CERRADO")               # ACCION drenaje cerrado


def _salir_boot():
    """Fin del BOOT: page3 si hubo corte (el seguro se abre hasta el
    toque) o splash."""
    global guardado_motivo
    if _corte_al_arrancar:
        guardado_motivo = "CORTE"
        mostrar_final()
    else:
        iniciar_splash()

# ── Lo que pasa en cada vuelta del loop segun el estado ──────────────

def tick_estado(ahora, cmds):
    global ciclo_restante, t_seg, nebu_fin
    global resist_usada, t_uv_on

    # Pantallas de espera (splash, menu, final): toques y reposo
    if estado in _ESPERA:
        if en_reposo:                          # dormida: cualquier toque
            if cmds:                           # (0x87 o un boton) la
                if estado == "FINALIZADO":     # despierta
                    mostrar_final()            # otra vez page3: hace
                else:                          # falta otro toque
                    iniciar_splash()
            return
        if REPOSO_MS and _transcurrido() >= REPOSO_MS:
            entrar_reposo()                    # sin tocar REPOSO_MS
            return
        if estado == "SPLASH":
            if "W" in cmds:
                iniciar_menu()
                return
        elif estado == "FINALIZADO":           # sin tiempo: espera el toque
            if "W" in cmds:
                iniciar_splash()               # abre el seguro
                return
        else:
            for c in cmds:
                if c in MATERIALES:
                    seleccionar(c)
                    return
        oled_tick(ahora)
        return

    # CANCEL desde cualquier etapa activa -> guardado seguro
    if "CANCEL" in cmds and estado in _ACTIVOS:
        iniciar_guardado("CANCEL")
        return

    if estado == "VALIDANDO":
        p = _pct()
        set_progreso(p)
        oled_tick(ahora, p, _restante_s())
        if _transcurrido() >= dur:
            tanque = MATERIALES[sel][3]
            if not flotadores[tanque].ok():    # sensor: solo visual
                print("[NIVEL] el sensor de %s marca vacio (solo aviso)" %
                      TANQUES_UI[tanque][0])
            iniciar_dosificacion()

    elif estado == "DOSIFICANDO":
        p = _pct()
        set_progreso(p)
        oled_tick(ahora, p, _restante_s())
        r = _llenado_tick(MATERIALES[sel][3])
        if r == 1:
            _fin_dosificacion()                # tanque comun lleno

    elif estado == "PRECALENTANDO":
        p, s = _pct(), _restante_s()
        set_segundos("tContador", s)
        set_progreso(p)
        oled_tick(ahora, p, s)
        if _transcurrido() >= dur:
            iniciar_ciclo()

    elif estado == "CICLO":
        if t_uv_on is None and MATERIALES[sel][1] == "UV":    # primero el foco a listo
            if not eje_uv.asentado:        # llego a 69 + 0.5 s
                return
            rele_uv.on()                       # ACCION UV ON con el foco en posicion
            t_uv_on = t_seg = ahora         # la cuenta empieza con la UV ON
            print("[CICLO] foco en posicion, UV ON")
            oled_fase(_fase_ciclo())
        if nebu_fin is not None and time.ticks_diff(ahora, nebu_fin) >= 0:
            nebu_act.off()                     # ACCION spray OFF
            nebu_fin = None
            if resist_usada:                   # FLASH: pistola recien
                resist_usada = False           # usada (precalentamiento)
                marcar_interaccion()
            if ciclo_restante > 1:             # sigue el contacto
                print("[CICLO] spray terminado, actuando %d s" %
                      (ciclo_restante - 1))
            else:
                print("[CICLO] spray terminado")
            oled_fase(_fase_ciclo())
        if time.ticks_diff(ahora, t_seg) >= 1000:
            t_seg = time.ticks_add(t_seg, 1000)    # sin deriva acumulada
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
                _abrir_drenaje()               # ACCION abrir drenaje
            else:
                _fin_guardado()                # ACCION cerrar drenaje

    elif estado == "PURGA":
        p, s = _pct(), _restante_s()
        set_segundos("tContador", s)
        set_progreso(p)
        oled_tick(ahora, p, s)
        if purga_fase == 1:
            r = _llenado_tick("agua")
            if r == 1:
                purga_siguiente()              # comun lleno de agua
        elif _transcurrido() >= dur:
            purga_siguiente()

    elif estado == "AVISO_LIMPIEZA":           # sin Cancelar: solo espera
        oled_tick(ahora)
        if _transcurrido() >= dur:
            iniciar_menu()                     # sigue bloqueado hasta el M8

    elif estado == "VERIFICAR":                # espera a la persona
        oled_tick(ahora)
        if "W" in cmds:
            verificar_toque()                  # sigue o (pasado 1 min) cancela
        else:
            verificar_tarde()

    elif estado == "AVISO_BOTE":               # espera el toque, sin limite
        oled_tick(ahora)
        if "W" in cmds:
            aviso_bote_ok()                    # cuenta a 0 -> page3

# ═════════════════════════════════════════════════════════════════════
# ARRANQUE (BOOT, page4 "Inicializando")
# ═════════════════════════════════════════════════════════════════════

print("=== Camara de Sanitizado SUNNYRAIN v1.2 ===")
todo_off()
puerta_bloquear()
servo_dren.ir("CERRADO")         # ACCION drenaje cerrado desde el inicio
migrar_flash()                   # FLASH: nombres anteriores -> SUNNYRAIN

# Arranque: el ESP32 no tiene reloj con bateria y no sabe cuanto estuvo
# apagado. FLASH /sunnyrain_estado.txt dice cuanto llevaba la pistola sin
# uso al apagarse (en pasos de 5 min). Si se habia usado hace < 30 min se
# toma como TIBIA: tomarla como fria con la pistola aun caliente la haria
# escupir mucho antes del spray (desborde). Si no, fria.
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
comun_liq = _leer_comun()        # FLASH: liquido del tanque comun
_leer_botes()                    # FLASH: usos de cada bote
print("[FLASH] botes (usos): agua %d, sales %d, quim %d" %
      (bote_usos["agua"], bote_usos["sales"], bote_usos["quim"]))
print("[FLASH] tanque comun: %s" %
      (TANQUES_UI[comun_liq][0] if comun_liq else "sin registro"))
if purga_pendiente:
    print("[FLASH] purga pendiente (quedo cloro de un M7)")
print("[FLASH] usos sin limpieza: %d de %d" %
      (usos_sin_limpieza, USOS_PARA_LIMPIEZA))

nextion_iniciar()

# Corte de luz o RESET a medio ciclo: asegurar la camara antes de todo;
# al terminar el BOOT se muestra page3 y el seguro espera el toque.
_corte = hubo_corte()
if _corte is not None:
    print("[FLASH] ciclo interrumpido (corte de luz o RESET):", _corte)
    if _corte in MATERIALES and MATERIALES[_corte][1] == "QUIM":
        set_purga(True)          # el M7 alcanzo a cargar cloro
    try:
        secuencia_segura("Recuperando",
                         "Ciclo interrumpido, drenando camara...",
                         "SUNNYRAIN")
        borrar_activo()
    except Exception as e:
        todo_off()
        print("[ERROR] al recuperar el corte:", e)
    _corte_al_arrancar = True

leds_off()                       # ACCION LEDs: solo en el splash
ir_pagina(4)
p4_cancelar(False)               # UART: el arranque no se cancela
set_num("tContador.pco", AMBAR)

# Homing en dos pasos: base (0) TIEMPO_HOMING_BASE_MS y luego guardado
# (-39), para no forzar el foco desde una posicion desconocida de golpe.
_entrar("BOOT", TIEMPO_BOOT_MIN_MS)
eje_uv.ir_a(ANGULO_BASE)
_homing_guardado = False
p4("Inicializando", "Preparando sistema...", "", 0)
p4_checks()
oled_proceso("SUNNYRAIN", "Iniciando", "sistema...")
gc.collect()                     # libera lo que uso compilar el programa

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

# ═════════════════════════════════════════════════════════════════════
# LOOP PRINCIPAL (~100 vueltas por segundo, nada bloquea)
# ═════════════════════════════════════════════════════════════════════

while True:
    try:
        ahora = time.ticks_ms()
        cmds = leer_comandos()                 # UART: toques de la Nextion
        tick_servos(ahora)                     # ACCION: rampa / soltar servos
        if tick_flotadores(ahora) and estado in _PAGE4:
            p4_checks()                        # UART: nivel cambio
        tick_persistencia(ahora)               # FLASH: tiempo sin uso
        tick_estado(ahora, cmds)               # logica de la etapa actual
        time.sleep_ms(10)
    except KeyboardInterrupt:                  # Stop / Ctrl+C en Thonny
        todo_off()
        leds_off()
        print("[STOP] Detenido desde Thonny, actuadores apagados")
        raise
    except Exception as e:                     # cualquier error: paro
        todo_off()
        leds_off()
        _errores_seguidos += 1
        print("[ERROR #%d en %s]" % (_errores_seguidos, estado), e)
        if TERMINAL and hasattr(sys, "print_exception"):
            sys.print_exception(e)             # linea exacta en Thonny
        try:
            _activo_err = estado in _ACTIVOS
            if _activo_err and _errores_seguidos < 2:
                # Primer error a medio ciclo: guardado seguro normal. Se
                # asume lo peor (hubo spray y liquido), salvo en UV.
                if sel and MATERIALES[sel][1] != "UV":
                    uso_nebu = uso_liquido = True
                iniciar_guardado("ERROR")
            elif _activo_err or estado == "GUARDANDO":
                # Fallo otra vez (o fallo el guardado): secuencia fija
                # bloqueante y page3 (el seguro sigue cerrado).
                secuencia_segura("Error", "Asegurando camara...", "ERROR")
                guardado_motivo = "ERROR"
                finalizar()
            elif estado == "FINALIZADO":       # el seguro sigue cerrado
                mostrar_final()
            else:                              # SPLASH/MENU
                eje_uv.ir_a(ANGULO_GUARDADO)
                servo_dren.ir("CERRADO")
                time.sleep_ms(500)
                iniciar_splash()
        except Exception as e2:
            todo_off()                         # el seguro queda como
            print("[ERROR] al recuperar:", e2) # estaba (cerrado = seguro)
