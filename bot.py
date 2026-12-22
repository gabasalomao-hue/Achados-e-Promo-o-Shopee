import hashlib
import json
import os
import sys
import time

import requests

API_URL = "https://open-api.affiliate.shopee.com.br/graphql"
APP_ID = os.getenv("SHOPEE_APP_ID", "").strip()
APP_SECRET = os.getenv("SHOPEE_APP_SECRET", "").strip()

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
    print(f"Conexão validada. A Shopee retornou {len(products)} oferta(s).")
    for product in products:
        name = product.get("productName") or "Produto sem nome"
        price = product.get("priceMin")
        link = product.get("offerLink") or product.get("productLink") or ""
        print(f"- {name} | preço mínimo: {price} | link disponível: {'sim' if link else 'não'}")

    print(
        "Etapa concluída: ofertas consultadas. Nenhuma mensagem foi enviada "
        "ao WhatsApp."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERRO: {error}", file=sys.stderr)
        sys.exit(1)
