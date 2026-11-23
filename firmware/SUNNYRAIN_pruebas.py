"""
Camara de Sanitizado SUNNYRAIN
ESP32-S3-DevKitC-1 (N8R8) + Nextion NX4832K035 + OLED SH1106 1.3"
MicroPython SUNNYRAIN v1.1

SUNNYRAIN v1.x es la continuacion del firmware del prototipo (antes
"Parasol", v7.1 a v8.8). Archivos:
  SUNNYRAIN.py          produccion (se copia a la flash como main.py)
  SUNNYRAIN_pruebas.py  MODO_PRUEBAS = True + FLOTADORES_FORZAR_OK = True
                        + PASO A PASO por consola (Enter / a / m,
                        reporte de pines; con Nextion)
Base: v7.1 (maquina de estados, persistencia, OLED) + script de pruebas
1 a 1 (pines reales de servos/bomba/nebulizador) + flotadores de nivel.

RESUMEN DE CAMBIOS
  v1.1
  - Sensores mecanicos de nivel (J8, pull-down de 1 kOhm):
      botes de 300 ml NIV_T1/T2/T3 (GPIO40/41/42): abierto = hay,
        cerrado = vacio (cae el contrapeso);
      tanque comun NIV_TC (GPIO12): cerrado = lleno, abierto = vacio.
    Solo dicen si hay o no hay liquido (no revisan el cable).
  - LLENADO POR SENSOR: la bomba del bote trabaja hasta que el tanque
    comun dice "lleno". Se quitan la carga en mililitros, el caudal y el
    cebado (ya no importa si la manguera tenia liquido).
  - LLENADO FALLIDO: si el comun no se llena en TIEMPO_MAX_LLENADO_MS, la
    bomba se apaga, guardado seguro y page3 "Llenado fallido". Se cuenta
    en flash (tercer contador).
  - PAUSA por bote vacio: a media carga (o en la purga) la bomba se apaga
    y entra al pivote con el seguro cerrado; al rellenar regresa a la
    misma etapa (_reanudar, RAM). Sin rellenar en BLOQUEO_TIMEOUT_MS se
    cancela.
  - SPRAY DIRECTO: los ciclos de liquido terminan al acabar el spray (sin
    tiempo de contacto con la puerta cerrada ni espera de niebla). Sales
    35 s, M7 cloro 20 s (NEBU_F), M8 30 s. Guardado: TIEMPO_APAGADO_MS y
    drenaje TIEMPO_DRENADO_MS.
  - PURGA AUTOMATICA despues de cada M7 (cloro): agua hasta "lleno",
    NEBU_F PURGA_NEBU_S y drenaje, antes de page3. La purga obligatoria
    antes de sales/M8 queda de respaldo. Los usos se cuentan al empezar
    el spray (M4-M7).
  - SEGURO DE PUERTA: se cierra al elegir un ciclo y SOLO se abre en el
    splash, despues del toque en page3. Cancelar, error, llenado fallido
    o corte de luz tambien terminan en page3 (lblFin cambia de texto) y
    esperan el toque. Si la pantalla se duerme en page3, al despertar
    regresa a page3. Se quita la etapa AVISO_CANCEL.
  - Nextion fija a 9600 (se quita la opcion de 115200). Se quitan
    opciones y restos sin uso (DRENAR_DURANTE_ESPERA, espera de niebla,
    aviso 'DONE', TODOs resueltos).
  v1.0 (SUNNYRAIN)
  - Parte de la v8.8 del repositorio (23/10/26): bloqueo de M4-M7 con 3
    usos sin limpieza, "Completado" -> splash, servos MG90S sin pulso
    hasta la 1a orden, arranque con resistencia fria, thsp=0 en cada
    splash. Mismo comportamiento que esa v8.8: no cambian pines,
    tiempos, ciclos M1-M8, maquina de estados ni comandos de la Nextion.
  - Nombre del proyecto: SUNNYRAIN (ya no "Parasol Corporation"). OLED:
    splash "SUNNYRAIN / Sanitizado", menu y cabeceras "SUNNYRAIN", pie
    "SUNNYRAIN". Consola: "=== Camara de Sanitizado SUNNYRAIN v1.0 ===".
  - Archivos de flash renombrados a /sunnyrain_*.txt. migrar_flash()
    renombra una sola vez los /parasol_*.txt del prototipo al arrancar,
    asi no se pierden contadores, usos, purga pendiente ni el aviso de
    ciclo interrumpido.
  - Comentarios corregidos (sin cambio de codigo): bombas de 5 V, Nextion
    a 9600 (115200 queda como opcion) y que SUNNYRAIN_pruebas.py tambien
    trae el paso a paso.

HISTORIAL DEL PROTOTIPO (firmware "Parasol")
  v8.8
  - MODO_PRUEBAS: el MISMO firmware con tiempos de ciclo cortos (30 s,
    45 s y 1 min, tabla TIEMPOS_PRUEBA). SUNNYRAIN_pruebas.py es este
    mismo archivo con MODO_PRUEBAS = True y, ademas, el modo PASO A PASO
    por consola y el reporte de pines (~150 lineas mas, solo pruebas).
  - M7 nebulizacion en frio con NEBU_F: BOM3 llena el tanque intermedio
    (igual que antes), NEBU_F inyecta 2 min y se apaga, la camara se
    queda cerrada 8 min (10 min en total) y al terminar abre el
    desague. En pruebas: 1 min en total (12 s de inyeccion). No usa
    precalentamiento ni cuenta como uso de la resistencia.
  - Reposo desde splash, menu o fin (no solo splash). Los LEDs siguen a
    la Nextion: si ella se duerme, ellos se apagan; al despertar, todo
    regresa al splash con los LEDs prendidos.
  - Antes de dormir se guardan en flash los contadores de ciclos
    (completados / cancelados) y el tiempo desde el ultimo uso (para
    decidir si precalentar). Los contadores tambien se guardan al final
    de cada ciclo y se recuperan al arrancar.
  - "Completado" (page3) espera SIEMPRE el toque del usuario (abre la
    puerta, saca sus cosas y toca): LEDs apagados mientras; al tocar se
    prenden y regresa al splash (page0). El
    aviso de "Cancelado" tambien deja los LEDs apagados hasta el menu.
  - El firmware manda thsp=0 al arrancar: la Nextion ya no se duerme
    sola (el HMI traia thsp=60 en page0). El reposo lo maneja el ESP con
    REPOSO_MS = 60 s, igual que el HMI, y apaga pantalla, LEDs y OLED
    juntos.
  - Cancelar regresa al MENU (antes al splash): aviso "Cancelado" y
    luego menu; tambien desde el bloqueo de un bote.
  - Sin sensor de puerta: la seguridad la da el servo del seguro. El
    renglon "Puerta" de page4 muestra lo que se le mando al servo:
    "OK" (bloqueada, verde) o "LIBRE" (ambar).
  - Paro de emergencia = boton RESET del ESP32: al resetear, los 4N25
    se apagan (todo OFF); al arrancar, si habia un ciclo activo, se
    asegura la camara como en un corte de luz.
  - NEBU_F en GPIO15 -> opto nuevo (4N25 + 180 ohm, igual que CH1-CH12).
  - Se QUITA el bloqueo "vaso con quimico" de la v8.6: los ciclos de
    sales ya no piden nada despues de un M7. En su lugar, contador de
    usos: cada ciclo M4-M7 que nebulizo (terminado o cancelado) suma 1;
    con USOS_PARA_LIMPIEZA (3) el menu muestra en lblAviso "Haz la
    Limpieza manual" en ambar y M4-M7 quedan BLOQUEADOS: page4
    "Limpieza requerida" y regresa al menu hasta que se haga un M8
    completo (precalienta solo si la pistola esta fria). Un M8 completo
    regresa el contador a 0. Se guarda en flash.
  - Purga despues de M7 (quimico): al terminar o cancelar un M7 que
    cargo quimico queda purga_pendiente (en flash) y el menu recomienda
    la limpieza. Si no se hace la Limpieza manual y se elige un ciclo
    de sales (M4-M6), page4 obliga la PURGA: BOM1 carga agua, NEBU_F
    (en frio) la nebuliza PURGA_NEBU_S y se drena; luego sigue el ciclo
    elegido. Una Limpieza manual (M8) justo despues de un M7 tambien
    purga primero en frio, para no calentar el quimico en la pistola.
    Una purga o un M8 completos quitan la purga pendiente.
  - Opcion Nextion a 115200 baud (NEXTION_BAUD_ALTO = True): 12 veces mas
    rapido que 9600, la page4 y los contadores se actualizan sin cola.
    Si la pantalla no responde, regresar a False para descartar. Quedo
    en False: la Nextion trabaja a 9600 (ver NEXTION_BAUD_ALTO).
  v8.7
  - LED1-3 (transistores IRLZ44N, 12 V): prendidos con la maquina en
    espera de uso (arranque, splash, menu, bloqueo, fin y aviso de
    cancelado); se APAGAN durante todo el proceso (de elegir un ciclo
    hasta terminar el guardado) y en el modo de reposo.
  - Modo de reposo para ahorrar energia: tras REPOSO_MS en el splash sin
    tocar se apagan los LEDs, la OLED y la Nextion (sleep=1). Al tocar la
    pantalla (thup=1) la Nextion manda 0x87 y todo regresa al splash.
  - Pin nuevo NEBU_F (nebulizador en frio) en GPIO15, PENDIENTE de
    hardware: se crea apagado y todo_off() lo apaga, pero ningun ciclo
    lo prende todavia.
  v8.6
  - HMI: boton btnCancel4 en page4 (manda "CANCEL", igual que page2).
    p4_cancelar() lo muestra en VALIDANDO/DOSIFICANDO/PRECALENTANDO y
    BLOQUEO y lo oculta en el arranque y en el guardado (el guardado
    seguro no se puede saltar). Al cambiar de pagina la Nextion lo
    vuelve a mostrar: por eso se llama despues de cada ir_pagina(4).
  - Cancelacion mas clara: titulo "Cancelando" en todo el guardado y
    etapa corta AVISO_CANCEL ("Cancelado / Ya puedes abrir la puerta")
    antes del splash. Opcion DRENAR_DURANTE_ESPERA.
  - M7 (nebulizacion en frio) espera TIEMPO_ASENTAR_FRIO_MS antes de
    drenar y abrir si cargo liquido (antes solo esperaba 2 s).
  - Bandera vaso_con_quimico (si BOM3_AL_VASO): despues de un M7 que
    cargo liquido, M4-M6 piden "Limpieza requerida" hasta que se haga un
    M8 completo. Se guarda en flash.
  - Error inesperado a medio ciclo: ya no abre la puerta al instante.
    Primer error -> guardado seguro "ERROR" (espera niebla + drena).
    Segundo error seguido -> secuencia_segura() bloqueante.
  - Precalentamiento: el reloj de "resistencia sin uso" solo se reinicia
    si la pistola de verdad trabajo en el ciclo (resist_usada). Un ciclo
    UV o un CANCEL a medio precalentamiento ya no lo reinician.
  - Corte de luz a medio ciclo: /parasol_activo.txt se escribe al
    prender la bomba o la pistola y se borra al terminar. Si existe al
    arrancar, primero se asegura la camara (niebla + drenaje).
  v8.5
  - HMI page1 nueva (Prueba.HMI): btnQ1 ahora es "Nebulizacion en frio"
    (sigue mandando "M7", misma logica: dosifica en frio, la pistola NO
    se prende) y nuevo btnLimpieza "Limpieza manual" manda "M8".
  - M8: limpieza interna de la resistencia con agua (enjuague). Mismo
    flujo que un ciclo de sales pero con el bote de agua: VALIDANDO ->
    DOSIFICANDO (BOM1) -> PRECALENTANDO -> CICLO (pistola ON) ->
    GUARDANDO (niebla + drenaje) -> FINALIZADO. Puede servir tambien
    para purgar el vaso (pendiente: a donde descarga BOM3).
  - Textos cortos de page2 en la tabla TEXTOS_P2 (lblMaterial y
    lblMetodo miden 100 px con Arial 24). Tambien son la cabecera OLED.
  - Picture opcional en page2 (P2_ICONO): pic = 8 + numero de comando.
  - OLED: si "Metodo:xxx" no cabe junto al reloj se muestra solo el
    metodo; COMPLETADO dice "Limpieza terminada" en M8.
  v8.4
  - OLED: regresan las pantallas del v7 (splash, "Cargando menu", menu,
    ciclo con el material en 2 renglones + Metodo + % + barra, guardando,
    precalentando, completado, cancelado) y se suman bloqueo, validacion
    y arranque con el mismo estilo. Textos centrados.
  - Reloj de arena mejorado (mismo lugar y tamano del v7): la arena baja
    con volumen real (lento arriba, rapido al final), cae un chorro de
    granos, se hace un montoncito abajo y al terminar se ve girar.
  - OLED rapida: lo fijo de cada pantalla se dibuja una sola vez; en cada
    cuadro solo viaja por I2C la ventana del reloj (~3 ms) en lugar de la
    pantalla entera (~25 ms), y sin crear basura en memoria.
  - OLED opcional: si no responde al arrancar, el sistema sigue sin ella.
    Se apaga sola tras REPOSO_MS en el splash (evita que se queme).
  - Loop sin basura: ya no se crean listas ni textos en cada vuelta (eso
    obliga al recolector de basura a pausar el programa de vez en cuando).
  - UART: jProgreso se manda maximo 10 veces/s (antes podia saturar los
    9600 baud en las etapas cortas) y los contadores solo al cambiar el
    segundo.
  - Guardado inteligente: solo espera la niebla si la pistola de verdad
    se prendio y solo drena si de verdad se cargo liquido (un CANCEL en
    VALIDANDO ya no tarda 80 s). La lampara UV solo cuenta como tibia si
    estuvo prendida lo suficiente.
  - Si hay un error inesperado: todo OFF, eje UV a guardado y drenaje
    cerrado. Las Validaciones se refrescan en TODAS las etapas de page4.
  v8.3
  - Pines del esquematico SunnRain V5: Nextion 17/18, OLED SCL 1 / SDA 2,
    bombas 5/6/7, drenaje 8, puerta 4, niveles 40/41/42 (+12 camara),
    LEDs 21/39/38. Niveles con pull-down externo (activos en ALTO).
  v8.2
  - Tiempos calculados (ver bloque TIEMPOS): dosis UV estimada con la
    potencia UV-C del Philips TUV 8W y carga de liquido en mililitros.
  - 2 servos nuevos (MG90S): drenaje y seguro de puerta.
    El drenaje se abre al final de cada ciclo con liquido.
  - Calentamiento de la lampara UV solo en la primera carga (misma
    logica predictiva que el precalentamiento de la resistencia).
  v8.1
  - Reles: modulos azules (Songle SRD-05VDC). Polaridad configurable con
    RELE_ACTIVO (1 = se activa en ALTO, 0 = se activa en BAJO).
  - Flotadores forzados a "lleno" (FLOTADORES_FORZAR_OK = True) mientras
    se prueban; en la page4 salen en verde "OK".
  - Servos: base 0, guardado/cerrado 35, desplegado -80.
  - Tiempos marcados como PENDIENTE donde todavia no estan validados.
  - Opcion de subir la Nextion a 115200 baud (NEXTION_BAUD_ALTO).
  v8.0
  - Pines del script de pruebas, flotadores con antirrebote, page4 como
    pivote, flujo VALIDANDO -> DOSIFICANDO -> PRECALENTANDO -> CICLO,
    loop sin bloqueos, UART con buffer, I2C por hardware, cache Nextion.

DOS ACTUADORES DISTINTOS, NO CONFUNDIR:
  UV    -> foco en el eje de 2 servos MG996R en espejo + rele de balastra.
  SALES -> pistola nebulizadora Steren (resistencia 1200 W) por rele.

COMPONENTES NEXTION QUE USA ESTE CODIGO (objname max 14 caracteres)
  page0  splash             -> al tocar manda  prints "W",0
  page1  menu               -> btnMat1..6 mandan "M1".."M6",
                               btnQ1 "M7" (Nebulizacion en frio),
                               btnLimpieza "M8" (Limpieza manual).
                               lblAviso: el firmware pone el aviso de
                               limpieza; lblPruebas es fijo.
  page2  ciclo              -> lblMaterial, lblMetodo, lblTiempo,
                               boton cancelar manda "CANCEL",
                               Picture opcional P2_ICONO (pic = 8 + N)
  page3  final              -> al tocar manda "W"; lblFin cambia si se
                               cancelo, hubo error o fallo el llenado
  page4  pivote/validacion  -> tTitulo, tDetalle, tContador, jProgreso,
                               tChkPuerta, tChkAgua, tChkSales,
                               tChkQuim, tChkCalor,
                               btnCancel4 manda "CANCEL" (se muestra u
                               oculta con vis, ver p4_cancelar)
                               (las etiquetas fijas tL* no se escriben)

DRIVER OLED: sh1106.py de robert-hh (el que ya usaban en el v7).
"""

