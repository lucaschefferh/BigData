"""Gera app/.streamlit/secrets.toml (ignorado pelo Git) a partir do .env, com os usuários SOMENTE LEITURA. Não imprime segredos.
Na nuvem (Streamlit Community Cloud) cole o mesmo conteúdo em Settings > Secrets. Uso: python app/gerar_secrets.py"""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")
alvo = RAIZ / "app" / ".streamlit" / "secrets.toml"
alvo.parent.mkdir(parents=True, exist_ok=True)
e = os.environ
alvo.write_text(f"""[supabase]
host = "{e['SUPABASE_HOST']}"
port = {int(e['SUPABASE_PORT'])}
dbname = "{e['SUPABASE_DB']}"
user = "{e['SUPABASE_USER_LEITURA']}"
password = "{e['SUPABASE_PASSWORD_LEITURA']}"

[mongo]
host = "{e['MONGO_HOST']}"
user = "{e['MONGO_USER_LEITURA']}"
password = "{e['MONGO_PASSWORD_LEITURA']}"
db = "{e.get('MONGO_DB', 'dw_enem')}"
""", encoding="utf-8")
alvo.chmod(0o600)
print(f"{alvo.relative_to(RAIZ)} gerado (somente usuários de leitura; ignorado pelo Git)")
