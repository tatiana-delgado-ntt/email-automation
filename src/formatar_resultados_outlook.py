"""Monta os resultados do workflow Outlook numa estrutura plana e legível."""
import argparse
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path


def ler_json(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def gravar_json(caminho, valor):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(valor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def nome_seguro(valor):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(valor)).strip("_") or "sem_id"


def nome_unico(nome, usados):
    caminho = Path(nome)
    base, extensao = caminho.stem, caminho.suffix
    candidato = nome
    numero = 2
    while candidato.casefold() in usados:
        candidato = f"{base} {numero}{extensao}"
        numero += 1
    usados.add(candidato.casefold())
    return candidato


def formatar_resultados(emails_dir, resultados_dir, atribuicoes_path, alteracoes_path,
                        tickets_dir, saida_dir):
    emails_dir = Path(emails_dir)
    resultados_dir = Path(resultados_dir)
    atribuicoes_path = Path(atribuicoes_path)
    alteracoes_path = Path(alteracoes_path)
    tickets_dir = Path(tickets_dir)
    saida_dir = Path(saida_dir)

    resultados = [
        ler_json(caminho) for caminho in sorted(resultados_dir.glob("*.json"))
        if caminho.name != "_resumo.json"
    ]
    atribuicoes = ler_json(atribuicoes_path)
    alteracoes = ler_json(alteracoes_path)
    atribuicao_por_ficheiro = {item["ficheiro"]: item for item in atribuicoes}
    alteracao_por_ficheiro = {item["ficheiro"]: item for item in alteracoes}

    nomes = {}
    usados = set()
    contadores = defaultdict(int)
    duplicados = []

    for registo in resultados:
        original = registo["ficheiro"]
        decisao = atribuicao_por_ficheiro.get(original, {})
        acao = alteracao_por_ficheiro.get(original, {})
        if decisao.get("estado") == "duplicado":
            duplicados.append(registo)
            continue

        if acao.get("ticket"):
            ticket = nome_seguro(acao["ticket"])
            if acao.get("caso") == "B2":
                contadores[("comentario", ticket)] += 1
                base = f"{ticket} comentario {contadores[('comentario', ticket)]}"
            else:
                base = ticket
        elif registo.get("estado") == "erro":
            erro = registo.get("erro") or {}
            categoria = "erro" if erro.get("etapa") == "entrada" else "nao classificado"
            contadores[categoria] += 1
            base = f"{categoria} {contadores[categoria]}"
        else:
            contadores["nao classificado"] += 1
            base = f"nao classificado {contadores['nao classificado']}"
        nomes[original] = nome_unico(f"{base}.json", usados)

    for registo in duplicados:
        original = registo["ficheiro"]
        duplicado_de = atribuicao_por_ficheiro[original].get("duplicado_de") or registo.get("duplicado_de")
        base_original = Path(nomes.get(duplicado_de, "nao classificado")).stem
        contadores[("duplicado", base_original)] += 1
        base = f"{base_original} duplicado {contadores[('duplicado', base_original)]}"
        nomes[original] = nome_unico(f"{base}.json", usados)

    if saida_dir.exists() and any(saida_dir.iterdir()):
        raise FileExistsError(f"A pasta de resultados não está vazia: {saida_dir}")
    emails_saida = saida_dir / "emails-detetados"
    resultados_saida = saida_dir / "resultados-emails"
    tickets_saida = saida_dir / "tickets-atualizado"
    emails_saida.mkdir(parents=True)
    resultados_saida.mkdir(parents=True)

    resumo = {"total": len(resultados), "sucessos": 0, "erros": 0, "duplicados": 0, "ficheiros": []}
    for registo in resultados:
        original = registo["ficheiro"]
        novo = nomes[original]
        shutil.copy2(emails_dir / original, emails_saida / novo)
        atualizado = dict(registo)
        atualizado["ficheiro"] = novo
        if atualizado.get("duplicado_de"):
            atualizado["duplicado_de"] = nomes.get(atualizado["duplicado_de"], atualizado["duplicado_de"])
        gravar_json(resultados_saida / novo, atualizado)

        decisao = dict(atribuicao_por_ficheiro[original])
        decisao["ficheiro"] = novo
        if decisao.get("duplicado_de"):
            decisao["duplicado_de"] = nomes.get(decisao["duplicado_de"], decisao["duplicado_de"])
        atribuicao_por_ficheiro[original] = decisao

        estado = registo.get("estado", "erro")
        resumo["duplicados" if estado == "duplicado" else "erros" if estado == "erro" else "sucessos"] += 1
        acao = alteracao_por_ficheiro.get(original, {})
        resumo["ficheiros"].append({
            "ficheiro": novo,
            "estado": estado,
            "ticket": acao.get("ticket"),
        })

    resumo["ficheiros"].sort(key=lambda item: item["ficheiro"].casefold())
    gravar_json(resultados_saida / "_resumo.json", resumo)
    gravar_json(saida_dir / "_atribuicoes.json", [
        atribuicao_por_ficheiro[item["ficheiro"]] for item in atribuicoes
    ])

    alteracoes_formatadas = []
    for acao in alteracoes:
        item = dict(acao)
        item["ficheiro"] = nomes.get(item["ficheiro"], item["ficheiro"])
        if item.get("motivo", "").startswith("Duplicado de "):
            origem = item["motivo"][len("Duplicado de "):].rstrip(".")
            item["motivo"] = f"Duplicado de {nomes.get(origem, origem)}."
        alteracoes_formatadas.append(item)
    gravar_json(tickets_saida / "_alteracoes-excel.json", alteracoes_formatadas)

    tickets_dir.mkdir(parents=True, exist_ok=True)
    for ficheiro in tickets_dir.iterdir():
        if ficheiro.name == "_alteracoes-excel.json":
            continue
        destino = tickets_saida / ficheiro.name
        if ficheiro.is_file():
            shutil.copy2(ficheiro, destino)
        elif ficheiro.is_dir():
            shutil.copytree(ficheiro, destino)

    return resumo


def main():
    parser = argparse.ArgumentParser(description="Formata artifacts do workflow Outlook.")
    parser.add_argument("emails", type=Path)
    parser.add_argument("resultados", type=Path)
    parser.add_argument("atribuicoes", type=Path)
    parser.add_argument("alteracoes", type=Path)
    parser.add_argument("tickets", type=Path)
    parser.add_argument("saida", type=Path)
    args = parser.parse_args()
    resumo = formatar_resultados(
        args.emails, args.resultados, args.atribuicoes, args.alteracoes, args.tickets, args.saida
    )
    print(f"Resultados formatados: {resumo['total']} email(s), {resumo['duplicados']} duplicado(s).")


if __name__ == "__main__":
    main()
