"""Gera o índice local data/index.parquet (cod_imovel -> row group, posição).

Lê só as colunas leves do GeoParquet remoto (~170 MB de download, alguns minutos).
Rode uma vez (e de novo quando a base do source.coop for atualizada):

    python scripts/build_index.py
"""
import sys
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config  # noqa: E402
from app.rangefile import HttpRangeFile  # noqa: E402

COLUNAS = ["cod_imovel", "ind_status", "des_condic", "num_area", "dat_atuali"]


def construir(fonte: str, destino: Path) -> int:
    arq = HttpRangeFile(fonte, config.PARQUET_TIMEOUT) if fonte.startswith("http") else fonte
    pf = pq.ParquetFile(arq)
    partes = []
    t0 = time.time()
    for g in range(pf.num_row_groups):
        t = pf.read_row_group(g, columns=COLUNAS)
        n = t.num_rows
        t = t.append_column("rg", pa.array([g] * n, pa.int32()))
        t = t.append_column("pos", pa.array(range(n), pa.int32()))
        partes.append(t)
        print(f"\rrow group {g + 1}/{pf.num_row_groups}  ({time.time() - t0:.0f}s)", end="", flush=True)
    tabela = pa.concat_tables(partes).sort_by("cod_imovel")  # ordenado => filtros podam row groups
    destino.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(tabela, destino, row_group_size=200_000, compression="zstd")
    print(f"\nÍndice com {tabela.num_rows} linhas em {destino}")
    return tabela.num_rows


if __name__ == "__main__":
    construir(config.PARQUET_URL, config.INDICE_PATH)
