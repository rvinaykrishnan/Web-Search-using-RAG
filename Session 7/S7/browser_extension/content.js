// Content script to extract page content

(function() {
    'use strict';
    
    console.log('[Content Script] Loaded on:', window.location.href);
    
    // Extract text content from page
    function extractContent() {
        try {
            // Get title
            const title = document.title || document.querySelector('h1')?.textContent || document.querySelector('title')?.textContent || 'Untitled';
            
            // Clone body to avoid modifying original
            const bodyClone = document.body.cloneNode(true);
            
            // Remove script and style elements
            const scripts = bodyClone.querySelectorAll('script, style, noscript, iframe');
            scripts.forEach(el => el.remove());
            
            // Remove common non-content elements
            const nonContent = bodyClone.querySelectorAll('nav, header, footer, aside, .ad, .advertisement, .sidebar, .menu, .cookie, .popup');
            nonContent.forEach(el => el.remove());
            
            // Get text content
            const textContent = bodyClone.innerText || bodyClone.textContent || '';
            
            // Clean up text - preserve some structure
            const cleanText = textContent
                .replace(/\s+/g, ' ')
                .replace(/\n\s*\n/g, '\n')
                .trim();
            
            const result = {
                url: window.location.href,
                title: title.trim(),
                content: cleanText,
                html: document.documentElement.outerHTML.substring(0, 500000) // Limit HTML size
            };
            
            console.log('[Content Script] Extracted:', {
                url: result.url,
                title: result.title.substring(0, 50),
                contentLength: result.content.length,
                htmlLength: result.html.length
            });
            
            return result;
        } catch (error) {
            console.error('[Content Script] Error extracting content:', error);
            // Return minimal content
            return {
                url: window.location.href,
                title: document.title || 'Untitled',
                content: document.body?.innerText || document.body?.textContent || '',
                html: document.documentElement.outerHTML.substring(0, 100000)
            };
        }
    }
    
    // Send content to background script when page is ready
    let hasSent = false;
    
    function sendContent() {
        if (hasSent) {
            console.log('[Content Script] Already sent content, skipping');
            return;
        }
        
        const content = extractContent();
        
        // Only send if we have substantial content
        if (!content.content || content.content.length < 50) {
            console.log('[Content Script] Content too short, waiting...');
            return;
        }
        
        hasSent = true;
        console.log('[Content Script] Sending content to background script...');
        
        chrome.runtime.sendMessage({
            action: 'pageContent',
            data: content
        }, (response) => {
            if (chrome.runtime.lastError) {
                console.error('[Content Script] Error sending message:', chrome.runtime.lastError);
                hasSent = false; // Retry on error
            } else {
                console.log('[Content Script] ✅ Message sent successfully, response:', response);
            }
        });
    }
    
    // Try multiple times to catch dynamic content
    function trySendContent() {
        if (document.readyState === 'complete' || document.readyState === 'interactive') {
            // Wait for dynamic content
            setTimeout(sendContent, 3000);
        } else {
            window.addEventListener('load', () => {
                setTimeout(sendContent, 3000);
            });
        }
        
        // Also try after DOMContentLoaded
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => {
                setTimeout(sendContent, 4000);
            });
        }
        
        // Final attempt after a longer delay
        setTimeout(() => {
            if (!hasSent) {
                console.log('[Content Script] Final attempt to send content');
                sendContent();
            }
        }, 5000);
    }
    
    // Start trying to send content
    trySendContent();
})();

