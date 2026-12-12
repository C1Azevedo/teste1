# CAR Mapa

Digite um número de CAR (`UF-códigoIBGE-hash`) e veja o polígono do imóvel num mapa.

Estado atual: **Etapa 2 (backend)**. O frontend (Leaflet) vem na Etapa 3.

## Fontes de dados

| Ordem | Fonte | Situação |
|---|---|---|
| 1ª (primária) | WFS do SICAR (`geoserver.car.gov.br`) | **Camada e campos ainda não validados**: o servidor recusou conexões vindas de nuvem. Configure `WFS_CAMADA` após rodar um `GetCapabilities` de uma rede no Brasil. |
| 2ª (fallback) | GeoParquet público `AREA_IMOVEL` no source.coop (CC-BY-4.0) | Validado. Dados até 31/12/2025. |

Se o WFS falhar (timeout, bloqueio, camada errada), a API cai automaticamente no Parquet e
pausa o WFS por 60 s (`WFS_PAUSA_APOS_FALHA`).

### Formato do CAR
Aceita o hash com ou sem pontos, em qualquer caixa. Internamente é normalizado para
o hash sem pontos (como a base guarda):

```
MG-3112109-7709.AEC9.A53A.4BDB.815A.2621.3362.9991   (entrada)
MG-3112109-7709AEC9A53A4BDB815A262133629991          (canônico)
```

`cod_imovel` **não é único** na base. A deduplicação prioriza: não cancelado → atualização
mais recente → ativo → maior área.

## Executar localmente

```bash
cd car-mapa
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Gere o índice local uma vez (baixa ~170 MB do source.coop; alguns minutos):

```bash
python scripts/build_index.py
```

Suba a API:

```bash
uvicorn app.main:app --reload
```

Teste:

```bash
curl "http://127.0.0.1:8000/api/car/MG-3112109-7709.AEC9.A53A.4BDB.815A.2621.3362.9991"
```

## API

`GET /api/car/{codigo}` devolve:

```json
{
  "codigo": "MG-3112109-7709AEC9A53A4BDB815A262133629991",
  "fonte": "parquet",
  "cache": false,
  "centroide": {"lat": -20.5421, "lon": -41.8940},
  "bbox": [min_lon, min_lat, max_lon, max_lat],
  "feature": {"type": "Feature", "geometry": {...}, "properties": {
    "area_ha": 43.746, "municipio": "Caparao", "uf": "MG", "status": "Pendente",
    "tipo": "Imóvel rural", "condicao": "...", "modulos_fiscais": 1.8227, "...": "..."}}
}
```

| Código | Situação |
|---|---|
| 400 | formato do CAR inválido |
| 404 | CAR não encontrado |
| 502 | fonte de dados indisponível (ou índice ausente) |
| 504 | timeout da fonte |

`GET /api/saude` → `{"status": "ok"}`.

## Testes

```bash
python -m pytest -q
```

Cobrem a validação do CAR, o endpoint (fontes simuladas, sem rede) e a fonte Parquet
(duplicatas, centroide, bbox) com um arquivo minúsculo gerado nos testes.

## Configuração
Tudo por variáveis de ambiente (`.env.example`). Não há credenciais no código.

## Créditos
Geometrias: base `brazil-car-area-imovel` de Tristan Grupp (source.coop), derivada do SICAR,
licença CC-BY-4.0.
