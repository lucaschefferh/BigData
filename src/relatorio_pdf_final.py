"""Parte 2: converte reports/relatorio_final.md em PDF (A4, limite de 20 páginas).

Uso:
    python src/relatorio_pdf_final.py

(O relatório da Parte 1 continua sendo gerado por src/relatorio_pdf.py, que não foi alterado.)
"""

from __future__ import annotations

import sys
from pathlib import Path

import markdown
from weasyprint import HTML

RAIZ = Path(__file__).resolve().parents[1]
NOME = sys.argv[1] if len(sys.argv) > 1 else "relatorio_final"
ORIGEM = RAIZ / "reports" / f"{NOME}.md"
DESTINO = RAIZ / "reports" / f"{NOME}.pdf"
LIMITE_PAGINAS = 20

CSS = """
@page { size: A4; margin: 1.6cm 1.7cm; @bottom-right { content: counter(page) " / " counter(pages); font-size: 8pt; color: #898781; } }
body { font-family: "DejaVu Sans", sans-serif; font-size: 9pt; line-height: 1.38; color: #0b0b0b; }
h1 { font-size: 15pt; margin: 0 0 4pt; }
h2 { font-size: 12pt; margin: 12pt 0 4pt; border-bottom: 1px solid #e1e0d9; padding-bottom: 2pt; }
h3 { font-size: 10pt; margin: 9pt 0 3pt; }
p, li { margin: 3pt 0; }
table { border-collapse: collapse; width: 100%; font-size: 7.6pt; margin: 5pt 0; }
th, td { border-bottom: 1px solid #e1e0d9; padding: 2.5pt 4pt; text-align: left; vertical-align: top; }
th { color: #52514e; }
img { display: block; margin: 4pt auto; max-width: 90%; max-height: 11.5cm; object-fit: contain; }
code { font-size: 8pt; background: #f0efec; padding: 0 2pt; }
hr { border: none; border-top: 1px solid #e1e0d9; }
"""


def main() -> None:
    corpo = markdown.markdown(ORIGEM.read_text(encoding="utf-8"), extensions=["tables"])
    html = f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{corpo}</body></html>"
    doc = HTML(string=html, base_url=str(ORIGEM.parent)).render()
    doc.write_pdf(DESTINO)
    n = len(doc.pages)
    status = "ok" if n <= LIMITE_PAGINAS else f"ACIMA do limite de {LIMITE_PAGINAS}"
    print(f"{DESTINO.relative_to(RAIZ)}: {n} páginas ({status})")


if __name__ == "__main__":
    main()
