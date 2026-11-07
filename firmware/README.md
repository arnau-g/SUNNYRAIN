# Firmware

Firmware del controlador de Parasol en **MicroPython** para **ESP32-S3**. Solo existe la versión en MicroPython (no hay versión en C).

- Versión actual: **v6.0** — máquina de estados completa, asignación de pines confirmada en hardware.
- Periféricos: pantalla táctil **Nextion** (UART) y OLED **SH1106**.

## Estructura

```
firmware/
├── main.py        ← punto de entrada
└── lib/           ← módulos y drivers
```

## Máquina de estados

<!-- TODO: diagrama de estados y descripción de cada uno -->

## Asignación de pines

| Pin ESP32-S3 | Función | Periférico |
|---|---|---|
| <!-- TODO --> | | |

## Cómo cargar el firmware

<!-- TODO: versión de MicroPython, herramienta usada (Thonny / mpremote), pasos -->

## Historial

Ver [`CHANGELOG.md`](CHANGELOG.md).
