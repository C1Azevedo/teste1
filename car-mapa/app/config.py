"""Configuração lida de variáveis de ambiente (ver .env.example). Nada de credenciais no código."""
import os
from pathlib import Path

try:  # python-dotenv é opcional
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # pragma: no cover
    pass

RAIZ = Path(__file__).resolve().parent.parent


def _bool(nome: str, padrao: bool) -> bool:
    return os.getenv(nome, str(padrao)).strip().lower() in ("1", "true", "sim", "yes")


# --- Fonte primária: WFS do SICAR ---------------------------------------
WFS_ATIVO = _bool("WFS_ATIVO", True)
WFS_URL = os.getenv("WFS_URL", "https://geoserver.car.gov.br/geoserver/wfs")
# ATENÇÃO: o nome da camada NÃO foi validado (o WFS estava inacessível no teste).
# {uf} é substituído pela sigla minúscula. Ajuste após rodar o GetCapabilities.
WFS_CAMADA = os.getenv("WFS_CAMADA", "sicar:sicar_imoveis_{uf}")
WFS_TIMEOUT = float(os.getenv("WFS_TIMEOUT", "10"))
# Após uma falha do WFS, ele é ignorado por este tempo (segundos) e vai direto ao fallback
WFS_PAUSA_APOS_FALHA = float(os.getenv("WFS_PAUSA_APOS_FALHA", "60"))

# --- Fallback: GeoParquet público (source.coop, CC-BY-4.0) ----------------
PARQUET_URL = os.getenv(
    "PARQUET_URL",
    "https://data.source.coop/tristangruppwri/cadastral/brazil-car-area-imovel/"
    "brazil_car_area_imovel.parquet",
)
PARQUET_TIMEOUT = float(os.getenv("PARQUET_TIMEOUT", "120"))
# Índice local (cod_imovel -> row group), gerado por scripts/build_index.py
INDICE_PATH = Path(os.getenv("INDICE_PATH", RAIZ / "data" / "index.parquet"))

# --- Cache ---------------------------------------------------------------
CACHE_DIR = Path(os.getenv("CACHE_DIR", RAIZ / "data" / "cache"))
CACHE_TTL = float(os.getenv("CACHE_TTL", str(7 * 24 * 3600)))  # segundos
CACHE_MEM_MAX = int(os.getenv("CACHE_MEM_MAX", "256"))

# --- CORS ------------------------------------------------------------------
# Origens permitidas, separadas por vírgula. Em produção coloque a do GitHub Pages,
# ex.: https://seuusuario.github.io  (sem barra no final e sem o caminho do repositório).
ALLOWED_ORIGINS = [
    o.strip().rstrip("/")
    for o in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5500,http://127.0.0.1:5500,http://localhost:8080,http://127.0.0.1:8080",
    ).split(",")
    if o.strip()
]
