import hashlib
import json
import os
import random
import sys
import time
from datetime import datetime, timezone

import requests

API_URL = "https://open-api.affiliate.shopee.com.br/graphql"
APP_ID = os.getenv("SHOPEE_APP_ID", "").strip()
APP_SECRET = os.getenv("SHOPEE_APP_SECRET", "").strip()
ARQUIVO_OFERTAS = "ofertas_prontas.txt"
ARQUIVO_JSON = "ofertas.json"

QUERY = """
query ProductOfferV2($keyword: String, $listType: Int, $sortType: Int, $page: Int, $limit: Int) {
  productOfferV2(keyword: $keyword, listType: $listType, sortType: $sortType, page: $page, limit: $limit) {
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


def numero(valor):
    try:
        return float(str(valor).replace(",", "."))
    except (TypeError, ValueError):
        return 0.0


def pontuar_oferta(oferta):
    # Nota de 0 a 100: avaliação (40%), vendas (35%) e desconto (25%).
    avaliacao = max(0.0, min(numero(oferta.get("avaliacao")) / 5.0, 1.0))
    vendas = max(0.0, numero(oferta.get("vendas")))
    vendas_normalizadas = min(__import__("math").log10(1 + vendas) / 4.0, 1.0)
    desconto = max(0.0, min(numero(oferta.get("desconto")) / 100.0, 1.0))
    return avaliacao * 40 + vendas_normalizadas * 35 + desconto * 25


def criar_mensagem(oferta):
    nome = oferta.get("nome") or "Oferta da Shopee"
    preco = formatar_preco(oferta.get("preco"))
    link = oferta.get("link") or ""
    if not link:
        return None
    linhas = [
        "🔥 ACHADOS E PROMOÇÕES 🔥",
        "",
        f"🛍️ {nome}",
        f"💰 A partir de: {preco}",
    ]
    if oferta.get("loja"):
        linhas.append(f"🏪 Loja: {oferta['loja']}")
    linhas.extend([
        "",
        f"🛒 GARANTA O SEU: {link}",
        "",
        "⚠️ Preço e disponibilidade podem mudar. Confira no link.",
    ])
    return "\n".join(linhas)

def main():
    if not APP_ID or not APP_SECRET:
        raise RuntimeError(
            "Credenciais ausentes. Configure SHOPEE_APP_ID e SHOPEE_APP_SECRET "
            "em Settings > Secrets and variables > Actions."
        )

    # Busca ofertas gerais em várias ordenações e páginas para encontrar produtos inéditos.
    produtos_por_id = {}
    paginas_consultadas = []
    for tipo_ordenacao in (1, 2, 5):
        for pagina in range(1, 11):
            print(
                f"Consultando Shopee: ordenação {tipo_ordenacao}, página {pagina}..."
            )
            result = shopee_request(
                QUERY,
                {
                    "keyword": None,
                    "listType": 0,
                    "sortType": tipo_ordenacao,
                    "page": pagina,
                    "limit": 20,
                },
            )
            connection = result.get("data", {}).get("productOfferV2")
            if connection is None:
                raise RuntimeError(
                    "A Shopee não retornou productOfferV2 "
                    f"(ordenação {tipo_ordenacao}, página {pagina})."
                )
            products_page = connection.get("nodes") or []
            page_info = connection.get("pageInfo") or {}
            paginas_consultadas.append(
                {"sortType": tipo_ordenacao, "page": pagina}
            )
            for produto in products_page:
                item_id = str(produto.get("itemId") or "")
                if item_id:
                    produtos_por_id[item_id] = produto
            print(
                f"Ordenação {tipo_ordenacao}, página {pagina}: "
                f"{len(products_page)} produto(s)."
            )
            if not page_info.get("hasNextPage", True) or not products_page:
                break

    products = list(produtos_por_id.values())
    if not products:
        raise RuntimeError(
            "A Shopee não retornou produtos; os arquivos anteriores foram preservados."
        )
    print(
        f"Busca concluída: {len(products)} produtos únicos em "
        f"{len(paginas_consultadas)} página(s)."
    )

    ofertas = []
    mensagens = []
    ids_vistos = set()
    for produto in products:
        link = produto.get("offerLink") or produto.get("productLink")
        if not link or produto.get("itemId") in ids_vistos:
            continue
        ids_vistos.add(produto.get("itemId"))
        oferta = {
            "id": str(produto.get("itemId", "")),
            "nome": produto.get("productName") or "Oferta da Shopee",
            "preco": produto.get("priceMin"),
            "preco_maximo": produto.get("priceMax"),
            "desconto": produto.get("priceDiscountRate"),
            "imagem": produto.get("imageUrl"),
            "link": link,
            "loja": produto.get("shopName"),
            "avaliacao": produto.get("ratingStar"),
            "vendas": produto.get("sales"),
            "categoria": produto.get("_categoria", "Outros"),
        }
        ofertas.append(oferta)

    # Histórico permanente de IDs já exibidos: nunca repetir um produto no catálogo.
    arquivo_historico = "produtos_ja_exibidos.json"
    try:
        with open(arquivo_historico, "r", encoding="utf-8") as arquivo:
            ids_ja_exibidos = set(json.load(arquivo))
    except FileNotFoundError:
        ids_ja_exibidos = set()

    ofertas_novas = [
        oferta for oferta in ofertas
        if oferta.get("id") and oferta["id"] not in ids_ja_exibidos
    ]
    ofertas_novas.sort(key=pontuar_oferta, reverse=True)
    random.shuffle(ofertas_novas)
    # Publica até 10 produtos inéditos. Se não houver novidades suficientes,
    # publica menos em vez de repetir itens antigos.
    ofertas = ofertas_novas[:10]
    if not ofertas:
        raise RuntimeError(
            "A busca não encontrou produtos inéditos. O catálogo anterior foi preservado "
            "para não repetir ofertas já exibidas."
        )
    ids_ja_exibidos.update(oferta["id"] for oferta in ofertas)
    with open(arquivo_historico, "w", encoding="utf-8") as arquivo:
        json.dump(sorted(ids_ja_exibidos), arquivo, ensure_ascii=False, indent=2)

    mensagens = [
        mensagem
        for oferta in ofertas
        if (mensagem := criar_mensagem(oferta))
    ]

    if not ofertas:
        raise RuntimeError("A Shopee não retornou ofertas com links válidos; arquivos anteriores preservados.")

    with open(ARQUIVO_OFERTAS, "w", encoding="utf-8") as arquivo:
        arquivo.write(("\n\n" + ("—" * 32) + "\n\n").join(mensagens))

    dados_site = {
        "atualizado_em": datetime.now(timezone.utc).isoformat(),
        "paginas_consultadas": paginas_consultadas,
        "total": len(ofertas),
        "produtos": ofertas,
    }
    with open(ARQUIVO_JSON, "w", encoding="utf-8") as arquivo:
        json.dump(dados_site, arquivo, ensure_ascii=False, indent=2)

    print(f"A Shopee retornou {len(ofertas)} produto(s) na página {pagina}.")
    print(f"{len(mensagens)} mensagem(ns) promocional(is) preparada(s).")
    print(f"Arquivos gerados: {ARQUIVO_OFERTAS} e {ARQUIVO_JSON}")
    print("Nenhuma mensagem foi enviada ao WhatsApp.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERRO: {error}", file=sys.stderr)
        sys.exit(1)
