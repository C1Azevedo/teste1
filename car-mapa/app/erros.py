"""Exceções de domínio, mapeadas para códigos HTTP em main.py."""


class CarNaoEncontrado(Exception):
    """O CAR não existe na fonte consultada (404)."""


class FonteIndisponivel(Exception):
    """Fonte fora do ar ou configurada de forma incorreta (502)."""


class FonteTimeout(Exception):
    """A fonte demorou demais para responder (504)."""
