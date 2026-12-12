"""Testes do endpoint /api/car/{codigo} com fontes simuladas (sem rede)."""
import pytest
from fastapi.testclient import TestClient

from app import servico, wfs
from app.erros import CarNaoEncontrado, FonteIndisponivel, FonteTimeout
from app.main import app

CAR = "MG-3112109-7709.AEC9.A53A.4BDB.815A.2621.3362.9991"
CANON = "MG-3112109-7709AEC9A53A4BDB815A262133629991"

PAYLOAD = {
    "codigo": CANON, "fonte": "wfs",
    "centroide": {"lat": -20.54, "lon": -41.89},
    "bbox": [-41.9, -20.55, -41.88, -20.53],
    "feature": {"type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
                "properties": {"codigo": CANON, "area_ha": 43.746, "municipio": "Caparao", "uf": "MG"}},
}


@pytest.fixture(autouse=True)
def isolado(monkeypatch, tmp_path):
    """Cache limpo em disco temporário e WFS sempre 'disponível' (mockado por teste)."""
    monkeypatch.setattr(servico.cache, "dir", tmp_path)
    servico.cache._mem.clear()
    monkeypatch.setattr(wfs, "disponivel", lambda: True)


@pytest.fixture
def client():
    return TestClient(app)


def _falha(exc):
    def f(_):
        raise exc
    return f


def test_formato_invalido_400(client):
    r = client.get("/api/car/lixo")
    assert r.status_code == 400
    assert r.json()["erro"] == "formato_invalido"


def test_sucesso_via_wfs_e_cache(client, monkeypatch):
    chamadas = []
    monkeypatch.setattr(wfs, "buscar", lambda c: chamadas.append(c) or PAYLOAD)
    r = client.get(f"/api/car/{CAR}")
    assert r.status_code == 200
    assert r.json()["fonte"] == "wfs" and r.json()["cache"] is False
    assert r.json()["feature"]["properties"]["area_ha"] == 43.746
    # segunda chamada vem do cache, sem consultar a fonte
    r2 = client.get(f"/api/car/{CAR}")
    assert r2.json()["cache"] is True
    assert chamadas == [CANON]


def test_fallback_para_parquet_quando_wfs_cai(client, monkeypatch):
    monkeypatch.setattr(wfs, "buscar", _falha(FonteIndisponivel("fora do ar")))
    monkeypatch.setattr(servico.fonte_parquet, "buscar", lambda c: {**PAYLOAD, "fonte": "parquet"})
    r = client.get(f"/api/car/{CANON}")
    assert r.status_code == 200 and r.json()["fonte"] == "parquet"


def test_404_quando_nenhuma_fonte_tem(client, monkeypatch):
    monkeypatch.setattr(wfs, "buscar", _falha(CarNaoEncontrado(CANON)))
    monkeypatch.setattr(servico.fonte_parquet, "buscar", _falha(CarNaoEncontrado(CANON)))
    r = client.get(f"/api/car/{CAR}")
    assert r.status_code == 404 and r.json()["erro"] == "nao_encontrado"


def test_502_quando_todas_as_fontes_caem(client, monkeypatch):
    monkeypatch.setattr(wfs, "buscar", _falha(FonteIndisponivel("x")))
    monkeypatch.setattr(servico.fonte_parquet, "buscar", _falha(FonteIndisponivel("base fora")))
    r = client.get(f"/api/car/{CAR}")
    assert r.status_code == 502 and r.json()["erro"] == "fonte_indisponivel"


def test_504_em_timeout(client, monkeypatch):
    monkeypatch.setattr(wfs, "buscar", _falha(FonteTimeout("lento")))
    monkeypatch.setattr(servico.fonte_parquet, "buscar", _falha(FonteTimeout("lento")))
    r = client.get(f"/api/car/{CAR}")
    assert r.status_code == 504 and r.json()["erro"] == "timeout"


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_cors_origem_permitida_e_negada(client):
    ok = client.get("/health", headers={"Origin": "http://localhost:5500"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5500"
    ruim = client.get("/health", headers={"Origin": "https://malicioso.example"})
    assert "access-control-allow-origin" not in ruim.headers
