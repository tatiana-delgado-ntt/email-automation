import argparse
import json
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils.cell import range_boundaries


def extrair_pares(caminho: Path) -> list[dict[str, str]]:
    workbook = load_workbook(caminho, data_only=True)
    try:
        if "Skills" not in workbook.sheetnames:
            raise ValueError("A matriz deve conter a folha Skills.")
        folha = workbook["Skills"]
        if "Skills" not in folha.tables:
            raise ValueError("A folha Skills deve conter a tabela Skills.")
        tabela = folha.tables["Skills"]
        col_inicio, linha_inicio, col_fim, linha_fim = range_boundaries(tabela.ref)
        cabecalhos = [
            folha.cell(linha_inicio, coluna).value
            for coluna in range(col_inicio, col_fim + 1)
        ]
        if cabecalhos.count("Dominio") != 1 or cabecalhos.count("Competencia") != 1:
            raise ValueError("A tabela deve ter colunas unicas Dominio e Competencia.")
        coluna_dominio = col_inicio + cabecalhos.index("Dominio")
        coluna_competencia = col_inicio + cabecalhos.index("Competencia")
        pares: set[tuple[str, str]] = set()
        for linha in range(linha_inicio + 1, linha_fim - (tabela.totalsRowCount or 0) + 1):
            dominio = folha.cell(linha, coluna_dominio).value
            competencia = folha.cell(linha, coluna_competencia).value
            if dominio is None and competencia is None:
                continue
            if not isinstance(dominio, str) or not isinstance(competencia, str):
                raise ValueError(f"Dominio/Competencia invalidos na linha {linha}.")
            dominio, competencia = dominio.strip(), competencia.strip()
            if not dominio and not competencia:
                continue
            if not dominio or not competencia:
                raise ValueError(f"Par incompleto na linha {linha}.")
            if any(caracter in valor for valor in (dominio, competencia) for caracter in "\r\n|"):
                raise ValueError(f"Separador ou quebra de linha num par na linha {linha}.")
            pares.add((dominio, competencia))
        if not pares:
            raise ValueError("A tabela Skills nao contem pares validos.")
        return [
            {"dominio": dominio, "competencia": competencia}
            for dominio, competencia in sorted(pares)
        ]
    finally:
        workbook.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Extrair pares unicos da tabela Skills.")
    parser.add_argument("matriz", type=Path)
    parser.add_argument("saida", type=Path)
    args = parser.parse_args()
    pares = extrair_pares(args.matriz)
    args.saida.write_text(
        json.dumps(pares, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Taxonomia preparada: {len(pares)} pares unicos, sem pessoas ou niveis.")


if __name__ == "__main__":
    main()
