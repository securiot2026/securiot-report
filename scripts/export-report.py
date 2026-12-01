#!/usr/bin/env python3
"""Exporta README.md a PDF con los estilos del informe.

Requisitos: pandoc, Google Chrome y `pip install playwright`.
Uso: python3 scripts/export-report.py [tb2]
"""
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DELIVERY = (sys.argv[1] if len(sys.argv) > 1 else "tb2").upper()
OUTPUT = ROOT / f"upc-pre-202620-1asi0572-8729-centinela-labs-report-{DELIVERY}.pdf"
MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js"

# Secciones con diagramas anchos: ocupan una página horizontal.
LANDSCAPE = r"^(32-impact-mapping|42[1-5]5-|42[1-3]61-)"

FOOTER = (
    '<div style="width:100%;text-align:center;font:6.5pt Arial;color:#202733">'
    '<span class="pageNumber"></span> / <span class="totalPages"></span></div>'
)

PREPARE = """async (pattern) => {
  const wide = new RegExp(pattern);
  document.querySelectorAll('colgroup').forEach(node => node.remove());
  for (const heading of [...document.querySelectorAll('h2,h3,h4,h5')]) {
    if (!wide.test(heading.id)) continue;
    const box = document.createElement('div');
    box.className = 'landscape';
    heading.before(box);
    // Un título sin contenido propio acompaña a su primera subsección.
    while (/^H[2-5]$/.test(box.previousElementSibling?.tagName || '')) {
      box.prepend(box.previousElementSibling);
    }
    let node = heading;
    do {
      const next = node.nextElementSibling;
      box.append(node);
      node = next;
    } while (node && !/^H[1-5]$/.test(node.tagName)
             && !(node.getAttribute('style') || '').includes('page-break'));
  }
  // El salto pasa al bloque siguiente para evitar páginas en blanco.
  for (const mark of document.querySelectorAll('div[style*="page-break-after"]')) {
    let next = mark.nextElementSibling || mark.parentElement.nextElementSibling;
    if (next) next.style.breakBefore = 'page';
    mark.remove();
  }
  const diagrams = [...document.querySelectorAll('pre.mermaid')].map(pre => {
    const div = document.createElement('div');
    div.className = 'mermaid';
    div.textContent = pre.textContent;
    pre.replaceWith(div);
    return div;
  });
  if (diagrams.length) {
    for (const [index, node] of diagrams.entries()) {
      try {
        await mermaid.run({ nodes: [node] });
      } catch (error) {
        throw new Error(`Diagrama Mermaid ${index + 1}: ${error.str || error.message}`);
      }
    }
  }
  await Promise.all([...document.images].map(img => img.decode().catch(() => null)));
  return [...document.images].filter(img => !img.naturalWidth).map(img => img.src);
}"""


def main() -> None:
    body = subprocess.run(
        ["pandoc", "-f", "gfm+gfm_auto_identifiers", "-t", "html5",
         "--syntax-highlighting=none", str(ROOT / "README.md")],
        check=True, capture_output=True, text=True,
    ).stdout
    css = (ROOT / "scripts" / "report.css").read_text(encoding="utf-8")
    html = (
        '<!doctype html><html lang="es-419"><head><meta charset="utf-8">'
        f"<title>SecurIoT: Informe {DELIVERY}</title><style>{css}</style>"
        f'<script src="{MERMAID}"></script>'
        "<script>mermaid.initialize({startOnLoad: false, themeVariables: "
        "{clusterBkg: '#ffffff', clusterBorder: '#d9dee6'}});</script>"
        f"</head><body>{body}</body></html>"
    )
    page_file = ROOT / ".export-report.html"
    page_file.write_text(html, encoding="utf-8")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome")
            page = browser.new_page()
            page.goto(page_file.as_uri(), wait_until="load", timeout=180_000)
            broken = page.evaluate(PREPARE, LANDSCAPE)
            if broken:
                sys.exit("Imágenes sin cargar:\n" + "\n".join(broken))
            page.pdf(
                path=str(OUTPUT), prefer_css_page_size=True, print_background=True,
                display_header_footer=True, header_template="<span></span>",
                footer_template=FOOTER, tagged=True, outline=True,
            )
            browser.close()
    finally:
        page_file.unlink(missing_ok=True)
    print(OUTPUT)


if __name__ == "__main__":
    main()