from machine import UART, Pin, I2C, PWM
from micropython import const
import time
import gc
import os
import sys
import framebuf
import sh1106
import select                    # TECLADO: paso a paso (solo pruebas)

# ═════════════════════════════════════════════════════════════════════
# PINES — confirmar contra el arnes real antes de cargar
# ═════════════════════════════════════════════════════════════════════

# Mapa del esquematico "SunnRain V5" (hart.kicad_sch, rev 4, 20/10/26).
# Cada salida pasa por un 4N25 (canal CHn) -> MOSFET/rele/servo.
#   CH1 GPIO5  BOM1      CH5 GPIO11 NEBULA    CH9  GPIO4  SECURITY
#   CH2 GPIO6  BOM2      CH6 GPIO9  LUV       CH10 GPIO21 LED1
#   CH3 GPIO7  BOM3      CH7 GPIO13 SERD/R    CH11 GPIO39 LED2
#   CH4 GPIO8  DREN      CH8 GPIO14 SERI/L    CH12 GPIO38 LED3
#   NEX_TX GPIO17  NEX_RX GPIO18  OL_SCL GPIO1  OL_SDA GPIO2
#   NIV_T1 GPIO40  NIV_T2 GPIO41  NIV_T3 GPIO42  NIV_TC GPIO12
#   NEBU_F GPIO15 -> 4N25 nuevo (CH13, 180 ohm, igual que CH1-CH12)
# Libres: 10, 16, 47, 48. No usar: 0 (BOOT), 3/45/46 (strapping),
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
OLED_SCL  = 1           # OL_SCL
OLED_SDA  = 2           # OL_SDA
OLED_FREQ = 400000      # si hay glitches con cable largo: 100000
OLED_W, OLED_H = 128, 64
OLED_FRAME_MS    = 120              # cuadro de animacion (~8 por segundo)
PERIODO_ARENA_MS = 3000             # una vuelta del reloj (igual que v7)
REPOSO_MS        = 60 * 1000        # PENDIENTE (igual que thsp=60 del HMI) splash, menu o fin sin
                                    # tocar -> reposo: LEDs, OLED y Nextion OFF
                                    # (ahorro de energia y los OLED se
                                    # queman con imagen fija)
                                    # 0 = no entrar nunca a reposo
