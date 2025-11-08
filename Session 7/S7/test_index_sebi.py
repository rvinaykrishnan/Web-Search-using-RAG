"""
Test script to manually index SEBI website
"""
import requests
from bs4 import BeautifulSoup
from web_indexer import WebPageIndexer

def test_index_sebi():
    """Test indexing SEBI website."""
    print("=" * 60)
    print("Testing SEBI Website Indexing")
    print("=" * 60)
    
    url = "https://www.sebi.gov.in/"
    
    try:
        print(f"\n1. Fetching {url}...")
        response = requests.get(url, timeout=30, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        response.raise_for_status()
        print(f"   ✓ Status: {response.status_code}")
        
        print("\n2. Parsing HTML...")
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "header", "footer"]):
            script.decompose()
        
        title = soup.find('title')
        title_text = title.get_text() if title else "SEBI - Securities and Exchange Board of India"
        print(f"   ✓ Title: {title_text[:50]}...")
        
        # Get text content
        text_content = soup.get_text()
        text_content = ' '.join(text_content.split())
        
        print(f"   ✓ Content length: {len(text_content)} characters")
        
        if len(text_content) < 100:
            print("   ⚠️  Warning: Content is very short!")
            return False
        
        print("\n3. Testing indexing...")
        indexer = WebPageIndexer()
        
        success = indexer.index_webpage(
            url=url,
            title=title_text,
            content=text_content,
            html=response.text
        )
        
        if success:
            print(f"\n✅ Successfully indexed {url}")
            
            # Check stats
            total_pages = len(set(m["url"] for m in indexer.metadata))
            total_chunks = len(indexer.metadata)
            print(f"\n📊 Index Stats:")
            print(f"   Total pages: {total_pages}")
            print(f"   Total chunks: {total_chunks}")
            
            return True
        else:
            print(f"\n⚠️  Indexing returned False (may have been skipped)")
            return False
            
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    test_index_sebi()

