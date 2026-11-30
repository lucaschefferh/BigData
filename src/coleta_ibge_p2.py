"""Parte 2: população do IBGE para 2015–2024 (a Parte 1 usa 2019–2024 em parte1/src/coleta_ibge.py, que é reaproveitado).

Uso (apague antes data/bronze/ibge/populacao_uf.parquet e populacao_municipio.parquet, pois o script reaproveita
arquivos existentes):
    python src/coleta_ibge_p2.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "parte1" / "src"))
import coleta_ibge  # noqa: E402

coleta_ibge.ANOS_ESTIMATIVA = [2015, 2016, 2017, 2018, 2019, 2020, 2021, 2024]

if __name__ == "__main__":
    coleta_ibge.main()