NEXTION_DORMIR   = True             # False = en reposo la Nextion sigue
                                    # prendida (solo LEDs y OLED OFF)

# --- Servos del eje UV (PWM 50 Hz por 4N25, alimentacion 5 V) ------
PIN_SERVO_A = 13        # CH7 SERD/R  (recibe +angulo)
PIN_SERVO_B = 14        # CH8 SERI/L  (recibe -angulo, espejo)

# --- Reles SRD-05VDC (K1, K2) por 4N25 + IRLZ44N -------------------
PIN_NEBULIZADOR = 11    # CH5 NEBULA -> K1, pistola Steren
PIN_RELE_UV     = 9     # CH6 LUV    -> K2, balastra UV
RELE_ACTIVO     = 1     # la cadena 4N25 -> IRLZ44N es no inversora:
                        # GPIO en ALTO = rele activado

# --- Bombas BOM1-3 (5 V por 4N25 + IRLZ44N) ------------------------
# Cada bomba pasa su bote de 300 ml al tanque comun.
BOMBAS = {
    "agua":  5,         # CH1 BOM1
    "sales": 6,         # CH2 BOM2
    "quim":  7,         # CH3 BOM3 (cloro diluido)
}

# --- Iluminacion / indicadores 12 V (LED1-3 por IRLZ44N) -----------
# Prendidos con la maquina en espera de uso; apagados durante el proceso
# y en reposo (ver leds_on / leds_off).
# Nota: en la DevKitC-1 v1.1 GPIO38 tambien maneja el LED RGB de la
# tarjeta; puede parpadear cuando se use LED3.
LEDS = {
    "led1": 21,         # CH10
    "led2": 39,         # CH11
    "led3": 38,         # CH12
}

# --- Nebulizador en frio (NEBU_F) ----------------------------------
# Lo usa M7. GPIO15 -> 4N25 nuevo (180 ohm, igual que CH1-CH12) -> driver
# del nebulizador. PENDIENTE: modulo (voltaje, corriente) y su driver.
PIN_NEBU_F    = 15      # libre en J1 -> opto 4N25 nuevo (CH13)
NEBU_F_ACTIVO = 1       # PENDIENTE polaridad del driver

# --- Sensores mecanicos de nivel (conector J8) ----------------------
# Cada linea NIV_x tiene 1 kOhm a GND (pull-down externo).
#   Botes de 300 ml: el contrapeso cae al vaciarse y CIERRA el contacto
#     -> abierto (0) = hay liquido | cerrado (1) = vacio.
#   Tanque comun: el flotador sube al llenarse y CIERRA el contacto
#     -> cerrado (1) = lleno | abierto (0) = vacio.
# Solo dicen si hay o no hay liquido (no revisan el cable).
FLOTADORES = {               # bote: (gpio, nivel que significa "hay")
    "agua":  (40, 0),        # NIV_T1
    "sales": (41, 0),        # NIV_T2
    "quim":  (42, 0),        # NIV_T3 (cloro diluido)
}
TANQUE_COMUN = (12, 1)       # NIV_TC: (gpio, nivel que significa "lleno")
FLOTADOR_PULL = None         # pull-down externo de 1k: sin pull interno
BOTE_DEBOUNCE_MS  = 1000     # el liquido se mueve: 1 s estable
COMUN_DEBOUNCE_MS = 200      # corta la bomba rapido al llenarse
FLOTADORES_FORZAR_OK = True    # True SOLO en SUNNYRAIN_pruebas.py (banco
                               # sin liquido): botes siempre "hay" y el
                               # comun se da por lleno a
                               # LLENADO_SIMULADO_MS de bomba

# --- Servos MG90S de drenaje y puerta (PWM por 4N25) ---------------
# (gpio, {posicion: grados}, soltar_ms). soltar_ms > 0 = deja de mandar
# pulso ese tiempo despues de llegar (el servo queda flojo y no consume
# corriente de bloqueo). None = sigue sosteniendo la posicion.
# Grados PENDIENTE de ajustar al montar.
SERVO_DREN = (8, {"CERRADO": 0, "ABIERTO": 90}, 800)       # CH4 DREN
SERVO_PUERTA = (4, {"LIBRE": 0, "BLOQUEADA": 90}, None)    # CH9 SECURITY

# Texto que se muestra y componente de la page4 para cada bote
TANQUES_UI = {
    "agua":  ("agua",    "tChkAgua"),
    "sales": ("sales",   "tChkSales"),
    "quim":  ("quimico", "tChkQuim"),
}

# ═════════════════════════════════════════════════════════════════════
# MATERIALES / CICLOS
# clave: (nombre, metodo, ciclo_s, tanque, nebu_s)
#   metodo  : "UV", "SALES", "QUIM" (cloro diluido, en frio) o "LIMPIEZA"
#   ciclo_s : UV -> segundos de exposicion (sin contar calentamiento)
#             liquidos -> igual a nebu_s: el spray es DIRECTO sobre la
#             pieza y el ciclo termina en cuanto acaba (sin tiempo de
#             contacto con la puerta cerrada ni espera de niebla)
#   tanque  : bote que llena el tanque comun (None = no usa liquido)
#   nebu_s  : segundos de spray (pistola caliente o NEBU_F en frio)
#
# DE DONDE SALEN LOS TIEMPOS UV (estimacion, medir con radiometro o
# tarjetas indicadoras UV-C antes de darlos por buenos):
#   Philips TUV 8W = 2.4 W de UV-C. A ~15 cm del tubo, sin contar el
#   reflejo del aluminio, se estiman ~0.5 mW/cm2 (conservador).
#   Dosis = irradiancia x tiempo:
#   - Liso / no poroso (lentes): 3-log de SARS-CoV-2 ~4 mJ/cm2, bacterias
#     comunes <10, Candida hasta ~72. Objetivo 100 mJ/cm2 (incluye
#     sombras) -> 200 s -> 240 s.
#   - Geometria compleja + espuma (audifonos): ~200 mJ/cm2 -> 420 s.
#   - Tela: porosa y con sombras; para mascarillas N95 se pide >= 1 J/cm2
#     (100-1000 veces lo de una superficie lisa). Con esta lampara eso
#     serian ~33 min, asi que 900 s solo desinfecta la superficie
#     expuesta. Voltear la prenda a la mitad o combinar con liquido.
#
# LIQUIDOS (la bomba llena el tanque comun hasta que su sensor dice
# "lleno"; despues se aplica el spray por tiempo):
#   - Sales cuaternarias (M4-M6): pistola caliente 35 s.
#   - M7 cloro diluido en agua: NEBU_F (en frio) 20 s. Nunca alcohol ni
#     cloro en la pistola caliente. Despues de cada M7, purga con agua.
#   - M8 limpieza de la resistencia: agua por la pistola 30 s. Usar agua
#     destilada o desmineralizada (la de la llave deja sarro).
#   - Sin tiempo de contacto: la pieza sale mojada y debe secar al aire
#     el tiempo que pida la etiqueta del producto.
# ═════════════════════════════════════════════════════════════════════

MATERIALES = {
    "M1": ("Tela / Ropa",           "UV",       900, None,    0),
    "M2": ("Lentes / Gafas",        "UV",       240, None,    0),
    "M3": ("Audifonos",             "UV",       420, None,    0),
    "M4": ("Ceramica / Utensilios", "SALES",     35, "sales", 35),
    "M5": ("Billetera / Cuero",     "SALES",     35, "sales", 35),
    "M6": ("Cepillos / Plastico",   "SALES",     35, "sales", 35),
    "M7": ("Nebulizacion en frio",  "QUIM",      20, "quim",  20),
    "M8": ("Limpieza resistencia",  "LIMPIEZA",  30, "agua",  30),
}

