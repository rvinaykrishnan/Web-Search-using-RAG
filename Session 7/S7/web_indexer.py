"""
Webpage Indexer - Automatically indexes webpages browsed by the user
"""
import json
import hashlib
import time
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
import faiss
import numpy as np
import requests
from markitdown import MarkItDown
from tqdm import tqdm

EMBED_URL = "http://localhost:11434/api/embeddings"
EMBED_MODEL = "nomic-embed-text"
MAX_EMBEDDING_LENGTH = 2000
CHUNK_SIZE = 256
CHUNK_OVERLAP = 40
ROOT = Path(__file__).parent.resolve()
WEB_INDEX_DIR = ROOT / "web_index"
WEB_INDEX_DIR.mkdir(exist_ok=True)
BLOCKED_DOMAINS = {'mercomindia.com', 'economictimes.indiatimes.com'}

def get_embedding(text: str) -> np.ndarray:
    """Get embedding for text, truncating if necessary."""
    if not text or not text.strip():
        text = " "
    
    if len(text) > MAX_EMBEDDING_LENGTH:
        text = text[:MAX_EMBEDDING_LENGTH]
    
    try:
        response = requests.post(EMBED_URL, json={"model": EMBED_MODEL, "prompt": text}, timeout=60)
        response.raise_for_status()
        result = response.json()
        
        if "embedding" not in result or not result["embedding"]:
            return np.zeros(768, dtype=np.float32)
        
        return np.array(result["embedding"], dtype=np.float32)
    except requests.exceptions.HTTPError as e:
        if e.response and e.response.status_code == 500:
            truncated = text[:MAX_EMBEDDING_LENGTH // 2]
            try:
                response = requests.post(EMBED_URL, json={"model": EMBED_MODEL, "prompt": truncated}, timeout=60)
                response.raise_for_status()
                return np.array(response.json()["embedding"], dtype=np.float32)
            except Exception:
                minimal_text = text[:500] if len(text) > 500 else text
                response = requests.post(EMBED_URL, json={"model": EMBED_MODEL, "prompt": minimal_text}, timeout=60)
                response.raise_for_status()
                return np.array(response.json()["embedding"], dtype=np.float32)
        raise

def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Chunk text by words, ensuring chunks don't exceed MAX_EMBEDDING_LENGTH."""
    words = text.split()
    chunks = []
    for i in range(0, len(words), size - overlap):
        chunk = " ".join(words[i:i+size])
        if len(chunk) > MAX_EMBEDDING_LENGTH:
            chunk_words = chunk.split()
            truncated = []
            for word in chunk_words:
                if len(" ".join(truncated + [word])) <= MAX_EMBEDDING_LENGTH:
                    truncated.append(word)
                else:
                    break
            chunk = " ".join(truncated) if truncated else chunk[:MAX_EMBEDDING_LENGTH]
        chunks.append(chunk)
    return chunks

class WebPageIndexer:
    def __init__(self):
        self.index_file = WEB_INDEX_DIR / "web_index.bin"
        self.metadata_file = WEB_INDEX_DIR / "web_metadata.json"
        self.cache_file = WEB_INDEX_DIR / "web_cache.json"
        self.index = None
        self.metadata = []
        self.cache = {}
        self._load_index()
    
    def _load_index(self):
        """Load existing index and metadata."""
        if self.index_file.exists() and self.index_file.stat().st_size > 0:
            try:
                self.index = faiss.read_index(str(self.index_file))
            except Exception as e:
                print(f"[Indexer] Warning: Could not load index: {e}")
                self.index = None
        else:
            self.index = None
        
        if self.metadata_file.exists() and self.metadata_file.stat().st_size > 0:
            try:
                self.metadata = json.loads(self.metadata_file.read_text())
            except json.JSONDecodeError:
                print(f"[Indexer] Warning: Metadata file is invalid, starting fresh")
                self.metadata = []
        else:
            self.metadata = []
        
        if self.cache_file.exists() and self.cache_file.stat().st_size > 0:
            try:
                self.cache = json.loads(self.cache_file.read_text())
            except json.JSONDecodeError:
                print(f"[Indexer] Warning: Cache file is invalid, starting fresh")
                self.cache = {}
        else:
            self.cache = {}
    
    def reload_index(self):
        """Reload index and metadata from disk."""
        self._load_index()
    
    def _save_index(self):
        """Save index and metadata to disk."""
        if self.index and self.index.ntotal > 0:
            faiss.write_index(self.index, str(self.index_file))
        self.metadata_file.write_text(json.dumps(self.metadata, indent=2))
        self.cache_file.write_text(json.dumps(self.cache, indent=2))
    
    def index_webpage(self, url: str, title: str, content: str, html: Optional[str] = None) -> bool:
        """
        Index a webpage.
        
        Args:
            url: The webpage URL
            title: Page title
            content: Text content of the page
            html: Optional HTML content for highlighting
        
        Returns:
            True if indexed successfully, False if skipped
        """
        # Check if already indexed with same content
        # Use URL as key (like doc_index_cache uses filename)
        content_hash = hashlib.md5(content.encode()).hexdigest()
        if url in self.cache and self.cache[url] == content_hash:
            print(f"[Indexer] Skipping {url} - already indexed")
            return False
        
        print(f"[Indexer] Indexing {url}")
        
        # Chunk the content
        chunks = chunk_text(content)
        
        if not chunks:
            print(f"[Indexer] No chunks generated for {url}")
            return False
        
        # Generate embeddings
        embeddings = []
        new_metadata = []
        
        for i, chunk in enumerate(tqdm(chunks, desc=f"Embedding {url[:50]}", leave=False)):
            try:
                embedding = get_embedding(chunk)
                embeddings.append(embedding)
                
                # Create chunk_id from URL (simple, readable format)
                chunk_id = f"{url.replace('https://', '').replace('http://', '').replace('/', '_')}_{i}"
                metadata_entry = {
                    "url": url,
                    "title": title,
                    "chunk": chunk,
                    "chunk_id": chunk_id,
                    "chunk_index": i,
                    "html": html if html else None,
                    "timestamp": datetime.now().isoformat()
                }
                new_metadata.append(metadata_entry)
            except Exception as e:
                print(f"[Indexer] Error embedding chunk {i} for {url}: {e}")
                continue
        
        if not embeddings:
            print(f"[Indexer] No embeddings generated for {url}")
            return False
        
        # Add to index
        if self.index is None:
            dim = len(embeddings[0])
            self.index = faiss.IndexFlatL2(dim)
        
        embeddings_array = np.stack(embeddings)
        self.index.add(embeddings_array)
        
        # Update metadata
        self.metadata.extend(new_metadata)
        
        # Update cache (use URL as key, like doc_index_cache uses filename)
        self.cache[url] = content_hash
        
        # Save
        self._save_index()
        
        print(f"[Indexer] Successfully indexed {url} - {len(chunks)} chunks")
        return True
    
    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Search indexed webpages.
        
        Args:
            query: Search query
            top_k: Number of results to return
        
        Returns:
            List of search results with metadata
        """
        if self.index is None or self.index.ntotal == 0:
            return []
        
        try:
            query_vec = get_embedding(query).reshape(1, -1)
            D, I = self.index.search(query_vec, top_k)
            
            results = []
            for idx in I[0]:
                if idx >= len(self.metadata):
                    continue
                
                data = self.metadata[idx]
                chunk = data.get("chunk", "")
                chunk_lower = chunk.lower()
                
                # Filter out 404 pages and error pages
                if ('404' in chunk_lower or 
                    'not exist' in chunk_lower or 
                    'not found' in chunk_lower or
                    'page not found' in chunk_lower or
                    'error' in chunk_lower and '404' in chunk_lower):
                    continue
                
                # Skip very short chunks (likely navigation/UI elements)
                if len(chunk.strip()) < 50:
                    continue
                
                url_value = data["url"]
                if any(blocked in url_value for blocked in BLOCKED_DOMAINS):
                    continue
                
                results.append({
                    "url": data["url"],
                    "title": data["title"],
                    "chunk": data["chunk"],
                    "chunk_id": data["chunk_id"],
                    "chunk_index": data.get("chunk_index", 0),
                    "html": data.get("html"),
                    "distance": float(D[0][len(results)]),
                    "timestamp": data.get("timestamp")
                })
            
            return results
        except Exception as e:
            print(f"[Indexer] Search error: {e}")
            return []
    
    def get_page_by_url(self, url: str) -> Optional[Dict]:
        """Get all chunks for a specific URL."""
        url_results = [m for m in self.metadata if m["url"] == url]
        if not url_results:
            return None
        
        return {
            "url": url,
            "title": url_results[0]["title"],
            "chunks": url_results,
            "html": url_results[0].get("html")
        }

