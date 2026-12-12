"""Utilidades geométricas: GeoJSON, centroide e bounding box."""
import json

import shapely
from shapely.geometry import shape

# Siglas do SICAR (ind_status) -> texto legível
STATUS = {"AT": "Ativo", "PE": "Pendente", "SU": "Suspenso", "CA": "Cancelado"}
# Siglas do SICAR (ind_tipo) -> texto legível
TIPO = {
    "IRU": "Imóvel rural",
    "AST": "Assentamento de reforma agrária",
    "PCT": "Território de povos e comunidades tradicionais",
}


def geometria_de_wkb(wkb: bytes):
    return shapely.from_wkb(wkb)


def geometria_para_geojson(geom) -> dict:
    return json.loads(shapely.to_geojson(geom))


def centroide_e_bbox(geom) -> tuple[dict, list[float]]:
    """Retorna ({lat, lon}, [min_lon, min_lat, max_lon, max_lat])."""
    c = geom.centroid
    minx, miny, maxx, maxy = geom.bounds
    return {"lat": c.y, "lon": c.x}, [minx, miny, maxx, maxy]


def montar_resposta(codigo: str, geom, props: dict, fonte: str) -> dict:
    """Monta o payload final: Feature GeoJSON + centroide + bbox + fonte."""
    centroide, bbox = centroide_e_bbox(geom)
    return {
        "codigo": codigo,
        "fonte": fonte,
        "centroide": centroide,
        "bbox": bbox,
        "feature": {
            "type": "Feature",
            "geometry": geometria_para_geojson(geom),
            "properties": props,
        },
    }


def geometria_de_geojson(geojson: dict):
    return shape(geojson)


def propriedades_padrao(*, codigo, area_ha, municipio, uf, status, tipo, condicao,
                        modulos_fiscais=None, data_criacao=None, data_atualizacao=None) -> dict:
    """Esquema único de propriedades, independente da fonte."""
    return {
        "codigo": codigo,
        "area_ha": area_ha,
        "municipio": municipio,
        "uf": uf,
        "status": STATUS.get(status, status),
        "status_sigla": status,
        "tipo": TIPO.get(tipo, tipo),
        "tipo_sigla": tipo,
        "condicao": condicao,
        "modulos_fiscais": modulos_fiscais,
        "data_criacao": data_criacao,
        "data_atualizacao": data_atualizacao,
    }
