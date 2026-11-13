<p align="center"><img src="media/logo.png" alt="Parasol" width="360"></p>

# Parasol — Cámara de Sanitizado

Cámara de sanitizado automatizada desarrollada por **Parasol Corporation** (proyecto escolar, CETI Colomos).
Combina radiación **UV-C** con **nebulización** de soluciones desinfectantes, controlada por un ESP32-S3 con interfaz táctil Nextion.

> 🚧 Proyecto en desarrollo.

![Interfaz Nextion](hmi/vista_previa.png)

## Métodos de sanitizado

| Método | Agente | Ciclos |
|---|---|---|
| UV-C | Lámpara Philips TUV 8W en eje con 2 servos | M1 Ropa · M2 Lentes · M3 Audífonos |
| Nebulización térmica | Sales cuaternarias (pistola Steren, resistencia 1200 W) | M4 Utensilios · M5 Billetera · M6 Cepillos |
| Nebulización en frío | Método polivalente (el alcohol solo como posibilidad teórica) | M7 |
| Limpieza de la resistencia | Agua destilada | M8 |

Tiempos y dosis de cada ciclo en [`firmware/`](firmware/README.md#ciclos).

## Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| [`firmware/`](firmware/) | Firmware MicroPython del ESP32-S3 (producción y modo pruebas) |
| [`hmi/`](hmi/) | Interfaz Nextion: páginas, comandos e imágenes |
| [`hardware/sunnrain-pcb/`](hardware/sunnrain-pcb/) | Placa de control de actuadores "SunnRain" (KiCad) |
| `media/` | Logo |

## Estado actual

| Componente | Versión | Estado |
|---|---|---|
| Firmware | v8.8 | Máquina de estados con 8 ciclos, modo pruebas, purga y limpieza obligatoria |
| HMI Nextion | Imágenes v3 | Falta subir el `.HMI` |
| PCB SunnRain | V5 | Dos caras, THT, para fabricar en JLCPCB; falta subir el proyecto KiCad |
| Chasis | — | Por documentar |

Presupuesto estimado del prototipo: **$8,500 MXN** a precio unitario.

## Versionado

- **Commits** para el trabajo del día a día.
- **Tags / Releases** solo en hitos puntuales: placa enviada a fabricar, firmware estable probado en hardware, entrega del documento final (el PDF se adjunta al Release).
- Convención de tags: `firmware-vX.Y`, `sunnrain-vN`, `hmi-vX.Y`, `doc-vN`.
- En el repo solo vive la versión vigente de cada archivo; las anteriores quedan en el historial de Git.

## Equipo

- **Arnau Guiu Ortiz**
- **Felipe Azael Nuño Rangel**

Firmware y documentación desarrollados con apoyo de **Claude** (Anthropic).
