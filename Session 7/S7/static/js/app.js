// RAG Web Search Application

let currentAnswer = '';
let currentSource = null;

// Load stats on page load
document.addEventListener('DOMContentLoaded', () => {
    loadStats();
    
    // Search on Enter key
    document.getElementById('queryInput').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            search();
        }
    });
    
    // Search button click
    document.getElementById('searchBtn').addEventListener('click', search);
});

async function loadStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();
        document.getElementById('stats').innerHTML = `
            <strong>${data.total_pages}</strong> pages indexed | 
            <strong>${data.total_chunks}</strong> chunks
        `;
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

async function search() {
    const query = document.getElementById('queryInput').value.trim();
    
    if (!query) {
        alert('Please enter a query');
        return;
    }
    
    // Hide previous results/errors
    document.getElementById('resultsSection').style.display = 'none';
    document.getElementById('errorSection').style.display = 'none';
    document.getElementById('loading').style.display = 'block';
    
    try {
        const response = await fetch('/api/search', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ query })
        });
        
        const data = await response.json();
        
        document.getElementById('loading').style.display = 'none';
        
        if (response.ok) {
            displayResults(data);
        } else {
            displayError(data.error || 'Unknown error occurred');
        }
    } catch (error) {
        document.getElementById('loading').style.display = 'none';
        displayError(error.message);
    }
}

function displayResults(data) {
    currentAnswer = data.answer;
    currentSource = data.best_source;
    
    // Display answer
    document.getElementById('answerText').textContent = data.answer;
    
    // Set source link
    const sourceLink = document.getElementById('sourceLink');
    sourceLink.href = data.best_source.url;
    sourceLink.textContent = `${data.best_source.title} →`;
    
    // Add click handler to open with highlighting (webpages only)
    sourceLink.onclick = (e) => {
        e.preventDefault();
        openSourceWithHighlight(data.best_source.url, data.answer);
    };
    
    // Display sources
    const sourcesList = document.getElementById('sourcesList');
    sourcesList.innerHTML = '';
    
    data.sources.forEach((source, index) => {
        const sourceItem = document.createElement('div');
        sourceItem.className = 'source-item';
        sourceItem.innerHTML = `
            <h4>${source.title}</h4>
            <a href="${source.url}" target="_blank">${source.url}</a>
            <div class="chunk">${truncateText(source.chunk, 200)}</div>
        `;
        
        // Add click handler
        const link = sourceItem.querySelector('a');
        link.onclick = (e) => {
            e.preventDefault();
            openSourceWithHighlight(source.url, data.answer);
        };
        
        sourcesList.appendChild(sourceItem);
    });
    
    document.getElementById('resultsSection').style.display = 'block';
}

function displayError(error) {
    document.getElementById('errorText').textContent = error;
    document.getElementById('errorSection').style.display = 'block';
}

function truncateText(text, maxLength) {
    if (text.length <= maxLength) return text;
    return text.substring(0, maxLength) + '...';
}

async function openSourceWithHighlight(url, answerText) {
    try {
        console.log('[Highlight] Opening source:', url);
        console.log('[Highlight] Answer to highlight:', answerText);
        
        // Check if it's a PDF - PDFs can't be highlighted, just open them
        if (url.toLowerCase().endsWith('.pdf') || url.includes('.pdf')) {
            console.log('[Highlight] PDF detected - opening directly');
            window.open(url, '_blank');
            return;
        }
        
        // Use proxy endpoint to enable highlighting (same-origin)
        const cleanAnswer = encodeURIComponent(answerText.trim());
        const proxyUrl = `/api/proxy?url=${encodeURIComponent(url)}&answer=${cleanAnswer}`;
        
        console.log('[Highlight] Using proxy URL:', proxyUrl);
        
        // Open proxy URL in new window (same origin, so highlighting will work!)
        const newWindow = window.open(proxyUrl, '_blank');
        
        if (!newWindow) {
            console.error('[Highlight] Popup blocked');
            // Fallback: open direct URL
            window.open(url, '_blank');
            return;
        }
        
        console.log('[Highlight] ✅ Opened proxy page - highlighting will work automatically!');
        
    } catch (error) {
        console.error('[Highlight] Error opening source:', error);
        // Fallback: open direct URL
        window.open(url, '_blank');
    }
}

// REMOVED: highlightAnswerOnly - too complex, cross-origin issues
// Using simpler approach in openSourceWithHighlight

