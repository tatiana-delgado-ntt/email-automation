import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.table import Table

from src.atualizar_tickets import FUSO, LARANJA, VERMELHO, Tabela, atualizar, data_do_email

CABECALHOS = ["Ticket", "Data Receção", "Módulo", "Macro Categoria2", "Responsável", "Ação Equipa", "Comentário"]
AGORA = "2026-11-03 10:00 UTC"


def criar_folha():
    wb = Workbook()
    ws = wb.active
    ws.title = "Tickets"
    ws.append(CABECALHOS)
    ws.append(["I261103_900001", '=IFERROR(DATE(2026,11,3),"")', None, None, "Ana", "Fechado", "Comentario antigo"])
    ws.append(["I261103_900009", '=IFERROR(DATE(2026,11,3),"")', None, None, "Bruno", None, None])
    tabela = Table(displayName="Tickets", ref="A1:G3")
    ws.add_table(tabela)
    return wb, ws


def entrada(nome, ticket="", estado="sugerida", escolhido="Carla", macro="Macro", modulo="Mod", resultado=True,
            tipo="incidente", recebido="2026-11-03T09:30:00Z"):
    decisao = {"ficheiro": nome, "estado": estado}
    if estado == "sugerida":
        decisao["escolhido"] = escolhido
    elif estado != "duplicado":
        decisao["motivo"] = "Porque sim."
    res = ({"ticket_id": ticket, "macro_categoria": macro, "modulo": modulo, "tipo_pedido": tipo}
           if resultado else None)
    return {"ficheiro": nome,
            "email": {"subject": "Assunto X", "body": {"content": "Corpo do email"}, "receivedDateTime": recebido},
            "decisao": decisao, "resultado": res}


