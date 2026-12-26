"""Tests for PDF and HTML document extraction and scanned/corrupted handling."""

from io import BytesIO

import pytest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.rag.pdf_parser import (
    DocumentParseError,
    parse_html_bytes,
    parse_pdf_bytes,
)


def _make_pdf_bytes(pages_lines: list[list[str]]) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for lines in pages_lines:
        y = 750
        for line in lines:
            c.drawString(72, y, line)
            y -= 20
        c.showPage()
    c.save()
    return buf.getvalue()


def test_pdf_text_extraction_and_page_numbering():
    pdf_data = _make_pdf_bytes(
        [
            ["ELIGIBILITY CRITERIA", "Applicants must hold a valid Business Registration Certificate in Sri Lanka."],
            ["REQUIRED DOCUMENTS", "Submit 6 months bank statements and a detailed business plan."],
        ]
    )
    parsed = parse_pdf_bytes("ln_test_001", pdf_data)
    assert parsed.file_type == "pdf"
    assert len(parsed.pages) == 2
    assert parsed.pages[0].page == 1
    assert parsed.pages[1].page == 2
    assert "Business Registration Certificate" in parsed.pages[0].text
    assert "bank statements" in parsed.pages[1].text
    assert parsed.pages[0].is_scanned is False


def test_empty_and_scanned_pdf_detection():
    # Blank page and short text-only divider page (no images) should NOT trigger false-positive OCR warnings
    pdf_data = _make_pdf_bytes([[], ["Section II: Data Sheet"]])
    parsed = parse_pdf_bytes("ln_divider_001", pdf_data)
    assert len(parsed.pages) == 2
    assert parsed.pages[0].is_scanned is False
    assert parsed.pages[1].is_scanned is False
    assert parsed.warnings == []

    # Image-bearing page with <30 alnum chars MUST be flagged as scanned / OCR required
    from reportlab.lib.utils import ImageReader
    from PIL import Image

    img_buf = BytesIO()
    Image.new("RGB", (50, 50), color="white").save(img_buf, format="PNG")
    img_buf.seek(0)
    scan_buf = BytesIO()
    c = canvas.Canvas(scan_buf, pagesize=letter)
    c.drawImage(ImageReader(img_buf), 72, 500, width=200, height=200)
    c.showPage()
    c.save()
    scanned_parsed = parse_pdf_bytes("ln_scan_001", scan_buf.getvalue())
    assert len(scanned_parsed.pages) == 1
    assert scanned_parsed.pages[0].is_scanned is True
    assert any("OCR required" in w for w in scanned_parsed.warnings)


def test_corrupted_pdf_raises_error():
    with pytest.raises(DocumentParseError):
        parse_pdf_bytes("bad_pdf", b"%PDF-1.4\nnot-a-valid-pdf-stream")
    with pytest.raises(DocumentParseError):
        parse_pdf_bytes("empty_pdf", b"")


def test_html_content_extraction_and_heading_preservation():
    html = b"""
    <html>
      <head><title>BOC Green Loan Scheme</title></head>
      <body>
        <nav>Home | About | Contact</nav>
        <main>
          <h1>Special Loan Scheme for Sustainable Energy</h1>
          <p>Available for registered Sri Lankan SMEs.</p>
          <h2>Eligibility</h2>
          <ul>
            <li>Valid Business Registration</li>
            <li>Minimum 25% equity contribution</li>
          </ul>
          <table>
            <tr><th>Limit</th><th>Repayment</th></tr>
            <tr><td>Up to Rs. 25 Million</td><td>Up to 7 years</td></tr>
          </table>
        </main>
        <footer>Copyright Bank of Ceylon</footer>
      </body>
    </html>
    """
    parsed = parse_html_bytes("ln_html_001", html)
    assert parsed.file_type == "html"
    assert parsed.title == "BOC Green Loan Scheme"
    assert all(p.page is None for p in parsed.pages)
    combined = "\n".join(p.text for p in parsed.pages)
    assert "registered Sri Lankan SMEs" in combined
    assert "Up to Rs. 25 Million | Up to 7 years" in combined
    assert "Home | About | Contact" not in combined
    assert "Copyright Bank of Ceylon" not in combined
    sections = [p.section for p in parsed.pages if p.section]
    assert "Eligibility" in sections


def test_html_preserves_main_content_inside_header_named_wrapper():
    html = b"""
    <html>
      <head><title>BOC Green Loan</title></head>
      <body>
        <div class="navbar">Home | Loans | Rates</div>
        <div class="accessibility-toolbar"><p>Bigger Text</p><p>Invert Colors</p></div>
        <div class="main-content space-for-header">
          <div class="editor-content">
            <h4>To Purchase Solar Power Systems</h4>
            <p>For Commercial upto Rs. 100.0 Mn, 75% of total cost or loan amount, whichever is less.</p>
            <h4>Eligibility</h4>
            <p>Any individual resident in Sri Lanka and businesses duly registered in Sri Lanka, with a proven income/repayment capacity.</p>
          </div>
        </div>
        <div class="site-footer">Copyright BOC</div>
      </body>
    </html>
    """
    parsed = parse_html_bytes("ln_006_test", html)
    combined = "\n".join(p.text for p in parsed.pages)
    assert "Home | Loans | Rates" not in combined
    assert "Bigger Text" not in combined
    assert "Copyright BOC" not in combined
    assert "For Commercial upto Rs. 100.0 Mn" in combined
    assert "businesses duly registered in Sri Lanka" in combined
    assert any(p.section == "Eligibility" for p in parsed.pages)


def test_html_noise_only_raises_document_parse_error():
    noise_html = b"""
    <html>
      <head><title>Empty Portal</title></head>
      <body>
        <nav>Home | About</nav>
        <div><p>Bigger Text</p><p>Invert Colors</p><p>Highlight Links</p><p>Read Page</p></div>
        <footer>Footer</footer>
      </body>
    </html>
    """
    with pytest.raises(DocumentParseError, match="navigation/accessibility noise"):
        parse_html_bytes("noise_only", noise_html)


def test_html_excludes_related_product_teaser_cards():
    html = b"""
    <html>
      <head><title>BOC Sustainable Energy Loan</title></head>
      <body>
        <div class="main-content space-for-header">
          <section class="account-detail section-padding">
            <div class="editor-content">
              <h4>To Purchase Solar Power Systems</h4>
              <p>For Commercial upto Rs. 100.0 Mn, 75% of total cost or loan amount, whichever is less.</p>
              <h4>Eligibility</h4>
              <p>Any individual resident in Sri Lanka and businesses duly registered in Sri Lanka, with a proven income/repayment capacity.</p>
            </div>
          </section>
          <section class="related-accounts section-padding">
            <div class="related-accounts-slider swiper-container">
              <h4>Siriliya Saviya</h4>
              <p>Credit scheme to finance income generating projects for women</p>
              <h4>SME Energizer</h4>
              <p>Special Loan Scheme for Micro, Small and Medium Enterprises</p>
            </div>
          </section>
        </div>
      </body>
    </html>
    """
    parsed = parse_html_bytes("ln_006_clean", html)
    combined = "\n".join(p.text for p in parsed.pages)
    assert "For Commercial upto Rs. 100.0 Mn" in combined
    assert "businesses duly registered in Sri Lanka" in combined
    assert "Siriliya Saviya" not in combined
    assert "SME Energizer" not in combined
