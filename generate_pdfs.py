import os
from xhtml2pdf import pisa

def create_pdf(html_string, output_path):
    with open(output_path, "wb") as pdf_file:
        pisa.CreatePDF(src=html_string, dest=pdf_file)

def generate_pdfs():
    output_dir = "crpf_docs"
    os.makedirs(output_dir, exist_ok=True)

    print("Generating CRPF Tender Document...")
    create_pdf("""
    <html>
    <head><style>body { font-family: sans-serif; padding: 40px; }</style></head>
    <body>
        <h1>Tender Document: CRPF: Central Reserve Police Force — HQ Procurement Cell</h1>
        <h2>Reference: CRPF-HQ-2026-05</h2>
        <p>Procurement of Tactical Gear and Body Armor.</p>
        <hr>
        <h3>Eligibility Criteria:</h3>
        <p>1. The bidder must have an average annual turnover of at least 50 Crores over the last 3 years.</p>
        <p>2. The bidder must have a DPIIT certification.</p>
        <p>3. ISO 9001 certification is mandatory.</p>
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
        <p><strong>Financials:</strong> Our average annual turnover over the last 3 years is <strong>120 Crores</strong>.</p>
        <p><strong>Certifications:</strong> We are proud to be <strong>ISO 9001 Certified</strong>.</p>
        <p><strong>DPIIT:</strong> We do not hold a DPIIT certification.</p>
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
        <p><strong>Financials:</strong> Our average annual turnover over the last 3 years is <strong>15 Crores</strong>.</p>
        <p><strong>Certifications:</strong> We are <strong>ISO 9001 Certified</strong>.</p>
        <p><strong>DPIIT:</strong> We hold a valid DPIIT certification with number <strong>DPIIT-7890</strong>.</p>
    </body>
    </html>
    """, os.path.join(output_dir, "Defensys_Startups_Bid.pdf"))
    
    print(f"All PDFs generated successfully in '{os.path.abspath(output_dir)}'.")

if __name__ == "__main__":
    generate_pdfs()
