"""Converte os .eml de data/Emails Originais em Markdown (um ficheiro por email), so localmente.

Nao inclui remetentes nem destinatarios; os anexos sao apenas listados pelo nome.
"""
import re
import sys
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRADA = ROOT / "data" / "Emails Originais"
SAIDA = ROOT / "data" / "Emails MDs Completo"


class _HtmlParaTexto(HTMLParser):
    def __init__(self):
        super().__init__()
        self.partes = []
        self._ignorar = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self._ignorar += 1
        elif tag in ("br", "p", "div", "tr", "li"):
            self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self._ignorar -= 1
        elif tag in ("p", "div", "tr", "li"):
            self.partes.append("\n")

    def handle_data(self, data):
        if not self._ignorar:
            self.partes.append(data)


def html_para_texto(html):
    parser = _HtmlParaTexto()
    parser.feed(html)
    return "".join(parser.partes)


def corpo(msg):
    texto = msg.get_body(preferencelist=("plain",))
    if texto is not None:
        conteudo = texto.get_content()
    else:
        html = msg.get_body(preferencelist=("html",))
        conteudo = html_para_texto(html.get_content()) if html is not None else ""
    conteudo = conteudo.replace("\xa0", " ")
    conteudo = re.sub(r"[ \t]+\n", "\n", conteudo)
    return re.sub(r"\n{3,}", "\n\n", conteudo).strip()


def converter(caminho):
    with caminho.open("rb") as f:
        msg = BytesParser(policy=policy.default).parse(f)
    anexos = [p.get_filename() for p in msg.iter_attachments() if p.get_filename()]
    linhas = [
        f"# {caminho.stem}", "",
        f"**Assunto original:** {msg['subject'] or ''}", "",
        f"**Data:** {msg['date'] or ''}", "",
    ]
    if anexos:
        linhas += ["**Anexos:** " + "; ".join(anexos), ""]
    linhas += ["## Texto do email", "", corpo(msg), ""]
    return "\n".join(linhas)


def main():
    SAIDA.mkdir(exist_ok=True)
    ficheiros = sorted(ENTRADA.glob("*.eml"))
    for caminho in ficheiros:
        nome = re.sub(r"\s+", " ", caminho.stem).strip() + ".md"
        (SAIDA / nome).write_text(converter(caminho), encoding="utf-8")
    print(f"{len(ficheiros)} emails convertidos para {SAIDA}")


if __name__ == "__main__":
    sys.exit(main())
