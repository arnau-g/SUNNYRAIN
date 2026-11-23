# Tarjeta de desarrollo ESP32-S3

Tarjeta de desarrollo propia, equivalente a la ESP32-S3-DevKitC-1, diseñada en **KiCad 10**. Integra el microcontrolador, su alimentación y el programador USB, y se conecta a la [SunnRain V5](../sunnrain-pcb/) con una hilera de pines que usa las mismas etiquetas que el esquemático de esa placa.

![Tarjeta ESP32-S3](render_3d.png)

- Versión: **V1** (esquemático rev 1)
- **48 × 59 mm**, dos capas. Integrados y botones de montaje superficial (SMT); pasivos y transistores de montaje pasante.
- Es parte del diseño electrónico del proyecto. El prototipo físico usa la DevKitC-1 comercial sobre una tarjeta de expansión.

## Archivos

```
esp32s3-devboard/
├── ESP32S3_DevBoard.kicad_pro   ← abrir este
├── ESP32S3_DevBoard.kicad_sch
└── ESP32S3_DevBoard.kicad_pcb
```

Las librerías de símbolos, huellas y modelos 3D de terceros (fabricantes, SnapEDA y KiCad) no se incluyen en el repositorio. El esquemático y la PCB guardan internamente la copia de cada símbolo y huella, así que el proyecto abre y se puede revisar sin ellas; en el visor 3D esas piezas aparecen sin modelo.

## Bloques

| Bloque | Descripción |
|---|---|
| Microcontrolador | Módulo **ESP32-S3-WROOM-1-N8R8** (8 MB de flash, 8 MB de PSRAM). La antena sobresale del borde y no tiene cobre debajo |
| Alimentación | 5 V por **Micro USB**, diodo Schottky **1N5819**, regulador **AMS1117-3.3** con 10 µF y 100 nF. Plano de +3V3 en la capa superior y de GND en la inferior |
| Programador USB-UART | **CH340C** con dos transistores **S8050** para autoprogramación: DTR y RTS controlan EN e IO0, así que no hay que presionar botones para cargar el firmware. Botones BOOT (IO0) y RESET (EN, con red RC de 10 kΩ y 1 µF) |
| Conectores | Cara inferior, con los pines hacia abajo. **J2** (1 × 20) hacia la SunnRain V5: +5V, GND, CH1–CH12, NIV_T1–NIV_T3, NIV_TC, +3V3 y GND. **J3** (1 × 12): IO12, IO13, IO14, IO21, IO38, IO39, IO40, IO47, IO48, +3V3 y dos GND para expansión |

## Historial

Ver [`CHANGELOG.md`](CHANGELOG.md).