async function highlightAnswerOnly_DEPRECATED(win, answerText) {
    try {
        const doc = win.document;
        const body = doc.body;
        
        if (!body) {
            console.log('[Highlight] Body not ready');
            return;
        }
        
        console.log('[Highlight] Searching for:', answerText);
        
        // Clean the answer text - extract just the number and unit
        // e.g., "100 GW" from "100 GW" or "100GW"
        const cleanAnswer = answerText.trim();
        
        // Create flexible patterns to match the answer
        // Match "100 GW", "100GW", "100 GW", etc.
        const patterns = [
            cleanAnswer.replace(/\s+/g, '\\s*'), // Exact match with flexible spaces
            cleanAnswer.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), // Escaped exact match
            cleanAnswer.replace(/\s/g, ''), // No spaces version
        ];
        
        let found = false;
        
        // For percentage queries, try to scroll to the answer text directly FIRST
        if (answerText.includes('%') && doc.location && doc.location.href.includes('mnre.gov.in')) {
            try {
                console.log('[Highlight] Searching for answer text directly to scroll...');
                
                // FIRST: Try to find and scroll to element containing "51.13%" immediately
                const searchNumber = answerText.match(/\d+[\d,.]*/)?.[0] || '51.13';
                const allElements = Array.from(doc.querySelectorAll('*'));
                
                // Find element containing the exact number
                let answerElement = allElements.find(el => {
                    const text = el.textContent || '';
                    return text.includes(searchNumber) && text.includes('%');
                });
                
                if (answerElement) {
                    console.log('[Highlight] ✅ Found element with answer text, scrolling NOW');
                    // Try multiple scroll methods
                    try {
                        answerElement.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' });
                    } catch (e) {
                        try {
                            const rect = answerElement.getBoundingClientRect();
                            const scrollY = rect.top + win.pageYOffset - (win.innerHeight / 2);
                            win.scrollTo({ top: Math.max(0, scrollY), behavior: 'smooth' });
                        } catch (e2) {
                            // Try with document
                            const rect = answerElement.getBoundingClientRect();
                            doc.documentElement.scrollTop = rect.top + doc.documentElement.scrollTop - (win.innerHeight / 2);
                        }
                    }
                    await new Promise(resolve => setTimeout(resolve, 1500));
                }
                
                // SECOND: Try to find ACHIEVEMENTS heading
                const allHeadings = Array.from(doc.querySelectorAll('h1, h2, h3, h4, h5, h6'));
                const achievementsHeading = allHeadings.find(el => {
                    const text = el.textContent || '';
                    return text.toLowerCase().includes('achievement');
                });
                
                if (achievementsHeading && !answerElement) {
                    console.log('[Highlight] Found ACHIEVEMENTS heading, scrolling to it');
                    achievementsHeading.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    await new Promise(resolve => setTimeout(resolve, 1000));
                }
            } catch (e) {
                console.log('[Highlight] Could not scroll:', e);
            }
        }
        
        // Try each pattern
        for (const patternStr of patterns) {
            try {
                const answerPattern = new RegExp(patternStr, 'gi');
                
                // Find all text nodes
                const walker = doc.createTreeWalker(
                    body,
                    NodeFilter.SHOW_TEXT,
                    null,
                    false
                );
                
                const textNodes = [];
                let node;
                while (node = walker.nextNode()) {
                    textNodes.push(node);
                }
                
                console.log(`[Highlight] Searching ${textNodes.length} text nodes with pattern: ${patternStr}`);
                
                // Find and highlight the answer text
                for (const textNode of textNodes) {
                    const text = textNode.textContent;
                    const match = text.match(answerPattern);
                    
                    if (match) {
                        const parent = textNode.parentNode;
                        if (parent && parent.tagName !== 'SCRIPT' && parent.tagName !== 'STYLE') {
                            // Find the match position
                            const matchIndex = text.search(answerPattern);
                            const beforeText = text.substring(0, matchIndex);
                            const matchText = text.substring(matchIndex, matchIndex + match[0].length);
                            const afterText = text.substring(matchIndex + match[0].length);
                            
                            console.log(`[Highlight] Found match: "${matchText}" at index ${matchIndex}`);
                            console.log(`[Highlight] Parent element: ${parent.tagName}`, parent);
                            
                            // Create new nodes
                            if (beforeText) {
                                parent.insertBefore(doc.createTextNode(beforeText), textNode);
                            }
                            
                            // Create highlight element
                            const highlight = doc.createElement('mark');
                            highlight.style.backgroundColor = '#ffff00';
                            highlight.style.fontWeight = 'bold';
                            highlight.style.padding = '2px 4px';
                            highlight.style.borderRadius = '3px';
                            highlight.style.boxShadow = '0 2px 4px rgba(0,0,0,0.2)';
                            highlight.style.zIndex = '9999';
                            highlight.textContent = matchText;
                            parent.insertBefore(highlight, textNode);
                            
                            if (afterText) {
                                parent.insertBefore(doc.createTextNode(afterText), textNode);
                            }
                            
                            // Remove original node
                            parent.removeChild(textNode);
                            
                            // Scroll to highlight - try multiple methods
                            try {
                                highlight.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' });
                                console.log('[Highlight] Scrolled to highlight element');
                            } catch (e) {
                                console.log('[Highlight] ScrollIntoView failed, trying offset:', e);
                                const rect = highlight.getBoundingClientRect();
                                const scrollY = window.scrollY + rect.top - (window.innerHeight / 2);
                                window.scrollTo({ top: scrollY, behavior: 'smooth' });
                            }
                            
                            // Also try scrolling the parent window if it's a popup
                            try {
                                if (win.scrollTo) {
                                    const rect = highlight.getBoundingClientRect();
                                    const scrollY = rect.top + win.pageYOffset - (win.innerHeight / 2);
                                    win.scrollTo({ top: scrollY, behavior: 'smooth' });
                                }
                            } catch (e) {
                                console.log('[Highlight] Parent window scroll failed:', e);
                            }
                            
                            console.log('[Highlight] ✅ Successfully highlighted:', matchText);
                            found = true;
                            break;
                        }
                    }
                }
                
                if (found) break;
            } catch (e) {
                console.error('[Highlight] Pattern error:', e);
            }
        }
        
        if (!found) {
            console.log('[Highlight] Could not find exact match, trying partial match');
            // Try to find just the number or unit
            const numberMatch = answerText.match(/(\d+[\d,.]*\s*[GM]W|\d+[\d,.]*\s*%)/i);
            if (numberMatch) {
                console.log('[Highlight] Trying partial match with:', numberMatch[0]);
                await highlightAnswerOnly(win, numberMatch[0]);
            } else {
                // Last resort: try to find any element containing "51.13" or the number
                console.log('[Highlight] Trying to find element by text search...');
                const searchText = answerText.replace(/[%\s]/g, '').replace(/\./g, '\\.');
                const searchPattern = new RegExp(searchText, 'i');
                
                // Try to find and scroll to any element containing the text
                const allElements = Array.from(doc.querySelectorAll('*'));
                for (const el of allElements) {
                    const text = el.textContent || '';
                    if (searchPattern.test(text)) {
                        console.log('[Highlight] Found element with text, scrolling to it');
                        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
                        // Try to highlight the element
                        el.style.outline = '3px solid #ffff00';
                        el.style.outlineOffset = '2px';
                        setTimeout(() => {
                            el.style.outline = '';
                        }, 5000);
                        break;
                    }
                }
                
                console.log('[Highlight] ❌ Could not find any match for:', answerText);
            }
        }
    } catch (error) {
        console.error('[Highlight] Error in highlightAnswerOnly:', error);
    }
}

