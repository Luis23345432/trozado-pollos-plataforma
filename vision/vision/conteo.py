"""Conteo por cruce de línea.

Cada pieza seguida (track) se cuenta una sola vez, cuando su centro cruza la línea de conteo.
Su clase es la más votada durante todo el seguimiento, no la del último cuadro, así un error
puntual del modelo no cambia el tipo de pieza.
"""

from collections import Counter
from dataclasses import dataclass, field


@dataclass
class Deteccion:
    track_id: int
    clase: int
    confianza: float
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def centro(self) -> tuple[float, float]:
        return (self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2


@dataclass
class Conteo:
    track_id: int
    clase: int
    confianza: float
    ancho_px: int
    alto_px: int
    area_rel: float


@dataclass
class _Track:
    lado: float
    centro: tuple[float, float]
    ultimo_cuadro: int
    votos: Counter = field(default_factory=Counter)
    suma_conf: float = 0.0
    n: int = 0
    contado: bool = False


def _cruza(a, b, c, d) -> bool:
    """¿El segmento a-b corta al segmento c-d?"""

    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    return o1 * o2 <= 0 and o3 * o4 <= 0 and not (o1 == o2 == 0)


class ContadorLinea:
    """`linea` = (x1, y1, x2, y2) en coordenadas relativas (0 a 1).

    El sentido "positivo" es el de la flecha que se dibuja en el video: hacia la derecha de la
    línea recorrida del punto 1 al punto 2 (una línea vertical de arriba abajo cuenta de izquierda
    a derecha).
    """

    def __init__(self, linea: tuple[float, float, float, float], sentido: str = "ambos", olvido: int = 90):
        self.linea = linea
        self.sentido = sentido
        self.olvido = olvido
        self.tracks: dict[int, _Track] = {}
        self.total = 0

    def configurar(self, linea, sentido: str) -> None:
        self.linea, self.sentido = tuple(linea), sentido

    def puntos(self, ancho: int, alto: int) -> tuple[tuple[float, float], tuple[float, float]]:
        x1, y1, x2, y2 = self.linea
        return (x1 * ancho, y1 * alto), (x2 * ancho, y2 * alto)

    def _lado(self, p, p1, p2) -> float:
        # Producto con la normal (dy, -dx): positivo a la derecha de la línea recorrida de p1 a p2.
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        return (p[0] - p1[0]) * dy - (p[1] - p1[1]) * dx

    def actualizar(self, detecciones: list[Deteccion], cuadro: int, ancho: int, alto: int) -> list[Conteo]:
        p1, p2 = self.puntos(ancho, alto)
        nuevos = []
        for d in detecciones:
            centro = d.centro
            lado = self._lado(centro, p1, p2)
            t = self.tracks.get(d.track_id)
            if t is None:
                t = self.tracks[d.track_id] = _Track(lado=lado, centro=centro, ultimo_cuadro=cuadro)
            t.votos[d.clase] += 1
            t.suma_conf += d.confianza
            t.n += 1
            cruzo = t.lado * lado <= 0 and t.lado != lado and _cruza(t.centro, centro, p1, p2)
            sentido_ok = self.sentido == "ambos" or (self.sentido == "positivo") == (lado > t.lado)
            if not t.contado and cruzo and sentido_ok:
                t.contado = True
                self.total += 1
                ancho_px, alto_px = round(d.x2 - d.x1), round(d.y2 - d.y1)
                nuevos.append(
                    Conteo(
                        track_id=d.track_id,
                        clase=t.votos.most_common(1)[0][0],
                        confianza=t.suma_conf / t.n,
                        ancho_px=ancho_px,
                        alto_px=alto_px,
                        area_rel=ancho_px * alto_px / (ancho * alto),
                    )
                )
            t.lado, t.centro, t.ultimo_cuadro = lado, centro, cuadro
        for tid in [k for k, t in self.tracks.items() if cuadro - t.ultimo_cuadro > self.olvido]:
            del self.tracks[tid]
        return nuevos

    def contado(self, track_id: int) -> bool:
        t = self.tracks.get(track_id)
        return bool(t and t.contado)

    def clase_votada(self, track_id: int, por_defecto: int) -> int:
        t = self.tracks.get(track_id)
        return t.votos.most_common(1)[0][0] if t and t.votos else por_defecto
