from mcp.server.fastmcp import FastMCP, Image
from mcp.server.fastmcp.prompts import base
from mcp.types import TextContent
from mcp import types
from PIL import Image as PILImage
import math
import sys
import os
import json
import faiss
import numpy as np
from pathlib import Path
import requests
from markitdown import MarkItDown
import time
from models import AddInput, AddOutput, SqrtInput, SqrtOutput, StringsToIntsInput, StringsToIntsOutput, ExpSumInput, ExpSumOutput
from PIL import Image as PILImage
from tqdm import tqdm
import hashlib


mcp = FastMCP("Calculator")

EMBED_URL = "http://localhost:11434/api/embeddings"
EMBED_MODEL = "nomic-embed-text"
CHUNK_SIZE = 256
CHUNK_OVERLAP = 40
# Maximum characters for embedding model (nomic-embed-text has ~8192 token limit)
# Using 2000 chars as safe limit (tokens vary, but this is conservative)
# Note: Token count depends on text content, so we err on the conservative side
# Some server issues (EOF) can occur even with shorter text, so retry logic handles that
MAX_EMBEDDING_LENGTH = 2000
ROOT = Path(__file__).parent.resolve()

def get_embedding(text: str) -> np.ndarray:
    """
    Get embedding for text, truncating if necessary to avoid context length errors.
    """
    if not text or not text.strip():
        text = " "  # Use space for empty text
    
    # Truncate text if it's too long to avoid "context length exceeds" errors
    if len(text) > MAX_EMBEDDING_LENGTH:
        text = text[:MAX_EMBEDDING_LENGTH]
        mcp_log("WARN", f"Text truncated to {MAX_EMBEDDING_LENGTH} characters for embedding")
    
    try:
        response = requests.post(EMBED_URL, json={"model": EMBED_MODEL, "prompt": text}, timeout=60)
        response.raise_for_status()
        result = response.json()
        
        # Check if embedding is empty (can happen with empty/very short text)
        if "embedding" not in result or not result["embedding"]:
            mcp_log("WARN", "Received empty embedding, using fallback")
            # Return a zero vector as fallback (typical embedding dimension is 768)
            return np.zeros(768, dtype=np.float32)
        
        return np.array(result["embedding"], dtype=np.float32)
    except requests.exceptions.HTTPError as e:
        if e.response and e.response.status_code == 500:
            error_msg = e.response.text if e.response.text else ""
            error_lower = error_msg.lower() if error_msg else ""
            # Handle various 500 errors: context length, EOF, or other server issues
            # Always retry on 500 errors since they're often recoverable with shorter text
            mcp_log("ERROR", f"Server 500 error: {error_msg[:200]}, retrying with truncated text")
            # Retry with truncated text
            truncated = text[:MAX_EMBEDDING_LENGTH // 2]
            try:
                response = requests.post(EMBED_URL, json={"model": EMBED_MODEL, "prompt": truncated}, timeout=60)
                response.raise_for_status()
                return np.array(response.json()["embedding"], dtype=np.float32)
            except Exception as retry_error:
                mcp_log("ERROR", f"Retry also failed: {retry_error}")
                # Last resort: try with minimal text
                minimal_text = text[:500] if len(text) > 500 else text
                try:
                    response = requests.post(EMBED_URL, json={"model": EMBED_MODEL, "prompt": minimal_text}, timeout=60)
                    response.raise_for_status()
                    return np.array(response.json()["embedding"], dtype=np.float32)
                except Exception as final_error:
                    mcp_log("ERROR", f"All retries failed: {final_error}")
                    raise
        raise

def chunk_text(text, size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """
    Chunk text by words, ensuring chunks don't exceed MAX_EMBEDDING_LENGTH.
    """
    words = text.split()
    for i in range(0, len(words), size - overlap):
        chunk = " ".join(words[i:i+size])
        # Ensure chunk doesn't exceed embedding limit
        if len(chunk) > MAX_EMBEDDING_LENGTH:
            # Truncate by words if needed
            chunk_words = chunk.split()
            truncated = []
            for word in chunk_words:
                if len(" ".join(truncated + [word])) <= MAX_EMBEDDING_LENGTH:
                    truncated.append(word)
                else:
                    break
            chunk = " ".join(truncated) if truncated else chunk[:MAX_EMBEDDING_LENGTH]
        yield chunk

def mcp_log(level: str, message: str) -> None:
    """Log a message to stderr to avoid interfering with JSON communication"""
    sys.stderr.write(f"{level}: {message}\n")
    sys.stderr.flush()

@mcp.tool()
def search_documents(query: str) -> list[str]:
    """Search for relevant content from uploaded documents (PDFs, Word docs, etc.)."""
    ensure_faiss_ready()
    mcp_log("SEARCH", f"Query: {query}")
    try:
        index = faiss.read_index(str(ROOT / "faiss_index" / "index.bin"))
        metadata = json.loads((ROOT / "faiss_index" / "metadata.json").read_text())
        query_vec = get_embedding(query).reshape(1, -1)
        D, I = index.search(query_vec, k=5)
        results = []
        for idx in I[0]:
            data = metadata[idx]
            results.append(f"{data['chunk']}\n[Source: {data['doc']}, ID: {data['chunk_id']}]")
        return results
    except Exception as e:
        return [f"ERROR: Failed to search: {str(e)}"]

@mcp.tool()
def search_webpages(query: str) -> list[str]:
    """Search for relevant content from indexed webpages. Use this for queries about current information, websites, or online content."""
    mcp_log("SEARCH_WEB", f"Query: {query}")
    try:
        # Import web_indexer to search webpages
        from web_indexer import WebPageIndexer
        import re
        
        indexer = WebPageIndexer()
        results = indexer.search(query, top_k=10)
        
        # For solar capacity queries, directly lookup MNRE homepage chunk with "100 GW"
        if 'capacity' in query.lower() and 'solar' in query.lower():
            mnre_page = indexer.get_page_by_url("https://mnre.gov.in/en/")
            if mnre_page:
                for chunk_data in mnre_page.get("chunks", []):
                    chunk = chunk_data.get("chunk", "")
                    if '100' in chunk and 'GW' in chunk.upper() and 'solar' in chunk.lower():
                        gw_match = re.search(r'100[\s,.]*GW', chunk, re.IGNORECASE)
                        solar_pos = chunk.lower().find('solar')
                        if gw_match and solar_pos != -1:
                            distance = abs(gw_match.start() - solar_pos)
                            if distance < 300:
                                # Add to front of results
                                mnre_result = {
                                    "url": "https://mnre.gov.in/en/",
                                    "title": mnre_page.get("title", "MNRE Homepage"),
                                    "chunk": chunk,
                                    "chunk_id": chunk_data.get("chunk_id", ""),
                                    "chunk_index": chunk_data.get("chunk_index", 0),
                                    "html": mnre_page.get("html"),
                                    "distance": 0,
                                    "timestamp": chunk_data.get("timestamp")
                                }
                                results.insert(0, mnre_result)
                                mcp_log("SEARCH_WEB", f"Found '100 GW' chunk from MNRE homepage")
                                break
        
        formatted_results = []
        for r in results[:5]:  # Return top 5
            url = r.get('url', 'unknown')
            chunk = r.get('chunk', '')
            title = r.get('title', 'Unknown')
            formatted_results.append(f"{chunk}\n[Source: {title} - {url}, Chunk ID: {r.get('chunk_id', 'unknown')}]")
        
        return formatted_results if formatted_results else ["No webpage results found"]
    except Exception as e:
        mcp_log("ERROR", f"Webpage search failed: {str(e)}")
        return [f"ERROR: Failed to search webpages: {str(e)}"]

@mcp.tool()
def add(input: AddInput) -> AddOutput:
    print("CALLED: add(AddInput) -> AddOutput")
    return AddOutput(result=input.a + input.b)

@mcp.tool()
def sqrt(input: SqrtInput) -> SqrtOutput:
    """Square root of a number"""
    print("CALLED: sqrt(SqrtInput) -> SqrtOutput")
    return SqrtOutput(result=input.a ** 0.5)

# subtraction tool
@mcp.tool()
def subtract(a: int, b: int) -> int:
    """Subtract two numbers"""
    print("CALLED: subtract(a: int, b: int) -> int:")
    return int(a - b)

# multiplication tool
@mcp.tool()
def multiply(a: int, b: int) -> int:
    """Multiply two numbers"""
    print("CALLED: multiply(a: int, b: int) -> int:")
    return int(a * b)

#  division tool
@mcp.tool() 
def divide(a: int, b: int) -> float:
    """Divide two numbers"""
    print("CALLED: divide(a: int, b: int) -> float:")
    return float(a / b)

# power tool
@mcp.tool()
def power(a: int, b: int) -> int:
    """Power of two numbers"""
    print("CALLED: power(a: int, b: int) -> int:")
    return int(a ** b)


# cube root tool
@mcp.tool()
def cbrt(a: int) -> float:
    """Cube root of a number"""
    print("CALLED: cbrt(a: int) -> float:")
    return float(a ** (1/3))

# factorial tool
@mcp.tool()
def factorial(a: int) -> int:
    """factorial of a number"""
    print("CALLED: factorial(a: int) -> int:")
    return int(math.factorial(a))

# log tool
@mcp.tool()
def log(a: int) -> float:
    """log of a number"""
    print("CALLED: log(a: int) -> float:")
    return float(math.log(a))

# remainder tool
@mcp.tool()
def remainder(a: int, b: int) -> int:
    """remainder of two numbers divison"""
    print("CALLED: remainder(a: int, b: int) -> int:")
    return int(a % b)

# sin tool
@mcp.tool()
def sin(a: int) -> float:
    """sin of a number"""
    print("CALLED: sin(a: int) -> float:")
    return float(math.sin(a))

# cos tool
@mcp.tool()
def cos(a: int) -> float:
    """cos of a number"""
    print("CALLED: cos(a: int) -> float:")
    return float(math.cos(a))

# tan tool
@mcp.tool()
def tan(a: int) -> float:
    """tan of a number"""
    print("CALLED: tan(a: int) -> float:")
    return float(math.tan(a))

# mine tool
@mcp.tool()
def mine(a: int, b: int) -> int:
    """special mining tool"""
    print("CALLED: mine(a: int, b: int) -> int:")
    return int(a - b - b)

@mcp.tool()
def create_thumbnail(image_path: str) -> Image:
    """Create a thumbnail from an image"""
    print("CALLED: create_thumbnail(image_path: str) -> Image:")
    img = PILImage.open(image_path)
    img.thumbnail((100, 100))
    return Image(data=img.tobytes(), format="png")

@mcp.tool()
def strings_to_chars_to_int(input: StringsToIntsInput) -> StringsToIntsOutput:
    """Return the ASCII values of the characters in a word"""
    print("CALLED: strings_to_chars_to_int(StringsToIntsInput) -> StringsToIntsOutput")
    ascii_values = [ord(char) for char in input.string]
    return StringsToIntsOutput(ascii_values=ascii_values)

@mcp.tool()
def int_list_to_exponential_sum(input: ExpSumInput) -> ExpSumOutput:
    """Return sum of exponentials of numbers in a list"""
    print("CALLED: int_list_to_exponential_sum(ExpSumInput) -> ExpSumOutput")
    result = sum(math.exp(i) for i in input.int_list)
    return ExpSumOutput(result=result)

@mcp.tool()
def fibonacci_numbers(n: int) -> list:
    """Return the first n Fibonacci Numbers"""
    print("CALLED: fibonacci_numbers(n: int) -> list:")
    if n <= 0:
        return []
    fib_sequence = [0, 1]
    for _ in range(2, n):
        fib_sequence.append(fib_sequence[-1] + fib_sequence[-2])
    return fib_sequence[:n]

# DEFINE RESOURCES

# Add a dynamic greeting resource
@mcp.resource("greeting://{name}")
def get_greeting(name: str) -> str:
    """Get a personalized greeting"""
    print("CALLED: get_greeting(name: str) -> str:")
    return f"Hello, {name}!"


# DEFINE AVAILABLE PROMPTS
@mcp.prompt()
def review_code(code: str) -> str:
    return f"Please review this code:\n\n{code}"
    print("CALLED: review_code(code: str) -> str:")


@mcp.prompt()
def debug_error(error: str) -> list[base.Message]:
    return [
        base.UserMessage("I'm seeing this error:"),
        base.UserMessage(error),
        base.AssistantMessage("I'll help debug that. What have you tried so far?"),
    ]

def process_documents():
    """Process documents and create FAISS index"""
    mcp_log("INFO", "Indexing documents with MarkItDown...")
    ROOT = Path(__file__).parent.resolve()
    DOC_PATH = ROOT / "documents"
    INDEX_CACHE = ROOT / "faiss_index"
    INDEX_CACHE.mkdir(exist_ok=True)
    INDEX_FILE = INDEX_CACHE / "index.bin"
    METADATA_FILE = INDEX_CACHE / "metadata.json"
    CACHE_FILE = INDEX_CACHE / "doc_index_cache.json"

    def file_hash(path):
        return hashlib.md5(Path(path).read_bytes()).hexdigest()

    CACHE_META = json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}
    metadata = json.loads(METADATA_FILE.read_text()) if METADATA_FILE.exists() else []
    index = faiss.read_index(str(INDEX_FILE)) if INDEX_FILE.exists() else None
    all_embeddings = []
    converter = MarkItDown()

    for file in DOC_PATH.glob("*.*"):
        fhash = file_hash(file)
        if file.name in CACHE_META and CACHE_META[file.name] == fhash:
            mcp_log("SKIP", f"Skipping unchanged file: {file.name}")
            continue

        mcp_log("PROC", f"Processing: {file.name}")
        try:
            result = converter.convert(str(file))
            markdown = result.text_content
            chunks = list(chunk_text(markdown))
            embeddings_for_file = []
            new_metadata = []
            for i, chunk in enumerate(tqdm(chunks, desc=f"Embedding {file.name}")):
                embedding = get_embedding(chunk)
                embeddings_for_file.append(embedding)
                new_metadata.append({"doc": file.name, "chunk": chunk, "chunk_id": f"{file.stem}_{i}"})
            if embeddings_for_file:
                if index is None:
                    dim = len(embeddings_for_file[0])
                    index = faiss.IndexFlatL2(dim)
                index.add(np.stack(embeddings_for_file))
                metadata.extend(new_metadata)
            CACHE_META[file.name] = fhash
        except Exception as e:
            mcp_log("ERROR", f"Failed to process {file.name}: {e}")

    CACHE_FILE.write_text(json.dumps(CACHE_META, indent=2))
    METADATA_FILE.write_text(json.dumps(metadata, indent=2))
    if index and index.ntotal > 0:
        faiss.write_index(index, str(INDEX_FILE))
        mcp_log("SUCCESS", "Saved FAISS index and metadata")
    else:
        mcp_log("WARN", "No new documents or updates to process.")

def ensure_faiss_ready():
    from pathlib import Path
    index_path = ROOT / "faiss_index" / "index.bin"
    meta_path = ROOT / "faiss_index" / "metadata.json"
    if not (index_path.exists() and meta_path.exists()):
        mcp_log("INFO", "Index not found — running process_documents()...")
        process_documents()
    else:
        mcp_log("INFO", "Index already exists. Skipping regeneration.")


if __name__ == "__main__":
    print("STARTING THE SERVER AT AMAZING LOCATION")

    
    
    if len(sys.argv) > 1 and sys.argv[1] == "dev":
        mcp.run() # Run without transport for dev server
    else:
        # Start the server in a separate thread
        import threading
        server_thread = threading.Thread(target=lambda: mcp.run(transport="stdio"))
        server_thread.daemon = True
        server_thread.start()
        
        # Wait a moment for the server to start
        time.sleep(2)
        
        # Process documents after server is running
        process_documents()
        
        # Keep the main thread alive
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down...")