# ── MODO PRUEBAS ──────────────────────────────────────────────────────
# Solo acorta los ciclos UV (los de liquido ya son cortos).
# SUNNYRAIN_pruebas.py = este archivo con MODO_PRUEBAS = True,
# FLOTADORES_FORZAR_OK = True y el modo PASO A PASO por consola.
MODO_PRUEBAS = True
TIEMPOS_PRUEBA = {       # ciclo_s UV (+ UV_CALENTAMIENTO_S de pruebas)
    "M1": 20,            # + 10 s = 30 s
    "M2": 35,            # + 10 s = 45 s
    "M3": 50,            # + 10 s = 1 min
}
if MODO_PRUEBAS:
    for _k, _c in TIEMPOS_PRUEBA.items():
        _m = MATERIALES[_k]
        MATERIALES[_k] = (_m[0], _m[1], _c, _m[3], _m[4])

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
# TIEMPOS Y REGLAS  (PENDIENTE = valor provisional, cambiar al probar)
# ═════════════════════════════════════════════════════════════════════

TIEMPO_BOOT_MIN_MS          = 30 * 1000   # arranque minimo
TIEMPO_HOMING_BASE_MS       = 5 * 1000    # espera en base (0)
TIEMPO_GUARDAR_EJE_MS       = 10 * 1000   # foco UV de regreso a 35
TIEMPO_APAGADO_MS           = 10 * 1000   # guardado de liquido: todo OFF
                                          # (despues va el drenaje)
TIEMPO_DRENADO_MS           = 20 * 1000   # drenaje abierto al final
UV_CALENTAMIENTO_S          = 60          # PENDIENTE la lampara de
                                          # mercurio tarda en llegar a su
                                          # salida plena. Solo se suma en
                                          # la primera carga (ver
                                          # calcular_calentamiento_uv)
if MODO_PRUEBAS:
    UV_CALENTAMIENTO_S = 10       # pruebas: calentamiento corto
TIEMPO_VALIDACION_MS        = 1500        # page4 "Validando"
TIEMPO_MAX_LLENADO_MS       = 15 * 1000   # PENDIENTE seguro: si el tanque
                                          # comun no dice "lleno" en este
                                          # tiempo -> "Llenado fallido"
LLENADO_SIMULADO_MS         = 1500        # solo con FLOTADORES_FORZAR_OK
BLOQUEO_TIMEOUT_MS          = 60 * 1000   # PENDIENTE bote vacio sin
                                          # rellenar -> se cancela
TIEMPO_LISTO_MS             = 1500        # "Nivel recuperado" visible
USOS_PARA_LIMPIEZA          = 3           # ciclos M4-M7 con spray -> el
                                          # menu pide Limpieza manual (M8)
                                          # y bloquea M4-M7
TIEMPO_AVISO_LIMPIEZA_MS    = 3000        # "Limpieza requerida" -> menu
# --- Purga con agua despues de M7 (cloro) ----------------------------
PURGA_ANTES_DE   = ("SALES", "LIMPIEZA")  # la obligan si quedo pendiente
PURGA_AVISO_MS   = 3000                   # aviso en page4
PURGA_NEBU_S     = 20                     # NEBU_F con agua (igual que M7)

TIEMPO_PRECALENTAR_LARGO_MS   = 40 * 1000       # PENDIENTE
TIEMPO_PRECALENTAR_CORTO_MS   = 15 * 1000       # PENDIENTE
INTERVALO_RECALENTAR_LARGO_MS = 30 * 60 * 1000  # >= 30 min sin uso
INTERVALO_RECALENTAR_CORTO_MS = 10 * 60 * 1000  # >= 10 min sin uso

SIN_SENSOR_ES_OK     = True     # bote sin sensor = hay liquido
BLOQUEAR_TODO_SI_TODOS_VACIOS = True   # 3 botes vacios = ni UV

# --- Posiciones del eje (grados, referencia servo A) ---------------
ANGULO_BASE      = 0      # homing al arrancar
ANGULO_GUARDADO  = 35     # cerrado / reposo
ANGULO_ACTIVADO  = -80    # totalmente desplegado (solo ciclos UV)
SERVO_PASO_MS    = 10     # PENDIENTE rampa: 1 grado cada 10 ms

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
    """ACCION: prende LED1-3 (maquina en espera de uso)."""
    for l in _LEDS:
        l.on()


def leds_off():
    """ACCION: apaga LED1-3 (proceso en marcha o reposo)."""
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
    EJE_MIN = min(ANGULO_ACTIVADO, ANGULO_GUARDADO, ANGULO_BASE)   # -80
    EJE_MAX = max(ANGULO_ACTIVADO, ANGULO_GUARDADO, ANGULO_BASE)   #  35

    def __init__(self, pin_a, pin_b):
        self.pwm_a = PWM(Pin(pin_a), freq=50)
        self.pwm_b = PWM(Pin(pin_b), freq=50)
        self.angulo = ANGULO_BASE
        self.destino = ANGULO_BASE
        self._t = 0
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
        print("[SERVO] destino", self.destino)

    def en_destino(self):
        return self.angulo == self.destino

    def tick(self, ahora):
        """ACCION: avanza 1 grado hacia el destino cada SERVO_PASO_MS."""
        if self.angulo == self.destino:
            return
        if time.ticks_diff(ahora, self._t) >= SERVO_PASO_MS:
            self._t = ahora
            paso = 1 if self.destino > self.angulo else -1
            self._escribir(self.angulo + paso)


eje_uv = ServoDual(PIN_SERVO_A, PIN_SERVO_B)


class ServoSimple:
    """Servo MG90S de posiciones fijas (drenaje y seguro de puerta).
    Va directo a la posicion (son rapidos y ligeros). Si soltar_ms tiene
    valor, deja de mandar pulso despues de llegar para que no se quede
    forzando contra el tope (corriente de bloqueo ~700 mA)."""

    def __init__(self, nombre, cfg):
        gpio, self.pos, self.soltar_ms = cfg
        self.nombre = nombre
        self.pwm = PWM(Pin(gpio), freq=50, duty_u16=0) \
            if gpio is not None else None     # sin pulso hasta el 1er ir()
        self.actual = None
        self._t_soltar = None

    def ir(self, posicion):
        """ACCION: mueve a una posicion con nombre ('ABIERTO', etc.)."""
        if self.pwm is None or posicion == self.actual:
            return
        self.pwm.duty_u16(ServoDual._duty(self.pos[posicion]))
        self.actual = posicion
        if self.soltar_ms:
            self._t_soltar = time.ticks_add(time.ticks_ms(), self.soltar_ms)
        print("[SERVO %s] %s" % (self.nombre, posicion))

    def tick(self, ahora):
        """Suelta el servo cuando ya llego (si asi se configuro)."""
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

    def __init__(self, nombre, gpio, nivel_si, debounce_ms, forzado):
        self.nombre = nombre
        self.pin = None
        self.nivel = nivel_si
        self.debounce = debounce_ms
        self.estado = None
        self._crudo = None
        self._t_cambio = 0
        if forzado:
            self.estado = True       # banco de pruebas: siempre "hay"
        elif gpio is not None:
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


flotadores = {k: Flotador(k, g, n, BOTE_DEBOUNCE_MS, FLOTADORES_FORZAR_OK)
              for k, (g, n) in FLOTADORES.items()}
_FLOT = tuple(flotadores.values())       # para recorrer sin crear objetos
# Tanque comun: con FLOTADORES_FORZAR_OK no se lee (comun_lleno() lo simula)
comun = Flotador("comun", None if FLOTADORES_FORZAR_OK else TANQUE_COMUN[0],
                 TANQUE_COMUN[1], COMUN_DEBOUNCE_MS, False)


def todos_vacios():
    """True solo si hay al menos un bote con sensor y TODOS leen vacio."""
    hay = False
    for f in _FLOT:
        if f.estado is None:
            continue
        if f.estado:
            return False
        hay = True
    return hay


# Resultado guardado: solo se recalcula cuando un bote cambia.
vacios = todos_vacios()


def tick_flotadores(ahora):
    """Lee los 3 botes y el tanque comun. Devuelve True si alguno cambio."""
    global vacios
    cambio = False
    for f in _FLOT:
        if f.tick(ahora):
            cambio = True
    if cambio:
        vacios = todos_vacios()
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
_t_checks = 0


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
# Las mismas pantallas del v7, ahora sin sleep y sin basura:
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

_RX = const(98)       # columna izquierda del reloj (igual que el v7)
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
# Geometria (30x30 en x98, y1, como el v7):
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
    derecha y la barra del v7 (x0, y55, 128x8) con margen interior."""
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
    """SPLASH (v7): SUNNYRAIN / Sanitizado / linea / Esperando...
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
    """MENU (v7): 'Cargando menu' con puntos 4 cuadros de 120 ms (como el
    v7 pero sin sleep: la Nextion se sigue leyendo) y luego el menu fijo."""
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
    """Plantilla de proceso (Calentando/Asegurando del v7 + validando,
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
    """CICLO (v7): material en 2 renglones, 'Metodo:', linea, fase, %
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
    """Renglon y36 del ciclo ('Desinfectando', 'Nebulizando',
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
    """BLOQUEO (nuevo, con el marco del 'COMPLETADO' del v7): titulo que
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


