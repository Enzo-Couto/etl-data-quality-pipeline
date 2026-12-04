# Preço no Mercado

Dashboard em Streamlit para comparar preços de produtos entre mercados e acompanhar a evolução das coletas. Inclui dados fictícios para demonstração; substitua pelo seu próprio CSV para analisar preços reais.

## Executar localmente

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Formato do CSV

O arquivo deve conter as colunas `date`, `market`, `product` e `price`. Use datas reconhecidas pelo pandas e preços numéricos em reais, sem o símbolo da moeda. Linhas sem esses valores ou com preço negativo são ignoradas.

Exemplo:

```csv
date,market,product,price
2026-12-01,Mercado Central,Arroz 5kg,27.99
2026-12-01,Super Bairro,Arroz 5kg,29.10
```

Na barra lateral, carregue um CSV ou use o conjunto fictício incluído. Filtre mercados e produtos, compare médias, veja o histórico e baixe as linhas filtradas.

Os dados de demonstração não representam preços atuais nem pesquisas de mercado.
