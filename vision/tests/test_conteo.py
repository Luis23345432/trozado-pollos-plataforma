from vision.conteo import ContadorLinea, Deteccion


def caja(tid, x, clase=0, y=300, conf=0.8):
    return Deteccion(tid, clase, conf, x - 40, y - 40, x + 40, y + 40)


def mover(contador, tid, xs, clases=None):
    conteos = []
    for i, x in enumerate(xs):
        c = (clases or [0] * len(xs))[i]
        conteos += contador.actualizar([caja(tid, x, c)], i, 1000, 600)
    return conteos


def test_cuenta_una_vez_al_cruzar():
    c = ContadorLinea((0.5, 0, 0.5, 1))
    conteos = mover(c, 1, [400, 460, 520, 580, 480, 560])  # cruza, vuelve y cruza otra vez
    assert len(conteos) == 1 and c.total == 1


def test_no_cuenta_si_no_cruza():
    c = ContadorLinea((0.5, 0, 0.5, 1))
    assert mover(c, 1, [100, 200, 300, 450]) == []


def test_clase_por_votacion():
    c = ContadorLinea((0.5, 0, 0.5, 1))
    conteos = mover(c, 1, [420, 450, 480, 520], clases=[3, 3, 1, 3])
    assert conteos[0].clase == 3


def test_sentido():
    positivo = ContadorLinea((0.5, 0, 0.5, 1), "positivo")  # de izquierda a derecha
    assert len(mover(positivo, 1, [400, 600])) == 1
    assert mover(positivo, 2, [600, 400]) == []
    negativo = ContadorLinea((0.5, 0, 0.5, 1), "negativo")
    assert len(mover(negativo, 3, [600, 400])) == 1


def test_fuera_del_segmento_no_cuenta():
    c = ContadorLinea((0.5, 0, 0.5, 0.3))  # línea corta arriba; la pieza pasa por abajo (y=300 de 600)
    assert mover(c, 1, [400, 600]) == []


def test_olvida_tracks_viejos():
    c = ContadorLinea((0.5, 0, 0.5, 1), olvido=5)
    c.actualizar([caja(1, 100)], 0, 1000, 600)
    c.actualizar([], 10, 1000, 600)
    assert 1 not in c.tracks
