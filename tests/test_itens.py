import pytest

from app.itens import de_csv, validar


def test_de_csv_ponto_e_virgula_com_bom():
    csv = '﻿item;descricao;obrigatorios;fator\n1;Monitor 23,8;monitor + 23;\n'.encode()
    itens = de_csv(csv)
    assert itens[0]['descricao'] == 'Monitor 23,8'
    assert itens[0]['busca'] == 'Monitor 23,8'
    assert itens[0]['fator'] == '1'


def test_validar_exige_obrigatorios():
    with pytest.raises(ValueError, match='faltam obrigatorios'):
        validar([{'item': '1', 'descricao': 'Monitor'}])


def test_validar_numera_itens_sem_numero():
    itens = validar([{'descricao': 'A', 'obrigatorios': 'a'}, {'descricao': 'B', 'obrigatorios': 'b'}])
    assert [i['item'] for i in itens] == ['1', '2']


def test_validar_lista_vazia_e_limite():
    with pytest.raises(ValueError):
        validar([])
    with pytest.raises(ValueError, match='200'):
        validar([{'descricao': 'x', 'obrigatorios': 'x'}] * 201)
