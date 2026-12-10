import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook
from openpyxl.worksheet.table import Table

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from extrair_taxonomia import extrair_pares


class TaxonomiaTests(unittest.TestCase):
    def extrair(self, linhas: list[list[object]]) -> list[dict[str, str]]:
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "matriz.xlsx"
            workbook = Workbook()
            folha = workbook.active
            assert folha is not None
            folha.title = "Skills"
            folha.append(["Dominio", "Competencia", "Pessoa", "Nivel"])
            for linha in linhas:
                folha.append(linha)
            folha.add_table(Table(displayName="Skills", ref=f"A1:D{folha.max_row}"))
            workbook.save(caminho)
            workbook.close()
            return extrair_pares(caminho)

    def test_pares_unicos_sem_cruzar_dominios_ou_exportar_pessoas(self) -> None:
        pares = self.extrair([
            ["A", "X", "Pessoa 1", 3],
            ["A", "X", "Pessoa 2", 4],
            [" A ", " X ", "Pessoa 3", 2],
            ["B", "X", "Pessoa 4", 3],
            ["A", "Y", "Pessoa 5", 4],
        ])
        self.assertEqual(pares, [
            {"dominio": "A", "competencia": "X"},
            {"dominio": "A", "competencia": "Y"},
            {"dominio": "B", "competencia": "X"},
        ])

    def test_rejeita_par_incompleto(self) -> None:
        with self.assertRaisesRegex(ValueError, "linha 2"):
            self.extrair([["A", None, "Pessoa", 3]])

    def test_rejeita_taxonomia_vazia(self) -> None:
        with self.assertRaisesRegex(ValueError, "nao contem pares"):
            self.extrair([[None, None, "Pessoa", 3]])

    def test_preserva_acentos_e_grafia(self) -> None:
        self.assertEqual(
            self.extrair([["Domínio", "Integração", "Pessoa", 3]]),
            [{"dominio": "Domínio", "competencia": "Integração"}],
        )


if __name__ == "__main__":
    unittest.main()
