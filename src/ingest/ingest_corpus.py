import os
import sys
import re
import time
from pathlib import Path
import hashlib

# Add project root to sys.path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import DATA_DIR
from src.tools.parser import parse_pdf
from src.tools.rag import embed, get_or_create_collection

# Approximate token counting (1 token ~ 4 characters)
def count_tokens(text: str) -> int:
    return len(text) // 4

def chunk_text(text: str, max_tokens=600, overlap_tokens=80) -> list[str]:
    # Heuristic split on section boundaries
    lines = text.split('\n')
    chunks = []
    current_chunk_lines = []
    current_tokens = 0
    
    section_pattern = re.compile(r'^(Section|Sec\.|Article)\s+\d+', re.IGNORECASE)
    
    i = 0
    while i < len(lines):
        line = lines[i]
        line_tokens = count_tokens(line)
        
        # Split on section if chunk is decently sized
        is_section = section_pattern.match(line.strip())
        if is_section and current_tokens > 100:
            chunks.append("\n".join(current_chunk_lines))
            overlap_lines = []
            overlap_count = 0
            for ol in reversed(current_chunk_lines):
                overlap_count += count_tokens(ol)
                overlap_lines.insert(0, ol)
                if overlap_count >= overlap_tokens:
                    break
            current_chunk_lines = overlap_lines + [line]
            current_tokens = overlap_count + line_tokens
        else:
            current_chunk_lines.append(line)
            current_tokens += line_tokens
            
            if current_tokens >= max_tokens:
                chunks.append("\n".join(current_chunk_lines))
                overlap_lines = []
                overlap_count = 0
                for ol in reversed(current_chunk_lines):
                    overlap_count += count_tokens(ol)
                    overlap_lines.insert(0, ol)
                    if overlap_count >= overlap_tokens:
                        break
                current_chunk_lines = overlap_lines
                current_tokens = overlap_count
        i += 1
        
    if current_chunk_lines:
        chunks.append("\n".join(current_chunk_lines))
        
    return chunks

def extract_section(chunk_text: str) -> str | None:
    match = re.search(r'(Section\s+\d+[a-zA-Z]*|Sec\.\s*\d+[a-zA-Z]*|Article\s+\d+[a-zA-Z]*)', chunk_text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return None

def main():
    bare_acts_dir = DATA_DIR / "bare_acts"
    sc_judgments_dir = DATA_DIR / "sc_judgments"
    
    pdf_files = []
    if bare_acts_dir.exists():
        pdf_files.extend(list(bare_acts_dir.glob("*.pdf")))
    if sc_judgments_dir.exists():
        pdf_files.extend(list(sc_judgments_dir.glob("*.pdf")))
        
    if not pdf_files:
        print("No PDF files found in data/bare_acts or data/sc_judgments.")
        return
        
    collection = get_or_create_collection()
    
    total_docs = 0
    total_chunks = 0
    total_tokens = 0
    
    start_time = time.time()
    
    for pdf_path in pdf_files:
        print(f"Processing {pdf_path.name}...")
        try:
            text = parse_pdf(str(pdf_path))
        except Exception as e:
            print(f"  Skipping {pdf_path.name} due to error: {e}")
            continue
            
        chunks = chunk_text(text)
        total_docs += 1
        
        ids = []
        documents = []
        metadatas = []
        
        for idx, chunk in enumerate(chunks):
            chunk_id = hashlib.md5(f"{pdf_path.name}_{idx}".encode()).hexdigest()
            
            existing = collection.get(ids=[chunk_id])
            if existing and existing.get("ids") and existing["ids"]:
                total_chunks += 1
                total_tokens += count_tokens(chunk)
                continue
                
            ids.append(chunk_id)
            documents.append(chunk)
            section = extract_section(chunk)
            meta = {
                "source": pdf_path.name,
                "chunk_id": chunk_id
            }
            if section:
                meta["section"] = section
            metadatas.append(meta)
            
            total_chunks += 1
            total_tokens += count_tokens(chunk)
            
        if documents:
            print(f"  Embedding and inserting {len(documents)} new chunks for {pdf_path.name}...")
            # Batch embedding is handled in rag.py
            embeddings = embed(documents)
            collection.add(
                ids=ids,
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas
            )
        else:
            print(f"  All chunks for {pdf_path.name} already exist in DB.")
            
    end_time = time.time()
    print("\n--- Ingestion Complete ---")
    print(f"Total documents processed: {total_docs}")
    print(f"Total chunks in DB: {total_chunks}")
    print(f"Total approximate tokens: {total_tokens}")
    print(f"Total time: {end_time - start_time:.2f} seconds")

if __name__ == "__main__":
    main()
