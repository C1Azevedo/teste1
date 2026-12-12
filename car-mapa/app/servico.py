"""Orquestra: cache -> WFS (primário) -> Parquet (fallback)."""
import logging

from . import config, wfs
from .cache import Cache
from .erros import CarNaoEncontrado, FonteIndisponivel, FonteTimeout
from .parquet_source import FonteParquet

log = logging.getLogger("car-mapa")

cache = Cache(config.CACHE_DIR, config.CACHE_TTL, config.CACHE_MEM_MAX)
fonte_parquet = FonteParquet()


def consultar(canonico: str) -> dict:
    """Devolve o payload do CAR. Levanta CarNaoEncontrado, FonteIndisponivel ou FonteTimeout."""
    cacheado = cache.get(canonico)
    if cacheado:
        return {**cacheado, "cache": True}

    if wfs.disponivel():
        try:
            resp = wfs.buscar(canonico)
            cache.set(canonico, resp)
            return {**resp, "cache": False}
        except CarNaoEncontrado:
            # WFS respondeu "não existe": ainda tentamos o Parquet antes de dar 404
            # (evita falso negativo se o filtro do WFS não casar com a grafia do código).
            pass
        except (FonteIndisponivel, FonteTimeout) as e:
            log.warning("WFS falhou (%s); usando fallback Parquet", e)

    # Erros do Parquet (404/502/504) sobem direto para a API
    resp = fonte_parquet.buscar(canonico)
    cache.set(canonico, resp)
    return {**resp, "cache": False}
