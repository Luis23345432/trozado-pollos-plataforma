"""Servidor MJPEG: entrega al navegador el video con las detecciones dibujadas."""

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LIMITE = b"cuadro"


class Emisor:
    def __init__(self, fps_max: float = 20.0):
        self.jpeg: bytes | None = None
        self.numero = 0
        self.condicion = threading.Condition()
        self.intervalo = 1 / fps_max

    def publicar(self, jpeg: bytes) -> None:
        with self.condicion:
            self.jpeg = jpeg
            self.numero += 1
            self.condicion.notify_all()

    def esperar(self, visto: int, espera: float = 5.0) -> tuple[int, bytes | None]:
        with self.condicion:
            self.condicion.wait_for(lambda: self.numero != visto, timeout=espera)
            return self.numero, self.jpeg


def servir(emisor: Emisor, host: str, puerto: int) -> ThreadingHTTPServer:
    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *args):  # sin una línea de log por petición
            pass

        def _cabeceras(self, tipo: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", tipo)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

        def do_GET(self):
            ruta = self.path.split("?")[0]
            if ruta == "/salud":
                self._cabeceras("text/plain")
                self.wfile.write(b"ok")
            elif ruta == "/cuadro.jpg":
                _, jpeg = emisor.esperar(-1, 0)
                if jpeg is None:
                    self.send_error(503, "Todavía no hay video")
                    return
                self._cabeceras("image/jpeg")
                self.wfile.write(jpeg)
            elif ruta == "/video.mjpg":
                self._cabeceras(f"multipart/x-mixed-replace; boundary={LIMITE.decode()}")
                visto, ultimo_envio = -1, 0.0
                try:
                    while True:
                        visto, jpeg = emisor.esperar(visto)
                        if jpeg is None:
                            continue
                        pausa = emisor.intervalo - (time.monotonic() - ultimo_envio)
                        if pausa > 0:
                            time.sleep(pausa)
                        self.wfile.write(b"--" + LIMITE + b"\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                         + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
                        ultimo_envio = time.monotonic()
                except (BrokenPipeError, ConnectionResetError):
                    pass
            else:
                self.send_error(404)

    servidor = ThreadingHTTPServer((host, puerto), Manejador)
    servidor.daemon_threads = True
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor
