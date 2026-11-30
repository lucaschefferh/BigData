"""Roda E1 e E5 para pandas e DuckDB (um processo por combinação) e acrescenta as linhas em benchmarks/resultados.csv.
Falhas (memória, tempo limite de 30 min) são registradas como resultado. Uso: python benchmarks/rodar_host.py [E1|E5 ...]"""
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ARQ = RAIZ / "benchmarks" / "resultados.csv"
CAMPOS = ["Experimento", "Tecnologia", "Formato", "Fracao_dados", "Executores", "Repeticao", "Tempo_s", "consulta", "memoria_mb",
          "shuffle_mb", "linhas_resultado", "latencia_rede_ms", "tempo_servidor_ms", "cpu_s", "timestamp", "observacao"]
TOTAL = 54_629_733
E1 = {"mt_f0.01": 546_544, "mt_f0.1": 5_463_930, "mt_f0.5": 27_316_534, "mt_f1.0": 54_629_733}
E5 = {"bronze_n0.5M": 500_000, "bronze_n3.4M": 3_389_832, "bronze_n12.6M": 12_649_046, "bronze_n50.3M": 50_296_789}
LIMITE_S = 1800


def main():
    exps = sys.argv[1:] or ["E1", "E5"]
    novo = not ARQ.exists()
    with open(ARQ, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        if novo:
            w.writeheader()
        for exp in exps:
            conjuntos = E1 if exp == "E1" else E5
            consulta = "media_mt_por_ano_uf" if exp == "E1" else "duplicatas_hash_75_colunas"
            for tecnologia in ("pandas", "duckdb"):
                for nome, n in conjuntos.items():
                    caminho = RAIZ.parent / "data" / "gold" / "bench" / nome
                    print(f"{exp} {tecnologia} {nome} ...", flush=True)
                    base = {"Experimento": exp, "Tecnologia": tecnologia, "Formato": "parquet",
                            "Fracao_dados": round(n / TOTAL, 4), "Executores": 1, "consulta": consulta,
                            "timestamp": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")}
                    try:
                        p = subprocess.run([sys.executable, str(RAIZ / "benchmarks" / "e_host.py"), exp, tecnologia, str(caminho)],
                                           capture_output=True, text=True, timeout=LIMITE_S)
                        saidas = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
                        if not saidas:  # processo morto (ex.: OOM killer) sem saída
                            saidas = [{"rep": 1, "falha": "falha_memoria" if p.returncode in (-9, -6, 137) else f"erro:{p.returncode}", "t": 0}]
                    except subprocess.TimeoutExpired:
                        saidas = [{"rep": 1, "falha": "timeout_30min", "t": LIMITE_S, "pico_rss_mb": ""}]
                    for s in saidas:
                        linha = {**base, "Repeticao": s["rep"], "memoria_mb": round(s.get("pico_rss_mb", 0) or 0, 1) or "",
                                 "observacao": ("fria" if s["rep"] == 1 else "") + (" 1 thread" if tecnologia == "pandas" else " 6 threads")}
                        if "falha" in s:
                            linha.update({"Tempo_s": s["falha"], "observacao": f"{s['falha']} após {s['t']:.1f}s; teto 6 GiB (pandas)"})
                        else:
                            linha.update({"Tempo_s": round(s["t"], 3), "cpu_s": round(s["cpu_s"], 2), "linhas_resultado": s["resultado"][0]})
                        w.writerow(linha)
                    f.flush()
                    ok = [s["t"] for s in saidas if "falha" not in s]
                    print("   ", f"{len(ok)} execuções, mediana {sorted(ok[1:] or ok)[len(ok[1:] or ok)//2]:.2f}s" if ok else saidas[0]["falha"], flush=True)


if __name__ == "__main__":
    main()
