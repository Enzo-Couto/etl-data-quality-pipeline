from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

REQUIRED_COLUMNS = {"date", "market", "product", "price"}
SAMPLE_CSV = Path(__file__).resolve().parent / "data" / "precos_exemplo.csv"

st.set_page_config(page_title="Preço no Mercado", page_icon="🛒", layout="wide")
st.title("🛒 Preço no Mercado")
st.caption("Compare preços registrados por produto e mercado. Os valores dependem dos dados enviados.")

uploaded = st.sidebar.file_uploader("Carregue um CSV", type="csv")
if uploaded:
    try:
        raw = pd.read_csv(uploaded)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError):
        st.error("Não foi possível ler o arquivo. Envie um CSV em UTF-8 separado por vírgulas.")
        st.stop()
else:
    raw = pd.read_csv(SAMPLE_CSV)
    st.sidebar.info("Exibindo dados de demonstração.")

missing = REQUIRED_COLUMNS - set(raw.columns)
if missing:
    st.error("Colunas ausentes: " + ", ".join(sorted(missing)))
    st.stop()

prices = raw.copy()
prices["date"] = pd.to_datetime(prices["date"], errors="coerce")
prices["price"] = pd.to_numeric(prices["price"], errors="coerce")
prices["market"] = prices["market"].astype("string").str.strip()
prices["product"] = prices["product"].astype("string").str.strip()
prices = prices.dropna(subset=["date", "price", "market", "product"])
prices = prices[(prices["price"] >= 0) & (prices["market"] != "") & (prices["product"] != "")]

if prices.empty:
    st.warning("Nenhuma linha válida encontrada. Confira datas, preços e nomes no CSV.")
    st.stop()

products = sorted(prices["product"].unique())
markets = sorted(prices["market"].unique())
selected_products = st.sidebar.multiselect("Produtos", products, default=products)
selected_markets = st.sidebar.multiselect("Mercados", markets, default=markets)
filtered = prices[
    prices["product"].isin(selected_products) & prices["market"].isin(selected_markets)
]

if filtered.empty:
    st.info("Selecione pelo menos um produto e um mercado.")
    st.stop()

latest_date = filtered["date"].max()
latest = filtered[filtered["date"] == latest_date]
col1, col2, col3 = st.columns(3)
col1.metric("Produtos selecionados", filtered["product"].nunique())
col2.metric("Mercados selecionados", filtered["market"].nunique())
col3.metric("Última coleta", latest_date.strftime("%d/%m/%Y"))

st.subheader("Preço médio por produto e mercado")
comparison = (
    filtered.groupby(["product", "market"], as_index=False)["price"]
    .mean()
    .rename(columns={"price": "Preço médio (R$)"})
)
fig = px.bar(
    comparison,
    x="product",
    y="Preço médio (R$)",
    color="market",
    barmode="group",
    labels={"product": "Produto"},
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("Histórico de preços")
history = (
    filtered.groupby(["date", "product", "market"], as_index=False)["price"]
    .mean()
    .rename(columns={"price": "Preço (R$)"})
)
st.plotly_chart(
    px.line(history, x="date", y="Preço (R$)", color="market", facet_col="product",
            facet_col_wrap=2, markers=True),
    use_container_width=True,
)

st.subheader("Menor preço na última coleta")
best = latest.loc[latest.groupby("product")["price"].idxmin()]
best = best[["product", "market", "price"]].rename(
    columns={"product": "Produto", "market": "Mercado", "price": "Preço (R$)"}
)
st.dataframe(best, hide_index=True, use_container_width=True)

csv_bytes = filtered.to_csv(index=False).encode("utf-8")
st.download_button("Baixar dados filtrados", data=csv_bytes, file_name="precos_filtrados.csv",
                   mime="text/csv")
