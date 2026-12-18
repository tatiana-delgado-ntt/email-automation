"""Atualiza uma COPIA da Tickets Table com o resultado da classificacao e da atribuicao.

Caso A (email sem ticket_id): nova linha com ID gerado, Macro Categoria2, Modulo e Responsavel.
Caso B1 (ticket_id que nao existe na tabela): nova linha com o ID do email, como no caso A.
Caso B2 (ticket_id que ja existe): so o Comentario (acrescenta o email), celula laranja.
Sem atribuicao: Responsavel fica vazio, a vermelho e com comentario (nota) a explicar porque.
"""
import argparse
import json
import re
import unicodedata
from copy import copy
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import PatternFill
from openpyxl.utils.cell import range_boundaries

FOLHA = "Tickets"
TABELA = "Tickets"
# Cores pedidas: vermelho = sem atribuicao; laranja = novo email num ticket existente.
VERMELHO = PatternFill("solid", fgColor="FFFF0000")
LARANJA = PatternFill("solid", fgColor="FFFFC000")
# Os IDs gerados pela automacao (ex.: I261103_900009) mantem o prefixo do ticket anterior e o numero 9NNNNN sobe 1.
PADRAO_ID = re.compile(r"^(.*_)(9\d{5})$")
# O Excel limita o texto de uma celula a 32767 caracteres.
LIMITE_CELULA = 32000
AUTOR = "Automacao"
# Colunas calculadas que nao se preenchem por agora: a Data Rececao deriva do ID e, como o ID repete o
# prefixo do ticket anterior, nao refletiria a data real do email. Rever quando houver leitura do Outlook.
COLUNAS_NAO_PREENCHIDAS = {"data rececao"}
# Valor de "Acao Equipa" quando ha responsavel; e o que conta para a carga em atribuir.py.
ACAO_COM_RESPONSAVEL = "Em análise"


def _norm(valor):
    texto = unicodedata.normalize("NFKD", str(valor or "")).encode("ascii", "ignore").decode()
    return " ".join(texto.casefold().split())


def _id(valor):
    return str(valor or "").strip().upper()


class Tabela:
    """Acesso a tabela 'Tickets' da folha: colunas por cabecalho, indice de IDs e novas linhas."""

    def __init__(self, ws):
        self.ws = ws
        self.tabela = ws.tables[TABELA]
        col_min, self.linha_cab, col_max, self.ultima = range_boundaries(self.tabela.ref)
        self.col_min, self.col_max = col_min, col_max
        self.colunas = {_norm(ws.cell(self.linha_cab, c).value): c for c in range(col_min, col_max + 1)}
        for nome in ("ticket", "modulo", "macro categoria2", "responsavel", "acao equipa", "comentario"):
            if nome not in self.colunas:
                raise ValueError(f"Coluna em falta na tabela Tickets: {nome}")
        self.indice = {}
        self.modelo = self.ultima
        # Formulas de colunas calculadas (ex.: Data Rececao): a mais recente de cada coluna, pois
        # as ultimas linhas da tabela podem nao as ter.
        self.formulas = {}
        for c in range(self.col_min, self.col_max + 1):
            for linha in range(self.ultima, self.linha_cab, -1):
                valor = ws.cell(linha, c).value
                if _norm(ws.cell(self.linha_cab, c).value) in COLUNAS_NAO_PREENCHIDAS:
                    break
                if isinstance(valor, str) and valor.startswith("="):
                    self.formulas[c] = valor
                    break
        self.ultimo_id = None
        for linha in range(self.linha_cab + 1, self.ultima + 1):
            ticket = _id(ws.cell(linha, self.colunas["ticket"]).value)
            if not ticket:
                continue
            self.indice.setdefault(ticket, linha)
            m = PADRAO_ID.match(ticket)
            if m:
                self.ultimo_id = (m.group(1), int(m.group(2)))
        if self.ultimo_id is None:
            raise ValueError("Nenhum ticket com o padrao I<AAMMDD>_9<NNNNN> para continuar a sequencia.")

    def celula(self, linha, nome):
        return self.ws.cell(linha, self.colunas[nome])

    def novo_id(self):
        """ID do ticket anterior (o ultimo com este padrao na tabela) com o numero + 1; salta IDs ja usados."""
        prefixo, numero = self.ultimo_id
        while True:
            numero += 1
            if numero > 999999:
                raise ValueError("Sequencia de tickets 9xxxxx esgotada.")
            ticket = f"{prefixo}{numero}"
            if ticket not in self.indice:
                self.ultimo_id = (prefixo, numero)
                return ticket

    def nova_linha(self, ticket):
        """Acrescenta uma linha a tabela, copiando estilo e formulas (ex.: Data Rececao) da linha-modelo."""
        modelo, linha = self.modelo, self.ultima + 1
        for c in range(self.col_min, self.col_max + 1):
            origem, destino = self.ws.cell(modelo, c), self.ws.cell(linha, c)
            destino._style = copy(origem._style)
            if c in self.formulas:
                destino.value = self.formulas[c]
        self.ultima = linha
        ref = f"{self.tabela.ref.split(':')[0]}:{self.ws.cell(linha, self.col_max).coordinate}"
        self.tabela.ref = ref
        if self.tabela.autoFilter is not None:
            self.tabela.autoFilter.ref = ref
        self.celula(linha, "ticket").value = ticket
        self.indice[_id(ticket)] = linha
        return linha


