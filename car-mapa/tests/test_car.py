"""Testes da validação/normalização do número do CAR."""
import pytest

from app.car import CarInvalido, formatar_com_pontos, normalizar

COM_PONTOS = "MG-3112109-7709.AEC9.A53A.4BDB.815A.2621.3362.9991"
SEM_PONTOS = "MG-3112109-7709AEC9A53A4BDB815A262133629991"


def test_normaliza_formato_com_pontos():
    assert normalizar(COM_PONTOS) == SEM_PONTOS


def test_aceita_formato_sem_pontos_minusculo_e_espacos():
    assert normalizar("  " + SEM_PONTOS.lower() + " ") == SEM_PONTOS


def test_ida_e_volta_com_pontos():
    assert formatar_com_pontos(SEM_PONTOS) == COM_PONTOS


@pytest.mark.parametrize("ruim", [
    "", "   ", "abc",
    "MG-3112109-123",                                        # hash curto
    "XX-3112109-" + "A" * 32,                                # UF inexistente
    "MG-311210-" + "A" * 32,                                 # IBGE com 6 dígitos
    "MG-3112109-" + "G" * 32,                                # não-hex
    "MG-3112109-7709.AEC9.A53A.4BDB.815A.2621.3362",         # pontos, mas incompleto
    "CE-3112109-" + "A" * 32,                                # IBGE de MG com UF CE
])
def test_rejeita_invalidos(ruim):
    with pytest.raises(CarInvalido):
        normalizar(ruim)
