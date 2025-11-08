"""
Script to manually index demo websites for the RAG web application.
"""
import requests
from bs4 import BeautifulSoup
from web_indexer import WebPageIndexer
import sys

indexer = WebPageIndexer()

def fetch_and_index(url, title=None):
    """Fetch a webpage and index it."""
    try:
        print(f"\n[Fetching] {url}")
        response = requests.get(url, timeout=30, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "header", "footer"]):
            script.decompose()
        
        # Get title
        if not title:
            title_tag = soup.find('title')
            title = title_tag.get_text() if title_tag else url
        
        # Get text content
        text_content = soup.get_text()
        text_content = ' '.join(text_content.split())
        
        # Get HTML for highlighting
        html_content = response.text
        
        print(f"[Indexing] {title}")
        success = indexer.index_webpage(url, title, text_content, html_content)
        
        if success:
            print(f"[✓] Successfully indexed: {url}")
        else:
            print(f"[!] Skipped (already indexed or no content): {url}")
        
        return success
        
    except Exception as e:
        print(f"[✗] Error indexing {url}: {e}")
        return False

def main():
    """Index demo websites."""
    
    # Demo websites based on the example queries
    demo_sites = [
        {
            "url": "https://www.sebi.gov.in/",
            "title": "SEBI - Securities and Exchange Board of India",
            "description": "For queries about Indian companies, financial transactions"
        },
        {
            "url": "https://www.moneycontrol.com/news/",
            "title": "Moneycontrol News",
            "description": "For financial news and company information"
        },
        {
            "url": "https://www.bseindia.com/",
            "title": "BSE India",
            "description": "For stock exchange and company filings"
        }
    ]
    
    print("=" * 60)
    print("RAG Web Application - Demo Website Indexer")
    print("=" * 60)
    print("\nThis script will index the following websites:")
    for i, site in enumerate(demo_sites, 1):
        print(f"\n{i}. {site['title']}")
        print(f"   URL: {site['url']}")
        print(f"   Purpose: {site['description']}")
    
    print("\n" + "=" * 60)
    print("Starting indexing...")
    print("=" * 60)
    
    success_count = 0
    for site in demo_sites:
        if fetch_and_index(site['url'], site['title']):
            success_count += 1
    
    print("\n" + "=" * 60)
    print(f"Indexing complete: {success_count}/{len(demo_sites)} websites indexed")
    print("=" * 60)
    
    # Show stats
    total_pages = len(set(m["url"] for m in indexer.metadata))
    total_chunks = len(indexer.metadata)
    print(f"\nTotal indexed pages: {total_pages}")
    print(f"Total chunks: {total_chunks}")

if __name__ == "__main__":
    # Check if BeautifulSoup4 and requests are available
    try:
        import bs4
    except ImportError:
        print("Error: beautifulsoup4 is required. Install with: pip install beautifulsoup4")
        sys.exit(1)
    
    main()

