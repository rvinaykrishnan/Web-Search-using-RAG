#!/usr/bin/env python3
"""
Validate and fix demo queries by checking indexed content and creating new queries if needed.
"""
import json
from pathlib import Path
import re
from web_indexer import WebPageIndexer

def find_valid_chunks(query_keywords, number_pattern, min_value=0, max_value=1000000):
    """Find chunks matching query criteria."""
    web_meta_path = Path("web_index/web_metadata.json")
    if not web_meta_path.exists():
        return []
    
    with open(web_meta_path) as f:
        metadata = json.load(f)
    
    valid_chunks = []
    for item in metadata:
        chunk = item.get('chunk', '')
        chunk_lower = chunk.lower()
        url = item.get('url', '')
        
        # Skip 404 pages
        if '404' in chunk_lower or 'not exist' in chunk_lower or 'not found' in chunk_lower:
            continue
        
        # Check if chunk matches keywords
        if not all(kw in chunk_lower for kw in query_keywords):
            continue
        
        # Find matching number pattern
        match = re.search(number_pattern, chunk, re.IGNORECASE)
        if match:
            value = match.group()
            # Extract numeric value
            num_match = re.search(r'(\d+)', value.replace(',', ''))
            if num_match:
                num = int(num_match.group())
                if min_value <= num <= max_value:
                    valid_chunks.append({
                        'value': value,
                        'url': url,
                        'title': item.get('title', 'Unknown')[:60],
                        'chunk_preview': chunk[:300]
                    })
    
    return valid_chunks

def validate_queries():
    """Validate all demo queries."""
    print("=" * 70)
    print("📊 VALIDATING DEMO QUERIES")
    print("=" * 70)
    
    queries = [
        {
            'query': "What is India's current solar energy installed capacity?",
            'keywords': ['solar', 'installed', 'capacity'],
            'pattern': r'(\d+[\d,.]*\s*[GM]W)',
            'min': 10,
            'max': 1000000,
            'description': 'Solar capacity in GW/MW'
        },
        {
            'query': "What percentage of India's total electricity generation comes from renewable energy?",
            'keywords': ['renewable', 'generation', 'electricity'],
            'pattern': r'(\d+[\d,.]*\s*%)',
            'min': 0,
            'max': 100,
            'description': 'Renewable percentage'
        },
        {
            'query': "What is India's renewable energy target for 2030?",
            'keywords': ['2030', 'target', 'renewable'],
            'pattern': r'(\d+[\d,.]*\s*[GM]W)',
            'min': 100,
            'max': 1000000,
            'description': '2030 target in GW'
        }
    ]
    
    results = {}
    for q in queries:
        print(f"\n🔍 Validating: {q['query']}")
        print("-" * 70)
        chunks = find_valid_chunks(q['keywords'], q['pattern'], q['min'], q['max'])
        
        if chunks:
            # Check if URLs are valid (not 404)
            valid_urls = [c for c in chunks if '404' not in c['url'].lower()]
            if valid_urls:
                print(f"✅ Found {len(valid_urls)} valid chunks")
                print(f"   Best match: {valid_urls[0]['value']} from {valid_urls[0]['url'][:60]}...")
                results[q['query']] = {
                    'status': 'valid',
                    'chunks': len(valid_urls),
                    'best_value': valid_urls[0]['value'],
                    'best_url': valid_urls[0]['url']
                }
            else:
                print(f"❌ Found {len(chunks)} chunks but all have invalid URLs")
                results[q['query']] = {'status': 'invalid_urls', 'chunks': len(chunks)}
        else:
            print(f"❌ No valid chunks found")
            results[q['query']] = {'status': 'no_data', 'chunks': 0}
    
    return results

