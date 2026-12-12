"""Validação e normalização do número do CAR.

Formatos aceitos (maiúsculas/minúsculas, espaços nas pontas ignorados):
  - SICAR antigo:  MG-3112109-7709AEC9A53A4BDB815A262133629991   (hash de 32 hex)
  - SICAR novo:    MG-3112109-7709.AEC9.A53A.4BDB.815A.2621.3362.9991  (blocos de 4 com pontos)

A base de dados (GeoParquet) guarda o hash SEM pontos; por isso `normalizar`
sempre devolve esse formato canônico.
"""
import re

# UF -> código IBGE de 2 dígitos (prefixo do código do município)
UF_IBGE = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17",
    "MA": "21", "PI": "22", "CE": "23", "RN": "24", "PB": "25", "PE": "26", "AL": "27",
    "SE": "28", "BA": "29", "MG": "31", "ES": "32", "RJ": "33", "SP": "35",
    "PR": "41", "SC": "42", "RS": "43", "MS": "50", "MT": "51", "GO": "52", "DF": "53",
}

_RE_CAR = re.compile(r"^([A-Z]{2})-(\d{7})-([0-9A-F]{32})$")
_RE_CAR_PONTOS = re.compile(r"^([A-Z]{2})-(\d{7})-((?:[0-9A-F]{4}\.){7}[0-9A-F]{4})$")


class CarInvalido(ValueError):
    """Código de CAR fora do formato esperado."""


def normalizar(codigo: str) -> str:
    """Valida e devolve o CAR no formato canônico (hash sem pontos, maiúsculo).

    Levanta `CarInvalido` com mensagem em português se o formato não for válido.
    """
    if not isinstance(codigo, str) or not codigo.strip():
        raise CarInvalido("Informe o número do CAR.")
    c = codigo.strip().upper()

    m = _RE_CAR_PONTOS.match(c)
    if m:
        uf, ibge, h = m.group(1), m.group(2), m.group(3).replace(".", "")
    else:
        m = _RE_CAR.match(c)
        if not m:
            raise CarInvalido(
                "Formato inválido. Use UF-códigoIBGE-hash, "
                "ex.: MG-3112109-7709.AEC9.A53A.4BDB.815A.2621.3362.9991"
            )
        uf, ibge, h = m.groups()

    if uf not in UF_IBGE:
        raise CarInvalido(f"UF inválida: {uf}.")
    if not ibge.startswith(UF_IBGE[uf]):
        raise CarInvalido(f"O código IBGE {ibge} não pertence à UF {uf}.")
    return f"{uf}-{ibge}-{h}"


def formatar_com_pontos(canonico: str) -> str:
    """Converte o formato canônico para o formato com pontos (blocos de 4)."""
    uf, ibge, h = canonico.split("-")
    return f"{uf}-{ibge}-" + ".".join(h[i:i + 4] for i in range(0, 32, 4))
