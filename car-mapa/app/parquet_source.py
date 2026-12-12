"""Fallback: base GeoParquet pública de AREA_IMOVEL (source.coop, CC-BY-4.0).

Como funciona (o arquivo tem ~3,2 GB e 8,4 mi de linhas):
  1. Um índice local leve (data/index.parquet, gerado por scripts/build_index.py)
     mapeia cod_imovel -> (row group, posição). Consultar o índice é rápido.
  2. Lemos do arquivo remoto, por faixas HTTP, APENAS o row group necessário.

`cod_imovel` NÃO é único na base: escolhemos o melhor registro (veja `_ordem_sql`).
O parâmetro `fonte` aceita URL http(s) ou caminho local (usado nos testes).
"""
import threading

import duckdb
import pyarrow.parquet as pq
import requests

from . import config
from .erros import CarNaoEncontrado, FonteIndisponivel, FonteTimeout
from .geo import geometria_de_wkb, montar_resposta, propriedades_padrao

# Prioridade entre duplicatas: 1) não cancelado, 2) atualização mais recente,
# 3) status ativo, 4) maior área (desempate determinístico).
_ORDEM_SQL = """
    (coalesce(des_condic,'') LIKE 'Cancelado%' OR ind_status = 'CA') ASC,
    try_strptime(dat_atuali, '%d/%m/%Y') DESC NULLS LAST,
    (ind_status = 'AT') DESC,
    num_area DESC NULLS LAST,
    rg ASC, pos ASC
"""


class FonteParquet:
    def __init__(self, fonte: str | None = None, indice=None):
        self.fonte = fonte or config.PARQUET_URL
        self.indice = indice or config.INDICE_PATH
        self._pf = None
        self._lock = threading.Lock()

    # -- acesso ao arquivo (remoto ou local) ---------------------------------
    def _abrir(self) -> pq.ParquetFile:
        with self._lock:
            if self._pf is None:
                if self.fonte.startswith(("http://", "https://")):
                    from .rangefile import HttpRangeFile
                    self._pf = pq.ParquetFile(HttpRangeFile(self.fonte, config.PARQUET_TIMEOUT))
                else:
                    self._pf = pq.ParquetFile(self.fonte)
            return self._pf

    def _localizar(self, canonico: str) -> tuple[int, int]:
        """Consulta o índice local e devolve (row_group, posição) do melhor registro."""
        if not self.indice.exists():
            raise FonteIndisponivel(
                "Índice local não encontrado. Rode: python scripts/build_index.py"
            )
        con = duckdb.connect()
        try:
            achou = con.execute(
                f"SELECT rg, pos FROM read_parquet(?) WHERE cod_imovel = ? ORDER BY {_ORDEM_SQL} LIMIT 1",
                [str(self.indice), canonico],
            ).fetchone()
        finally:
            con.close()
        if not achou:
            raise CarNaoEncontrado(canonico)
        return achou

    # -- API pública ------------------------------------------------------------
    def buscar(self, canonico: str) -> dict:
        rg, pos = self._localizar(canonico)
        try:
            pf = self._abrir()
            tabela = pf.read_row_group(rg).slice(pos, 1)
        except requests.Timeout as e:
            raise FonteTimeout("A base Parquet demorou demais para responder.") from e
        except (requests.RequestException, OSError) as e:
            self._pf = None  # força reabrir na próxima tentativa
            raise FonteIndisponivel(f"Base Parquet inacessível: {type(e).__name__}") from e

        linha = tabela.to_pylist()[0]
        if linha["cod_imovel"] != canonico:  # índice desatualizado em relação ao arquivo
            raise FonteIndisponivel("Índice local não corresponde ao arquivo; reconstrua-o.")
        props = propriedades_padrao(
            codigo=canonico,
            area_ha=linha["num_area"],
            municipio=linha["municipio"],
            uf=linha["cod_estado"],
            status=linha["ind_status"],
            tipo=linha["ind_tipo"],
            condicao=linha["des_condic"],
            modulos_fiscais=linha["mod_fiscal"],
            data_criacao=linha["dat_criaca"],
            data_atualizacao=linha["dat_atuali"],
        )
        return montar_resposta(canonico, geometria_de_wkb(linha["geometry"]), props, fonte="parquet")