def oled_completado(titulo="COMPLETADO", l1="Desinfeccion", l2="exitosa!"):
    """FINAL (v7): titulo y 2 renglones; las lineas crecen desde el centro.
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
# Los /parasol_*.txt del prototipo se migran con migrar_flash().
# ═════════════════════════════════════════════════════════════════════

ARCHIVO_ESTADO      = "/sunnyrain_estado.txt"
ARCHIVO_USOS        = "/sunnyrain_usos.txt"
ARCHIVO_PURGA       = "/sunnyrain_purga.txt"
ARCHIVO_ACTIVO      = "/sunnyrain_activo.txt"
ARCHIVO_CONTADORES  = "/sunnyrain_contadores.txt"
# Nombres que usaba el firmware del prototipo (Parasol v8.x)
_ARCHIVOS_VIEJOS = (
    ("/parasol_estado.txt", ARCHIVO_ESTADO),
    ("/parasol_usos.txt", ARCHIVO_USOS),
    ("/parasol_purga.txt", ARCHIVO_PURGA),
    ("/parasol_activo.txt", ARCHIVO_ACTIVO),
    ("/parasol_contadores.txt", ARCHIVO_CONTADORES),
)


def migrar_flash():
    """FLASH: renombra los archivos del prototipo a los de SUNNYRAIN. Solo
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
    sin historial o >= 30 min -> largo | >= 10 min -> corto | < 10 -> 0."""
    u = control["ultima_interaccion_ms"]
    if u is None:
        return TIEMPO_PRECALENTAR_LARGO_MS
    t = time.ticks_diff(time.ticks_ms(), u)
    if t >= INTERVALO_RECALENTAR_LARGO_MS:
        return TIEMPO_PRECALENTAR_LARGO_MS
    if t >= INTERVALO_RECALENTAR_CORTO_MS:
        return TIEMPO_PRECALENTAR_CORTO_MS
    return 0


def calcular_calentamiento_uv():
    """Prediccion del calentamiento de la lampara UV (s):
    primera carga despues de arrancar, o >= 10 min sin prender la UV
    -> UV_CALENTAMIENTO_S | si se uso hace poco sigue tibia -> 0.
    No se guarda en flash: si se apago la maquina, la lampara esta fria."""
    u = control["ultima_uv_ms"]
    if u is None:
        return UV_CALENTAMIENTO_S
    if time.ticks_diff(time.ticks_ms(), u) >= INTERVALO_RECALENTAR_CORTO_MS:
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
# BLOQUEO: bote vacio a media carga = PAUSA (seguro cerrado); al
#   rellenar regresa a la etapa guardada en _reanudar. Sin rellenar en
#   BLOQUEO_TIMEOUT_MS se cancela. 3 botes vacios en BOOT/SPLASH/MENU =
#   bloqueo global (sin proceso).
# 3 usos sin limpieza + M4-M7: MENU -> AVISO_LIMPIEZA -> MENU (solo M8/UV)
# PURGA: automatica despues de cada M7 (antes de page3) y obligatoria
#   antes de sales/M8 si quedo pendiente.
# REPOSO: SPLASH, MENU o FINALIZADO sin tocar REPOSO_MS -> guarda en
#   flash; LEDs/OLED/Nextion OFF. Un toque despierta: en FINALIZADO
#   regresa a page3 (hace falta otro toque para abrir); si no, al SPLASH.
# LEDs: siguen a la Nextion (ON despierta y esperando, OFF dormida), OFF
#   en el proceso y en page3 hasta el toque.
# Pagina Nextion por estado:
#   SPLASH=page0  MENU=page1  CICLO=page2  FINALIZADO=page3
#   BOOT, VALIDANDO, DOSIFICANDO, PRECALENTANDO, BLOQUEO, GUARDANDO,
#   PURGA, AVISO_LIMPIEZA=page4
# ═════════════════════════════════════════════════════════════════════

estado = "BOOT"
t0 = 0              # momento en que se entro al estado actual
dur = 0             # duracion objetivo del estado actual (ms)
sel = None          # clave del material seleccionado ("M1".."M8")
nom_corto = ""      # nombre corto del material (cabecera OLED)
limpieza = False    # True = la corrida actual es la limpieza manual (M8)
bloqueo = None      # "GLOBAL" o nombre del bote que falta
_reanudar = None    # etapa a la que regresa la pausa por bote vacio (RAM)
t_listo = None      # momento en que se recupero el nivel en BLOQUEO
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
nebu_act = nebulizador     # nebulizador del ciclo: pistola o NEBU_F
# Lo que DE VERDAD paso en esta corrida (decide el guardado):
uso_nebu = False     # hubo spray (pistola o NEBU_F)
uso_liquido = False  # se lleno el tanque comun -> drenar al final
resist_usada = False # la pistola trabajo -> reinicia el reloj de
                     # precalentamiento al terminar
t_uv_on = None       # momento en que se prendio la lampara UV
en_purga = False     # corriendo una purga
purga_auto = False   # purga despues del M7 (al terminar va a page3)
purga_fase = 0       # 0 aviso, 1 llenado con agua, 2 NEBU_F, 3 drenaje
_corte_al_arrancar = False   # hubo corte: el BOOT termina en page3

_ESPERA = ("SPLASH", "MENU", "FINALIZADO")
_PAGE4 = ("VALIDANDO", "DOSIFICANDO", "PRECALENTANDO", "BLOQUEO",
          "GUARDANDO", "PURGA", "AVISO_LIMPIEZA")
_ACTIVOS = ("VALIDANDO", "DOSIFICANDO", "PRECALENTANDO", "CICLO",
            "PURGA")
# Pantalla final: texto de lblFin (page3; None = el del HMI) y OLED
_TEXTO_FIN = {
    "FIN": None,
    "CANCEL": "Proceso cancelado",
    "ERROR": "Detenido por error",
    "FALLA": "Llenado fallido",
    "CORTE": "Ciclo interrumpido",
}
_OLED_FIN = {
    "FIN": ("COMPLETADO", "Desinfeccion", "exitosa!"),
    "CANCEL": ("CANCELADO", "Proceso", "cancelado"),
    "ERROR": ("ERROR", "Detenido", "por error"),
    "FALLA": ("FALLA", "Llenado", "fallido"),
    "CORTE": ("RECUPERADO", "Ciclo", "interrumpido"),
}


def _entrar(nuevo, duracion=0):
    global estado, t0, dur, en_reposo, _pend_fn
    estado, t0, dur = nuevo, time.ticks_ms(), duracion
    en_reposo = False                    # cualquier etapa nueva = despierto
    _pend_fn = None                      # PASO A PASO: etapa nueva = sin
                                         # pausa (CANCEL / ERROR la borran)
    print("[ESTADO]", nuevo)
    reporte_salidas("al entrar a " + nuevo)   # CONSOLA: verificar pines


def _transcurrido():
    return time.ticks_diff(time.ticks_ms(), t0)


def _restante_s():
    return max(0, (dur - _transcurrido() + 999) // 1000)


def _pct():
    return min(100, 100 * _transcurrido() // dur) if dur else 100


def comun_lleno():
    """True si el tanque comun esta lleno (NIV_TC cerrado). Con
    FLOTADORES_FORZAR_OK (banco sin liquido) se da por lleno a
    LLENADO_SIMULADO_MS de bomba."""
    if FLOTADORES_FORZAR_OK:
        return _transcurrido() >= LLENADO_SIMULADO_MS
    return comun.estado is True


def _llenado_tick(tanque):
    """Revisa el llenado del tanque comun desde el bote 'tanque'.
    0 = sigue | 1 = lleno | 2 = bote vacio | 3 = tiempo maximo.
    En 1, 2 y 3 ACCION bomba OFF. Solo enteros: no crea nada."""
    if not flotadores[tanque].ok():
        bombas[tanque].off()
        return 2
    if comun_lleno():
        bombas[tanque].off()
        return 1
    if _transcurrido() >= dur:
        bombas[tanque].off()
        return 3
    return 0

# ── PASO A PASO (solo pruebas) ───────────────────────────────────────
# Desde la consola de Thonny: Enter = sigue a la siguiente etapa,
# "a" + Enter = AUTOMATICO (corre solo), "m" + Enter = MANUAL otra vez.
# Arranca en MANUAL. La pausa es al FINAL de cada etapa y deja las
# salidas como las dejo esa etapa (bomba, pistola, NEBU_F o UV en ALTO)
# para medir cada pin con el multimetro (la bomba si se apaga al
# llenarse el comun). SOLO PARA BANCO SIN CARGAS: con
# la pistola o la UV conectadas se quedarian prendidas esperando el
# Enter. CANCEL funciona durante la pausa (todo OFF) y un CANCEL o ERROR
# nunca espera Enter. No bloquea el loop: la consola se lee con
# ipoll(0), que no crea objetos si no hay tecla.

_auto = False        # True = AUTOMATICO, False = MANUAL (espera Enter)
_pend_fn = None      # etapa que espera el Enter (None = sin pausa)
_tecla = ""          # linea que se esta tecleando
_ult = ""            # ultimo caracter leido (para el \r\n)
_poll_teclado = select.poll()
_poll_teclado.register(sys.stdin, select.POLLIN)

# Salidas que se reportan en la consola: (salida, nombre, gpio)
_REPORTE = (
    (nebulizador, "PISTOLA K1", PIN_NEBULIZADOR),
    (rele_uv, "UV K2", PIN_RELE_UV),
    (nebu_f, "NEBU_F", PIN_NEBU_F),
    (bombas["agua"], "BOM1 agua", BOMBAS["agua"]),
    (bombas["sales"], "BOM2 sales", BOMBAS["sales"]),
    (bombas["quim"], "BOM3 quim", BOMBAS["quim"]),
    (leds["led1"], "LED1", LEDS["led1"]),
    (leds["led2"], "LED2", LEDS["led2"]),
    (leds["led3"], "LED3", LEDS["led3"]),
)


def reporte_salidas(txt):
    """CONSOLA: que actuadores deben estar trabajando en este momento,
    con el nivel REAL del pin (en el ESP32 un Pin OUT tambien se lee),
    para verificarlos uno a uno con el multimetro. Solo se llama al
    cambiar algo (no en cada vuelta)."""
    on, off = [], []
    for s, nom, g in _REPORTE:
        if s.pin is None:
            continue
        nivel = s.pin.value()
        (on if nivel == s.activo else off).append(
            "%s GPIO%d=%d" % (nom, g, nivel))
    print("[SALIDAS] %s" % txt)
    print("   TRABAJANDO: %s" % (", ".join(on) if on else "ninguno"))
    print("   APAGADOS  : %s" % ", ".join(off))
    print("   SERVOS    : EJE %d grados (destino %d, GPIO%d/%d) | "
          "DREN %s (GPIO%d) | PUERTA %s (GPIO%d)" %
          (eje_uv.angulo, eje_uv.destino, PIN_SERVO_A, PIN_SERVO_B,
           servo_dren.actual, SERVO_DREN[0],
           servo_puerta.actual, SERVO_PUERTA[0]))


def _leer_teclado():
    """TECLADO: lee 1 caracter de la consola si hay. Devuelve la linea en
    minusculas al llegar el Enter ('' = Enter solo) o None."""
    global _tecla, _ult
    for _ in _poll_teclado.ipoll(0):
        c = sys.stdin.read(1)
        prev, _ult = _ult, c
        if c == "\n" and prev == "\r":
            return None                    # segunda mitad del \r\n
        if c == "\r" or c == "\n":
            linea, _tecla = _tecla.strip().lower(), ""
            return linea
        _tecla += c
    return None


def tick_teclado():
    """TECLADO: 'a' = AUTOMATICO, 'm' = MANUAL, Enter = sigue la etapa
    pendiente ('a' tambien la sigue)."""
    global _auto, _pend_fn
    linea = _leer_teclado()
    if linea is None:
        return
    if linea == "a":
        _auto = True
        print("[PASO] modo AUTOMATICO")
    elif linea == "m":
        _auto = False
        print("[PASO] modo MANUAL (Enter = siguiente etapa)")
    elif linea:
        print("[PASO] usa: Enter, a o m")
        return
    if _pend_fn is not None and (linea == "" or _auto):
        fn, _pend_fn = _pend_fn, None
        print("[PASO] sigue")
        fn()


def _pausa(txt, fn):
    """PASO A PASO: en AUTOMATICO corre fn() ya; en MANUAL la deja
    pendiente hasta el Enter (las salidas no se tocan mientras)."""
    global _pend_fn
    if _auto:
        fn()
        return
    _pend_fn = fn
    reporte_salidas(txt + " llego a 0")    # CONSOLA: asi quedan los pines
    print("[PASO] %s terminado -> Enter = seguir, a = automatico" % txt)


def _guardar_fin():
    """Fin del ciclo: guardado seguro normal."""
    iniciar_guardado("FIN")

# ── Etapas (cada una deja actuadores y pantallas en su lugar) ────────

def iniciar_splash():
    """ETAPA SPLASH (page0): todo apagado, espera 'W'. Es el UNICO lugar
    donde se abre el seguro de la puerta."""
    global limpieza, _errores_seguidos, en_reposo
    limpieza = False
    _errores_seguidos = 0
    en_reposo = False
    todo_off()
    leds_on()                              # ACCION LEDs: en espera de uso
    puerta_desbloquear()                   # ACCION seguro abierto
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
    reporte_salidas("REPOSO")             # CONSOLA: LEDs OFF
    print("[REPOSO] LEDs, OLED y Nextion apagados (%d completados, "
          "%d cancelados)" % (control["ciclos_completados"],
                              control["ciclos_cancelados"]))


def iniciar_menu():
    """ETAPA MENU (page1): espera 'M1'..'M8'. ACCION LEDs ON. Si ya toca
    limpieza, UART cambia lblAviso (con 3 usos M4-M7 quedan bloqueados
    hasta el M8)."""
    leds_on()
    ir_pagina(1)
    if purga_pendiente:                    # quedo cloro de un M7
        set_texto("lblAviso", "Se recomienda limpieza")
        set_num("lblAviso.pco", AMBAR)
    elif usos_sin_limpieza >= USOS_PARA_LIMPIEZA:
        set_texto("lblAviso", "Haz la Limpieza manual")
        set_num("lblAviso.pco", AMBAR)
    oled_menu()
    flush_uart()
    _entrar("MENU")
    gc.collect()


def entrar_bloqueo(motivo, reanudar=None):
    """ETAPA BLOQUEO (page4): falta liquido. ACCION todo OFF; el seguro NO
    se abre (los botes se rellenan por fuera).
    motivo   = 'GLOBAL' (3 botes vacios, sin proceso) o nombre del bote.
    reanudar = etapa a la que regresa al rellenar (PAUSA a media carga);
               None = sin proceso."""
    global bloqueo, t_listo, _reanudar
    bloqueo, t_listo, _reanudar = motivo, None, reanudar
    todo_off()
    leds_on()                              # ACCION LEDs: esperando
    ir_pagina(4)
    p4_cancelar(True)                      # UART: boton Cancelar visible
    if motivo == "GLOBAL":
        p4("Botes vacios", "Rellena al menos un bote para continuar", "!", 0)
        oled_bloqueo("Botes vacios", "Rellena uno")
    else:
        nom = TANQUES_UI[motivo][0]
        p4("Bote vacio", "Rellena el bote de " + nom, "!", 0)
        oled_bloqueo("Bote vacio:", nom)
    set_num("tContador.pco", ROJO)
    p4_checks()
    _entrar("BLOQUEO")


def seleccionar(clave):
    """Entrada desde el menu. ACCION seguro cerrado. UV va directo al
    ciclo; los liquidos (y la limpieza M8, que usa el bote de agua) pasan
    primero por VALIDANDO (page4)."""
    global sel, nom_corto, uso_nebu, uso_liquido, t_uv_on, limpieza
    global resist_usada, en_purga, purga_auto
    en_purga = purga_auto = False
    sel = clave
    uso_nebu = uso_liquido = resist_usada = False
    t_uv_on = None
    nombre, metodo, _, tanque, _ = MATERIALES[clave]
    nom_corto = TEXTOS_P2[clave][0]
    limpieza = metodo == "LIMPIEZA"
    if usos_sin_limpieza >= USOS_PARA_LIMPIEZA and \
            metodo in ("SALES", "QUIM"):
        iniciar_aviso_limpieza()           # 3 usos: primero el M8
        return
    leds_off()                             # ACCION LEDs OFF: proceso
    puerta_bloquear()                      # ACCION seguro cerrado
    if purga_pendiente and metodo in PURGA_ANTES_DE:
        iniciar_purga()                    # quedo cloro de un M7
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
    _entrar("VALIDANDO", TIEMPO_VALIDACION_MS)


def iniciar_purga(auto=False):
    """ETAPA PURGA (page4, con Cancelar): agua por NEBU_F para sacar el
    cloro del tanque comun y del nebulizador en frio.
    auto=True : justo despues de un M7 (al terminar va a page3).
    auto=False: obligatoria antes de sales/M8 porque quedo pendiente (al
                terminar sigue el ciclo elegido).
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
    else:
        p4("Purga requerida", "Quedo cloro del ultimo ciclo", "", 0)
    set_num("tContador.pco", AMBAR)
    oled_proceso("PURGA", "Cloro en", "el tanque...")
    _entrar("PURGA", PURGA_AVISO_MS)
    p4_checks()


