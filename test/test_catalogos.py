import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook
from openpyxl.worksheet.table import Table

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from extrair_catalogos import extrair_catalogos, extrair_listas


class CatalogosTests(unittest.TestCase):
    def criar_tickets(
        self,
        caminho: Path,
        linhas: list[list[object]],
        cabecalhos: list[str] | None = None,
        folha: str = "Tabelas Auxiliares",
    ) -> None:
        workbook = Workbook()
        sheet = workbook.active
        assert sheet is not None
        sheet.title = folha
        sheet.append(cabecalhos or ["Ignorar", "Macro Categorias", "Módulo"])
        for linha in linhas:
            sheet.append(linha)
        workbook.save(caminho)
        workbook.close()

    def criar_matriz(self, caminho: Path) -> None:
        workbook = Workbook()
        sheet = workbook.active
        assert sheet is not None
        sheet.title = "Skills"
        sheet.append(["Dominio", "Competencia", "Pessoa", "Nivel"])
        sheet.append(["A", "X", "Nao exportar", 4])
        sheet.add_table(Table(displayName="Skills", ref="A1:D2"))
        workbook.save(caminho)
        workbook.close()

    def test_catalogos_unicos_sem_historico_e_com_grafia_preservada(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            tickets, matriz = Path(pasta) / "tickets.xlsx", Path(pasta) / "matriz.xlsx"
            self.criar_tickets(tickets, [
                ["Nao exportar", " Integração SAP ", " Integrações "],
                [None, None, None],
                ["Nao exportar", "Integração SAP", "Integrações"],
                [None, "Acessos Dynamics", "N/A"],
                [None, " ", " "],
            ])
            self.criar_matriz(matriz)
            self.assertEqual(extrair_catalogos(tickets, matriz), {
                "macro_categorias": ["Integração SAP", "Acessos Dynamics"],
                "modulos": ["Integrações", "N/A"],
                "pares": [{"dominio": "A", "competencia": "X"}],
            })

    def test_rele_ficheiro_em_cada_extracao_sem_cache(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            tickets = Path(pasta) / "tickets.xlsx"
            self.criar_tickets(tickets, [[None, "Antes", "M1"]])
            self.assertEqual(extrair_listas(tickets), (["Antes"], ["M1"]))
            self.criar_tickets(tickets, [[None, "Depois", "M2"]])
            self.assertEqual(extrair_listas(tickets), (["Depois"], ["M2"]))

    def test_localiza_colunas_pelo_cabecalho(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            tickets = Path(pasta) / "tickets.xlsx"
            self.criar_tickets(tickets, [["M", "A"]], ["Módulo", "Macro Categorias"])
            self.assertEqual(extrair_listas(tickets), (["A"], ["M"]))

    def test_rejeita_folha_cabecalhos_e_catalogos_invalidos(self) -> None:
        casos = [
            ("Outra", ["Macro Categorias", "Módulo"], [["A", "M"]]),
            ("Tabelas Auxiliares", ["Outra", "Módulo"], [["A", "M"]]),
            ("Tabelas Auxiliares", ["Macro Categorias", "Módulo", "Módulo"], [["A", "M", "M"]]),
            ("Tabelas Auxiliares", ["Macro Categorias", "Módulo"], [[None, "M"]]),
            ("Tabelas Auxiliares", ["Macro Categorias", "Módulo"], [["A", None]]),
            ("Tabelas Auxiliares", ["Macro Categorias", "Módulo"], [[12, "M"]]),
            ("Tabelas Auxiliares", ["Macro Categorias", "Módulo"], [["A\nB", "M"]]),
            ("Tabelas Auxiliares", ["Macro Categorias", "Módulo"], [['="A"', "M"]]),
        ]
        with tempfile.TemporaryDirectory() as pasta:
            tickets = Path(pasta) / "tickets.xlsx"
            for folha, cabecalhos, linhas in casos:
                with self.subTest(folha=folha, cabecalhos=cabecalhos, linhas=linhas):
                    self.criar_tickets(tickets, linhas, cabecalhos, folha)
                    with self.assertRaises(ValueError):
                        extrair_listas(tickets)
            with self.assertRaises(FileNotFoundError):
                extrair_listas(Path(pasta) / "inexistente.xlsx")

    def test_cli_escreve_catalogos_atuais_e_falha_sem_fallback(self) -> None:
        script = Path(__file__).resolve().parents[1] / "src" / "extrair_catalogos.py"
        with tempfile.TemporaryDirectory() as pasta:
            tickets, matriz, saida = [Path(pasta) / nome for nome in (
                "tickets.xlsx", "matriz.xlsx", "catalogos.json"
            )]
            self.criar_tickets(tickets, [[None, "Antes", "M"]])
            self.criar_matriz(matriz)
            comando = [sys.executable, str(script), str(tickets), str(matriz), str(saida)]
            subprocess.run(comando, check=True, capture_output=True)
            self.assertEqual(json.loads(saida.read_text(encoding="utf-8"))["macro_categorias"], ["Antes"])
            self.criar_tickets(tickets, [[None, "Depois", "M"]])
            subprocess.run(comando, check=True, capture_output=True)
            self.assertEqual(json.loads(saida.read_text(encoding="utf-8"))["macro_categorias"], ["Depois"])
            self.criar_tickets(tickets, [[None, None, "M"]])
            falha = subprocess.run(comando, capture_output=True, text=True)
            self.assertNotEqual(falha.returncode, 0)
            self.assertIn("Catalogo vazio", falha.stderr)
            self.assertEqual(json.loads(saida.read_text(encoding="utf-8"))["macro_categorias"], ["Depois"])


if __name__ == "__main__":
    unittest.main()
