"""Leitor de arquivos .dbc do DATASUS, em Python puro.

Um .dbc é um .dbf com o cabeçalho intacto, 4 bytes de verificação e os registros
comprimidos no formato "implode" da PKWARE (DCL). As bibliotecas prontas não têm
versão para o Python 3.14 no Windows; este módulo evita instalar um compilador.
A descompressão segue o algoritmo publicado por Mark Adler em blast.c (licença zlib).
"""
from __future__ import annotations

# Comprimentos dos códigos de Huffman, compactados: 4 bits altos = repetições - 1,
# 4 bits baixos = número de bits (tabelas do blast.c).
_LITERAIS = bytes([
    11, 124, 8, 7, 28, 7, 188, 13, 76, 4, 10, 8, 12, 10, 12, 10, 8, 23, 8, 9, 7, 6, 7, 8, 7, 6,
    55, 8, 23, 24, 12, 11, 7, 9, 11, 12, 6, 7, 22, 5, 7, 24, 6, 11, 9, 6, 7, 22, 7, 11, 38, 7,
    9, 8, 25, 11, 8, 11, 9, 12, 8, 12, 5, 38, 5, 38, 5, 11, 7, 5, 6, 21, 6, 10, 53, 8, 7, 24,
    10, 27, 44, 253, 253, 253, 252, 252, 252, 13, 12, 45, 12, 45, 12, 61, 12, 45, 44, 173])
_COMPRIMENTOS = bytes([2, 35, 36, 53, 38, 23])
_DISTANCIAS = bytes([2, 20, 53, 230, 247, 151, 248])
_BASE = (3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264)
_EXTRA = (0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8)
_FIM = 519


class DbcInvalido(ValueError):
    """O arquivo não é um .dbc íntegro."""


def _tabela(compactada: bytes) -> tuple[list[tuple[int, int]], int]:
    """Tabela direta: os próximos `n` bits do fluxo -> (símbolo, bits do código)."""
    bits = [b & 15 for b in compactada for _ in range((b >> 4) + 1)]
    n = max(bits)
    tabela = [(-1, 0)] * (1 << n)
    codigo = anterior = 0
    for tamanho, simbolo in sorted((t, s) for s, t in enumerate(bits)):
        codigo <<= tamanho - anterior
        anterior = tamanho
        # no fluxo, os bits do código vêm invertidos e do mais significativo ao menos
        chave = int(format(codigo ^ ((1 << tamanho) - 1), f"0{tamanho}b")[::-1], 2)
        for i in range(chave, 1 << n, 1 << tamanho):
            tabela[i] = (simbolo, tamanho)
        codigo += 1
    return tabela, (1 << n) - 1


_TAB_LIT, _MASC_LIT = _tabela(_LITERAIS)
_TAB_COMP, _MASC_COMP = _tabela(_COMPRIMENTOS)
_TAB_DIST, _MASC_DIST = _tabela(_DISTANCIAS)


def explodir(dados: bytes) -> bytes:
    """Descomprime um fluxo "implode" da PKWARE."""
    if len(dados) < 2 or dados[0] > 1 or not 4 <= dados[1] <= 6:
        raise DbcInvalido("fluxo comprimido com cabeçalho inválido")
    codificado, bits_dist = dados[0], dados[1]
    saida = bytearray()
    pos, reserva, n = 2, 0, 0
    while True:
        # um símbolo inteiro usa no máximo 30 bits
        if n < 32:
            bloco = dados[pos:pos + 8]
            reserva |= int.from_bytes(bloco, "little") << n
            pos += len(bloco)
            n += 8 * len(bloco)
        if not reserva & 1:                       # literal
            reserva >>= 1
            if codificado:
                simbolo, b = _TAB_LIT[reserva & _MASC_LIT]
            else:
                simbolo, b = reserva & 255, 8
            reserva >>= b
            n -= b + 1
            if n < 0:
                raise DbcInvalido("fluxo comprimido truncado")
            saida.append(simbolo)
            continue
        reserva >>= 1                             # cópia de um trecho anterior
        simbolo, b = _TAB_COMP[reserva & _MASC_COMP]
        reserva >>= b
        extra = _EXTRA[simbolo]
        tamanho = _BASE[simbolo] + (reserva & ((1 << extra) - 1))
        reserva >>= extra
        n -= 1 + b + extra
        if n < 0:
            raise DbcInvalido("fluxo comprimido truncado")
        if tamanho == _FIM:
            return bytes(saida)
        simbolo, b = _TAB_DIST[reserva & _MASC_DIST]
        reserva >>= b
        baixos = 2 if tamanho == 2 else bits_dist
        distancia = (simbolo << baixos) + (reserva & ((1 << baixos) - 1)) + 1
        reserva >>= baixos
        n -= b + baixos
        if n < 0:
            raise DbcInvalido("fluxo comprimido truncado")
        inicio = len(saida) - distancia
        if inicio < 0:
            raise DbcInvalido("referência a dados antes do início")
        if distancia >= tamanho:
            saida += saida[inicio:inicio + tamanho]
        else:                                     # o trecho se sobrepõe: repete o padrão
            padrao = saida[inicio:]
            saida += (padrao * (tamanho // distancia + 1))[:tamanho]


def dbc_para_dbf(dados: bytes) -> bytes:
    """Devolve o conteúdo do .dbf equivalente, conferindo o tamanho pelo cabeçalho."""
    if len(dados) < 32:
        raise DbcInvalido("arquivo menor que um cabeçalho .dbf")
    registros = int.from_bytes(dados[4:8], "little")
    cabecalho = int.from_bytes(dados[8:10], "little")
    largura = int.from_bytes(dados[10:12], "little")
    corpo = explodir(dados[cabecalho + 4:])
    if len(corpo) < registros * largura:
        raise DbcInvalido(f"esperava {registros * largura} bytes de registros, vieram {len(corpo)}")
    return dados[:cabecalho] + corpo