def _reanudar_purga():
    """Regreso de la pausa por bote de agua vacio: repite el llenado."""
    global purga_fase
    purga_fase = 0
    purga_siguiente()


def purga_siguiente():
    """Avanza la purga:
    1 ACCION BOM1 agua ON hasta que el tanque comun diga lleno
    2 ACCION BOM1 OFF + NEBU_F ON (frio) PURGA_NEBU_S
    3 ACCION NEBU_F OFF + drenaje abierto TIEMPO_DRENADO_MS
    fin: drenaje cerrado, quita la purga pendiente y sigue (page3 si fue
    automatica, el ciclo elegido si no)."""
    global purga_fase, uso_liquido, en_purga, purga_auto
    purga_fase += 1
    if purga_fase == 1:
        leds_off()
        servo_dren.ir("CERRADO")
        set_num("tContador.pco", AMBAR)
        p4("Purga", "Llenando con agua...", "", 0)
        oled_proceso("PURGA", "Llenando", "con agua...")
        _entrar("PURGA", TIEMPO_MAX_LLENADO_MS)
        uso_liquido = True                 # drenar si cancelan
        if not FLOTADORES_FORZAR_OK and comun.estado:
            purga_siguiente()              # el comun ya estaba lleno
            return
        bombas["agua"].on()                # ACCION BOM1 ON
        marcar_activo()                    # FLASH: por si se va la luz
    elif purga_fase == 2:
        bombas["agua"].off()               # ACCION BOM1 OFF
        nebu_f.on()                        # ACCION NEBU_F ON (frio)
        p4("Purga", "Purgando en frio con agua...", "", 0)
        oled_proceso("PURGA", "Purgando", "en frio...")
        _entrar("PURGA", PURGA_NEBU_S * 1000)
    elif purga_fase == 3:
        nebu_f.off()                       # ACCION NEBU_F OFF
        servo_dren.ir("ABIERTO")           # ACCION drenaje abierto
        p4("Purga", "Drenando camara...", "", 0)
        oled_proceso("PURGA", "Drenando", "camara...")
        _entrar("PURGA", TIEMPO_DRENADO_MS)
    else:
        servo_dren.ir("CERRADO")           # ACCION drenaje cerrado
        set_purga(False)                   # FLASH: tanque purgado
        en_purga = False
        if purga_auto:
            purga_auto = False
            finalizar()                    # page3 (motivo del M7)
        else:
            seleccionar(sel)               # sigue el ciclo elegido


