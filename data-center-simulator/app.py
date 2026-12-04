from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

HOURS_PER_MONTH = 730


def estimate(
    servers: int,
    utilization: float,
    idle_watts: float,
    peak_watts: float,
    pue: float,
    energy_price: float,
    capacity_kw: float,
    carbon_kg_kwh: float,
) -> dict[str, float]:
    it_kw = servers * (idle_watts + utilization / 100 * (peak_watts - idle_watts)) / 1000
    facility_kw = it_kw * pue
    monthly_kwh = facility_kw * HOURS_PER_MONTH
    return {
        "it_kw": it_kw,
        "facility_kw": facility_kw,
        "monthly_kwh": monthly_kwh,
        "monthly_cost": monthly_kwh * energy_price,
        "monthly_co2": monthly_kwh * carbon_kg_kwh,
        "capacity_used": facility_kw / capacity_kw * 100 if capacity_kw else 0,
        "headroom_kw": capacity_kw - facility_kw,
    }


st.set_page_config(page_title="Data Center Simulator", page_icon="🖥️", layout="wide")
st.title("🖥️ Data Center Simulator")
st.caption(
    "Explore como servidores, utilização, refrigeração e tarifa afetam a capacidade e o custo. "
    "Estimativas simplificadas para planejamento inicial."
)

with st.sidebar:
    st.header("Configuração")
    servers = st.number_input("Servidores", min_value=1, max_value=100_000, value=500, step=10)
    utilization = st.slider("Utilização média (%)", min_value=0, max_value=100, value=55)
    idle_watts = st.number_input("Potência ociosa por servidor (W)", min_value=0, max_value=5000, value=120)
    peak_watts = st.number_input("Potência máxima por servidor (W)", min_value=1, max_value=10000, value=450)
    pue = st.slider("PUE", min_value=1.0, max_value=3.0, value=1.5, step=0.05,
                    help="Energia total da instalação dividida pela energia dos equipamentos de TI.")
    capacity_kw = st.number_input("Capacidade elétrica da instalação (kW)", min_value=1, value=500)
    energy_price = st.number_input("Tarifa de energia (R$/kWh)", min_value=0.0, value=0.82, step=0.01)
    carbon_kg_kwh = st.number_input("Fator de emissão (kg CO₂/kWh)", min_value=0.0, value=0.08, step=0.01)

if peak_watts < idle_watts:
    st.error("A potência máxima deve ser maior ou igual à potência ociosa.")
    st.stop()

current = estimate(servers, utilization, idle_watts, peak_watts, pue, energy_price,
                   capacity_kw, carbon_kg_kwh)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Carga de TI", f"{current['it_kw']:,.1f} kW")
m2.metric("Consumo da instalação", f"{current['facility_kw']:,.1f} kW",
          f"{current['capacity_used']:.1f}% da capacidade")
m3.metric("Custo mensal estimado", f"R$ {current['monthly_cost']:,.0f}")
m4.metric("Energia mensal", f"{current['monthly_kwh']:,.0f} kWh")

if current["headroom_kw"] < 0:
    st.error(f"Capacidade excedida em {abs(current['headroom_kw']):,.1f} kW.")
elif current["capacity_used"] >= 85:
    st.warning(f"Capacidade próxima do limite: restam {current['headroom_kw']:,.1f} kW.")
else:
    st.success(f"Margem disponível: {current['headroom_kw']:,.1f} kW.")

left, right = st.columns(2)
with left:
    st.subheader("Distribuição de potência")
    power = pd.DataFrame({
        "Componente": ["Equipamentos de TI", "Refrigeração e infraestrutura"],
        "Potência (kW)": [current["it_kw"], current["facility_kw"] - current["it_kw"]],
    })
    st.plotly_chart(px.pie(power, names="Componente", values="Potência (kW)", hole=0.45),
                    use_container_width=True)
with right:
    st.subheader("Indicadores ambientais")
    st.metric("Emissões mensais estimadas", f"{current['monthly_co2']:,.0f} kg CO₂")
    st.caption("O fator de emissão varia por região e contrato de energia.")

st.subheader("Comparação de cenários")
st.write("Compare a configuração atual com uma expansão ou uma redução de utilização.")
scenario_servers = st.number_input("Servidores no cenário alternativo", min_value=1,
                                   max_value=100_000, value=min(servers + 100, 100_000), step=10)
scenario_utilization = st.slider("Utilização no cenário alternativo (%)", 0, 100,
                                 min(int(utilization), 100), key="scenario_util")
alternative = estimate(scenario_servers, scenario_utilization, idle_watts, peak_watts, pue,
                       energy_price, capacity_kw, carbon_kg_kwh)
comparison = pd.DataFrame([
    {"Cenário": "Atual", "Potência total (kW)": current["facility_kw"],
     "Custo mensal (R$)": current["monthly_cost"], "Uso da capacidade (%)": current["capacity_used"]},
    {"Cenário": "Alternativo", "Potência total (kW)": alternative["facility_kw"],
     "Custo mensal (R$)": alternative["monthly_cost"], "Uso da capacidade (%)": alternative["capacity_used"]},
])
st.plotly_chart(px.bar(comparison, x="Cenário", y="Potência total (kW)", color="Cenário"),
                use_container_width=True)
st.dataframe(comparison, hide_index=True, use_container_width=True)
st.caption(
    f"Premissas: {HOURS_PER_MONTH} horas por mês; consumo linear entre potência ociosa e máxima. "
    "O modelo não substitui medições de infraestrutura nem estudo de engenharia."
)
