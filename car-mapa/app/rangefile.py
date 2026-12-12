"""Arquivo 'file-like' que lê um objeto HTTP por faixas (Range).

Usado para ler só os trechos necessários do GeoParquet de 3,2 GB. Usa `requests`
(que respeita as variáveis de proxy do ambiente).
"""
import io

import requests


class HttpRangeFile(io.RawIOBase):
    def __init__(self, url: str, timeout: float = 120.0):
        self.url = url
        self.timeout = timeout
        self.s = requests.Session()
        self.pos = 0
        self.bytes_lidos = 0
        h = self.s.head(url, allow_redirects=True, timeout=timeout)
        h.raise_for_status()
        self.size = int(h.headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = {0: offset, 1: self.pos + offset, 2: self.size + offset}[whence]
        return self.pos

    def read(self, n=-1):
        if n < 0 or self.pos + n > self.size:
            n = self.size - self.pos
        if n <= 0:
            return b""
        r = self.s.get(
            self.url,
            headers={"Range": f"bytes={self.pos}-{self.pos + n - 1}"},
            timeout=self.timeout,
        )
        r.raise_for_status()
        self.pos += n
        self.bytes_lidos += len(r.content)
        return r.content

    def readinto(self, b):
        d = self.read(len(b))
        b[:len(d)] = d
        return len(d)