def _comentario_novo_email(existente, email, agora):
    cabecalho = (f"[{AUTOR} {agora}] Recebido novo email relativo a este ticket.\n"
                 f"Assunto: {email.get('subject', '')}\n"
                 f"Email:\n{(email.get('body') or {}).get('content', '')}")
    base = f"{existente}\n\n" if existente else ""
    disponivel = max(LIMITE_CELULA - len(base), 0)
    if len(cabecalho) > disponivel:
        cabecalho = cabecalho[:max(disponivel - 20, 0)] + "\n[texto truncado]"
    return base + cabecalho


def _motivo_sem_atribuicao(decisao):
    estado = decisao["estado"]
    motivo = decisao.get("motivo", "")
    if estado == "triagem":
        return f"Sem atribuicao: triagem. {motivo}"
    if estado == "sem_candidatos":
        return f"Sem atribuicao: sem candidatos. {motivo}"
    return f"Sem atribuicao: {estado}. {motivo}"


def _marcar_sem_atribuicao(celula, texto):
    celula.value = None
    celula.fill = VERMELHO
    comentario = Comment(texto, AUTOR)
    comentario.width, comentario.height = 320, 120
    celula.comment = comentario


def atualizar(tabela, entradas, agora):
    """entradas: lista de dicts {ficheiro, email, resultado, decisao}. Devolve o registo de acoes."""
    acoes = []
    for e in entradas:
        ficheiro, decisao = e["ficheiro"], e["decisao"]
        estado = decisao["estado"]
        if estado in ("duplicado", "sem_classificacao") or e.get("resultado") is None:
            motivo = (f"Duplicado de {decisao.get('duplicado_de')}." if estado == "duplicado"
                      else "Sem classificacao valida; nenhuma alteracao ao Excel (rever manualmente).")
            acoes.append({"ficheiro": ficheiro, "caso": "ignorado", "motivo": motivo})
            continue
        resultado = e["resultado"]
        ticket = _id(resultado.get("ticket_id"))
        linha = tabela.indice.get(ticket) if ticket else None
        if linha is not None:
            celula = tabela.celula(linha, "comentario")
            celula.value = _comentario_novo_email(celula.value, e["email"], agora)
            celula.fill = LARANJA
            acoes.append({"ficheiro": ficheiro, "caso": "B2", "ticket": ticket, "linha": linha})
            continue
        caso = "B1" if ticket else "A"
        ticket = ticket or tabela.novo_id()
        linha = tabela.nova_linha(ticket)
        if resultado.get("macro_categoria"):
            tabela.celula(linha, "macro categoria2").value = resultado["macro_categoria"]
        if resultado.get("modulo"):
            tabela.celula(linha, "modulo").value = resultado["modulo"]
        responsavel = tabela.celula(linha, "responsavel")
        if estado == "sugerida":
            responsavel.value = decisao["escolhido"]
            tabela.celula(linha, "acao equipa").value = ACAO_COM_RESPONSAVEL
        else:
            _marcar_sem_atribuicao(responsavel, _motivo_sem_atribuicao(decisao))
        acoes.append({"ficheiro": ficheiro, "caso": caso, "ticket": ticket, "linha": linha,
                      "responsavel": decisao.get("escolhido") if estado == "sugerida" else None,
                      "estado": estado})
    return acoes


def carregar_entradas(pasta_emails, pasta_resultados, caminho_atribuicoes):
    decisoes = json.loads(caminho_atribuicoes.read_text(encoding="utf-8"))
    entradas = []
    for decisao in decisoes:
        nome = decisao["ficheiro"]
        registo = json.loads((pasta_resultados / nome).read_text(encoding="utf-8"))
        email = {}
        if decisao["estado"] not in ("duplicado", "sem_classificacao"):
            email = json.loads((pasta_emails / nome).read_text(encoding="utf-8"))
        entradas.append({"ficheiro": nome, "email": email, "decisao": decisao,
                         "resultado": registo.get("resultado") if registo["estado"] == "ok" else None})
    return entradas


def main():
    parser = argparse.ArgumentParser(description="Atualizar uma copia da Tickets Table.")
    parser.add_argument("emails", type=Path)
    parser.add_argument("resultados", type=Path)
    parser.add_argument("atribuicoes", type=Path, help="_atribuicoes.json")
    parser.add_argument("tickets", type=Path)
    parser.add_argument("saida", type=Path, help="pasta de saida (recebe a copia do Excel)")
    args = parser.parse_args()
    agora_utc = datetime.now(timezone.utc)
    wb = load_workbook(args.tickets)
    tabela = Tabela(wb[FOLHA])
    entradas = carregar_entradas(args.emails, args.resultados, args.atribuicoes)
    acoes = atualizar(tabela, entradas, agora_utc.strftime("%Y-%m-%d %H:%M UTC"))
    args.saida.mkdir(parents=True, exist_ok=True)
    wb.save(args.saida / args.tickets.name)
    (args.saida / "_alteracoes-excel.json").write_text(
        json.dumps(acoes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    contagem = {}
    for a in acoes:
        contagem[a["caso"]] = contagem.get(a["caso"], 0) + 1
    print("Alteracoes ao Excel (copia):", contagem)


if __name__ == "__main__":
    main()
