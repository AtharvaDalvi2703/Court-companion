import fitz  # PyMuPDF
from pathlib import Path

def parse_pdf(file_path: str) -> str:
    """Extract text from a PDF using PyMuPDF. Returns plain text with page breaks marked as '\n\n--- Page N ---\n\n'. Raises FileNotFoundError or ValueError on failures."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {file_path}")
    
    extracted_text = []
    
    try:
        with fitz.open(str(path)) as doc:
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                text = page.get_text()
                extracted_text.append(f"\n\n--- Page {page_num + 1} ---\n\n")
                extracted_text.append(text)
    except Exception as e:
        raise ValueError(f"Failed to read PDF: {e}")
        
    full_text = "".join(extracted_text).strip()
    
    # If the file is just blank spaces or empty, treat as empty
    if not full_text or len(full_text.replace("\n", "").replace("-", "").replace("Page", "").replace(" ", "")) < 10:
        raise ValueError("PDF appears to be scanned or empty — OCR not supported in v1")
        
    return full_text
