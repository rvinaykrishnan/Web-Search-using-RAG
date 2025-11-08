// Background service worker for indexing webpages

const API_URL = 'http://localhost:5001/api/index';
const INDEXED_URLS = new Set();

// Listen for page content
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.action === 'pageContent') {
        indexPage(message.data);
        sendResponse({ received: true });
    }
    return true; // Keep channel open for async response
});

// Track tab updates - inject content script if needed
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
    if (changeInfo.status === 'complete' && tab.url && tab.url.startsWith('http')) {
        // Check if it's a PDF - handle differently
        const isPdf = tab.url.toLowerCase().endsWith('.pdf') || tab.url.includes('.pdf?');
        
        if (isPdf) {
            // For PDFs, fetch and index on server side
            console.log(`[Indexer] Detected PDF: ${tab.url}`);
            indexPdfFromUrl(tab.url);
        } else {
            // For HTML pages, inject content script
            try {
                chrome.scripting.executeScript({
                    target: { tabId: tabId },
                    files: ['content.js']
                }).catch(err => {
                    // Content script might already be injected, ignore error
                    console.log('[Indexer] Content script injection:', err.message);
                });
            } catch (e) {
                console.log('[Indexer] Script injection error:', e.message);
            }
        }
    }
});

// Index PDF from URL (server-side processing)
async function indexPdfFromUrl(url) {
    try {
        const urlKey = url.split('?')[0].split('#')[0];
        if (INDEXED_URLS.has(urlKey)) {
            console.log(`[Indexer] PDF already indexed: ${urlKey}`);
            return;
        }
        
        console.log(`[Indexer] Indexing PDF: ${url}`);
        
        // Notify popup about indexing
        try {
            chrome.runtime.sendMessage({
                action: 'indexingStatus',
                indexing: true,
                url: url
            }).catch(() => {});
        } catch (e) {}
        
        // Use fetch_and_index endpoint which handles PDFs
        const response = await fetch(`http://localhost:5001/api/fetch_and_index?url=${encodeURIComponent(url)}`);
        
        if (response.ok) {
            const result = await response.json();
            console.log(`[Indexer] ✅ PDF indexed: ${url}`, result);
            INDEXED_URLS.add(urlKey);
            
            // Notify popup about success
            try {
                chrome.runtime.sendMessage({
                    action: 'indexingStatus',
                    indexing: false,
                    success: true,
                    url: url
                }).catch(() => {});
            } catch (e) {}
        } else {
            const error = await response.text();
            console.error(`[Indexer] ❌ PDF indexing error: ${url}`, error);
            
            // Notify popup about error
            try {
                chrome.runtime.sendMessage({
                    action: 'indexingStatus',
                    indexing: false,
                    success: false,
                    error: error.substring(0, 100)
                }).catch(() => {});
            } catch (e) {}
        }
    } catch (error) {
        console.error(`[Indexer] ❌ PDF indexing exception: ${url}`, error);
    }
}

async function indexPage(pageData) {
    try {
        // Skip if already indexed (check more carefully)
        const urlKey = pageData.url.split('?')[0].split('#')[0]; // Remove query params and hash
        if (INDEXED_URLS.has(urlKey)) {
            console.log(`[Indexer] Already indexed: ${urlKey}`);
            return;
        }
        
        // Only index if content is substantial
        if (!pageData.content || pageData.content.length < 100) {
            console.log(`[Indexer] Skipping ${pageData.url} - too short (${pageData.content?.length || 0} chars)`);
            return;
        }
        
        console.log(`[Indexer] Indexing ${pageData.url} (${pageData.content.length} chars)`);
        
        // Notify popup about indexing
        try {
            chrome.runtime.sendMessage({
                action: 'indexingStatus',
                indexing: true,
                url: pageData.url
            }).catch(() => {}); // Ignore if no popup open
        } catch (e) {}
        
        const response = await fetch(API_URL, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                url: pageData.url,
                title: pageData.title,
                content: pageData.content,
                html: pageData.html
            })
        });
        
        if (response.ok) {
            const result = await response.json();
            console.log(`[Indexer] ✅ Success: ${pageData.url}`, result);
            INDEXED_URLS.add(urlKey);
            
            // Notify popup about success
            try {
                chrome.runtime.sendMessage({
                    action: 'indexingStatus',
                    indexing: false,
                    success: true,
                    url: pageData.url
                }).catch(() => {}); // Ignore if no popup open
            } catch (e) {}
        } else {
            const error = await response.text();
            console.error(`[Indexer] ❌ Error: ${pageData.url}`, error);
            
            // Notify popup about error
            try {
                chrome.runtime.sendMessage({
                    action: 'indexingStatus',
                    indexing: false,
                    success: false,
                    error: error.substring(0, 100)
                }).catch(() => {}); // Ignore if no popup open
            } catch (e) {}
        }
    } catch (error) {
        console.error(`[Indexer] ❌ Exception: ${pageData.url}`, error);
    }
}

