"""Testa a fonte Parquet com um arquivo e um índice minúsculos gerados localmente:
duplicatas de cod_imovel, escolha do melhor registro, geometria, centroide e bbox."""
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import shapely

from app.erros import CarNaoEncontrado, FonteIndisponivel
from app.parquet_source import FonteParquet

A = "MG-3112109-7709AEC9A53A4BDB815A262133629991"  # duplicado
B = "MG-3112109-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"  # único


def _quadrado(x, y, lado=1.0):
    return shapely.to_wkb(shapely.box(x, y, x + lado, y + lado))


@pytest.fixture
def base(tmp_path):
    linhas = [
        # (cod, area, status, condicao, dat_atuali, geometria)
        (A, 10.0, "CA", "Cancelado por duplicidade", "01/01/2024", _quadrado(0, 0)),   # cancelado: pior
        (A, 20.0, "AT", "Aguardando analise", "01/01/2020", _quadrado(10, 10)),         # mais antigo
        (A, 30.0, "AT", "Aguardando analise", "05/06/2023", _quadrado(20, 20, 2.0)),    # VENCEDOR
        (B, 5.0, "PE", "Em analise", "02/02/2022", _quadrado(5, 5)),
    ]
    c = list(zip(*linhas))
    tab = pa.table({
        "cod_imovel": c[0], "num_area": c[1], "ind_status": c[2], "des_condic": c[3],
        "dat_atuali": c[4], "geometry": c[5],
        "mod_fiscal": [1.0] * 4, "ind_tipo": ["IRU"] * 4, "municipio": ["Caparao"] * 4,
        "cod_estado": ["MG"] * 4, "dat_criaca": ["01/01/2010"] * 4,
    })
    arq = tmp_path / "base.parquet"
    pq.write_table(tab, arq, row_group_size=2)  # 2 row groups
    idx = pa.table({
        "cod_imovel": c[0], "ind_status": c[2], "des_condic": c[3], "num_area": c[1],
        "dat_atuali": c[4],
        "rg": pa.array([0, 0, 1, 1], pa.int32()), "pos": pa.array([0, 1, 0, 1], pa.int32()),
    })
    pq.write_table(idx, tmp_path / "idx.parquet")
    return FonteParquet(str(arq), tmp_path / "idx.parquet")


def test_deduplica_priorizando_ativo_e_recente(base):
    r = base.buscar(A)
    assert r["fonte"] == "parquet"
    p = r["feature"]["properties"]
    assert p["area_ha"] == 30.0 and p["status"] == "Ativo"
    assert p["tipo"] == "Imóvel rural" and p["uf"] == "MG"


def test_centroide_e_bbox(base):
    r = base.buscar(A)  # quadrado de lado 2 em (20,20)
    assert r["bbox"] == [20.0, 20.0, 22.0, 22.0]
    assert r["centroide"] == pytest.approx({"lat": 21.0, "lon": 21.0})
    assert r["feature"]["geometry"]["type"] == "Polygon"


def test_nao_encontrado(base):
    with pytest.raises(CarNaoEncontrado):
        base.buscar("MG-3112109-" + "B" * 32)


def test_indice_ausente(tmp_path):
    with pytest.raises(FonteIndisponivel):
        FonteParquet("x.parquet", tmp_path / "nao_existe.parquet").buscar(A)
