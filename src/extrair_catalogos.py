import argparse
import json
from pathlib import Path
from typing import TypedDict

from openpyxl import load_workbook

from extrair_taxonomia import extrair_pares


class Catalogos(TypedDict):
    macro_categorias: list[str]
    modulos: list[str]
    pares: list[dict[str, str]]


def extrair_listas(caminho: Path) -> tuple[list[str], list[str]]:
    workbook = load_workbook(caminho, read_only=True, data_only=False)
    try:
        if "Tabelas Auxiliares" not in workbook.sheetnames:
            raise ValueError("O Excel de tickets deve conter a folha Tabelas Auxiliares.")
        folha = workbook["Tabelas Auxiliares"]
        cabecalhos = [celula.value for celula in next(folha.iter_rows(min_row=1, max_row=1))]
        colunas: dict[int, list[str]] = {}
        for cabecalho in ("Macro Categorias", "Módulo"):
            if cabecalhos.count(cabecalho) != 1:
                raise ValueError(f"A folha deve ter um cabecalho unico {cabecalho}.")
            colunas[cabecalhos.index(cabecalho)] = []
        for numero, linha in enumerate(folha.iter_rows(min_row=2), start=2):
            for coluna, valores in colunas.items():
                celula = linha[coluna]
                valor = celula.value
                if valor is None:
                    continue
                if celula.data_type == "f" or not isinstance(valor, str):
                    raise ValueError(
                        f"Valor nao textual ou formula em {cabecalhos[coluna]}, linha {numero}."
                    )
                valor = valor.strip()
                if not valor:
                    continue
                if any(caracter in valor for caracter in "\r\n"):
                    raise ValueError(f"Quebra de linha em {cabecalhos[coluna]}, linha {numero}.")
                if valor not in valores:
                    valores.append(valor)
        for coluna, valores in colunas.items():
            if not valores:
                raise ValueError(f"Catalogo vazio: {cabecalhos[coluna]}.")
        return (
            colunas[cabecalhos.index("Macro Categorias")],
            colunas[cabecalhos.index("Módulo")],
        )
    finally:
        workbook.close()


def extrair_catalogos(tickets: Path, matriz: Path) -> Catalogos:
    macro_categorias, modulos = extrair_listas(tickets)
    return {
        "macro_categorias": macro_categorias,
        "modulos": modulos,
        "pares": extrair_pares(matriz),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Extrair catalogos atuais dos dois Excel.")
    parser.add_argument("tickets", type=Path)
    parser.add_argument("matriz", type=Path)
    parser.add_argument("saida", type=Path)
    args = parser.parse_args()
    catalogos = extrair_catalogos(args.tickets, args.matriz)
    args.saida.write_text(
        json.dumps(catalogos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Catalogos preparados: {len(catalogos['macro_categorias'])} macrocategorias, "
        f"{len(catalogos['modulos'])} modulos, {len(catalogos['pares'])} pares. "
        "Sem pessoas, niveis ou historico."
    )


if __name__ == "__main__":
    main()
