"""Fonte primária: WFS do GeoServer do SICAR.

AVISO: a camada e os nomes dos campos do WFS NÃO foram validados na Etapa 1 (o
servidor recusou conexões vindas da nuvem). Por isso o mapeamento de campos é
tolerante (várias grafias possíveis) e a camada é configurável em WFS_CAMADA.
Se o WFS falhar, o chamador usa o fallback em Parquet.
"""
import time

import requests

from . import config
from .car import formatar_com_pontos
from .erros import CarNaoEncontrado, FonteIndisponivel, FonteTimeout
from .geo import geometria_de_geojson, montar_resposta, propriedades_padrao

_pausado_ate = 0.0  # circuito simples: após falha, evita insistir por um tempo


def disponivel() -> bool:
    return config.WFS_ATIVO and time.time() >= _pausado_ate


def _pausar() -> None:
    global _pausado_ate
    _pausado_ate = time.time() + config.WFS_PAUSA_APOS_FALHA


def _primeiro(props: dict, *chaves):
    for k in chaves:
        if props.get(k) not in (None, ""):
            return props[k]
    return None


def buscar(canonico: str) -> dict:
    """Consulta o WFS pelo cod_imovel. Levanta CarNaoEncontrado / FonteIndisponivel / FonteTimeout."""
    uf = canonico[:2].lower()
    # o SICAR pode guardar o código com ou sem pontos: testamos as duas grafias
    codigos = [canonico, formatar_com_pontos(canonico)]
    filtro = "cod_imovel IN (" + ",".join(f"'{c}'" for c in codigos) + ")"
    params = {
        "service": "WFS", "version": "2.0.0", "request": "GetFeature",
        "typeNames": config.WFS_CAMADA.format(uf=uf),
        "outputFormat": "application/json",
        "CQL_FILTER": filtro,
        "count": "5",
    }
    try:
        r = requests.get(config.WFS_URL, params=params, timeout=config.WFS_TIMEOUT)
    except requests.Timeout as e:
        _pausar()
        raise FonteTimeout("O WFS do SICAR demorou demais para responder.") from e
    except requests.RequestException as e:
        _pausar()
        raise FonteIndisponivel(f"WFS do SICAR inacessível: {type(e).__name__}") from e

    if r.status_code != 200:
        _pausar()
        raise FonteIndisponivel(f"WFS do SICAR respondeu HTTP {r.status_code}.")
    try:
        dados = r.json()  # erros do GeoServer costumam vir como XML -> falha aqui
    except ValueError as e:
        _pausar()
        raise FonteIndisponivel("Resposta inesperada do WFS (não é JSON; camada incorreta?).") from e

    feicoes = dados.get("features") or []
    if not feicoes:
        raise CarNaoEncontrado(canonico)

    # Mais de um registro: prefere o não cancelado e o mais recente (dd/mm/aaaa não ordena como texto)
    def chave(f):
        p = f.get("properties") or {}
        cond = str(_primeiro(p, "des_condic", "des_condicao") or "")
        d = str(_primeiro(p, "dat_atuali", "dat_atualizacao") or "")
        try:
            dd, mm, aa = d[:10].split("/")
            ordem = f"{aa}{mm}{dd}"
        except ValueError:
            ordem = d  # ISO ou vazio
        return (not cond.startswith("Cancelado"), ordem)

    f = max(feicoes, key=chave)
    p = f.get("properties") or {}
    props = propriedades_padrao(
        codigo=canonico,
        area_ha=_primeiro(p, "num_area", "area"),
        municipio=_primeiro(p, "municipio", "nom_munici", "nom_municipio"),
        uf=_primeiro(p, "cod_estado", "uf") or canonico[:2],
        status=_primeiro(p, "ind_status"),
        tipo=_primeiro(p, "ind_tipo"),
        condicao=_primeiro(p, "des_condic", "des_condicao"),
        modulos_fiscais=_primeiro(p, "mod_fiscal"),
        data_criacao=_primeiro(p, "dat_criaca", "dat_criacao"),
        data_atualizacao=_primeiro(p, "dat_atuali", "dat_atualizacao"),
    )
    geom = geometria_de_geojson(f["geometry"])
    return montar_resposta(canonico, geom, props, fonte="wfs")
