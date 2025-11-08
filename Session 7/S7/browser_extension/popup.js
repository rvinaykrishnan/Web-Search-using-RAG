// Popup script for extension

document.addEventListener('DOMContentLoaded', () => {
    const openAppBtn = document.getElementById('openApp');
    const checkStatusBtn = document.getElementById('checkStatus');
    const statusDiv = document.getElementById('status');
    const lastIndexedDiv = document.getElementById('lastIndexed');
    
    openAppBtn.addEventListener('click', () => {
        chrome.tabs.create({ url: 'http://localhost:5001' });
    });
    
    checkStatusBtn.addEventListener('click', async () => {
        try {
            const response = await fetch('http://localhost:5001/api/stats');
            const data = await response.json();
            statusDiv.textContent = `${data.total_pages} pages indexed, ${data.total_chunks} chunks`;
            statusDiv.className = 'status success';
        } catch (error) {
            statusDiv.textContent = 'Error connecting to server';
            statusDiv.className = 'status error';
        }
    });
    
    // Check status on load
    checkStatusBtn.click();
    
    // Listen for indexing updates
    chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
        if (message.action === 'indexingStatus') {
            if (message.indexing) {
                statusDiv.textContent = `Indexing: ${message.url}`;
                statusDiv.className = 'status indexing';
            } else if (message.success) {
                statusDiv.textContent = `✅ Indexed: ${message.url}`;
                statusDiv.className = 'status success';
                lastIndexedDiv.textContent = `Last indexed: ${new Date().toLocaleTimeString()}`;
            } else if (message.error) {
                statusDiv.textContent = `❌ Error: ${message.error}`;
                statusDiv.className = 'status error';
            }
        }
    });
});