def create_new_queries():
    """Create new queries based on available indexed content."""
    print("\n" + "=" * 70)
    print("🔧 CREATING NEW VALIDATED QUERIES")
    print("=" * 70)
    
    web_meta_path = Path("web_index/web_metadata.json")
    if not web_meta_path.exists():
        print("❌ No web index found")
        return []
    
    with open(web_meta_path) as f:
        metadata = json.load(f)
    
    # Find all chunks with useful numbers and valid URLs
    useful_chunks = []
    for item in metadata:
        chunk = item.get('chunk', '')
        chunk_lower = chunk.lower()
        url = item.get('url', '')
        
        # Skip 404 pages
        if '404' in chunk_lower or 'not exist' in chunk_lower or 'not found' in chunk_lower:
            continue
        
        # Skip very short chunks
        if len(chunk) < 150:
            continue
        
        # Look for renewable energy related content with numbers
        if ('renewable' in chunk_lower or 'solar' in chunk_lower or 'wind' in chunk_lower):
            # Find numbers
            if re.search(r'\d+[\d,.]*\s*[GM]W|\d+[\d,.]*\s*%|\d+[\d,.]*\s*crore|\d+[\d,.]*\s*billion', chunk, re.IGNORECASE):
                useful_chunks.append({
                    'chunk': chunk,
                    'url': url,
                    'title': item.get('title', 'Unknown'),
                    'chunk_preview': chunk[:400]
                })
    
    print(f"\n✅ Found {len(useful_chunks)} useful chunks")
    
    # Create queries based on actual content
    new_queries = []
    
    # Try to find specific, answerable questions
    for chunk_data in useful_chunks[:20]:  # Check top 20
        chunk = chunk_data['chunk']
        chunk_lower = chunk.lower()
        
        # Pattern 1: Solar capacity
        solar_cap = re.search(r'(\d+[\d,.]*\s*[GM]W).*solar|solar.*(\d+[\d,.]*\s*[GM]W)', chunk, re.IGNORECASE)
        if solar_cap and chunk_data['url'] not in [q.get('url') for q in new_queries]:
            cap_value = solar_cap.group(1) or solar_cap.group(2)
            new_queries.append({
                'query': f"What is India's current solar energy installed capacity?",
                'expected_answer': cap_value,
                'url': chunk_data['url'],
                'title': chunk_data['title'],
                'chunk_preview': chunk_data['chunk_preview']
            })
            break
    
    # Pattern 2: Renewable percentage
    ren_pct = re.search(r'(\d+[\d,.]*\s*%).*renewable|renewable.*(\d+[\d,.]*\s*%)', chunk, re.IGNORECASE)
    if ren_pct and len(new_queries) < 3:
        pct_value = ren_pct.group(1) or ren_pct.group(2)
        new_queries.append({
            'query': f"What percentage of India's electricity comes from renewable energy?",
            'expected_answer': pct_value,
            'url': chunk_data['url'],
            'title': chunk_data['title'],
            'chunk_preview': chunk_data['chunk_preview']
        })
    
    # Pattern 3: Wind capacity or other specific metrics
    wind_cap = re.search(r'(\d+[\d,.]*\s*[GM]W).*wind|wind.*(\d+[\d,.]*\s*[GM]W)', chunk, re.IGNORECASE)
    if wind_cap and len(new_queries) < 3:
        cap_value = wind_cap.group(1) or wind_cap.group(2)
        new_queries.append({
            'query': f"What is India's current wind energy installed capacity?",
            'expected_answer': cap_value,
            'url': chunk_data['url'],
            'title': chunk_data['title'],
            'chunk_preview': chunk_data['chunk_preview']
        })
    
    return new_queries

if __name__ == '__main__':
    # Validate existing queries
    results = validate_queries()
    
    # Create new queries if needed
    print("\n" + "=" * 70)
    print("📝 SUMMARY")
    print("=" * 70)
    valid_count = sum(1 for r in results.values() if r.get('status') == 'valid')
    print(f"\n✅ {valid_count}/3 existing queries are valid")
    
    if valid_count < 3:
        print("\n🔧 Creating new queries...")
        new_queries = create_new_queries()
        if new_queries:
            print(f"\n✅ Created {len(new_queries)} new validated queries:")
            for i, q in enumerate(new_queries, 1):
                print(f"\n{i}. Query: {q['query']}")
                print(f"   Expected Answer: {q['expected_answer']}")
                print(f"   Source: {q['url']}")
                print(f"   Title: {q['title']}")

