import unittest

from src.atribuir import atribuir_lote, decidir

P1 = ("Dynamics365", "A")
P2 = ("Dynamics365", "B")
MATRIZ = {
    P1: {"Ana": 4, "Bruno": 3, "Carla": 2},
    P2: {"Ana": 2, "Bruno": 4},
}


def resultado(*confs, triage=False, ticket=""):
    pares = [{"dominio": "Dynamics365", "competencia": c, "confidence_par": v, "evidence": "x"}
             for c, v in zip("ABC", confs)]
    return {"pares_candidatos": pares, "needs_triage": triage, "ticket_id": ticket}


class TestAtribuir(unittest.TestCase):
    def test_um_par_menor_carga_antes_de_nivel(self):
        d = decidir(resultado(0.8), MATRIZ, {"ana": 3, "bruno": 1})
        self.assertEqual(d["escolhido"], "Bruno")
        self.assertEqual({c["pessoa"] for c in d["candidatos"]}, {"Ana", "Bruno"})

    def test_empate_de_carga_usa_nivel(self):
        self.assertEqual(decidir(resultado(0.8), MATRIZ, {})["escolhido"], "Ana")

    def test_nivel_2_so_sem_3_ou_4(self):
        d = decidir(resultado(0.8), {P1: {"Carla": 2}}, {})
        self.assertEqual(d["escolhido"], "Carla")

    def test_triagem_e_limiar(self):
        self.assertEqual(decidir(resultado(0.8, triage=True), MATRIZ, {})["estado"], "triagem")
        self.assertEqual(decidir(resultado(0.29), MATRIZ, {})["estado"], "triagem")
        self.assertEqual(decidir(resultado(0.3), MATRIZ, {})["estado"], "sugerida")

    def test_par_fora_da_margem_e_ignorado(self):
        d = decidir(resultado(0.6, 0.44), MATRIZ, {})
        self.assertEqual(len(d["pares_usados"]), 1)
        d = decidir(resultado(0.6, 0.45), MATRIZ, {})
        self.assertEqual(len(d["pares_usados"]), 2)

    def test_margem_exata_nao_falha_por_virgula_flutuante(self):
        # 0.40-0.25 = 0.15000000000000002 em float
        d = decidir(resultado(0.40, 0.25, 0.25), MATRIZ, {})
        self.assertEqual(len(d["pares_usados"]), 3)
        d = decidir(resultado(0.40, 0.24), MATRIZ, {})
        self.assertEqual(len(d["pares_usados"]), 1)

    def test_multi_par_pesa_niveis_por_confianca(self):
        # pesos 0.5/0.5: Ana=3.0, Bruno=3.5; Ana fora da margem 0.5 apenas se diferenca > 0.5
        d = decidir(resultado(0.5, 0.5), MATRIZ, {"ana": 0, "bruno": 5})
        self.assertEqual(d["escolhido"], "Ana")  # diferenca 0.5 ainda dentro da margem, carga menor
        d = decidir(resultado(0.5, 0.5), {P1: {"Ana": 3, "Bruno": 3}, P2: {"Bruno": 4}},
                    {"ana": 0, "bruno": 5})
        self.assertEqual(d["escolhido"], "Bruno")  # Ana 1.5 vs Bruno 3.5: fora da margem

    def test_duplicado_nao_conta_carga(self):
        carga = {}
        saida = atribuir_lote([("a", resultado(0.8)), ("b", None, "a")], MATRIZ, set(), carga)
        self.assertEqual(saida[1], {"ficheiro": "b", "estado": "duplicado", "duplicado_de": "a"})
        self.assertEqual(carga, {"ana": 1})

    def test_sem_candidatos(self):
        self.assertEqual(decidir(resultado(0.8), {}, {})["estado"], "sem_candidatos")

    def test_lote_atualiza_carga_e_preserva_ticket_existente(self):
        carga = {}
        saida = atribuir_lote(
            [("a", resultado(0.8)), ("b", resultado(0.8)), ("c", resultado(0.8, ticket="T1")),
             ("d", None)],
            MATRIZ, {"T1"}, carga)
        self.assertEqual([s.get("escolhido") for s in saida], ["Ana", "Bruno", "Ana", None])
        self.assertTrue(saida[2]["ticket_existente"])
        self.assertEqual(carga, {"ana": 1, "bruno": 1})
        self.assertEqual(saida[3]["estado"], "sem_classificacao")


if __name__ == "__main__":
    unittest.main()
