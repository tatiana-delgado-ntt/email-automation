"""Atribuicao simulada: escolhe o responsavel a partir dos pares do LLM, sem escrever nos Excel."""
import argparse
import json
import unicodedata
from pathlib import Path

from openpyxl import load_workbook

# Confianca mínima do 1o par (domínio/competência); abaixo disto o email vai para triagem.
LIMIAR_CONFIANCA = 0.3
# Um 2o/3o par só e considerado se a sua confianca estiver, no máximo, a esta distância do 1o par.
MARGEM_PARES = 0.15
# Entre os candidatos (pessoas), só entram na escolha os que tiverem score até esta distância do melhor
# (o score é a soma dos níveis de skill em cada par ponderados pela confiança); depois desempata a menor carga.
MARGEM_SCORE = 0.5
# Valores de "Acao Equipa" (normalizados) que contam como trabalho em curso na carga de uma pessoa.
# Tickets com a acao vazia nao contam.
ACOES_ATIVAS = {"em analise"}


def _norm(valor):
    texto = unicodedata.normalize("NFKD", str(valor or "")).encode("ascii", "ignore").decode()
    return " ".join(texto.casefold().split())


def ler_matriz(caminho):
    wb = load_workbook(caminho, data_only=True, read_only=True)
    try:
        linhas = wb["Skills"].iter_rows(values_only=True)
        cab = [str(c).strip() if c else "" for c in next(linhas)]
        i = {nome: cab.index(nome) for nome in ("Dominio", "Competencia", "Pessoa", "Nivel")}
        matriz = {}
        for linha in linhas:
            dominio, competencia, pessoa, nivel = (linha[i[k]] for k in i)
            if not isinstance(pessoa, str) or not pessoa.strip():
                continue
            try:
                nivel = int(float(nivel))
            except (TypeError, ValueError):
                continue
            pessoas = matriz.setdefault((str(dominio).strip(), str(competencia).strip()), {})
            nome = pessoa.strip()
            pessoas[nome] = max(nivel, pessoas.get(nome, 0))
        return matriz
    finally:
        wb.close()


def ler_tickets(caminho):
    """Devolve (ids existentes, carga por pessoa normalizada)."""
    wb = load_workbook(caminho, data_only=True, read_only=True)
    try:
        linhas = wb["Tickets"].iter_rows(values_only=True)
        cab = [str(c).strip() if c else "" for c in next(linhas)]
        i_ticket, i_resp = cab.index("Ticket"), cab.index("Responsável")
        i_acao = cab.index("Ação Equipa")
        ids, carga = set(), {}
        for linha in linhas:
            if linha[i_ticket]:
                ids.add(str(linha[i_ticket]).strip())
            pessoa = _norm(linha[i_resp])
            if pessoa and _norm(linha[i_acao]) in ACOES_ATIVAS:
                carga[pessoa] = carga.get(pessoa, 0) + 1
        return ids, carga
    finally:
        wb.close()


def pares_relevantes(pares):
    primeiro = pares[0]["confidence_par"]
    escolhidos = [p for p in pares if round(primeiro - p["confidence_par"], 6) <= MARGEM_PARES]
    total = sum(p["confidence_par"] for p in escolhidos)
    return [(p, p["confidence_par"] / total) for p in escolhidos]


