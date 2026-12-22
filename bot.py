import hashlib
import json
import os
import sys
import time

import requests

API_URL = "https://open-api.affiliate.shopee.com.br/graphql"
APP_ID = os.getenv("SHOPEE_APP_ID", "").strip()
APP_SECRET = os.getenv("SHOPEE_APP_SECRET", "").strip()
ARQUIVO_OFERTAS = "ofertas_prontas.txt"

QUERY = """
query ProductOfferV2($listType: Int, $sortType: Int, $page: Int, $limit: Int) {
  productOfferV2(listType: $listType, sortType: $sortType, page: $page, limit: $limit) {
    nodes {
      itemId
      productName
      priceMin
      priceMax
      priceDiscountRate
      imageUrl
      offerLink
      productLink
      commissionRate
      sales
      ratingStar
      shopName
    }
    pageInfo {
      page
      limit
      hasNextPage
    }
  }
}
"""


def shopee_request(query, variables):
    body = json.dumps(
        {"query": query, "variables": variables},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    timestamp = str(int(time.time()))
    signature_base = f"{APP_ID}{timestamp}{body}{APP_SECRET}"
    signature = hashlib.sha256(signature_base.encode("utf-8")).hexdigest()

    headers = {
        "Content-Type": "application/json",
        "Authorization": (
            f"SHA256 Credential={APP_ID}, Timestamp={timestamp}, "
            f"Signature={signature}"
        ),
    }
    response = requests.post(
        API_URL, data=body.encode("utf-8"), headers=headers, timeout=30
    )
    response.raise_for_status()
    result = response.json()
    if result.get("errors"):
        messages = "; ".join(
            error.get("message", "Erro GraphQL") for error in result["errors"]
        )
        raise RuntimeError(f"A Shopee retornou erro GraphQL: {messages}")
    return result


def formatar_preco(valor):
    if valor is None or valor == "":
        return "Consulte o preço no link"
    try:
        numero = float(valor)
        formatado = f"{numero:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"R$ {formatado}"
    except (TypeError, ValueError):
        return str(valor)


def criar_mensagem(produto):
    nome = produto.get("productName") or "Oferta da Shopee"
    preco = formatar_preco(produto.get("priceMin"))
    link = produto.get("offerLink") or produto.get("productLink") or ""

    if not link:
        return None

    loja = produto.get("shopName")
    linhas = [
        "🔥 ACHADOS E PROMOÇÕES 🔥",
        "",
        f"🛍️ {nome}",
        f"💰 A partir de: {preco}",
    ]
    if loja:
        linhas.append(f"🏪 Loja: {loja}")
    linhas.extend(
        [
            "",
            f"🛒 GARANTA O SEU: {link}",
            "",
            "⚠️ Preço e disponibilidade podem mudar. Confira no link.",
        ]
    )
    return "\n".join(linhas)


def main():
    if not APP_ID or not APP_SECRET:
        raise RuntimeError(
            "Credenciais ausentes. Configure SHOPEE_APP_ID e SHOPEE_APP_SECRET "
            "em Settings > Secrets and variables > Actions."
        )

    print("Conectando à API de Afiliados da Shopee...")
    result = shopee_request(
        QUERY,
        {"listType": 0, "sortType": 2, "page": 1, "limit": 10},
    )
    connection = result.get("data", {}).get("productOfferV2")
    if connection is None:
        raise RuntimeError("A resposta não trouxe data.productOfferV2.")

    products = connection.get("nodes") or []
    mensagens = [
        mensagem
        for produto in products
        if (mensagem := criar_mensagem(produto)) is not None
    ]

    with open(ARQUIVO_OFERTAS, "w", encoding="utf-8") as arquivo:
        arquivo.write(
            ("\n\n" + ("—" * 32) + "\n\n").join(mensagens)
            if mensagens
            else "Nenhuma oferta com link válido foi encontrada."
        )

    print(f"A Shopee retornou {len(products)} produto(s).")
    print(f"{len(mensagens)} mensagem(ns) promocional(is) preparada(s).")
    print(f"Arquivo gerado: {ARQUIVO_OFERTAS}")
    print("Nenhuma mensagem foi enviada ao WhatsApp.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERRO: {error}", file=sys.stderr)
        sys.exit(1)
