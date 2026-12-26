#!/usr/bin/env python3
"""Render analisis.html -> PDF + JPG pages and optionally check layout geometry."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from html import unescape

import pymupdf

ROOT = Path(__file__).resolve().parent
HTML = ROOT / "analisis.html"
PDF = ROOT / "Analisis_Studi_Kasus_LaundryTepat.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

DEBUG_JS = r"""
<script>
window.addEventListener('load', () => {
  const mm = px => +(px * 25.4 / 96).toFixed(1);
  const out = [];
  document.querySelectorAll('.page').forEach((p, pi) => {
    const pr = p.getBoundingClientRect();
    const els = p.querySelectorAll(
      ':scope > *, .sec-01 > *, .sec-02 > *, .sec-03 > *, .sec-04 > *, .sec-05 > *, ' +
      '.flow-card, .gain-card, .idea-meta, .problem-grid, .relief, .order-tag, .case-band, .conclusion, .page-footer'
    );
    els.forEach(el => {
      const r = el.getBoundingClientRect();
      out.push({
        page: pi + 1,
        cls: (el.className || el.tagName).toString().slice(0, 44),
        top: mm(r.top - pr.top), bottom: mm(r.bottom - pr.top),
        h: mm(r.height), left: mm(r.left - pr.left), right: mm(r.right - pr.left)
      });
    });
    const children = [...p.children].filter(el => !el.classList.contains('page-footer'));
    const contentBottom = Math.max(...children.map(el => el.getBoundingClientRect().bottom - pr.top));
    const footerTop = p.querySelector('.page-footer').getBoundingClientRect().top - pr.top;
    out.push({ page: pi + 1, cls: 'SUMMARY', contentBottom: mm(contentBottom), footerTop: mm(footerTop), gap: mm(footerTop - contentBottom) });
  });
  const pre = document.createElement('pre');
  pre.id = '__debug';
  pre.textContent = JSON.stringify(out);
  document.body.appendChild(pre);
});
</script>
"""


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def render_pdf():
    cmd = [
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--allow-file-access-from-files", "--no-pdf-header-footer",
        f"--print-to-pdf={PDF}", HTML.as_uri(),
    ]
    run(cmd)
    doc = pymupdf.open(PDF)
    assert doc.page_count == 2, f"expected 2 pages, got {doc.page_count}"
    doc.set_metadata({
        "title": "Analisis Studi Kasus — LaundryTepat: Lima Komponen Bisnis",
        "author": "",
        "subject": "Quiz Pra UAS — Masalah, Ide Bisnis, Pain Reliever, Gain Creator, dan Value Proposition",
        "keywords": "analisis studi kasus, ide bisnis, pain reliever, gain creator, value proposition, LaundryTepat",
        "creator": "",
    })
    doc.saveIncr()
    doc = pymupdf.open(PDF)
    return doc


def geometry():
    with tempfile.TemporaryDirectory() as td:
        dbg = Path(td) / "debug.html"
        dbg.write_text(HTML.read_text().replace("</body>", DEBUG_JS + "</body>"))
        cmd = [
            CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
            "--allow-file-access-from-files", "--virtual-time-budget=1500",
            "--dump-dom", dbg.as_uri(),
        ]
        res = run(cmd)
        m = re.search(r'<pre id="__debug">(.*?)</pre>', res.stdout, re.S)
        if not m:
            raise RuntimeError("debug data not found")
        data = json.loads(unescape(m.group(1)))
    for x in data:
        if x["cls"] == "SUMMARY":
            print(f"== PAGE {x['page']} == content bottom {x['contentBottom']}mm | footer top {x['footerTop']}mm | gap {x['gap']}mm")
        else:
            print(f"p{x['page']} top={x['top']:6.1f} bot={x['bottom']:6.1f} h={x['h']:5.1f} L={x['left']:5.1f} R={x['right']:5.1f}  {x['cls']}")
    return data


def export_images(doc):
    for i, page in enumerate(doc, start=1):
        # full-resolution preview PNG for visual QA
        pix = page.get_pixmap(dpi=180, alpha=False)
        pix.save(ROOT / f"preview_{i}.png")
        # final JPG at 200 dpi, high quality
        pix = page.get_pixmap(dpi=200, alpha=False)
        out = ROOT / f"Analisis_Studi_Kasus_LaundryTepat_Halaman-{i}.jpg"
        pix.pil_save(out, format="JPEG", quality=93, optimize=True)


if __name__ == "__main__":
    doc = render_pdf()
    if "--debug" in sys.argv:
        geometry()
    export_images(doc)
    print("rendered", PDF.name, f"({doc.page_count} pages)")
