"""API FastAPI do CAR Mapa.

Rodar:  uvicorn app.main:app --reload
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import config, servico
from .car import CarInvalido, normalizar
from .erros import CarNaoEncontrado, FonteIndisponivel, FonteTimeout

app = FastAPI(title="CAR Mapa", version="0.1.0")

# CORS: só as origens configuradas (ALLOWED_ORIGINS) podem chamar a API pelo navegador
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_methods=["GET"],
    allow_headers=["*"],
    max_age=3600,
)


def _erro(status: int, codigo: str, mensagem: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"erro": codigo, "mensagem": mensagem})


@app.get("/health")
@app.get("/api/saude")
def saude():
    return {"status": "ok"}


@app.get("/api/car/{codigo}")
def obter_car(codigo: str):
    try:
        canonico = normalizar(codigo)
    except CarInvalido as e:
        return _erro(400, "formato_invalido", str(e))
    try:
        return servico.consultar(canonico)
    except CarNaoEncontrado:
        return _erro(404, "nao_encontrado",
                     "CAR não encontrado. Confira o número; a base pública pode estar defasada "
                     "(dados até 31/12/2025).")
    except FonteTimeout as e:
        return _erro(504, "timeout", f"{e} Tente novamente em instantes.")
    except FonteIndisponivel as e:
        return _erro(502, "fonte_indisponivel", f"Fonte de dados indisponível: {e}")
