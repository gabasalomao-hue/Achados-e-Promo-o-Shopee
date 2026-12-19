
import json
import os
from pathlib import Path

ARQUIVO = Path("produtos_publicados.json")


def carregar_publicados():
    if ARQUIVO.exists():
        return json.loads(ARQUIVO.read_text(encoding="utf-8"))
    return []


def salvar_publicados(produtos):
    ARQUIVO.write_text(
        json.dumps(produtos, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def criar_oferta(produto):
    return f"""
🔥 ACHADOS E PROMOÇÕES 🔥

🛍️ {produto['nome']}

💰 De: R$ {produto['preco_antigo']}
🔥 Por: R$ {produto['preco_atual']}

🛒 GARANTA O SEU:
{produto['link']}

⚠️ Preço e disponibilidade podem mudar.
"""


def registrar_oferta(produto):
    publicados = carregar_publicados()

    if produto["id"] in publicados:
        print("Oferta já registrada!")
        return

    mensagem = criar_oferta(produto)
    print(mensagem)

    publicados.append(produto["id"])
    salvar_publicados(publicados)


if __name__ == "__main__":
    exemplo = {
        "id": "produto-teste-001",
        "nome": "Produto de demonstração",
        "preco_antigo": "99,90",
        "preco_atual": "49,90",
        "link": "LINK_DE_AFILIADO_AQUI"
    }

    registrar_oferta(exemplo)