def decidir(resultado, matriz, carga):
    """Decide sem alterar `carga`. Devolve o registo de decisao."""
    pares = resultado["pares_candidatos"]
    if resultado["needs_triage"]:
        return {"estado": "triagem", "motivo": "needs_triage proposto pelo LLM."}
    if pares[0]["confidence_par"] < LIMIAR_CONFIANCA:
        return {"estado": "triagem",
                "motivo": f"Confianca do 1o par abaixo de {LIMIAR_CONFIANCA}."}
    usados = pares_relevantes(pares)
    chaves = [(p["dominio"], p["competencia"]) for p, _ in usados]
    niveis = [matriz.get(chave, {}) for chave in chaves]
    principal = niveis[0]
    grupo = [n for n, v in principal.items() if v >= 3] or [n for n, v in principal.items() if v == 2]
    pares_info = [{"dominio": c[0], "competencia": c[1], "peso": round(w, 3)}
                  for c, (_, w) in zip(chaves, usados)]
    if not grupo:
        return {"estado": "sem_candidatos", "pares_usados": pares_info,
                "motivo": "Ninguem com nivel 2+ no 1o par; validacao manual."}
    candidatos = []
    for nome in grupo:
        por_par = [n.get(nome, 0) for n in niveis]
        score = sum(nv * w for nv, (_, w) in zip(por_par, usados))
        candidatos.append({"pessoa": nome, "niveis": por_par, "score": round(score, 3),
                           "carga": carga.get(_norm(nome), 0)})
    if len(usados) > 1:
        topo = max(c["score"] for c in candidatos)
        elegiveis = [c for c in candidatos if c["score"] >= topo - MARGEM_SCORE]
        ordem = lambda c: (c["carga"], -c["score"], _norm(c["pessoa"]))
        regra = "multi-par: score ponderado, margem, menor carga"
    else:
        elegiveis = candidatos
        ordem = lambda c: (c["carga"], -c["niveis"][0], _norm(c["pessoa"]))
        regra = "1 par: menor carga, maior nivel, nome"
    elegiveis.sort(key=ordem)
    escolhido = elegiveis[0]
    return {"estado": "sugerida", "regra": regra, "pares_usados": pares_info,
            "candidatos": sorted(candidatos, key=ordem), "escolhido": escolhido["pessoa"],
            "motivo": f"Carga {escolhido['carga']}, score {escolhido['score']}."}


def atribuir_lote(resultados, matriz, ids_existentes, carga):
    """resultados: lista de (ficheiro, resultado|None[, duplicado_de]). A carga e atualizada em memoria."""
    saida = []
    for ficheiro, resultado, *resto in resultados:
        if resto and resto[0]:
            # Duplicado: nao ha nova atribuicao nem carga; a decisao e a do ficheiro original.
            saida.append({"ficheiro": ficheiro, "estado": "duplicado", "duplicado_de": resto[0]})
            continue
        if resultado is None:
            saida.append({"ficheiro": ficheiro, "estado": "sem_classificacao"})
            continue
        decisao = decidir(resultado, matriz, carga)
        decisao = {"ficheiro": ficheiro, **decisao}
        existente = resultado["ticket_id"] in ids_existentes
        if existente:
            decisao["ticket_existente"] = True
            decisao["nota"] = "Responsavel preservado; sugestao apenas informativa."
        elif decisao["estado"] == "sugerida":
            chave = _norm(decisao["escolhido"])
            carga[chave] = carga.get(chave, 0) + 1
        saida.append(decisao)
    return saida


def main():
    parser = argparse.ArgumentParser(description="Simular atribuicao a partir dos resultados do LLM.")
    parser.add_argument("resultados", type=Path)
    parser.add_argument("matriz", type=Path)
    parser.add_argument("tickets", type=Path)
    parser.add_argument("saida", type=Path)
    args = parser.parse_args()
    matriz = ler_matriz(args.matriz)
    ids, carga = ler_tickets(args.tickets)
    entradas = []
    for caminho in sorted(args.resultados.glob("*.json")):
        if caminho.name == "_resumo.json":
            continue
        registo = json.loads(caminho.read_text(encoding="utf-8"))
        entradas.append((caminho.name, registo.get("resultado") if registo["estado"] == "ok" else None,
                         registo.get("duplicado_de")))
    decisoes = atribuir_lote(entradas, matriz, ids, carga)
    args.saida.mkdir(parents=True, exist_ok=True)
    (args.saida / "_atribuicoes.json").write_text(
        json.dumps(decisoes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    contagem = {}
    for d in decisoes:
        contagem[d["estado"]] = contagem.get(d["estado"], 0) + 1
    print("Atribuicao simulada:", contagem)


if __name__ == "__main__":
    main()
