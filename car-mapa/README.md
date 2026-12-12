# CAR Mapa

Digite o número de um **CAR** (Cadastro Ambiental Rural, formato `UF-códigoIBGE-hash`) e veja o
polígono do imóvel num mapa (satélite ou ruas), com área, município, status, tipo e condição.
Baixe o contorno em **GeoJSON** ou **KML**, copie as coordenadas do centroide ou abra no Google Maps.

## Arquitetura

```
 Navegador ──► GitHub Pages (frontend/, HTML+JS+Leaflet, estático)
                    │  GET /api/car/{codigo}   (CORS: só a origem do Pages)
                    ▼
              Render (backend/FastAPI, plano gratuito)
                    ├─ 1ª fonte: WFS do SICAR (geoserver.car.gov.br)   ← camada ainda não validada
                    └─ fallback: GeoParquet público (source.coop) via índice local
```

- **Frontend** (`frontend/`): sem build. A URL da API fica só em `frontend/config.js`.
- **Backend** (`app/`): valida/normaliza o CAR, consulta as fontes, deduplica, faz cache e devolve
  GeoJSON + centroide + bbox.
- **Fonte de dados:** o WFS do SICAR recusou conexões de nuvem nos testes, então a camada e os campos
  dele **não foram validados** (`WFS_CAMADA` é um palpite configurável). Na prática tudo sai do
  GeoParquet `brazil-car-area-imovel` (Tristan Grupp, source.coop, **CC-BY-4.0**), com dados **até 31/12/2025**.
  CARs mais novos retornam "não encontrado".

### Formato do CAR
Aceita o hash com ou sem pontos, em qualquer caixa; internamente vira o hash sem pontos (como a base guarda):

```
MG-3112109-7709.AEC9.A53A.4BDB.815A.2621.3362.9991   (entrada)
MG-3112109-7709AEC9A53A4BDB815A262133629991          (canônico)
```

`cod_imovel` não é único na base. A deduplicação prioriza: não cancelado → atualização mais recente
→ ativo → maior área.

## Rodar localmente

```bash
cd car-mapa
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
python scripts/build_index.py        # uma vez: baixa ~170 MB e gera data/index.parquet (~240 MB)
uvicorn app.main:app --port 8000     # API em http://127.0.0.1:8000
```

Em outro terminal, sirva o frontend (a origem `http://127.0.0.1:5500` já é permitida por padrão no CORS):

```bash
cd car-mapa/frontend
python -m http.server 5500
```

Abra `http://127.0.0.1:5500`. Em `localhost`/`127.0.0.1` o frontend usa automaticamente `API_URL_LOCAL`
(`http://127.0.0.1:8000`); em qualquer outro endereço usa `API_URL_PRODUCAO`.

Testes do backend: `python -m pytest -q`

## Deploy

Ordem recomendada: **backend (Render) → config.js → frontend (Pages) → CORS**.

### 1. Backend no Render
1. Crie uma conta em <https://render.com> e conecte seu GitHub.
2. **New → Blueprint** (ou *Web Service*) e escolha o repositório do CAR Mapa. O `render.yaml` define:
   - build: `pip install -r requirements.txt && python scripts/build_index.py` (baixa ~170 MB e gera o
     índice; leva alguns minutos e roda só no build);
   - start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`;
   - health check: `/health`.
3. Preencha a variável **`ALLOWED_ORIGINS`** com a origem do Pages, ex.: `https://c1azevedo.github.io`
   (sem barra no final e **sem** `/car-mapa`). Várias origens: separe por vírgula.
4. Anote a URL do serviço, ex.: `https://car-mapa-api.onrender.com`. Teste: `<URL>/health` → `{"status":"ok"}`.

> Plano gratuito: o serviço "dorme" após ~15 min parado; a primeira consulta depois disso leva ~30–60 s.
> O frontend avisa o usuário. O plano gratuito tem 512 MB de RAM — se faltar memória, use um plano maior.

### 2. URL da API no frontend
Edite `frontend/config.js` e troque `API_URL_PRODUCAO` (hoje `https://SEU-BACKEND.onrender.com`) pela URL do Render.

### 3. Frontend no GitHub Pages
O workflow `.github/workflows/pages.yml` publica a pasta `frontend/` a cada push na branch `main`.
Em **Settings → Pages → Source**, escolha **GitHub Actions**. Link final: `https://<usuario>.github.io/<repositorio>/`.

### CORS
O backend só aceita chamadas do navegador vindas das origens em `ALLOWED_ORIGINS`. Erro de CORS no
console do navegador = a origem do Pages não está na lista (confira ortografia, `https://`, sem barra final).

## API

`GET /api/car/{codigo}` → `{codigo, fonte, cache, centroide{lat,lon}, bbox[minLon,minLat,maxLon,maxLat], feature}`

| Código | Situação |
|---|---|
| 400 | formato do CAR inválido |
| 404 | CAR não encontrado |
| 502 | fonte de dados indisponível (ou índice ausente) |
| 504 | timeout da fonte |

`GET /health` → `{"status": "ok"}`

## Configuração (variáveis de ambiente)
Veja `.env.example`. Não há credenciais no código; as fontes são públicas.

## Créditos e aviso
Geometrias: base `brazil-car-area-imovel` de Tristan Grupp (source.coop), derivada do SICAR, CC-BY-4.0.
Imagens: Esri World Imagery. Ruas: © colaboradores do OpenStreetMap.
Ferramenta informativa: **não substitui a consulta oficial no SICAR**.
