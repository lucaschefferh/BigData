"""Exporta uma tabela AGREGADA pequena do catálogo `gold` para CSV em /reports (conferências e gráficos).
Uso: spark-submit exportar_tabela.py <tabela> [limite_de_linhas]  — recusa tabelas grandes (fato/dimensões de perfil)."""
import csv
import os
import sys

from comum import sessao

tabela, limite = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 50000
spark = sessao("exportar_tabela", catalogo=True)
df = spark.table(f"gold.{tabela}")
n = df.count()
assert n <= limite, f"{tabela} tem {n:,} linhas (> {limite:,}): exporte só agregados"
destino = f"/reports/gold_{tabela}.csv"
with open(destino, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(df.columns)
    w.writerows(df.collect())
os.chmod(destino, 0o666)
print(f"[ok] {destino}: {n:,} linhas")
spark.stop()
