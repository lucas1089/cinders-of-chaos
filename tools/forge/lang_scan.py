#!/usr/bin/env python3
"""The pt-BR texts of the Forge's pages, as the page shows them (O1105): every piece of text of static/*.js and index.html between two
tags, with `{}` where the page puts a value. static/lang_en.js holds the English of each one.

usage: python3 -I lang_scan.py --check | --missing | --list   (--check: exit 1 when a text has no English or an English row is unused)
"""
import ast
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
EN = STATIC / "lang_en.json"
WORD = re.compile(r"[A-Za-zÀ-ÿ]{2,}")
PT = re.compile(r"[áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇ]")
PTW = re.compile(r"\b(de|da|do|das|dos|em|no|na|um|uma|os|as|para|por|com|sem|que|ou|mais|ao|já|só|este|esta|deste|desta|cada|quando|fora|ainda)\b", re.I)
# Portuguese words with no accent: enough alone, "5 moedas" is a text
PTN = set("""
aberto achados agora alterado alvo alvos andar andares anotada antes apaga aprovada aqui arquivo arquivos arrumados artes
ataque busca buscar campanha campo cancelada canto capturas carregado casas categoria centro certa chave checagens chefe
cidade clara cliente coisa colados combate como conjura contraste copiada cores corpo corrija criado criaturas dano dele
dentro depois desenhar desfaz desfeito detalhe detectado detectar devolve disso dois dono duplicados durar efeitos elemento
encontrados enfeites enquanto escolha espera estar estudar etapas excluir exportado falhou faltam fazer fechado fica folha
forma gerado gerador golpe grandes gravar grupos guarda guardado idiomas igual imagens iniciado inteira inteiro interrompam
isolado itens jeito jogadores largura leitura lidos linhas lugar lugares luta luzes magia magias manchas mapa mapas mediana
meia menor minutos modelo moedas moitas monstro monstros montado montagem montarias mostrando muda mudado mudam mudaram mudou
nenhum nenhuma noite nome nota objetos ocupa olho ouro outra palavras para parado parede parou parte passe passos pedido
pedra pequenas personagem plano pode ponta precisa preenchidos pretos principal prioridade prontos publicado quadrados quadro
quadros qualquer quebrem ramo rascunho recebem refinado refine regra removido requer responde rosa saiu salvar salvo saque
segura seguro selecionados semente senha servidor silhueta sobe sobre somente sozinho tarefa teleportes templo temporada
teste tira tirados todos travado trazidos tudo usar valor vazio vida zero zona zonas
""".split())
# attributes a player of the page reads
SHOWN = ("title", "placeholder", "aria-label", "data-tip", "alt", "label")


def literals(src):
    """the string and template literals of a JavaScript text; a template is a list of str and None (a value), nested ones on their own"""
    out, i, n = [], 0, len(src)
    regex_ok = True

    def template(i):
        parts, cur = [], ""
        while src[i] != "`":
            if src[i] == "\\":
                cur += {"n": "\n", "t": "\t"}.get(src[i + 1], src[i + 1])
                i += 2
            elif src.startswith("${", i):
                parts += [cur, None]
                cur, i = "", code(i + 2)
            else:
                cur += src[i]
                i += 1
        out.append(parts + [cur])
        return i + 1

    def code(i):
        """walks code up to the closing brace of a ${ } (or the end)"""
        nonlocal regex_ok
        depth = 0
        while i < n:
            c = src[i]
            if c in "'\"":
                j, cur = i + 1, ""
                while src[j] != c:
                    if src[j] == "\\":
                        esc = src[j + 1]
                        if esc == "u" and src[j + 2] != "{":
                            cur += chr(int(src[j + 2:j + 6], 16))
                            j += 6
                            continue
                        cur += {"n": "\n", "t": "\t"}.get(esc, esc)
                        j += 2
                    else:
                        cur += src[j]
                        j += 1
                out.append([cur])
                i, regex_ok = j + 1, False
            elif c == "`":
                i, regex_ok = template(i + 1), False
            elif src.startswith("//", i):
                i = src.find("\n", i) if "\n" in src[i:] else n
            elif src.startswith("/*", i):
                i = src.index("*/", i) + 2
            elif c == "/" and regex_ok:
                j, box = i + 1, False
                while src[j] != "/" or box:
                    box = True if src[j] == "[" else False if src[j] == "]" else box
                    j += 2 if src[j] == "\\" else 1
                i, regex_ok = j + 1, False
            elif c == "}" and depth == 0:
                regex_ok = False
                return i + 1
            else:
                depth += (c == "{") - (c == "}")
                if not c.isspace():
                    word = re.match(r"[\w$]+", src[i:i + 40])
                    if word:
                        regex_ok = word.group(0) in ("return", "typeof", "case", "in", "of")
                        i += len(word.group(0))
                        continue
                    regex_ok = c not in ")]}"
                i += 1
        return i

    code(0)
    return out


