"""Cache simples: memória (LRU) + disco (JSON), com TTL."""
import json
import threading
import time
from collections import OrderedDict
from pathlib import Path


class Cache:
    def __init__(self, diretorio: Path, ttl: float, mem_max: int = 256):
        self.dir = Path(diretorio)
        self.ttl = ttl
        self.mem_max = mem_max
        self._mem: OrderedDict[str, tuple[float, dict]] = OrderedDict()
        self._lock = threading.Lock()

    def _arquivo(self, chave: str) -> Path:
        # a chave já é validada (UF-IBGE-hash), mas garantimos um nome de arquivo seguro
        seguro = "".join(ch for ch in chave if ch.isalnum() or ch in "-_")
        return self.dir / f"{seguro}.json"

    def get(self, chave: str) -> dict | None:
        agora = time.time()
        with self._lock:
            item = self._mem.get(chave)
            if item and agora - item[0] <= self.ttl:
                self._mem.move_to_end(chave)
                return item[1]
        arq = self._arquivo(chave)
        try:
            if agora - arq.stat().st_mtime > self.ttl:
                return None
            valor = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        self._guardar_mem(chave, valor)
        return valor

    def set(self, chave: str, valor: dict) -> None:
        self._guardar_mem(chave, valor)
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            self._arquivo(chave).write_text(json.dumps(valor), encoding="utf-8")
        except OSError:
            pass  # cache em disco é só uma otimização

    def _guardar_mem(self, chave: str, valor: dict) -> None:
        with self._lock:
            self._mem[chave] = (time.time(), valor)
            self._mem.move_to_end(chave)
            while len(self._mem) > self.mem_max:
                self._mem.popitem(last=False)
