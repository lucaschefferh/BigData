# Painel Streamlit — Desempenho no ENEM, 2015–2024

Lê a camada de serviço em nuvem (Supabase/PostgreSQL ou MongoDB Atlas, à escolha na barra lateral). Os números são idênticos nas duas fontes.

## Arquivos
| Arquivo | Papel |
|---|---|
| `streamlit_app.py` | interface: barra lateral (fonte e filtros) e 3 abas |
| `dados.py` | segredos (`st.secrets`), conexões (`st.cache_resource`) e cache das consultas (`st.cache_data`, ttl 1 h) |
| `fontes.py` | as consultas, em SQL (Supabase) e em *pipelines* (Atlas), com as mesmas colunas de saída |
| `desempenho.py` | gráficos da aba 3, a partir de `dados/resultados.csv` |
| `testar_fontes.py` | confere que as duas fontes devolvem os mesmos números (11 combinações de filtros) |
| `gerar_secrets.py` | cria `.streamlit/secrets.toml` a partir do `.env` (só usuários de leitura) |
| `capturas.py` | captura as telas para o relatório (Chrome headless) |

## Executar localmente (dentro de `parte2/`)
```bash
pip install -r app/requirements.txt            # ou use a .venv do projeto
python app/gerar_secrets.py                    # lê parte2/.env; não imprime segredos
streamlit run app/streamlit_app.py
python app/testar_fontes.py                    # opcional: Supabase × Atlas
```

## Publicar (Streamlit Community Cloud)
1. Suba o repositório para o GitHub (o `.env` e o `secrets.toml` **não** vão: estão no `.gitignore`).
2. Em share.streamlit.io: *New app* → repositório, branch `main`, arquivo `parte2/app/streamlit_app.py`.
3. *Settings → Secrets*: cole o conteúdo gerado em `app/.streamlit/secrets.toml` (blocos `[supabase]` e `[mongo]`).
4. No Atlas, *Network Access*: permita `0.0.0.0/0` (os IPs do Streamlit Cloud variam). O usuário do painel é somente leitura.
5. O Supabase gratuito **pausa após 7 dias sem uso**: acesse o painel na véspera da apresentação e tenha capturas de reserva (`reports/figuras/p2_painel_*.png`).

Alternativa com Ngrok: `streamlit run app/streamlit_app.py` e, em outro terminal, `ngrok http 8501`.
