import json
import tempfile
import unittest
from pathlib import Path

from src.formatar_resultados_outlook import formatar_resultados


class TestFormatarResultadosOutlook(unittest.TestCase):
    def test_artifact_flattened_and_names_match_across_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            emails = root / "emails"
            resultados = root / "resultados"
            atribuicoes_dir = root / "atribuicoes"
            tickets = root / "tickets-atualizado"
            saida = root / "artifact"
            for pasta in (emails, resultados, atribuicoes_dir, tickets):
                pasta.mkdir()

            entradas = {
                "a.json": {"subject": "Original"},
                "b.json": {"subject": "Cópia"},
                "c.json": {"subject": "Sem classificação"},
                "d.json": {"subject": "Erro na entrada"},
            }
            for nome, email in entradas.items():
                (emails / nome).write_text(json.dumps(email), encoding="utf-8")

            registos = [
                {"ficheiro": "a.json", "estado": "ok", "resultado": {"ticket_id": ""}},
                {"ficheiro": "b.json", "estado": "duplicado", "duplicado_de": "a.json"},
                {"ficheiro": "c.json", "estado": "erro", "erro": {"etapa": "copilot"}},
                {"ficheiro": "d.json", "estado": "erro", "erro": {"etapa": "entrada"}},
            ]
            for registo in registos:
                (resultados / registo["ficheiro"]).write_text(json.dumps(registo), encoding="utf-8")

            atribuicoes = [
                {"ficheiro": "a.json", "estado": "sugerida"},
                {"ficheiro": "b.json", "estado": "duplicado", "duplicado_de": "a.json"},
                {"ficheiro": "c.json", "estado": "sem_classificacao"},
                {"ficheiro": "d.json", "estado": "sem_classificacao"},
            ]
            (atribuicoes_dir / "_atribuicoes.json").write_text(json.dumps(atribuicoes), encoding="utf-8")
            alteracoes = [
                {"ficheiro": "a.json", "caso": "A", "ticket": "I261218_900001"},
                {"ficheiro": "b.json", "caso": "ignorado", "motivo": "Duplicado de a.json."},
                {"ficheiro": "c.json", "caso": "ignorado", "motivo": "Sem classificação."},
                {"ficheiro": "d.json", "caso": "ignorado", "motivo": "Sem classificação."},
            ]
            (tickets / "_alteracoes-excel.json").write_text(json.dumps(alteracoes), encoding="utf-8")
            (tickets / "Tickets Table.xlsx").write_bytes(b"test")

            resumo = formatar_resultados(
                emails, resultados, atribuicoes_dir / "_atribuicoes.json",
                tickets / "_alteracoes-excel.json", tickets, saida
            )

            original = "I261218_900001.json"
            duplicado = "I261218_900001 duplicado 1.json"
            self.assertTrue((saida / "emails-detetados" / original).exists())
            self.assertTrue((saida / "emails-detetados" / duplicado).exists())
            self.assertTrue((saida / "resultados-emails" / "nao classificado 1.json").exists())
            self.assertTrue((saida / "resultados-emails" / "erro 1.json").exists())
            self.assertEqual(
                json.loads((saida / "resultados-emails" / duplicado).read_text(encoding="utf-8"))["duplicado_de"],
                original,
            )
            self.assertEqual(
                json.loads((saida / "tickets-atualizado" / "_alteracoes-excel.json").read_text(
                    encoding="utf-8"
                ))[1]["ficheiro"],
                duplicado,
            )
            self.assertTrue((saida / "tickets-atualizado" / "Tickets Table.xlsx").exists())
            self.assertTrue((saida / "_atribuicoes.json").exists())
            self.assertFalse((saida / "atribuicoes").exists())
            self.assertEqual(resumo["duplicados"], 1)


if __name__ == "__main__":
    unittest.main()
