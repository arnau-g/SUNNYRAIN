# Firmware

Firmware del controlador de SUNNYRAIN en **MicroPython** para **ESP32-S3-DevKitC-1 (N8R8)**.
Solo existe la versión en MicroPython (no hay versión en C).

- Versión actual: **SUNNYRAIN v1.1**
- Periféricos: pantalla táctil **Nextion NX4832K035** (UART, fija a **9600 baud**) y OLED **SH1106 1.3"** (I2C).
- Pines tomados del esquemático **SunnRain V5** ([`../hardware/sunnrain-pcb/`](../hardware/sunnrain-pcb/)).

## Archivos

| Archivo | Uso |
|---|---|
| `SUNNYRAIN.py` | Firmware de producción. Se copia a la flash como `main.py` |
| `SUNNYRAIN_pruebas.py` | Mismo firmware con `MODO_PRUEBAS = True` (ciclos UV cortos), `FLOTADORES_FORZAR_OK = True` (botes siempre con líquido y tanque común simulado) y modo **paso a paso** por la consola de Thonny: Enter = siguiente etapa, `a` = automático, `m` = manual, con reporte de pines. Solo para banco **sin cargas** conectadas. |

Dependencia: `sh1106.py` (driver de [robert-hh](https://github.com/robert-hh/SH1106)) debe estar en la flash del ESP32.

## Cómo cargar

1. Grabar MicroPython para ESP32-S3 (variante SPIRAM/octal para N8R8).
2. Con Thonny, copiar `sh1106.py` a la flash.
3. Copiar `SUNNYRAIN.py` a la flash como **`main.py`** para que arranque solo.

## Asignación de pines (SunnRain V5)

Cada salida pasa por un optoacoplador **4N25** (canal CHn) hacia MOSFET IRLZ44N, relé o servo.

| GPIO | Señal | Canal | Función |
|---|---|---|---|
| 5 | BOM1 | CH1 | Bomba de agua (5 V) |
| 6 | BOM2 | CH2 | Bomba de sales (5 V) |
| 7 | BOM3 | CH3 | Bomba de cloro diluido (5 V) |
| 8 | DREN | CH4 | Servo MG90S de drenaje |
| 11 | NEBULA | CH5 | Relé K1 → pistola nebulizadora Steren (1200 W) |
| 9 | LUV | CH6 | Relé K2 → balastra de la lámpara UV-C |
| 13 | SERD/R | CH7 | Servo MG996R A del eje UV |
| 14 | SERI/L | CH8 | Servo MG996R B del eje UV (espejo) |
| 4 | SECURITY | CH9 | Servo MG90S del seguro de puerta |
| 21 / 39 / 38 | LED1-3 | CH10-12 | Iluminación 12 V |
| 15 | NEBU_F | CH13 | 4N25 nuevo → nebulizador en frío |
| 17 / 18 | NEX_TX / NEX_RX | — | UART1 a la Nextion |
| 1 / 2 | OL_SCL / OL_SDA | — | I2C0 a la OLED (J4) |
| 40 / 41 / 42 | NIV_T1-3 | — | Sensores de los botes de agua / sales / cloro (J8) |
| 12 | NIV_TC | — | Sensor del tanque común (J8) |

Libres: 10, 16, 47, 48. No usar: 0 (BOOT), 3/45/46 (strapping), 19/20 (USB), 43/44 (consola), 35-37 (PSRAM).

### Sensores de nivel (J8)

Sensores mecánicos con pull-down externo de 1 kΩ. Solo detectan si hay o no hay líquido.

| Sensor | GPIO | Abierto | Cerrado |
|---|---|---|---|
| Botes de 300 ml NIV_T1/T2/T3 | 40 / 41 / 42 | Hay líquido | Vacío (cae el contrapeso) |
| Tanque común NIV_TC | 12 | Vacío | Lleno (sube el flotador) |

## Ciclos

| Comando | Material | Método | Duración | Bote |
|---|---|---|---|---|
| M1 | Tela / Ropa | UV | 900 s | — |
| M2 | Lentes / Gafas | UV | 240 s | — |
| M3 | Audífonos | UV | 420 s | — |
| M4 | Cerámica / Utensilios | Sales (pistola) | 35 s de spray | sales |
| M5 | Billetera / Cuero | Sales (pistola) | 35 s de spray | sales |
| M6 | Cepillos / Plástico | Sales (pistola) | 35 s de spray | sales |
| M7 | Nebulización en frío | Cloro diluido (NEBU_F) | 20 s de spray | cloro |
| M8 | Limpieza de la resistencia | Agua (pistola) | 30 s de spray | agua |

- **Spray directo:** los ciclos de líquido terminan al acabar el spray, sin tiempo de contacto con la puerta cerrada ni espera de niebla. Después viene el guardado: 10 s con todo apagado y 20 s de drenaje.
- **UV:** se suma el calentamiento de la lámpara (60 s) solo en la primera carga. Los tiempos UV siguen **PENDIENTES** de validar (dosis estimada con Philips TUV 8W; medir con radiómetro o tarjetas UV-C).
- En `SUNNYRAIN_pruebas.py` los ciclos UV duran 30 s, 45 s y 1 min (con 10 s de calentamiento).

## Funcionamiento

```
SPLASH → MENU → VALIDANDO → DOSIFICANDO → PRECALENTANDO → CICLO → GUARDANDO [→ PURGA si fue M7]
       → FINALIZADO (page3, espera el toque) → SPLASH (abre el seguro)
```

- **Llenado por sensor:** la bomba del bote trabaja hasta que el tanque común marca «lleno». Si no se llena en **15 s**, la bomba se apaga, se hace el guardado seguro y page3 muestra «Llenado fallido» (se cuenta en flash).
- **Pausa por bote vacío:** si un bote se vacía a media carga (o en la purga), la bomba se apaga y el proceso queda en pausa con el seguro cerrado. Al rellenar, regresa a la misma etapa. Si nadie rellena en 60 s, se cancela.
- **Purga automática después de cada M7:** carga agua hasta «lleno», la nebuliza con NEBU_F 20 s y drena, antes de page3. La purga antes de un ciclo de sales o del M8 queda como respaldo si quedó pendiente.
- **Seguro de puerta:** se cierra al elegir un ciclo y **solo se abre en el splash**, después del toque en page3. Cancelar, un error, un llenado fallido o un corte de luz también terminan en page3 (`lblFin` cambia de texto: «Proceso cancelado», «Detenido por error», «Llenado fallido») y esperan el toque.
- **Mantenimiento:** cada ciclo M4-M7 suma un uso al empezar el spray. Con 3 usos se pide la Limpieza manual (M8) y se bloquean M4-M7 hasta hacerla.
- **Corte de luz:** `/sunnyrain_activo.txt` marca un ciclo en curso; al arrancar, si existe, se asegura la cámara y se termina en page3.
- **Memoria flash:** contadores (completados, cancelados y llenados fallidos), usos, purga pendiente y tiempo sin uso se guardan en `/sunnyrain_*.txt`.
- **Reposo:** tras 60 s sin uso se apagan Nextion, OLED y LEDs. Si la pantalla se duerme en page3, al despertar regresa a page3.
- **Paro de emergencia:** botón RESET del ESP32 (los 4N25 quedan apagados).

## Trabajo futuro

- Definir qué hacer con el líquido que queda en el tanque común entre ciclos.
- Decidir si la pistola se apaga cuando el tanque común se vacía.
- Ajustar la duración del spray de la pistola frente a la de NEBU_F.
- Verificar en la Nextion que los textos de `lblFin` quepan.

## Historial

Ver [`CHANGELOG.md`](CHANGELOG.md). El detalle completo de cada versión está en el encabezado de `SUNNYRAIN.py`.
