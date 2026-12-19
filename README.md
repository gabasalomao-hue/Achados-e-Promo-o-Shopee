# Achados e Promoções — Shopee

Projeto de automação para organizar ofertas e preparar mensagens de divulgação de produtos afiliados.

## Estado atual

- O GitHub Actions executa o script automaticamente a cada 30 minutos, a cada atualização da branch `main` ou manualmente.
- O script lê `produtos.json`, valida os dados e prepara o texto promocional.
- Nesta etapa, o bot **não consulta automaticamente a Shopee e não publica/envia mensagens**. A integração oficial da Shopee e um canal de publicação ainda precisam ser configurados.

## Como cadastrar uma oferta

Edite `produtos.json` e adicione produtos seguindo este formato:

```json
[
  {
    "id": "produto-001",
    "nome": "Nome do produto",
    "preco_antigo": "99,90",
    "preco_atual": "49,90",
    "link": "https://seu-link-de-afiliado"
  }
]
```

Use uma lista JSON válida. Cada produto precisa ter os cinco campos acima e um ID exclusivo.

## Executar manualmente

No GitHub, abra **Actions**, selecione **Achados e Promocoes** e toque em **Run workflow**.

## Próximas etapas para automatizar de verdade

1. Obter e confirmar o acesso à API/ferramenta oficial de afiliados Shopee disponível para a conta.
2. Configurar com segurança as credenciais necessárias como GitHub Actions Secrets — nunca colocar tokens no código.
3. Escolher e configurar o canal de publicação. O envio para grupos do WhatsApp pode ter limitações nas APIs oficiais; não presumir que a API do WhatsApp Business publique em grupos.
4. Testar com uma oferta real antes de ativar publicações automáticas.

**Importante:** não cadastre links ou credenciais fictícias. O fluxo atual apenas prepara e valida mensagens.
