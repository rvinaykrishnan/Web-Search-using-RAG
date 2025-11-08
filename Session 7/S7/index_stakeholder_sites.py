"""
Index only the websites required for the 6 stakeholder demo queries
"""
import requests
from bs4 import BeautifulSoup
from web_indexer import WebPageIndexer
import time

# URLs to index for the 6 stakeholder queries
STAKEHOLDER_URLS = {
    "MNRE": "https://mnre.gov.in/en/physical-progress/",
    "SECI": "https://www.seci.co.in/tenders",
    "IREDA": "https://www.ireda.in/project-financing",
    "CEA": "https://cea.nic.in/renewable-generation-report/",
    "NIWE": "https://niwe.res.in/",
    "Energy News 1": "https://www.mercomindia.com/",
    "Energy News 2": "https://energy.economictimes.indiatimes.com/"
}

def fetch_and_index_url(url, indexer):
    """Fetch a URL and index it."""
    print(f"\n{'='*80}")
    print(f"Indexing: {url}")
    print(f"{'='*80}")
    
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Extract title
        title = soup.title.string if soup.title else "Untitled"
        
        # Extract text content
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()
        
        # Get text
        text = soup.get_text()
        
        # Clean up text
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = ' '.join(chunk for chunk in chunks if chunk)
        
        if len(text) < 100:
            print(f"  ⚠️  Warning: Very little text extracted ({len(text)} chars)")
        
        # Index the webpage
        success = indexer.index_webpage(url, title, text, html=response.text)
        
        if success:
            print(f"  ✅ Successfully indexed: {title[:60]}...")
            print(f"     Text length: {len(text)} characters")
        else:
            print(f"  ⚠️  Already indexed or failed")
        
        return success
        
    except Exception as e:
        print(f"  ❌ Error indexing {url}: {e}")
        return False

def main():
    print("🚀 Indexing Stakeholder Demo Websites")
    print("=" * 80)
    
    indexer = WebPageIndexer()
    
    # Index each URL
    for name, url in STAKEHOLDER_URLS.items():
        fetch_and_index_url(url, indexer)
        time.sleep(2)  # Be nice to servers
    
    print("\n" + "=" * 80)
    print("✅ Indexing complete!")
    print("=" * 80)
    
    # Reload index to get stats
    indexer.reload_index()
    
    # Get stats
    with open('web_index/web_metadata.json', 'r') as f:
        metadata = json.load(f)
    
    print(f"\n📊 Index Statistics:")
    print(f"   Total chunks indexed: {len(metadata)}")
    print(f"   Unique URLs: {len(set(m.get('url') for m in metadata))}")

if __name__ == "__main__":
    import json
    main()