class TestAtualizarTickets(unittest.TestCase):
    def setUp(self):
        self.wb, self.ws = criar_folha()
        self.tabela = Tabela(self.ws)

    def test_caso_a_nova_linha_com_id_seguinte_e_campos(self):
        acoes = atualizar(self.tabela, [entrada("a.json")], AGORA)
        self.assertEqual(acoes[0]["caso"], "A")
        self.assertEqual(self.ws["A4"].value, "I261103_900010")
        self.assertEqual(self.ws["B4"].value, '=IFERROR(DATE(2026,11,3),"")')  # formula da Data Rececao
        self.assertEqual([self.ws["C4"].value, self.ws["D4"].value, self.ws["E4"].value],
                         ["Mod", "Macro", "Carla"])
        self.assertEqual(self.ws.tables["Tickets"].ref, "A1:G4")

    def test_ids_novos_sao_sequenciais(self):
        atualizar(self.tabela, [entrada("a.json"), entrada("b.json")], AGORA)
        self.assertEqual([self.ws["A4"].value, self.ws["A5"].value],
                         ["I261103_900010", "I261103_900011"])

    def test_prefixo_pelo_tipo_e_contagem_partilhada_no_dia(self):
        atualizar(self.tabela, [entrada("a.json", tipo="pedido"), entrada("b.json", tipo="incidente")], AGORA)
        self.assertEqual([self.ws["A4"].value, self.ws["A5"].value],
                         ["S261103_900010", "I261103_900011"])

    def test_tipo_desconhecido_assume_pedido(self):
        atualizar(self.tabela, [entrada("a.json", tipo="outro")], AGORA)
        self.assertEqual(self.ws["A4"].value[0], "S")

    def test_data_do_id_vem_do_email_e_cada_dia_reinicia_a_contagem(self):
        atualizar(self.tabela, [entrada("a.json", recebido="2026-11-04T08:00:00Z"),
                                entrada("b.json", recebido="2026-11-04T09:00:00Z"),
                                entrada("c.json", recebido="2026-11-05T09:00:00Z")], AGORA)
        self.assertEqual([self.ws["A4"].value, self.ws["A5"].value, self.ws["A6"].value],
                         ["I261104_900001", "I261104_900002", "I261105_900001"])

    def test_data_usa_a_hora_de_lisboa(self):
        if FUSO is timezone.utc:
            self.skipTest("Sem base de dados de fusos horarios (tzdata).")
        self.assertEqual(data_do_email({"receivedDateTime": "2026-07-01T23:30:00Z"}), "260702")

    def test_email_sem_data_usa_a_data_atual(self):
        hoje = datetime.now(timezone.utc).astimezone(FUSO).strftime("%y%m%d")
        self.assertEqual(data_do_email({}), hoje)

    def test_sem_atribuicao_fica_vermelho_com_nota(self):
        atualizar(self.tabela, [entrada("a.json", estado="triagem")], AGORA)
        celula = self.ws["E4"]
        self.assertIsNone(celula.value)
        self.assertEqual(celula.fill.fgColor.rgb, VERMELHO.fgColor.rgb)
        self.assertIn("triagem", celula.comment.text)
        self.assertIn("Porque sim.", celula.comment.text)

    def test_caso_b1_usa_id_do_email_e_b2_no_mesmo_lote(self):
        acoes = atualizar(self.tabela, [entrada("a.json", ticket="i261101_000123"),
                                        entrada("b.json", ticket="I261101_000123")], AGORA)
        self.assertEqual([a["caso"] for a in acoes], ["B1", "B2"])
        self.assertEqual(self.ws["A4"].value, "I261101_000123")
        self.assertIn("Corpo do email", self.ws["G4"].value)

    def test_caso_b2_so_altera_comentario_a_laranja_e_preserva_o_anterior(self):
        acoes = atualizar(self.tabela, [entrada("a.json", ticket="I261103_900001")], AGORA)
        self.assertEqual(acoes[0], {"ficheiro": "a.json", "caso": "B2", "ticket": "I261103_900001", "linha": 2})
        comentario = self.ws["G2"].value
        self.assertTrue(comentario.startswith("Comentario antigo\n\n"))
        self.assertIn("Assunto X", comentario)
        self.assertIn("Corpo do email", comentario)
        self.assertEqual(self.ws["G2"].fill.fgColor.rgb, LARANJA.fgColor.rgb)
        self.assertEqual(self.ws["E2"].value, "Ana")
        self.assertEqual(self.ws.max_row, 3)

    def test_estilo_vermelho_nao_se_propaga_as_linhas_seguintes(self):
        atualizar(self.tabela, [entrada("a.json", estado="triagem"), entrada("b.json")], AGORA)
        self.assertNotEqual(self.ws["E5"].fill.fgColor.rgb, VERMELHO.fgColor.rgb)
        self.assertEqual(self.ws["E5"].value, "Carla")

    def test_numero_continua_apos_o_maior_do_dia_mesmo_com_linhas_fora_do_padrao(self):
        self.ws.append(["S260101_000001", None, None, None, None, None, None])
        self.ws.tables["Tickets"].ref = "A1:G4"
        self.assertEqual(Tabela(self.ws).novo_id("incidente", "261103"), "I261103_900010")

    def test_nao_repete_ids_ja_existentes(self):
        self.ws["A2"].value = "S261103_900010"  # numero ja usado no dia por outro tipo
        tabela = Tabela(self.ws)
        self.assertEqual(tabela.novo_id("incidente", "261103"), "I261103_900011")
        self.assertEqual(tabela.novo_id("pedido", "261103"), "S261103_900012")

    def test_com_responsavel_acao_equipa_em_analise_e_sem_nao(self):
        atualizar(self.tabela, [entrada("a.json"), entrada("b.json", estado="triagem")], AGORA)
        self.assertEqual(self.ws["F4"].value, "Em análise")
        self.assertIsNone(self.ws["F5"].value)

    def test_duplicados_e_sem_classificacao_nao_alteram_o_excel(self):
        acoes = atualizar(self.tabela, [
            entrada("a.json", estado="duplicado"),
            entrada("b.json", estado="sem_classificacao", resultado=False)], AGORA)
        self.assertEqual([a["caso"] for a in acoes], ["ignorado", "ignorado"])
        self.assertEqual(self.ws.max_row, 3)

    def test_comentario_truncado_respeita_limite_da_celula(self):
        e = entrada("a.json", ticket="I261103_900001")
        e["email"]["body"]["content"] = "x" * 40000
        atualizar(self.tabela, [e], AGORA)
        self.assertLessEqual(len(self.ws["G2"].value), 32000)
        self.assertTrue(self.ws["G2"].value.endswith("[texto truncado]"))

    def test_guardar_e_reabrir_mantem_tabela_e_nota(self):
        atualizar(self.tabela, [entrada("a.json", estado="triagem")], AGORA)
        with tempfile.TemporaryDirectory() as d:
            caminho = Path(d) / "t.xlsx"
            self.wb.save(caminho)
            ws = load_workbook(caminho)["Tickets"]
            self.assertEqual(ws.tables["Tickets"].ref, "A1:G4")
            self.assertIn("triagem", ws["E4"].comment.text)


if __name__ == "__main__":
    unittest.main()
