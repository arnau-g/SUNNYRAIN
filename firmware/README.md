# Firmware

Firmware del controlador de SUNNYRAIN en **MicroPython** para **ESP32-S3-DevKitC-1 (N8R8)**.
Solo existe la versión en MicroPython (no hay versión en C).

- Versión actual: **SUNNYRAIN v1.0**
- Periféricos: pantalla táctil **Nextion NX4832K035** (UART) y OLED **SH1106 1.3"** (I2C).
- Pines tomados del esquemático **SunnRain V5** ([`../hardware/sunnrain-pcb/`](../hardware/sunnrain-pcb/)).

## Archivos

| Archivo | Uso |
|---|---|
| `SUNNYRAIN.py` | Firmware de producción (`MODO_PRUEBAS = False`) |
| `SUNNYRAIN_pruebas.py` | Mismo firmware con `MODO_PRUEBAS = True`: tiempos cortos y modo **paso a paso** desde la consola de Thonny (Enter = siguiente etapa, `a` = automático, `m` = manual). Solo para banco **sin cargas** conectadas. |

Dependencia: `sh1106.py` (driver de [robert-hh](https://github.com/robert-hh/SH1106)) debe estar en la flash del ESP32.

## Cómo cargar

1. Grabar MicroPython para ESP32-S3 (variante SPIRAM/octal para N8R8).
2. Con Thonny, copiar `sh1106.py` a la flash.
3. Copiar `SUNNYRAIN.py` a la flash como **`main.py`** para que arranque solo.

## Asignación de pines (SunnRain V5)

Cada salida pasa por un optoacoplador **4N25** (canal CHn) hacia MOSFET IRLZ44N, relé o servo.

| GPIO | Señal | Canal | Función |
|---|---|---|---|
| 5 | BOM1 | CH1 | Bomba de agua |
| 6 | BOM2 | CH2 | Bomba de sales |
| 7 | BOM3 | CH3 | Bomba de químico |
| 8 | DREN | CH4 | Servo MG90S de drenaje |
| 11 | NEBULA | CH5 | Relé K1 → pistola nebulizadora Steren (1200 W) |
| 9 | LUV | CH6 | Relé K2 → balastra de la lámpara UV-C |
| 13 | SERD/R | CH7 | Servo MG996R A del eje UV |
| 14 | SERI/L | CH8 | Servo MG996R B del eje UV (espejo) |
| 4 | SECURITY | CH9 | Servo MG90S del seguro de puerta |
| 21 / 39 / 38 | LED1-3 | CH10-12 | Iluminación 12 V |
| 15 | NEBU_F | (CH13, nuevo) | Nebulizador en frío — sin canal en la V5 todavía |
| 17 / 18 | NEX_TX / NEX_RX | — | UART1 a la Nextion |
| 1 / 2 | OL_SCL / OL_SDA | — | I2C0 a la OLED (J4) |
| 40 / 41 / 42 | NIV_T1-3 | — | Nivel de botes agua / sales / químico (J8) |
| 12 | NIV_TC | — | Nivel de cámara (se lee, uso por definir) |

Libres: 10, 16, 47, 48. No usar: 0 (BOOT), 3/45/46 (strapping), 19/20 (USB), 43/44 (consola), 35-37 (PSRAM).

## Ciclos

| Comando | Material | Método | Ciclo | Bote | Dosis | Nebulización |
|---|---|---|---|---|---|---|
| M1 | Tela / Ropa | UV | 900 s | — | — | — |
| M2 | Lentes / Gafas | UV | 240 s | — | — | — |
| M3 | Audífonos | UV | 420 s | — | — | — |
| M4 | Cerámica / Utensilios | Sales | 600 s | sales | 45 ml | 35 s |
| M5 | Billetera / Cuero | Sales | 600 s | sales | 45 ml | 35 s |
| M6 | Cepillos / Plástico | Sales | 720 s | sales | 45 ml | 35 s |
| M7 | Nebulización en frío | Químico | 600 s | químico | 45 ml | 120 s (NEBU_F) |
| M8 | Limpieza de resistencia | Agua | 30 s | agua | 45 ml | 30 s |

Todos los tiempos siguen marcados como **PENDIENTE** de validar en el código (dosis UV estimada con Philips TUV 8W; medir con radiómetro o tarjetas UV-C).

## Máquina de estados

Flujo general de un ciclo:

```
SPLASH → MENU → VALIDANDO → DOSIFICANDO → PRECALENTANDO → CICLO → GUARDANDO → FINALIZADO
                    │                                                   ▲
                    └── BLOQUEO (bote vacío / limpieza requerida)       └── CANCEL / ERROR
```

- **Seguridad:** sin sensor de puerta; el seguro lo da el servo. Paro de emergencia = botón RESET del ESP32 (los 4N25 quedan apagados).
- **Corte de luz:** `/sunnyrain_activo.txt` marca un ciclo en curso; al arrancar, si existe, se asegura la cámara (niebla + drenaje).
- **Memoria flash:** contadores, usos, purga pendiente y tiempo sin uso se guardan en `/sunnyrain_*.txt`. Al arrancar, `migrar_flash()` renombra los archivos de la versión anterior para no perder esos datos.
- **Mantenimiento:** cada 3 ciclos M4-M7 se pide Limpieza manual (M8) y se bloquean M4-M7. Después de un M7 se obliga una purga en frío antes de un ciclo de sales.
- **Reposo:** tras 60 s sin uso se apagan Nextion, OLED y LEDs.

## Historial

Ver [`CHANGELOG.md`](CHANGELOG.md). El detalle completo de cada versión está en el encabezado de `SUNNYRAIN.py`.
