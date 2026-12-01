# Desempenho no ENEM — Projeto Final de Big Data e Data Analytics

| Parte | Conteúdo | Pasta | Relatório |
|---|---|---|---|
| **Parte 1** | Coleta, EDA, limpeza e visualizações do ENEM 2019–2024 (26 mi de inscrições, DuckDB em uma máquina) | [`parte1/`](parte1/README.md) | `parte1/reports/relatorio.pdf` |
| **Parte 2** | HDFS + Spark (Bronze, Silver, Gold), data warehouse, Supabase, MongoDB Atlas, benchmarks, painel Streamlit e apresentação (ENEM 2015–2024, 54,6 mi de inscrições) | [`parte2/`](parte2/README.md) | `parte2/reports/relatorio_final.pdf` |

```
ProjetoFinal/
├── parte1/   src/ · notebooks/ · reports/ · requirements.txt · README.md
├── parte2/   spark/ · hdfs/ · warehouse/ · supabase/ · mongodb/ · app/ · benchmarks/
│             notebooks/ · reports/ · src/ · apresentacao/ · docker-compose.yml · README.md
└── data/     bronze/ · silver/ · gold/ — compartilhado pelas duas partes (não versionado; os scripts o recriam)
```

**Painel (Parte 2):** <https://bigdata-lucasscheffer.streamlit.app>

Cada parte tem seu README com o passo a passo de reprodução.

**Fontes:** INEP (microdados do ENEM, CC BY-ND 3.0) e IBGE (SIDRA, localidades e malhas). Os dados não são redistribuídos neste repositório.