function highlightText(win, answerText, contextChunk) {
    try {
        const doc = win.document;
        const body = doc.body;
        
        if (!body) return;
        
        const walker = doc.createTreeWalker(
            body,
            NodeFilter.SHOW_TEXT,
            null,
            false
        );
        
        const textNodes = [];
        let node;
        while (node = walker.nextNode()) {
            textNodes.push(node);
        }
        
        // Find and highlight the answer text
        const answerLower = answerText.toLowerCase();
        const answerWords = answerText.split(/\s+/).filter(w => w.length > 2);
        
        textNodes.forEach(textNode => {
            const text = textNode.textContent;
            const textLower = text.toLowerCase();
            
            // Check if answer text appears in this node
            if (textLower.includes(answerLower) || 
                answerWords.some(word => textLower.includes(word.toLowerCase()))) {
                
                const parent = textNode.parentNode;
                if (parent && parent.tagName !== 'SCRIPT' && parent.tagName !== 'STYLE') {
                    const range = doc.createRange();
                    range.selectNodeContents(textNode);
                    
                    // Try to find exact match
                    const answerIndex = textLower.indexOf(answerLower);
                    if (answerIndex !== -1) {
                        range.setStart(textNode, answerIndex);
                        range.setEnd(textNode, answerIndex + answerText.length);
                        
                        const highlight = doc.createElement('mark');
                        highlight.style.backgroundColor = 'yellow';
                        highlight.style.fontWeight = 'bold';
                        highlight.style.padding = '2px 4px';
                        
                        try {
                            range.surroundContents(highlight);
                        } catch (e) {
                            // If surrounding fails, try a different approach
                            const span = doc.createElement('span');
                            span.style.backgroundColor = 'yellow';
                            span.style.fontWeight = 'bold';
                            span.textContent = answerText;
                            textNode.splitText(answerIndex);
                            textNode.nextSibling.splitText(answerText.length);
                            textNode.parentNode.replaceChild(span, textNode.nextSibling);
                        }
                        
                        // Scroll to highlight
                        highlight.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    }
                }
            }
        });
    } catch (error) {
        console.error('Error in highlightText:', error);
    }
}

