# Data Center Simulator

Aplicação interativa em Streamlit para explorar o impacto de capacidade, utilização de servidores, refrigeração (PUE) e tarifa elétrica em um data center.

## Executar localmente

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## O que o simulador estima

- Potência de TI a partir da potência ociosa e máxima dos servidores e da utilização média.
- Potência total da instalação aplicando o PUE informado.
- Energia e custo mensal, usando 730 horas por mês e a tarifa em R$/kWh.
- Margem ou excedente frente à capacidade elétrica configurada.
- Emissões estimadas pelo fator de CO₂ informado.
- Comparação da configuração atual com um cenário alternativo de quantidade de servidores e utilização.

Os valores são estimativas lineares para exploração. Configure-os com medições e tarifas locais antes de usar em decisões operacionais; o resultado não substitui um estudo de engenharia.

## Testes

Os cálculos ficam em `simulator.py`, separados da interface, e podem ser testados sem instalar o Streamlit:

```bash
cd data-center-simulator
python -m unittest
```
