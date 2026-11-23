# SunnRain V5 — Placa de actuadores

Placa de actuadores de SUNNYRAIN diseñada en **KiCad 10**. Recibe las 12 señales de control del ESP32-S3 (CH1–CH12) y acciona las cargas de la cámara.

![SunnRain V5](render_3d.png)

- Versión: **V5** (esquemático rev 4)
- **100 × 100 mm**, dos capas (F.Cu y B.Cu), 1.6 mm, componentes de montaje pasante (**THT**)
- Fabricada en **JLCPCB** e instalada en el prototipo
- ERC y DRC sin errores (24-oct-2026)
- En el prototipo, el ESP32-S3-DevKitC-1 va en una tarjeta de expansión aparte y se conecta por cable. La tarjeta propia equivalente está en [`../esp32s3-devboard/`](../esp32s3-devboard/).

## Archivos

```
sunnrain-pcb/
├── hart.kicad_pro          ← abrir este (el proyecto se llama "hart")
├── hart.kicad_sch
├── hart.kicad_pcb
├── sym-lib-table / fp-lib-table
├── libs/                   ← símbolos, huellas y modelos 3D propios (rutas ${KIPRJMOD})
└── fab/                    ← gerbers y barrenos enviados a JLCPCB (26-oct-2026)
```

Las librerías son relativas al proyecto, así que la carpeta se puede clonar y abrir en cualquier PC sin configurar nada. Los componentes estándar (capacitores, diodos, headers) usan las librerías que trae KiCad 10.

## Etapas

| Etapa | Descripción |
|---|---|
| Aislamiento | 12 optoacopladores **4N25** separan la lógica de 3.3 V del lado de potencia, con tierra propia (GND2) y fuente Hi-Link de 5 V |
| Potencia | 8 MOSFET **IRLZ44N** conmutan las 3 bombas de 5 V, los 3 LED de 12 V y las bobinas de los 2 relevadores **SRD-05VDC-SL-C**. Diodos de rueda libre en las cargas inductivas |
| Cargas de 127 V AC | **K1** → pistola nebulizadora · **K2** → balastra del tubo UV-C |
| Servomotores | 4 señales PWM con su optoacoplador hacia SERV1–SERV4: los 2 servos del eje UV, el de drenaje y el del seguro de la puerta |
| Filtrado | Capacitores de 100 nF y 10 nF, electrolíticos de 470 µF y 2200 µF |
| Conexión de cargas | Borneras de tornillo TE 4-1437652-6 (UV, BOM1–BOM3, LED1–LED3, nebulizador, 12 V y 5 V) y borneras TB002 de 5 mm (3V3, drenaje, seguridad y servos del eje) |
| Prueba manual | 8 puentes «ManualActiv» activan cada salida sin el microcontrolador, para revisar cableado y cargas |

La asignación de cada canal al GPIO del ESP32-S3 está en el [README del firmware](../../firmware/README.md#asignación-de-pines-sunnrain-v5).

El canal del nebulizador en frío (**NEBU_F**, GPIO15) todavía no está en esta revisión de la placa.

## Fabricación

1. En KiCad: *Archivo → Trazar*. La salida ya apunta a `fab/`.
2. Generar también los barrenos (`PTH` y `NPTH`).
3. Comprimir `fab/` y subir el `.zip` a JLCPCB: 2 capas, 1.6 mm.
4. Al mandar a fabricar una versión nueva, crear el tag `sunnrain-vN` y adjuntar el `.zip` al Release.

## Historial

Ver [`CHANGELOG.md`](CHANGELOG.md).
