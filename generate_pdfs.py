import os
import re
from html import unescape


def create_pdf(html_string, output_path):
    text = _html_to_text(html_string)
    lines = _wrap_lines(text, width=92)
    _write_text_pdf(lines, output_path)


def _html_to_text(html_string):
    text = re.sub(r"<\s*br\s*/?>", "\n", html_string, flags=re.IGNORECASE)
    text = re.sub(r"</\s*(p|h1|h2|h3|li|hr)\s*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    lines = [unescape(line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def _wrap_lines(text, width):
    wrapped = []
    for raw_line in text.splitlines():
        words = raw_line.split()
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if len(candidate) > width and line:
                wrapped.append(line)
                line = word
            else:
                line = candidate
        if line:
            wrapped.append(line)
    return wrapped


def _pdf_escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _write_text_pdf(lines, output_path):
    page_height = 792
    y_start = 742
    line_height = 16
    lines_per_page = 42
    pages = [lines[index:index + lines_per_page] for index in range(0, len(lines), lines_per_page)] or [[]]

    objects = []
    pages_object_id = 2
    font_object_id = 3
    next_object_id = 4
    page_object_ids = []
    content_object_ids = []

    for page_lines in pages:
        page_id = next_object_id
        content_id = next_object_id + 1
        next_object_id += 2
        page_object_ids.append(page_id)
        content_object_ids.append(content_id)

        content = ["BT", "/F1 10 Tf", "50 742 Td", "14 TL"]
        for line in page_lines:
            content.append(f"({_pdf_escape(line)}) Tj")
            content.append("T*")
        content.append("ET")
        content_bytes = "\n".join(content).encode("latin-1", errors="replace")
        objects.append((content_id, b"<< /Length " + str(len(content_bytes)).encode() + b" >>\nstream\n" + content_bytes + b"\nendstream"))
        objects.append((page_id, f"<< /Type /Page /Parent {pages_object_id} 0 R /MediaBox [0 0 612 {page_height}] /Resources << /Font << /F1 {font_object_id} 0 R >> >> /Contents {content_id} 0 R >>".encode()))

    kids = " ".join(f"{page_id} 0 R" for page_id in page_object_ids)
    objects.extend(
        [
            (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
            (pages_object_id, f"<< /Type /Pages /Kids [{kids}] /Count {len(page_object_ids)} >>".encode()),
            (font_object_id, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
        ]
    )
    objects.sort(key=lambda item: item[0])

    with open(output_path, "wb") as pdf_file:
        pdf_file.write(b"%PDF-1.4\n")
        offsets = [0]
        for object_id, body in objects:
            offsets.append(pdf_file.tell())
            pdf_file.write(f"{object_id} 0 obj\n".encode())
            pdf_file.write(body)
            pdf_file.write(b"\nendobj\n")
        xref_offset = pdf_file.tell()
        pdf_file.write(f"xref\n0 {len(objects) + 1}\n".encode())
        pdf_file.write(b"0000000000 65535 f \n")
        for offset in offsets[1:]:
            pdf_file.write(f"{offset:010d} 00000 n \n".encode())
        pdf_file.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF".encode())


def generate_pdfs():
    output_dir = "crpf_docs"
    os.makedirs(output_dir, exist_ok=True)

    print("Generating CRPF Tender Document...")
    create_pdf("""
    <html>
    <head><style>body { font-family: sans-serif; padding: 40px; }</style></head>
    <body>
        <h1>Tender Document: CRPF: Central Reserve Police Force - HQ Procurement Cell</h1>
        <h2>Reference: CRPF-HQ-2026-05</h2>
        <p>Procurement of Tactical Gear and Body Armor.</p>
        <hr>
        <h3>Eligibility Criteria:</h3>
        <p>1. The bidder must have an average annual turnover of at least 50 Crores over the last 3 years.</p>
        <p>2. The bidder must have a DPIIT certification.</p>
        <p>3. ISO 9001 certification is mandatory.</p>
        <p>4. The bidder must have supplied tactical protective equipment to at least 3 government or PSU clients.</p>
        <p>5. Delivery capability must cover all designated CRPF sector stores within 90 days of award.</p>
        <p>6. Blacklisting declaration for the last 5 years is mandatory.</p>
        <h3>Documents Required:</h3>
        <p>Audited financial statements, ISO certificates, client completion certificates, DPIIT certificate if claimed,
        undertaking for delivery schedule, and self-declaration regarding blacklisting.</p>
    </body>
    </html>
    """, os.path.join(output_dir, "CRPF_Tender_Document.pdf"))

    print("Generating Bidder 1 Document (Tata Advanced Systems)...")
    create_pdf("""
    <html>
    <head><style>body { font-family: sans-serif; padding: 40px; }</style></head>
    <body>
        <h1>Bidder Proposal: Tata Advanced Systems</h1>
        <h2>Tender Ref: CRPF-HQ-2026-05</h2>
        <hr>
        <h3>Company Details</h3>
        <p>Organization Type: GENERAL</p>
        <p><strong>Financials:</strong> Average annual turnover over the last 3 years is <strong>120 Crores</strong>.</p>
        <p><strong>Certifications:</strong> ISO 9001 certification is valid.</p>
        <p><strong>DPIIT:</strong> We do not hold a DPIIT certification.</p>
        <p><strong>Experience:</strong> Supplied tactical protective equipment to 8 government and PSU clients.</p>
        <p><strong>Delivery:</strong> Delivery to all CRPF sector stores can be completed within 75 days.</p>
        <p><strong>Blacklisting:</strong> The company has not been blacklisted in the last 5 years.</p>
    </body>
    </html>
    """, os.path.join(output_dir, "Tata_Advanced_Systems_Bid.pdf"))

    print("Generating Bidder 2 Document (Defensys Startups)...")
    create_pdf("""
    <html>
    <head><style>body { font-family: sans-serif; padding: 40px; }</style></head>
    <body>
        <h1>Bidder Proposal: Defensys Startups</h1>
        <h2>Tender Ref: CRPF-HQ-2026-05</h2>
        <hr>
        <h3>Company Details</h3>
        <p>Organization Type: STARTUP</p>
        <p><strong>Financials:</strong> Average annual turnover over the last 3 years is <strong>15 Crores</strong>.</p>
        <p><strong>Certifications:</strong> ISO 9001 certification is valid.</p>
        <p><strong>DPIIT:</strong> Valid DPIIT certification number <strong>DPIIT-7890</strong>.</p>
        <p><strong>Experience:</strong> Supplied tactical gear to 2 government clients and 1 private security integrator.</p>
        <p><strong>Delivery:</strong> Delivery can be completed within 105 days due to outsourced plate fabrication.</p>
        <p><strong>Blacklisting:</strong> No blacklisting declaration has been attached.</p>
    </body>
    </html>
    """, os.path.join(output_dir, "Defensys_Startups_Bid.pdf"))

    print("Generating Bidder 3 Document (Bharat Armour Systems)...")
    create_pdf("""
    <html>
    <head><style>body { font-family: sans-serif; padding: 40px; }</style></head>
    <body>
        <h1>Bidder Proposal: Bharat Armour Systems LLP</h1>
        <h2>Tender Ref: CRPF-HQ-2026-05</h2>
        <hr>
        <h3>Company Details</h3>
        <p>Organization Type: MSE</p>
        <p><strong>Financials:</strong> Average annual turnover over the last 3 years is <strong>68 Crores</strong>.</p>
        <p><strong>Certifications:</strong> ISO 9001 certification is valid until March 2028.</p>
        <p><strong>DPIIT:</strong> DPIIT certificate is not claimed; MSE registration is submitted separately.</p>
        <p><strong>Experience:</strong> Completed supplies for 4 state police organizations and 2 PSU security divisions.</p>
        <p><strong>Delivery:</strong> Delivery to CRPF sector stores can be completed within 88 days.</p>
        <p><strong>Blacklisting:</strong> No blacklisting or debarment in the last 5 years.</p>
    </body>
    </html>
    """, os.path.join(output_dir, "Bharat_Armour_Systems_Bid.pdf"))

    print(f"All PDFs generated successfully in '{os.path.abspath(output_dir)}'.")


if __name__ == "__main__":
    generate_pdfs()
