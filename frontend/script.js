// Check system status
async function checkStatus() {
    const services = [
        { id: 'postgres-status', url: 'http://localhost:5432', name: 'Database' },
        { id: 'directus-status', url: 'http://localhost:8055/server/health', name: 'CMS' },
        { id: 'docgen-status', url: 'http://localhost:5000/health', name: 'Doc Generator' }
    ];

    for (const service of services) {
        const statusItem = document.getElementById(service.id);
        const indicator = statusItem.querySelector('.status-indicator');
        
        try {
            // For postgres, we can't directly check from browser, so we'll check if Directus is healthy
            if (service.id === 'postgres-status') {
                const directusResponse = await fetch('http://localhost:8055/server/health');
                if (directusResponse.ok) {
                    indicator.textContent = '✅';
                    indicator.className = 'status-indicator healthy';
                } else {
                    throw new Error('Directus not healthy');
                }
            } else {
                const response = await fetch(service.url);
                if (response.ok) {
                    indicator.textContent = '✅';
                    indicator.className = 'status-indicator healthy';
                } else {
                    throw new Error(`${service.name} not responding`);
                }
            }
        } catch (error) {
            indicator.textContent = '❌';
            indicator.className = 'status-indicator unhealthy';
            console.log(`${service.name} check failed:`, error);
        }
    }
}

// Generate test document
async function generateTestDocument() {
    try {
        const response = await fetch('http://localhost:5000/generate/test_project');
        const result = await response.json();
        
        if (result.success) {
            alert('Test document generated successfully! Check the downloads folder.');
            // Automatically download the file
            const downloadUrl = `http://localhost:5000/download/${result.filename}`;
            const link = document.createElement('a');
            link.href = downloadUrl;
            link.download = result.filename;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
        } else {
            alert('Error generating document: ' + result.error);
        }
    } catch (error) {
        alert('Error connecting to document service: ' + error.message);
    }
}

// Check status on page load
document.addEventListener('DOMContentLoaded', function() {
    checkStatus();
    
    // Auto-refresh status every 30 seconds
    setInterval(checkStatus, 30000);
});