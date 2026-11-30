"""Parte 2: população do IBGE para 2015–2024 (a Parte 1 usa 2019–2024; src/coleta_ibge.py permanece intacto).

Uso (apague antes data/bronze/ibge/populacao_uf.parquet e populacao_municipio.parquet, pois o script reaproveita
arquivos existentes):
    python src/coleta_ibge_p2.py
"""
import coleta_ibge

coleta_ibge.ANOS_ESTIMATIVA = [2015, 2016, 2017, 2018, 2019, 2020, 2021, 2024]

if __name__ == "__main__":
    coleta_ibge.main()
