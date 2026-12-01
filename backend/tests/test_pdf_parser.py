"""
PdfDocumentParser ve MessageFormatterService PDF -> Markdown tablo testleri.
"""
import base64
import os
import sys
import types
import unittest

import pymupdf as fitz  # type: ignore

BACKEND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_ROOT not in sys.path:
    sys.path.insert(0, BACKEND_ROOT)

# app/services/__init__.py AuthService -> ProxyRepository DB bağlantısını tetiklediği için
# izole birim testinde hafif paket alanı tanımlıyoruz.
if "app" not in sys.modules:
    app_pkg = types.ModuleType("app")
    app_pkg.__path__ = [os.path.join(BACKEND_ROOT, "app")]
    sys.modules["app"] = app_pkg
if "app.services" not in sys.modules:
    svc_pkg = types.ModuleType("app.services")
    svc_pkg.__path__ = [os.path.join(BACKEND_ROOT, "app", "services")]
    sys.modules["app.services"] = svc_pkg

from app.services.document_parsers.pdf_parser import PdfDocumentParser
from app.services.message_formatter_service import MessageFormatterService


def _draw_bordered_table(
    page: fitz.Page,
    x0: float,
    y0: float,
    col_widths: list[float],
    row_height: float,
    rows: list[list[str]],
) -> None:
    """Test PDF sayfasına kenarlıklı tablo çizer."""
    total_w = sum(col_widths)
    total_h = row_height * len(rows)

    for r_idx in range(len(rows) + 1):
        y = y0 + r_idx * row_height
        page.draw_line(fitz.Point(x0, y), fitz.Point(x0 + total_w, y), color=(0, 0, 0), width=0.8)

    cur_x = x0
    for w in col_widths:
        page.draw_line(fitz.Point(cur_x, y0), fitz.Point(cur_x, y0 + total_h), color=(0, 0, 0), width=0.8)
        cur_x += w
    page.draw_line(fitz.Point(x0 + total_w, y0), fitz.Point(x0 + total_w, y0 + total_h), color=(0, 0, 0), width=0.8)

    for r_idx, row in enumerate(rows):
        cur_x = x0
        for c_idx, cell in enumerate(row):
            if cell:
                rect = fitz.Rect(cur_x + 4, y0 + r_idx * row_height + 4, cur_x + col_widths[c_idx] - 4, y0 + (r_idx + 1) * row_height - 2)
                page.insert_textbox(rect, cell, fontsize=9, fontname="helv")
            cur_x += col_widths[c_idx]


def _build_sample_fiyat_farki_pdf() -> bytes:
    """Fiyat Farkı belgesine benzer çok sayfalı, tablolu ve Türkçe karakterli örnek PDF üretir."""
    doc = fitz.open()

    # Sayfa 1: Düz metin + madde işaretleri
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((50, 60), "Genel Kampanya Hakedis Uygulama Detayi", fontsize=14, fontname="helv")
    p1.insert_text((50, 95), "04-15 Kasim 2026 tarihleri arasinda gecerli perakende uygulamalarimiz:", fontsize=10, fontname="helv")
    p1.insert_text((60, 125), "- Ilgili faturalandirmalar Diva&Logo entegrasyonu ile e-fatura olmalidir.", fontsize=10, fontname="helv")
    p1.insert_text((60, 145), "- Stok mutabakati yapilmis bayilerde oran minimum %75,00 olmalidir.", fontsize=10, fontname="helv")

    # Sayfa 2: 4 sütunlu Fiyat Farkı tablosu + 6 sütunlu yan yana tablo
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text((50, 50), "Tekil Fiyat Farklari 04-15 Kasim 2026", fontsize=13, fontname="helv")
    _draw_bordered_table(
        p2,
        x0=40,
        y0=70,
        col_widths=[100, 120, 130, 160],
        row_height=24,
        rows=[
            ["Urun Grubu", "Urun Kodu", "Birim Fiyat Farki", "Odeme Yontemi"],
            ["NF TF", "KDN55NWE0N", "1.424,42", "Diva Hemen Teslim Fatura"],
            ["XL BF", "KGN76CIE0N", "11.463,56", "Diva Hemen Teslim Fatura"],
            ["Bulasik", "SMS26DW00T", "1.513,60", "Diva Hemen Teslim Fatura"],
        ],
    )

    p2.insert_text((50, 210), "Tekil Sogutucu Kampanyasi", fontsize=13, fontname="helv")
    _draw_bordered_table(
        p2,
        x0=40,
        y0=230,
        col_widths=[80, 95, 80, 95, 80, 95],
        row_height=22,
        rows=[
            ["Modeller", "Yontem", "Modeller", "Yontem", "Modeller", "Yontem"],
            ["KDN55NWE0N", "Diva Hemen", "KDN76XIE1N", "Diva Hemen", "KDN86AID1N", "Diva Hemen"],
            ["KDN55NWE1N", "Diva Hemen", "KDN76AIE1N", "Diva Hemen", "KGN86VWE0N", "Diva Hemen"],
        ],
    )

    return doc.tobytes()


class PdfParserMarkdownTests(unittest.TestCase):
    def test_parse_to_markdown_preserves_text_and_tables(self) -> None:
        pdf_bytes = _build_sample_fiyat_farki_pdf()
        parser = PdfDocumentParser()

        md = parser.parse_to_markdown("fiyat_farki.pdf", pdf_bytes)

        self.assertIn("## Sayfa 1", md)
        self.assertIn("Genel Kampanya Hakedis Uygulama Detayi", md)
        self.assertIn("## Sayfa 2", md)
        self.assertIn("| Urun Grubu | Urun Kodu | Birim Fiyat Farki | Odeme Yontemi |", md)
        self.assertIn("| --- | --- | --- | --- |", md)
        self.assertIn("| NF TF | KDN55NWE0N | 1.424,42 | Diva Hemen Teslim Fatura |", md)
        self.assertIn("| XL BF | KGN76CIE0N | 11.463,56 | Diva Hemen Teslim Fatura |", md)
        self.assertIn("| Modeller | Yontem | Modeller | Yontem | Modeller | Yontem |", md)
        self.assertIn("| KDN55NWE0N | Diva Hemen | KDN76XIE1N | Diva Hemen | KDN86AID1N | Diva Hemen |", md)

    def test_message_formatter_resolves_pdf_attachment_with_markdown_tables(self) -> None:
        pdf_bytes = _build_sample_fiyat_farki_pdf()
        b64_data_url = "data:application/pdf;base64," + base64.b64encode(pdf_bytes).decode("ascii")

        part = {
            "type": "file",
            "file_name": "bsh_fiyat_farki.pdf",
            "mime_type": "application/pdf",
            "preserve_content": False,
            "file_data": b64_data_url,
            "content": "eski duz metin",
        }

        fname, mime_type, file_size, est_tokens, resolved_text = MessageFormatterService.resolve_document_part(part)

        self.assertEqual(fname, "bsh_fiyat_farki.pdf")
        self.assertEqual(mime_type, "application/pdf")
        self.assertGreater(file_size, 0)
        self.assertGreater(est_tokens, 0)
        self.assertIn("| Urun Grubu | Urun Kodu | Birim Fiyat Farki | Odeme Yontemi |", resolved_text)
        self.assertIn("| NF TF | KDN55NWE0N | 1.424,42 | Diva Hemen Teslim Fatura |", resolved_text)


if __name__ == "__main__":
    unittest.main()
