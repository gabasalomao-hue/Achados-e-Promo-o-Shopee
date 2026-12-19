
import json
from pathlib import Path

ARQUIVO = Path("produtos_publicados.json")


def carregar_publicados():
    if ARQUIVO.exists():
        try:
            return json.loads(ARQUIVO.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []

    return []


def salvar_publicados(produtos):
    ARQUIVO.write_text(
        json.dumps(produtos, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def criar_oferta(produto):
    return (
        f"🔥 ACHADOS E PROMOÇÕES 🔥\n\n"
        f"🛍️ {produto['nome']}\n\n"
        f"💰 De: R$ {produto['preco_antigo']}\n"
        f"🔥 Por: R$ {produto['preco_atual']}\n\n"
        f"🛒 GARANTA O SEU:\n"
        f"{produto['link']}\n\n"
        f"⚠️ Preço e disponibilidade podem mudar."
    )


def registrar_oferta(produto):
    campos = ["id", "nome", "preco_antigo",
              "preco_atual", "link"]

    if not all(produto.get(campo) for campo in campos):
        print("Erro: dados incompletos.")
        return

    publicados = carregar_publicados()

    if produto["id"] in publicados:
        print("Oferta já registrada!")
        return

    mensagem = criar_oferta(produto)
    print("\n" + mensagem)

    publicados.append(produto["id"])
    salvar_publicados(publicados)

    print("\nOferta registrada com sucesso!")


if __name__ == "__main__":
    exemplo = {
        "id": "produto-teste-001",
        "nome": "Produto de demonstração",
        "preco_antigo": "99,90",
        "preco_atual": "49,90",
        "link": "LINK_DE_AFILIADO_AQUI"
    }

    registrar_oferta(exemplo)
