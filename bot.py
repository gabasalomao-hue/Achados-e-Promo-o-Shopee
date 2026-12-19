import json
from pathlib import Path

ARQUIVO_PRODUTOS = Path("produtos.json")
CAMPOS_OBRIGATORIOS = ("id", "nome", "preco_antigo", "preco_atual", "link")


def carregar_produtos():
    if not ARQUIVO_PRODUTOS.exists():
        print("Nenhum produtos.json encontrado. Crie esse arquivo para cadastrar ofertas.")
        return []

    try:
        dados = json.loads(ARQUIVO_PRODUTOS.read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro:
        raise ValueError(f"produtos.json contém JSON inválido: {erro}") from erro

    if not isinstance(dados, list):
        raise ValueError("produtos.json deve conter uma lista de produtos.")

    return dados


def validar_produto(produto, indice):
    if not isinstance(produto, dict):
        raise ValueError(f"Produto na posição {indice} não é um objeto.")

    faltando = [
        campo for campo in CAMPOS_OBRIGATORIOS
        if not str(produto.get(campo, "")).strip()
    ]
    if faltando:
        raise ValueError(
            f"Produto na posição {indice} está sem: {', '.join(faltando)}"
        )


def criar_oferta(produto):
    return (
        "🔥 ACHADOS E PROMOÇÕES 🔥\n\n"
        f"🛍️ {produto['nome']}\n\n"
        f"💰 De: R$ {produto['preco_antigo']}\n"
        f"🔥 Por: R$ {produto['preco_atual']}\n\n"
        "🛒 GARANTA O SEU:\n"
        f"{produto['link']}\n\n"
        "⚠️ Preço e disponibilidade podem mudar."
    )


def main():
    produtos = carregar_produtos()

    if not produtos:
        print("Bot executado. Ainda não há ofertas cadastradas.")
        print("A integração com a Shopee e o envio ao WhatsApp ainda precisam ser configurados.")
        return

    ids = set()
    for indice, produto in enumerate(produtos, start=1):
        validar_produto(produto, indice)
        produto_id = str(produto["id"])
        if produto_id in ids:
            raise ValueError(f"ID duplicado encontrado: {produto_id}")
        ids.add(produto_id)

        print("\n" + "=" * 40)
        print(criar_oferta(produto))

    print(f"\nValidação concluída: {len(produtos)} oferta(s) preparada(s).")
    print("Aviso: as mensagens foram apenas preparadas; nada foi publicado ou enviado.")


if __name__ == "__main__":
    main()
