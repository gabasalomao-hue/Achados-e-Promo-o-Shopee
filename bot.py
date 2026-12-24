import hashlib
import json
import os
import random
import sys
import time
import math
from datetime import datetime, timezone

import requests

API_URL = "https://open-api.affiliate.shopee.com.br/graphql"
APP_ID = os.getenv("SHOPEE_APP_ID", "").strip()
APP_SECRET = os.getenv("SHOPEE_APP_SECRET", "").strip()
ARQUIVO_OFERTAS = "ofertas_prontas.txt"
ARQUIVO_JSON = "ofertas.json"
HISTORICO = "produtos_ja_exibidos.json"
LIMITE_CATALOGO = 40
LIMITE_POR_CATEGORIA = 4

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
      commissionRate
      sales
      ratingStar
      shopName
    }
    pageInfo { page limit hasNextPage }
  }
}
"""

# Consultas por assunto para que o catálogo não fique limitado a roupas.
BUSCAS = {
    "Skincare": ["skincare", "protetor solar facial", "serum facial"],
    "Maquiagem": ["maquiagem", "batom", "paleta de sombras"],
    "Eletrônicos": ["eletronicos", "fone bluetooth", "carregador"],
    "Brinquedos": ["brinquedos", "lego brinquedo", "boneca"],
    "Acessórios": ["acessorios", "bolsa feminina", "relogio"],
    "Alimentos": ["doces", "snacks", "chocolate"],
    "Casa": ["utensilios de cozinha", "decoracao casa", "organizacao casa"],
    "Pets": ["produtos para pets", "brinquedo cachorro", "cama pet"],
    "Moda masculina": [
        "roupas masculinas", "camisetas masculinas", "calcas jeans masculinas",
        "bermudas masculinas", "camisas masculinas", "tenis masculino",
        "jaquetas masculinas", "roupas masculinas promocao", "shorts masculinos",
        "moletons masculinos", "cuecas masculinas", "moda masculina casual",
    ],
    "Moda feminina": [
        "roupas femininas", "vestidos femininos", "blusas femininas",
        "conjuntos femininos", "shorts femininos", "saias femininas",
        "calcas femininas", "tenis feminino", "sandalias femininas",
        "jaquetas femininas", "moda intima feminina", "pijamas femininos",
        "moda feminina promocao", "bolsas femininas",
    ],
    "Fitness": ["fitness", "academia", "garrafa esportiva"],
    "Games": ["games", "controle videogame", "acessorios gamer"],
    "Papelaria": ["papelaria", "material escolar", "canetas"],
    "Bebês": ["produtos para bebe", "brinquedo bebe"],
    "Automotivo": ["acessorios automotivos", "organizadores carro"],
}

def shopee_request(keyword, page=1):
    variables = {
        "keyword": keyword,
        "listType": 0,
        "sortType": 2,
        "page": page,
        "limit": 20,
    }
    body = json.dumps({"query": QUERY, "variables": variables},
                      ensure_ascii=False, separators=(",", ":"))
    timestamp = str(int(time.time()))
    signature_base = f"{APP_ID}{timestamp}{body}{APP_SECRET}"
    signature = hashlib.sha256(signature_base.encode("utf-8")).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"SHA256 Credential={APP_ID}, Timestamp={timestamp}, Signature={signature}",
    }
    ultimo_erro = None
    # A Shopee pode responder com erro interno transitório. Repetimos com
    # espera crescente, sem acelerar chamadas em sequência.
    for tentativa, espera in enumerate((0, 2, 5), start=1):
        if espera:
            time.sleep(espera)
        try:
            response = requests.post(API_URL, data=body.encode("utf-8"),
                                     headers=headers, timeout=40)
            response.raise_for_status()
            result = response.json()
            if result.get("errors"):
                messages = "; ".join(e.get("message", "Erro GraphQL") for e in result["errors"])
                raise RuntimeError(messages)
            connection = result.get("data", {}).get("productOfferV2")
            if connection is None:
                raise RuntimeError("A Shopee não retornou productOfferV2.")
            return connection.get("nodes") or []
        except Exception as exc:
            ultimo_erro = exc
            if tentativa < 3:
                print(f"Tentativa {tentativa}/3 falhou para '{keyword}': {exc}. Tentando novamente.")
    raise RuntimeError(f"Erro da API Shopee na busca '{keyword}' após 3 tentativas: {ultimo_erro}")

def numero(valor):
    try:
        return float(str(valor).replace(",", "."))
    except (TypeError, ValueError):
        return 0.0

def formatar_preco(valor):
    if valor is None or valor == "":
        return "Consulte o preço no link"
    try:
        return "R$ " + f"{float(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return str(valor)

def pontuar(oferta):
    avaliacao = max(0.0, min(numero(oferta.get("avaliacao")) / 5, 1))
    vendas = min(math.log10(1 + max(0, numero(oferta.get("vendas")))) / 4, 1)
    desconto = max(0.0, min(numero(oferta.get("desconto")) / 100, 1))
    return avaliacao * 40 + vendas * 35 + desconto * 25

def criar_mensagem(oferta):
    link = oferta.get("link")
    if not link:
        return None
    linhas = [
        "🔥 ACHADOS E PROMOÇÕES 🔥", "",
        f"🛍️ {oferta.get('nome') or 'Oferta da Shopee'}",
        f"💰 A partir de: {formatar_preco(oferta.get('preco'))}",
        f"🏷️ Categoria: {oferta.get('categoria', 'Outros')}",
    ]
    if oferta.get("loja"):
        linhas.append(f"🏪 Loja: {oferta['loja']}")
    linhas += ["", f"🛒 GARANTA O SEU: {link}", "",
               "⚠️ Preço e disponibilidade podem mudar. Confira no link."]
    return "\n".join(linhas)

def carregar_historico():
    try:
        with open(HISTORICO, "r", encoding="utf-8") as f:
            dados = json.load(f)
            # Mantém a ordem: o item mais antigo fica no começo.
            if isinstance(dados, list):
                return [str(x) for x in dados]
            return []
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def main():
    if not APP_ID or not APP_SECRET:
        raise RuntimeError("Configure SHOPEE_APP_ID e SHOPEE_APP_SECRET em Settings > Secrets and variables > Actions.")

    por_id = {}
    buscas_ok = []
    erros_busca = []
    for categoria, termos in BUSCAS.items():
        for termo in termos:
            print(f"Buscando {categoria}: {termo}")
            try:
                produtos = shopee_request(termo)
                buscas_ok.append({"categoria": categoria, "termo": termo, "quantidade": len(produtos)})
                for p in produtos:
                    item_id = str(p.get("itemId") or "")
                    link = p.get("offerLink")
                    if not item_id or not link:
                        continue
                    atual = por_id.get(item_id)
                    if atual is None:
                        por_id[item_id] = (p, categoria)
                time.sleep(1.2)
            except Exception as exc:
                erros_busca.append(f"{categoria}/{termo}: {exc}")
                print(f"Aviso: {exc}", file=sys.stderr)

    if not por_id:
        raise RuntimeError("Nenhuma oferta foi encontrada. Catálogo anterior preservado. " +
                           " | ".join(erros_busca[:3]))

    historico = carregar_historico()
    posicao_historico = {item_id: i for i, item_id in enumerate(historico)}
    candidatos = []
    for item_id, (p, categoria) in por_id.items():
        candidatos.append({
            "id": item_id,
            "nome": p.get("productName") or "Oferta da Shopee",
            "preco": p.get("priceMin"),
            "preco_maximo": p.get("priceMax"),
            "desconto": p.get("priceDiscountRate"),
            "imagem": p.get("imageUrl"),
            "link": p.get("offerLink"),
            "loja": p.get("shopName"),
            "avaliacao": p.get("ratingStar"),
            "vendas": p.get("sales"),
            "categoria": categoria,
        })

    por_categoria = {}
    for oferta in candidatos:
        por_categoria.setdefault(oferta["categoria"], []).append(oferta)

    # Em cada categoria, ofertas nunca exibidas têm prioridade. Quando a
    # busca não traz novidades, reutilizamos primeiro as mais antigas do
    # histórico, em vez de deixar o catálogo vazio ou preso a uma categoria.
    for cat, itens in por_categoria.items():
        itens.sort(key=lambda o: (
            o["id"] in posicao_historico,
            posicao_historico.get(o["id"], -1),
            -pontuar(o),
        ))

    escolhidos = []
    ids_escolhidos = set()
    contagem = {cat: 0 for cat in por_categoria}
    categorias_ordenadas = [cat for cat in BUSCAS if cat in por_categoria]

    # Rodízio equilibrado: no máximo 4 itens por categoria por catálogo.
    # Assim, roupas masculinas + femininas não podem ocupar mais de 8 das
    # 40 vagas quando há ofertas disponíveis nas demais categorias.
    while len(escolhidos) < LIMITE_CATALOGO:
        adicionou = False
        for cat in categorias_ordenadas:
            if contagem[cat] >= LIMITE_POR_CATEGORIA:
                continue
            oferta = next(
                (item for item in por_categoria[cat]
                 if item["id"] not in ids_escolhidos),
                None,
            )
            if oferta is None:
                continue
            escolhidos.append(oferta)
            ids_escolhidos.add(oferta["id"])
            contagem[cat] += 1
            adicionou = True
            if len(escolhidos) >= LIMITE_CATALOGO:
                break
        if not adicionou:
            break

    if not escolhidos:
        raise RuntimeError("Não há produtos inéditos nesta rodada. O catálogo anterior foi preservado para evitar repetidos.")

    mensagens = [m for o in escolhidos if (m := criar_mensagem(o))]
    dados = {
        "atualizado_em": datetime.now(timezone.utc).isoformat(),
        "total": len(escolhidos),
        "categorias": sorted({o["categoria"] for o in escolhidos}),
        "buscas_consultadas": buscas_ok,
        "avisos_busca": erros_busca[:10],
        "produtos": escolhidos,
    }
    with open(ARQUIVO_OFERTAS, "w", encoding="utf-8") as f:
        f.write(("\n\n" + ("—" * 32) + "\n\n").join(mensagens))
    with open(ARQUIVO_JSON, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    historico_atualizado = [item_id for item_id in historico
                            if item_id not in ids_escolhidos]
    historico_atualizado.extend(o["id"] for o in escolhidos)
    # Janela de memória para evitar repetição frequente sem bloquear ofertas
    # para sempre quando uma categoria tiver poucas novidades.
    historico_atualizado = historico_atualizado[-1000:]
    with open(HISTORICO, "w", encoding="utf-8") as f:
        json.dump(historico_atualizado, f, ensure_ascii=False, indent=2)

    print(f"Catálogo preparado: {len(escolhidos)} produtos em {len(dados['categorias'])} categorias.")
    print("Distribuição: " + ", ".join(f"{cat}: {qtd}" for cat, qtd in contagem.items() if qtd))
    print("Categorias: " + ", ".join(dados["categorias"]))
    print("Nenhuma mensagem foi enviada ao WhatsApp.")

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERRO: {error}", file=sys.stderr)
        sys.exit(1)
