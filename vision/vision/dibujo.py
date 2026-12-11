"""Dibujo de las detecciones y la línea de conteo sobre el video."""

import cv2
import numpy as np

from .conteo import ContadorLinea, Deteccion

FUENTE = cv2.FONT_HERSHEY_DUPLEX


def bgr(color_hex: str) -> tuple[int, int, int]:
    c = color_hex.lstrip("#")
    return int(c[4:6], 16), int(c[2:4], 16), int(c[0:2], 16)


def _texto_sobre(color: tuple[int, int, int]) -> tuple[int, int, int]:
    b, g, r = color
    return (20, 20, 20) if 0.299 * r + 0.587 * g + 0.114 * b > 150 else (255, 255, 255)


def dibujar(
    cuadro: np.ndarray,
    detecciones: list[Deteccion],
    contador: ContadorLinea,
    clases: dict[int, dict],
    destellos: dict[int, int],
) -> np.ndarray:
    """`destellos`: clase -> cuadros restantes de resaltado de la línea tras un conteo."""
    alto, ancho = cuadro.shape[:2]
    p1, p2 = contador.puntos(ancho, alto)
    p1, p2 = tuple(map(round, p1)), tuple(map(round, p2))

    # Línea de conteo: blanca con borde oscuro; se pinta del color de la última pieza contada.
    color_linea = (255, 255, 255)
    if destellos:
        clase, _ = max(destellos.items(), key=lambda kv: kv[1])
        color_linea = bgr(clases.get(clase, {}).get("color", "#ffffff"))
    cv2.line(cuadro, p1, p2, (20, 20, 20), 6, cv2.LINE_AA)
    cv2.line(cuadro, p1, p2, color_linea, 3 if not destellos else 5, cv2.LINE_AA)
    if contador.sentido != "ambos":
        medio = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        largo = max((dx * dx + dy * dy) ** 0.5, 1)
        nx, ny = dy / largo, -dx / largo
        if contador.sentido == "negativo":
            nx, ny = -nx, -ny
        fin = (round(medio[0] + nx * 46), round(medio[1] + ny * 46))
        cv2.arrowedLine(cuadro, tuple(map(round, medio)), fin, (255, 255, 255), 3, cv2.LINE_AA, tipLength=0.35)

    for d in detecciones:
        clase = contador.clase_votada(d.track_id, d.clase)
        info = clases.get(clase, {"nombre": str(clase), "color": "#cccccc"})
        color = bgr(info["color"])
        contado = contador.contado(d.track_id)
        x1, y1, x2, y2 = map(round, (d.x1, d.y1, d.x2, d.y2))
        cv2.rectangle(cuadro, (x1, y1), (x2, y2), color, 4 if contado else 2, cv2.LINE_AA)
        etiqueta = f"{info['nombre']} {d.track_id % 10000}"
        (tw, th), _ = cv2.getTextSize(etiqueta, FUENTE, 0.55, 1)
        ya = max(y1, th + 10)
        cv2.rectangle(cuadro, (x1, ya - th - 10), (x1 + tw + 12 + (18 if contado else 0), ya), color, -1)
        cv2.putText(cuadro, etiqueta, (x1 + 6, ya - 6), FUENTE, 0.55, _texto_sobre(color), 1, cv2.LINE_AA)
        if contado:  # marca de "ya contada"
            cx = x1 + tw + 14
            cy = ya - th // 2 - 5
            tinta = _texto_sobre(color)
            cv2.line(cuadro, (cx, cy), (cx + 4, cy + 4), tinta, 2, cv2.LINE_AA)
            cv2.line(cuadro, (cx + 4, cy + 4), (cx + 11, cy - 5), tinta, 2, cv2.LINE_AA)
    return cuadro
