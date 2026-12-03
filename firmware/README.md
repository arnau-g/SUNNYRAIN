# Firmware

Firmware del controlador de SUNNYRAIN en **MicroPython** para **ESP32-S3-DevKitC-1 (N8R8)**.
Solo existe la versión en MicroPython (no hay versión en C).

- Versión actual: **SUNNYRAIN v1.2**
- Periféricos: pantalla táctil **Nextion NX4832K035** (UART, fija a **9600 baud**) y OLED **SH1106 1.3"** (I2C).
- Pines tomados del esquemático **SunnRain V5** ([`../hardware/sunnrain-pcb/`](../hardware/sunnrain-pcb/)).

## Archivos

| Archivo | Uso |
|---|---|
| `SUNNYRAIN.py` | Firmware de producción. Se copia a la flash como `main.py` |
| `SUNNYRAIN_pruebas.py` | Mismo firmware con `MODO_PRUEBAS = True` (ciclos UV cortos y M4-M7 de 30 s en total), sensores de nivel reales y modo **paso a paso** por la consola de Thonny: Enter = siguiente etapa, `a` = automático, `m` = manual, con reporte de pines. Solo para banco. |

Dependencia: `sh1106.py` (driver de [robert-hh](https://github.com/robert-hh/SH1106)) debe estar en la flash del ESP32.

## Cómo cargar

1. Grabar MicroPython para ESP32-S3 (variante SPIRAM/octal para N8R8).
2. Con Thonny, copiar `sh1106.py` a la flash.
3. Copiar `SUNNYRAIN.py` a la flash como **`main.py`** para que arranque solo.

## Asignación de pines (SunnRain V5)

Cada salida pasa por un optoacoplador **4N25** (canal CHn) hacia MOSFET IRLZ44N, relé o servo.

| GPIO | Señal | Canal | Función |
|---|---|---|---|
| 12 | BOM1 | CH1 | Bomba de agua (5 V) |
| 13 | BOM2 | CH2 | Bomba de sales (5 V) |
| 14 | BOM3 | CH3 | Bomba de cloro diluido (5 V) |
| 11 | DREN | CH4 | Servo MG90S de drenaje |
| 10 | NEBULA | CH5 | Relé K1 → pistola nebulizadora Steren (1200 W) |
| 9 | LUV | CH6 | Relé K2 → balastra de la lámpara UV-C |
| 46 | SERD/R | CH7 | Servo MG996R A del eje UV (derecho) |
| 3 | SERI/L | CH8 | Servo MG996R B del eje UV (izquierdo, espejo) |
| 8 | SECURITY | CH9 | Servo SG90 del seguro de puerta |
| 16 / 15 / 7 | LED1-3 | CH10-12 | Iluminación 12 V |
| 6 | NEBU_F | CH13 | 4N25 nuevo → nebulizador en frío |
| 17 / 18 | NEX_TX / NEX_RX | — | UART1 a la Nextion |
| 4 / 5 | OL_SCL / OL_SDA | — | I2C0 a la OLED (J4) |
| 40 / 41 / 42 | NIV_T1-3 | — | Sensores de los botes de agua / sales / cloro (J8) |
| 39 | NIV_TC | — | Sensor del tanque común (J8) |

Los cuatro sensores de nivel (39-42) quedan juntos en el header J3 de la DevKitC-1.

Libres: 1, 2, 21, 38, 47, 48. No usar: 0 (BOOT), 45 (strapping), 19/20 (USB), 43/44 (consola), 35-37 (PSRAM).

Los servos del eje usan GPIO46 y GPIO3, que son de strapping. Para el arranque normal no importan (basta GPIO0 en alto); el 46 solo debe estar en bajo al flashear MicroPython en modo descarga, y el LED del 4N25 a GND lo deja bajo (no le pongan pull-up). El firmware no manda pulso a los servos hasta la primera orden.

### Sensores de nivel (J8)

Sensores mecánicos con pull-down externo de 1 kΩ. Solo detectan si hay o no hay líquido.

| Sensor | GPIO | Abierto | Cerrado |
|---|---|---|---|
| Botes de 300 ml NIV_T1/T2/T3 | 40 / 41 / 42 | Hay líquido | Vacío (cae el contrapeso) |
| Tanque común NIV_TC | 39 | Vacío | Lleno (sube el flotador) |

El tanque común es «super sensible»: no tiene filtro de rebote y usa una interrupción (IRQ), así que cualquier pulso de lleno, por corto que sea, corta la bomba. El pulso se rearma justo antes de cada llenado.

## Ciclos

| Comando | Material | Método | Spray | Contacto | Duración total | Bote |
|---|---|---|---|---|---|---|
| M1 | Tela / Ropa | UV | — | — | 900 s | — |
| M2 | Lentes / Gafas | UV | — | — | 240 s | — |
| M3 | Audífonos | UV | — | — | 420 s | — |
| M4 | Cerámica / Utensilios | Sales | 10 s (pistola) | Sí | 60 s | sales |
| M5 | Billetera / Cuero | Sales | 10 s (pistola) | Sí | 60 s | sales |
| M6 | Cepillos / Plástico | Sales | 10 s (pistola) | Sí | 60 s | sales |
| M7 | Nebulización en frío | Cloro diluido | 20 s (NEBU_F) | Sí | 600 s | cloro |
| M8 | Limpieza de la resistencia | Agua | 10 s (pistola) | No | 10 s | agua |

**Los tiempos de contacto dependen de la ficha técnica del producto que se use** (concentración, superficie y nivel: sanitizar o desinfectar). El firmware solo los hace configurables en `MATERIALES`; los valores de la tabla son de demostración y están PENDIENTES de validar con la etiqueta del producto. Con 10 s de spray la cámara queda llena de niebla, y la niebla se asienta dentro de la misma fase «Actuando».

**Sensores y tiempos:** los sensores de nivel son de apoyo. Los de los botes pausan si detectan vacío; el del tanque común (el pivote) corta la bomba al llenarse. En paralelo el software valida por tiempo (VERIFICAR) y una persona decide. Como no hay sensor de vacío en el común y el drenaje puede perder un poco de líquido, por ahora el común se llena en cada ciclo; reutilizarlo cuando el líquido es el mismo queda para una versión posterior. Los tiempos del prototipo (pruebas y definitivo) son cortos con fines demostrativos.

- **Spray y tiempo de contacto:** cada ciclo de líquido aplica el spray directo. Si el ciclo tiene contacto, la cámara se queda cerrada, con todos los actuadores apagados, hasta completar la duración total (fase «Actuando» en la OLED; page2 sigue con la cuenta regresiva del total). Si no tiene contacto, termina al acabar el spray. No hay espera de niebla: después viene el guardado (10 s con todo apagado y 5 s de drenaje: el servo abre la manguera y la cierra, soltando el pulso).
- **Interruptores:** el contacto de cada ciclo se activa con el último campo de `MATERIALES` (única fuente de los tiempos). Con `CONTACTO_ACTIVO = False` todos los líquidos terminan al acabar el spray. CANCEL durante el contacto pasa al guardado y a page3 «Proceso cancelado».
- **UV:** primero el eje lleva el foco a la posición de listo (60°) y solo entonces se prende la lámpara; la cuenta regresiva empieza con la UV encendida. Al terminar se apaga la UV y el eje regresa a guardado (−50°). Ángulos del eje validados en banco: guardado −50°, base 0°, abierto 60°. Se suma el calentamiento de la lámpara (60 s) solo en la primera carga. Los tiempos UV siguen **PENDIENTES** de validar (dosis estimada con Philips TUV 8W; medir con radiómetro o tarjetas UV-C).
- En `SUNNYRAIN_pruebas.py` los ciclos UV duran 30 s, 45 s y 1 min (con 10 s de calentamiento) y M4-M7 duran 30 s en total, spray incluido, para demostración.

## Funcionamiento

```
SPLASH → MENU [→ PURGA si cambia el líquido] → VALIDANDO → DOSIFICANDO → PRECALENTANDO
       → CICLO (spray → Actuando) → GUARDANDO [→ PURGA si fue M7]
       → FINALIZADO (page3, espera el toque) → SPLASH (abre el seguro)
```

- **Llenado por sensor con seguro de tiempo (VERIFICAR):** la bomba del bote trabaja hasta que el tanque común marca «lleno». Si no lo marca en `TIEMPO_LLENADO_MS` + 1.5 s (pendiente de medir, 6 s), o ya marcaba «lleno» antes de bombear (sensor trabado), la bomba se apaga y page4 pide «Revisa tanque comun — Toca para continuar». Espera sin límite: un toque antes de 1 min sigue el ciclo sin bombear; después de 1 min la leyenda cambia a «Toca para cancelar» y el toque termina en «Llenado fallido» (guardado seguro, se cuenta en flash). Cancelar hace el guardado. El HMI debe mandar `prints "W",0` al tocar page4 (Touch Release Event de la página).
- **Pausa por bote vacío:** si un bote se vacía a media carga (o en la purga), la bomba se apaga y el proceso queda en pausa con el seguro cerrado. Al rellenar, regresa a la misma etapa. Si nadie rellena en 60 s, se cancela.
- **Purga automática después de cada M7:** carga agua hasta «lleno», la nebuliza con NEBU_F 2 s (PENDIENTE validar) y drena, antes de page3. La purga antes de un ciclo de sales o del M8 queda como respaldo si quedó pendiente.
- **Líquido del tanque común:** `/sunnyrain_comun.txt` registra el último líquido que entró al común (agua, sales o cloro). Antes de un ciclo de líquido se purga con agua si el común tenía sales o cloro distinto al del ciclo (si antes hubo agua, no se purga). El atajo de «común ya lleno» solo se toma si el líquido es el mismo. Al encender la bomba de cloro la purga queda pendiente en ese momento, así que un M7 cancelado a media carga también se purga.
- **Seguro de puerta:** se cierra al elegir un ciclo y **solo se abre en el splash**, después del toque en page3. Cancelar, un error, un llenado fallido o un corte de luz también terminan en page3 (`lblFin` cambia de texto: «Proceso cancelado», «Detenido por error», «Llenado fallido») y esperan el toque. El SG90 va a 90° con 2.5 ms (bloqueada) y a 10° con 1.61 ms (libre) y suelta el pulso 500 ms después de llegar.
- **Mantenimiento:** cada ciclo M4-M7 suma un uso al empezar el spray. Con 3 usos se pide la Limpieza manual (M8) y se bloquean M4-M7 hasta hacerla.
- **Corte de luz:** `/sunnyrain_activo.txt` marca un ciclo en curso; al arrancar, si existe, se asegura la cámara y se termina en page3.
- **Memoria flash:** contadores (completados, cancelados y llenados fallidos), usos, purga pendiente, líquido del tanque común y tiempo sin uso se guardan en `/sunnyrain_*.txt`.
- **Reposo:** tras 60 s sin uso se apagan Nextion, OLED y LEDs. Si la pantalla se duerme en page3, al despertar regresa a page3.
- **Paro de emergencia:** botón RESET del ESP32 (los 4N25 quedan apagados).

## Trabajo futuro

- **Desagüe del tanque común (PENDIENTE):** el común (~100 ml) puede quedar con el líquido del ciclo anterior. El firmware lo registra y purga con agua al cambiar de líquido, pero si el común ya marca «lleno» con otro líquido, la bomba no puede cambiarlo (NIV_TC solo detecta «lleno»); se avisa en la consola y el ciclo sigue con lo que hay.
- **Tiempos de contacto:** validar con la ficha técnica del producto (sales cuaternarias y cloro). En M5 (cuero) las sales cuaternarias no están validadas para superficies porosas.
- **DREN (GPIO11):** pasa a ser una válvula de estrangulamiento con servo sobre la manguera; confirmar si vacía la cámara, el tanque común o ambos (hoy la pantalla dice «Drenando cámara»).
- Validar en banco: precalentamiento corto (15 s), purga por NEBU_F (2 s) y M7 completo (NEBU_F aún sin probar con líquido).
- Verificar en la Nextion que los textos de `lblFin` quepan.

## Historial

Ver [`CHANGELOG.md`](CHANGELOG.md).