class Pieces(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []

    def handle_starttag(self, tag, attrs):
        self.out += [v for k, v in attrs if k in SHOWN and v]

    handle_startendtag = handle_starttag

    def handle_data(self, data):
        self.out.append(data)


def norm(text):
    return re.sub(r"\s+", " ", text).strip()


def pieces(text):
    """a literal cut at its tags"""
    if "<" not in text:
        return [html.unescape(text)]
    p = Pieces()
    p.feed(text)
    p.close()
    return p.out


def shown(text):
    """is it a text for a reader: words, not a key, a path, a selector or a colour"""
    t = text.replace("{}", " ").strip()
    if not WORD.search(t):
        return False
    if PT.search(t) or " " in t and PTW.search(t) and not re.search(r"[<>=;]|\bno-|^[a-z-]+: ", t):
        return True
    if {w.lower() for w in WORD.findall(t)} & PTN and (" " in t or t[-1:] in ":.,") and not re.search(r"[<>=;/_`]|\w-\w", t):
        return True
    if re.search(r"[<>=;{}]|^[.#/]|\.(js|py|lua|json|xml|csv|png)\b|^[a-z][\w-]*( [a-z][\w-]*)*$|^[\w./:-]*[/_:][\w./:-]*$|^[A-Z][A-Z_0-9]+$|^[a-z]+[A-Z]\w*$", t):
        return " " in t and bool(re.search(r"^[A-Z].*[a-z] [a-z]", t)) and not re.search(r"[<>=;{}]", t)
    return bool(re.match(r"^[^a-z]*[A-Z][a-z]", t))


def python_texts(path):
    """the strings of a Python file that are no docstring; an f-string and a "{m}" format have {} for a value"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    for n in ast.walk(tree):
        if isinstance(n, ast.JoinedStr):
            skip |= {id(v) for v in n.values}
            yield "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip:
            yield re.sub(r"\{\w*(?::[^}]*)?\}|%[ds]", "{}", n.value)


def scan():
    """text -> the files it is in"""
    out = {}
    for f in [HERE / "forge.py", *sorted((HERE / "core").glob("*.py"))]:
        for lit in python_texts(f):
            for t in map(norm, pieces(lit)):
                if shown(t) and (PT.search(t) or " " in t):
                    out.setdefault(t, set()).add(f.name)
    for f in sorted(STATIC.glob("*.js")):
        for lit in literals(f.read_text(encoding="utf-8")):
            for t in pieces("".join("{}" if p is None else p for p in lit)):
                t = norm(t)
                if shown(t):
                    out.setdefault(t, set()).add(f.name)
    p = Pieces()
    p.feed(re.sub(r"(?s)<(script|style)\b.*?</\1>", "", (STATIC / "index.html").read_text(encoding="utf-8")))
    for t in map(norm, p.out):
        if shown(t):
            out.setdefault(t, set()).add("index.html")
    return out


def main(argv):
    have = json.loads(EN.read_text(encoding="utf-8")) if EN.is_file() else {}
    found = scan()
    if argv == ["--list"]:
        print("\n".join(sorted(found)))
        return 0
    missing = sorted(t for t in found if t not in have)
    if argv == ["--missing"]:
        print(json.dumps(missing, ensure_ascii=False, indent=0))
        return 0
    for t in missing:
        print("no English:", t, "(%s)" % ", ".join(sorted(found[t])))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