def iniciar_dosificacion():
    """ETAPA DOSIFICANDO (page4): ACCION drenaje cerrado + bomba del bote
    ON hasta que el tanque comun diga lleno (NIV_TC), con
    TIEMPO_MAX_LLENADO_MS de seguro. Si el comun ya estaba lleno no
    bombea. Tambien es la etapa a la que regresa la pausa por bote
    vacio."""
    global uso_liquido
    tanque = MATERIALES[sel][3]
    leds_off()
    servo_dren.ir("CERRADO")
    uso_liquido = True                     # drenar al final
    if not FLOTADORES_FORZAR_OK and comun.estado:
        print("[LLENADO] el tanque comun ya estaba lleno")
        _fin_dosificacion()
        return
    bombas[tanque].on()                    # ACCION bomba ON
    marcar_activo()                        # FLASH: por si se va la luz
    set_num("tContador.pco", AMBAR)
    p4("Llenando tanque comun", "Bomba del bote de " + TANQUES_UI[tanque][0],
       "", 0)
    oled_proceso(nom_corto, "Llenando", "tanque comun")
    _entrar("DOSIFICANDO", TIEMPO_MAX_LLENADO_MS)


def _fin_dosificacion():
    """Tanque comun lleno: ACCION bomba OFF y sigue a precalentar o al
    ciclo. Si se cargo cloro (M7) queda la purga pendiente en flash."""
    bombas[MATERIALES[sel][3]].off()
    if MATERIALES[sel][1] == "QUIM":
        set_purga(True)                    # FLASH: cloro en el tanque
    iniciar_precalentamiento_o_ciclo()


def llenado_fallido():
    """El tanque comun no dijo 'lleno' en TIEMPO_MAX_LLENADO_MS (la bomba
    ya esta OFF). FLASH cuenta la falla y hace el guardado seguro ->
    page3 'Llenado fallido'. No se aplica nada."""
    control["fallas_llenado"] += 1
    guardar_contadores()
    print("[LLENADO] FALLA: el tanque comun no se lleno (revisa bomba, "
          "manguera o sensor NIV_TC)")
    iniciar_guardado("FALLA")


def iniciar_precalentamiento_o_ciclo():
    """ETAPA PRECALENTANDO (page4): ACCION pistola ON segun la tabla de
    precalentamiento. Si no hace falta (o es NEBU_F), salta al ciclo."""
    global uso_nebu
    metodo, nebu_s = MATERIALES[sel][1], MATERIALES[sel][4]
    precal = calcular_precalentamiento() \
        if nebu_s and metodo != "QUIM" else 0      # el frio no calienta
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
    if ciclo_total - ciclo_restante < ciclo_calent:
        return "Calentando UV"
    return "Desinfectando"


def iniciar_ciclo():
    """ETAPA CICLO (page2), seguro cerrado:
    UV       -> ACCION eje a desplegado (-80) + rele UV ON todo el ciclo
                (exposicion + calentamiento solo si es la primera carga).
    SALES    -> ACCION pistola ON nebu_s (spray directo).
    QUIM     -> ACCION NEBU_F ON nebu_s (cloro en frio).
    LIMPIEZA -> ACCION pistola ON nebu_s con agua (enjuague).
    En liquidos el ciclo dura lo mismo que el spray. Los usos (M4-M7) se
    cuentan aqui, al empezar el spray."""
    global ciclo_restante, t_seg, nebu_fin, ciclo_total, ciclo_calent
    global t_uv_on, uso_nebu, resist_usada, nebu_act
    nombre, metodo, ciclo_s, _, nebu_s = MATERIALES[sel]
    puerta_bloquear()
    servo_dren.ir("CERRADO")
    ciclo_calent = calcular_calentamiento_uv() if metodo == "UV" else 0
    ciclo_restante = ciclo_s + ciclo_calent
    ciclo_total = max(1, ciclo_restante)
    t_seg = time.ticks_ms()
    nebu_fin = None
    if metodo == "UV":
        eje_uv.ir_a(ANGULO_ACTIVADO)
        rele_uv.on()
        t_uv_on = t_seg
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
        nebu_fin = time.ticks_add(t_seg, nebu_s * 1000)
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
    UV      -> foco a guardado (35) y TIEMPO_GUARDAR_EJE_MS.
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
        espera = TIEMPO_GUARDAR_EJE_MS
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
    """ACCION drenaje abierto TIEMPO_DRENADO_MS (2a parte del guardado)."""
    global drenar_pendiente, drenando
    drenar_pendiente = False
    drenando = True
    servo_dren.ir("ABIERTO")
    p4(titulo_guardado, "Drenando camara...", "", 0)
    oled_proceso(cab_guardado, "Drenando", "camara...")
    _entrar("GUARDANDO", TIEMPO_DRENADO_MS)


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
    mostrar_final()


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
        oled_completado("COMPLETADO", "Limpieza", "terminada")
    else:
        t, l1, l2 = _OLED_FIN.get(guardado_motivo, _OLED_FIN["FIN"])
        oled_completado(t, l1, l2)
    flush_uart()
    _entrar("FINALIZADO")
    gc.collect()


def iniciar_aviso_limpieza():
    """ETAPA AVISO_LIMPIEZA (page4, sin boton): ya van USOS_PARA_LIMPIEZA
    ciclos sin limpieza y se eligio M4-M7. No se carga nada y el seguro
    sigue abierto. TIEMPO_AVISO_LIMPIEZA_MS y regresa al menu: solo pasan
    el M8 (Limpieza manual) y los UV."""
    leds_on()                              # ACCION LEDs: no hay proceso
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
    TIEMPO_DRENADO_MS. No lee la Nextion (no se puede cancelar)."""
    todo_off()
    leds_off()
    puerta_bloquear()
    eje_uv.ir_a(ANGULO_GUARDADO)
    servo_dren.ir("ABIERTO")               # ACCION drenaje abierto
    ir_pagina(4)
    p4_cancelar(False)
    set_num("tContador.pco", AMBAR)
    p4(titulo, detalle, "", 0)
    oled_proceso(cab, "Drenando", "camara...")
    ms = TIEMPO_DRENADO_MS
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
    toque), bloqueo global si los 3 botes estan vacios, o splash."""
    global guardado_motivo
    if _corte_al_arrancar:
        guardado_motivo = "CORTE"
        mostrar_final()
    elif BLOQUEAR_TODO_SI_TODOS_VACIOS and vacios:
        entrar_bloqueo("GLOBAL")
    else:
        iniciar_splash()

# ── Lo que pasa en cada vuelta del loop segun el estado ──────────────

