# Firmware

Firmware del controlador de SUNNYRAIN en **MicroPython** para **ESP32-S3-DevKitC-1 (N8R8)**.
Solo existe la versión en MicroPython (no hay versión en C).

- Versión actual: **SUNNYRAIN v1.2**
- Periféricos: pantalla táctil **Nextion NX4832K035** (UART, fija a **9600 baud**) y OLED **SH1106 1.3"** (I2C).
- Canales y señales del esquemático **SunnRain V5** ([`../hardware/sunnrain-pcb/`](../hardware/sunnrain-pcb/)); los GPIO se reasignaron en la v1.2.

## Archivos

| Archivo | Uso |
|---|---|
| `SUNNYRAIN.py` | Firmware de producción. Se copia a la flash como `main.py` |
| `SUNNYRAIN_pruebas.py` | Mismo firmware con `MODO_PRUEBAS = True` (ciclos UV cortos), `FLOTADORES_FORZAR_OK = True` (botes siempre con líquido y tanque común simulado), 30 s de contacto después del spray en M4-M7 y modo **paso a paso** por la consola de Thonny: Enter = siguiente etapa, `a` = automático, `m` = manual, con reporte de pines. Solo para banco **sin cargas** conectadas. |

Dependencia: `sh1106.py` (driver de [robert-hh](https://github.com/robert-hh/SH1106)) debe estar en la flash del ESP32.

## Cómo cargar

1. Grabar MicroPython para ESP32-S3 (variante SPIRAM/octal para N8R8).
2. Con Thonny, copiar `sh1106.py` a la flash.
3. Copiar `SUNNYRAIN.py` a la flash como **`main.py`** para que arranque solo.

## Asignación de pines (v1.2)

Cada salida pasa por un optoacoplador **4N25** (canal CHn) hacia MOSFET IRLZ44N, relé o servo. Los canales y las señales son los del esquemático SunnRain V5; en la v1.2 cambió el GPIO que maneja cada uno.

| GPIO | Señal | Canal | Función |
|---|---|---|---|
| 12 | BOM1 | CH1 | Bomba de agua (5 V) |
| 13 | BOM2 | CH2 | Bomba de sales (5 V) |
| 14 | BOM3 | CH3 | Bomba de cloro diluido (5 V) |
| 11 | DREN | CH4 | Servo MG90S de drenaje |
| 10 | NEBULA | CH5 | Relé K1 → pistola nebulizadora Steren (1200 W) |
| 9 | LUV | CH6 | Relé K2 → balastra de la lámpara UV-C |
| 46 | SERD/R | CH7 | Servo MG996R derecho (A) del eje UV |
| 3 | SERI/L | CH8 | Servo MG996R izquierdo (B) del eje UV (espejo) |
| 8 | SECURITY | CH9 | Servo MG90S del seguro de puerta |
| 16 / 15 / 7 | LED1-3 | CH10-12 | Iluminación 12 V |
| 6 | NEBU_F | CH13 | 4N25 nuevo → nebulizador en frío |
| 17 / 18 | NEX_TX / NEX_RX | — | UART1 a la Nextion |
| 1 / 2 | OL_SCL / OL_SDA | — | I2C0 a la OLED (J4) |
| 40 / 41 / 42 | NIV_T1-3 | — | Sensores de los botes de agua / sales / cloro (J8) |
| 5 | NIV_TC | — | Sensor del tanque común (J8) |

GPIO46 y GPIO3 son pines de *strapping*: el 46 debe quedar en BAJO al arrancar (sin pull-up; el LED del 4N25 a GND lo mantiene bajo) y los servos no reciben pulso hasta la primera orden.

Libres: 4, 21, 38, 39, 47, 48. No usar: 0 (BOOT), 45 (strapping), 19/20 (USB), 43/44 (consola), 35-37 (PSRAM).

### Sensores de nivel (J8)

Sensores mecánicos con pull-down externo de 1 kΩ. Solo detectan si hay o no hay líquido.

| Sensor | GPIO | Abierto | Cerrado |
|---|---|---|---|
| Botes de 300 ml NIV_T1/T2/T3 | 40 / 41 / 42 | Hay líquido | Vacío (cae el contrapeso) |
| Tanque común NIV_TC | 5 | Vacío | Lleno (sube el flotador) |

## Ciclos

| Comando | Material | Método | Spray | Duración total |
|---|---|---|---|---|
| M1 | Tela / Ropa | UV | — | 900 s |
| M2 | Lentes / Gafas | UV | — | 240 s |
| M3 | Audífonos | UV | — | 420 s |
| M4 | Cerámica / Utensilios | Sales (pistola) | 35 s | 600 s |
| M5 | Billetera / Cuero | Sales (pistola) | 35 s | 600 s |
| M6 | Cepillos / Plástico | Sales (pistola) | 35 s | 720 s |
| M7 | Nebulización en frío | Cloro diluido (NEBU_F) | 20 s | 600 s |
| M8 | Limpieza de la resistencia | Agua (pistola) | 30 s | 30 s (sin contacto) |

- **Tiempo de contacto:** después del spray la cámara queda cerrada y con todo apagado hasta completar la duración total (fase «Actuando» en la OLED; page2 sigue con la cuenta regresiva). Con `CONTACTO_ACTIVO = False` todos los ciclos de líquido terminan al acabar el spray. Cancelar durante el contacto pasa al guardado y a page3 «Proceso cancelado».
- **Guardado:** 10 s con todo apagado y 20 s de drenaje.
- **UV:** se suma el calentamiento de la lámpara (60 s) solo en la primera carga. Los tiempos UV siguen **PENDIENTES** de validar (dosis estimada con Philips TUV 8W; medir con radiómetro o tarjetas UV-C).
- En `SUNNYRAIN_pruebas.py` los ciclos UV duran 30 s, 45 s y 1 min (con 10 s de calentamiento) y M4-M7 tienen 30 s de contacto después del spray.

## Funcionamiento

```
SPLASH → MENU → VALIDANDO → DOSIFICANDO → PRECALENTANDO → CICLO → GUARDANDO [→ PURGA si fue M7]
       → FINALIZADO (page3, espera el toque) → SPLASH (abre el seguro)
```

- **Llenado por sensor:** la bomba del bote trabaja hasta que el tanque común marca «lleno». Si no se llena en **15 s**, la bomba se apaga, se hace el guardado seguro y page3 muestra «Llenado fallido» (se cuenta en flash).
- **Pausa por bote vacío:** si un bote se vacía a media carga (o en la purga), la bomba se apaga y el proceso queda en pausa con el seguro cerrado. Al rellenar, regresa a la misma etapa. Si nadie rellena en 60 s, se cancela.
- **Purga automática después de cada M7:** carga agua hasta «lleno», la nebuliza con NEBU_F 20 s y drena, antes de page3. La purga queda pendiente desde que se enciende la bomba de cloro, así que un M7 cancelado o fallido a media carga también se purga.
- **Líquido del tanque común:** se guarda en flash qué líquido quedó en el común. Si un ciclo necesita otro líquido (sales o cloro distinto), primero se purga con agua. Si el común ya está lleno con el mismo líquido, el ciclo se salta la carga.
- **Seguro de puerta:** se cierra al elegir un ciclo y **solo se abre en el splash**, después del toque en page3. Cancelar, un error, un llenado fallido o un corte de luz también terminan en page3 (`lblFin` cambia de texto: «Proceso cancelado», «Detenido por error», «Llenado fallido») y esperan el toque.
- **Mantenimiento:** cada ciclo M4-M7 suma un uso al empezar el spray. Con 3 usos se pide la Limpieza manual (M8) y se bloquean M4-M7 hasta hacerla.
- **Corte de luz:** `/sunnyrain_activo.txt` marca un ciclo en curso; al arrancar, si existe, se asegura la cámara y se termina en page3.
- **Memoria flash:** contadores (completados, cancelados y llenados fallidos), usos, purga pendiente, líquido del tanque común y tiempo sin uso se guardan en `/sunnyrain_*.txt`.
- **Reposo:** tras 60 s sin uso se apagan Nextion, OLED y LEDs. Si la pantalla se duerme en page3, al despertar regresa a page3.
- **Paro de emergencia:** botón RESET del ESP32 (los 4N25 quedan apagados).

## Trabajo futuro

- Desagüe del tanque común: hoy, si queda otro líquido, se purga con agua y solo se avisa en consola.
- Decidir si la pistola se apaga cuando el tanque común se vacía.
- Ajustar la duración del spray de la pistola frente a la de NEBU_F.
- Verificar en la Nextion que los textos de `lblFin` quepan.

## Historial

Ver [`CHANGELOG.md`](CHANGELOG.md).