def tick_estado(ahora, cmds):
    global ciclo_restante, t_seg, nebu_fin, t_listo, _t_checks, _reanudar

    # PASO A PASO: etapa terminada esperando el Enter (solo CANCEL pasa)
    if _pend_fn is not None:
        if "CANCEL" in cmds and estado in _ACTIVOS:
            iniciar_guardado("CANCEL")         # _entrar borra la pausa
        else:
            oled_tick(ahora, 100, 0)
        return

    # Pantallas de espera: revisan si los 3 botes se vaciaron
    if estado in _ESPERA:
        if estado != "FINALIZADO" and BLOQUEAR_TODO_SI_TODOS_VACIOS \
                and vacios:
            entrar_bloqueo("GLOBAL")
            return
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

    # BLOQUEO: espera a que regrese el nivel, CANCEL o timeout
    if estado == "BLOQUEO":
        if time.ticks_diff(ahora, _t_checks) >= 1000:
            _t_checks = ahora               # 1 vez/s
            p4_checks()
        listo = (not vacios) if bloqueo == "GLOBAL" \
            else flotadores[bloqueo].ok()
        if listo and t_listo is None:
            t_listo = ahora
            p4("Listo", "Nivel recuperado", "OK")
            set_num("tContador.pco", VERDE)
            oled_bloqueo("Nivel OK", "Continuando...", alerta=False)
        if t_listo is not None and \
                time.ticks_diff(ahora, t_listo) >= TIEMPO_LISTO_MS:
            if _reanudar is not None:          # PAUSA: regresa a la etapa
                fn, _reanudar = _reanudar, None
                fn()
            else:
                iniciar_splash()               # bloqueo global
        elif "CANCEL" in cmds:
            if _reanudar is not None:
                _reanudar = None
                iniciar_guardado("CANCEL")     # -> page3
            else:
                iniciar_splash()
        elif _reanudar is not None and \
                _transcurrido() >= BLOQUEO_TIMEOUT_MS:
            _reanudar = None
            iniciar_guardado("CANCEL")         # nadie relleno
        else:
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
            if flotadores[tanque].ok():
                _pausa("VALIDANDO", iniciar_dosificacion)
            else:
                entrar_bloqueo(tanque, iniciar_dosificacion)

    elif estado == "DOSIFICANDO":
        p = _pct()
        set_progreso(p)
        oled_tick(ahora, p, _restante_s())
        r = _llenado_tick(MATERIALES[sel][3])
        if r == 1:
            _pausa("DOSIFICANDO", _fin_dosificacion)   # comun lleno
        elif r == 2:
            entrar_bloqueo(MATERIALES[sel][3], iniciar_dosificacion)
        elif r == 3:
            llenado_fallido()

    elif estado == "PRECALENTANDO":
        p, s = _pct(), _restante_s()
        set_segundos("tContador", s)
        set_progreso(p)
        oled_tick(ahora, p, s)
        if _transcurrido() >= dur:
            _pausa("PRECALENTANDO", iniciar_ciclo)

    elif estado == "CICLO":
        if nebu_fin is not None and time.ticks_diff(ahora, nebu_fin) >= 0:
            nebu_act.off()                     # ACCION spray OFF
            nebu_fin = None
            print("[CICLO] spray terminado")
            reporte_salidas("CICLO sin spray")     # CONSOLA
            oled_fase(_fase_ciclo())
        if time.ticks_diff(ahora, t_seg) >= 1000:
            t_seg = time.ticks_add(t_seg, 1000)    # sin deriva acumulada
            ciclo_restante -= 1
            set_texto("lblTiempo", formatear_tiempo(max(0, ciclo_restante)))
            if ciclo_restante <= 0:
                _pausa("CICLO", _guardar_fin)
                return
            oled_fase(_fase_ciclo())
        oled_tick(ahora, 100 * (ciclo_total - ciclo_restante) // ciclo_total,
                  ciclo_restante)

    elif estado == "GUARDANDO":
        p, s = _pct(), _restante_s()
        set_segundos("tContador", s)
        set_progreso(p)
        oled_tick(ahora, p, s)
        if _transcurrido() >= dur and eje_uv.en_destino():
            if drenar_pendiente:
                _pausa("GUARDANDO (apagado)", _abrir_drenaje)
            else:
                _pausa("GUARDANDO", _fin_guardado)

    elif estado == "PURGA":
        p, s = _pct(), _restante_s()
        set_segundos("tContador", s)
        set_progreso(p)
        oled_tick(ahora, p, s)
        if purga_fase == 1:
            r = _llenado_tick("agua")
            if r == 1:
                _pausa("PURGA llenado", purga_siguiente)
            elif r == 2:
                entrar_bloqueo("agua", _reanudar_purga)
            elif r == 3:
                llenado_fallido()
        elif _transcurrido() >= dur:
            _pausa("PURGA fase %d" % purga_fase, purga_siguiente)

    elif estado == "AVISO_LIMPIEZA":           # sin Cancelar: solo espera
        oled_tick(ahora)
        if _transcurrido() >= dur:
            iniciar_menu()                     # sigue bloqueado hasta el M8

# ═════════════════════════════════════════════════════════════════════
# ARRANQUE (BOOT, page4 "Inicializando")
# ═════════════════════════════════════════════════════════════════════

print("=== Camara de Sanitizado SUNNYRAIN v1.1%s ===" %
      (" MODO PRUEBAS" if MODO_PRUEBAS else ""))
print("[PASO] modo MANUAL: Enter = siguiente etapa, a = automatico, "
      "m = manual")
todo_off()
puerta_bloquear()
servo_dren.ir("CERRADO")         # ACCION drenaje cerrado desde el inicio
migrar_flash()                   # FLASH: nombres del prototipo -> SUNNYRAIN

# Arranque = resistencia fria: el ESP32 no tiene reloj con bateria y no
# sabe cuanto estuvo apagado. FLASH: se reescribe /sunnyrain_estado.txt en
# cada arranque (los contadores, usos y purga NO se tocan).
_escribir_bucket(MAX_BUCKETS)
print("[FLASH] arranque: resistencia fria (precalentamiento largo)")
leer_contadores()
print("[FLASH] ciclos: %d completados, %d cancelados, %d llenados "
      "fallidos" % (control["ciclos_completados"],
                    control["ciclos_cancelados"],
                    control["fallas_llenado"]))
usos_sin_limpieza = _leer_usos()
purga_pendiente = _leer_purga()
if purga_pendiente:
    print("[FLASH] purga pendiente (quedo cloro de un M7)")
print("[FLASH] usos sin limpieza: %d de %d" %
      (usos_sin_limpieza, USOS_PARA_LIMPIEZA))
if FLOTADORES_FORZAR_OK:
    print("[NIVEL] sensores FORZADOS (banco de pruebas sin liquido)")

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

leds_on()                        # ACCION LEDs: maquina encendida
ir_pagina(4)
p4_cancelar(False)               # UART: el arranque no se cancela
set_num("tContador.pco", AMBAR)

# Homing en dos pasos: base (0) TIEMPO_HOMING_BASE_MS y luego guardado
# (35), para no forzar el foco desde una posicion desconocida de golpe.
_entrar("BOOT", TIEMPO_BOOT_MIN_MS)
eje_uv.ir_a(ANGULO_BASE)
_homing_guardado = False
p4("Inicializando", "MODO PRUEBAS: tiempos cortos" if MODO_PRUEBAS
   else "Preparando sistema...", "", 0)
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
    tick_teclado()                       # TECLADO: Enter / a / m
    if estado == "BOOT" and _pend_fn is None and \
            _transcurrido() >= dur and eje_uv.en_destino():
        _pausa("BOOT", _salir_boot)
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
        tick_teclado()                         # TECLADO: Enter / a / m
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
        if hasattr(sys, "print_exception"):
            sys.print_exception(e)             # linea exacta en Thonny
        try:
            _activo_err = estado in _ACTIVOS or \
                (estado == "BLOQUEO" and _reanudar is not None)
            if _activo_err and _errores_seguidos < 2:
                # Primer error a medio ciclo: guardado seguro normal. Se
                # asume lo peor (hubo spray y liquido), salvo en UV.
                _reanudar = None
                if sel and MATERIALES[sel][1] != "UV":
                    uso_nebu = uso_liquido = True
                iniciar_guardado("ERROR")
            elif _activo_err or estado == "GUARDANDO":
                # Fallo otra vez (o fallo el guardado): secuencia fija
                # bloqueante y page3 (el seguro sigue cerrado).
                _reanudar = None
                secuencia_segura("Error", "Asegurando camara...", "ERROR")
                guardado_motivo = "ERROR"
                finalizar()
            elif estado == "FINALIZADO":       # el seguro sigue cerrado
                mostrar_final()
            else:                              # SPLASH/MENU/BLOQUEO global
                eje_uv.ir_a(ANGULO_GUARDADO)
                servo_dren.ir("CERRADO")
                time.sleep_ms(500)
                iniciar_splash()
        except Exception as e2:
            todo_off()                         # el seguro queda como
            print("[ERROR] al recuperar:", e2) # estaba (cerrado = seguro)
