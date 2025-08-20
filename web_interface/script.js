/**
 * SpecGen V3 Web Interface
 * Frontend JavaScript for document generation
 */

class SpecGenApp {
    constructor() {
        this.apiBase = 'http://localhost:8055';
        this.token = localStorage.getItem('specgen_token');
        this.selectedPanels = new Set();
        this.panels = [];
        
        this.init();
    }

    init() {
        this.bindEvents();
        if (this.token) {
            this.showDashboard();
            this.loadPanels();
        } else {
            this.showLogin();
        }
    }

    bindEvents() {
        // Login form
        document.getElementById('loginForm').addEventListener('submit', (e) => {
            e.preventDefault();
            this.handleLogin();
        });

        // Logout
        document.getElementById('logoutBtn').addEventListener('click', () => {
            this.handleLogout();
        });

        // Panel selection buttons
        document.getElementById('selectAllBtn').addEventListener('click', () => {
            this.selectAllPanels();
        });

        document.getElementById('clearSelectionBtn').addEventListener('click', () => {
            this.clearSelection();
        });

        // Configuration Wizard
        document.getElementById('configureWizardBtn').addEventListener('click', () => {
            window.location.href = '/wizard.html';
        });

        // Document generation
        document.getElementById('generateDocBtn').addEventListener('click', () => {
            this.generateDocument();
        });

        // Download button
        document.getElementById('downloadBtn').addEventListener('click', () => {
            this.downloadDocument();
        });
    }

    async handleLogin() {
        const email = document.getElementById('email').value;
        const password = document.getElementById('password').value;
        const errorDiv = document.getElementById('loginError');
        
        try {
            const response = await fetch(`${this.apiBase}/auth/login`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ email, password })
            });

            const data = await response.json();

            if (response.ok && data.data?.access_token) {
                this.token = data.data.access_token;
                localStorage.setItem('specgen_token', this.token);
                errorDiv.classList.add('hidden');
                this.showDashboard();
                this.loadPanels();
            } else {
                throw new Error(data.errors?.[0]?.message || 'Login failed');
            }
        } catch (error) {
            console.error('Login error:', error);
            errorDiv.textContent = error.message;
            errorDiv.classList.remove('hidden');
        }
    }

    handleLogout() {
        this.token = null;
        localStorage.removeItem('specgen_token');
        this.selectedPanels.clear();
        this.showLogin();
    }

    showLogin() {
        document.getElementById('loginSection').classList.remove('hidden');
        document.getElementById('dashboardSection').classList.add('hidden');
        document.getElementById('userInfo').classList.add('hidden');
    }

    showDashboard() {
        document.getElementById('loginSection').classList.add('hidden');
        document.getElementById('dashboardSection').classList.remove('hidden');
        document.getElementById('userInfo').classList.remove('hidden');
    }

    async loadPanels() {
        try {
            const response = await fetch(`${this.apiBase}/items/panels?sort=panel_id&limit=100`, {
                headers: {
                    'Authorization': `Bearer ${this.token}`,
                    'Content-Type': 'application/json'
                }
            });

            if (!response.ok) {
                throw new Error('Failed to load panels');
            }

            const data = await response.json();
            this.panels = data.data || [];
            this.renderPanels();
            this.updateStats();
        } catch (error) {
            console.error('Error loading panels:', error);
            this.showError('Failed to load panels: ' + error.message);
        }
    }

    renderPanels() {
        const panelGrid = document.getElementById('panelGrid');
        panelGrid.innerHTML = '';

        this.panels.forEach(panel => {
            const panelCard = document.createElement('div');
            panelCard.className = 'panel-card bg-gray-50 border border-gray-200 rounded-lg p-4 cursor-pointer hover:border-indigo-300 transition';
            panelCard.dataset.panelId = panel.id;
            
            panelCard.innerHTML = `
                <div class="flex items-start justify-between">
                    <div class="flex items-start space-x-3">
                        <input type="checkbox" class="mt-1 h-4 w-4 text-indigo-600 rounded focus:ring-indigo-500" />
                        <div>
                            <h4 class="font-medium text-gray-800">${panel.panel_id}</h4>
                            <p class="text-sm text-gray-600 mt-1">${panel.name || 'No description'}</p>
                            <div class="mt-2 flex items-center space-x-4 text-xs text-gray-500">
                                <span><i class="fas fa-list-ol mr-1"></i>${panel.paragraph_count || 0} paragraphs</span>
                                ${panel.has_suppression ? '<span><i class="fas fa-shield-alt mr-1"></i>Suppression</span>' : ''}
                                ${panel.has_network ? '<span><i class="fas fa-network-wired mr-1"></i>Network</span>' : ''}
                            </div>
                        </div>
                    </div>
                    <div class="text-right">
                        <span class="text-xs px-2 py-1 bg-blue-100 text-blue-800 rounded">${panel.panel_type || 'Standard'}</span>
                    </div>
                </div>
            `;

            // Add click handler
            panelCard.addEventListener('click', (e) => {
                if (e.target.type === 'checkbox') return;
                this.togglePanelSelection(panel.id, panelCard);
            });

            // Add checkbox handler
            const checkbox = panelCard.querySelector('input[type="checkbox"]');
            checkbox.addEventListener('change', (e) => {
                e.stopPropagation();
                this.togglePanelSelection(panel.id, panelCard);
            });

            panelGrid.appendChild(panelCard);
        });
    }

    togglePanelSelection(panelId, panelCard) {
        const checkbox = panelCard.querySelector('input[type="checkbox"]');
        
        if (this.selectedPanels.has(panelId)) {
            this.selectedPanels.delete(panelId);
            checkbox.checked = false;
            panelCard.classList.remove('bg-indigo-50', 'border-indigo-300');
            panelCard.classList.add('bg-gray-50', 'border-gray-200');
        } else {
            this.selectedPanels.add(panelId);
            checkbox.checked = true;
            panelCard.classList.remove('bg-gray-50', 'border-gray-200');
            panelCard.classList.add('bg-indigo-50', 'border-indigo-300');
        }

        this.updateSelectionUI();
    }

    selectAllPanels() {
        this.panels.forEach(panel => {
            if (!this.selectedPanels.has(panel.id)) {
                this.selectedPanels.add(panel.id);
                const panelCard = document.querySelector(`[data-panel-id="${panel.id}"]`);
                if (panelCard) {
                    const checkbox = panelCard.querySelector('input[type="checkbox"]');
                    checkbox.checked = true;
                    panelCard.classList.remove('bg-gray-50', 'border-gray-200');
                    panelCard.classList.add('bg-indigo-50', 'border-indigo-300');
                }
            }
        });
        this.updateSelectionUI();
    }

    clearSelection() {
        this.selectedPanels.clear();
        document.querySelectorAll('.panel-card').forEach(card => {
            const checkbox = card.querySelector('input[type="checkbox"]');
            checkbox.checked = false;
            card.classList.remove('bg-indigo-50', 'border-indigo-300');
            card.classList.add('bg-gray-50', 'border-gray-200');
        });
        this.updateSelectionUI();
    }

    updateSelectionUI() {
        const count = this.selectedPanels.size;
        document.getElementById('selectedCount').textContent = count;
        document.getElementById('generateDocBtn').disabled = count === 0;
    }

    async generateDocument() {
        if (this.selectedPanels.size === 0) return;

        // Show progress section
        document.getElementById('progressSection').classList.remove('hidden');
        document.getElementById('resultsSection').classList.add('hidden');

        // Get selected panel data
        const selectedPanelData = this.panels.filter(panel => this.selectedPanels.has(panel.id));
        
        try {
            // Start document generation process
            await this.runDocumentGeneration(selectedPanelData);
        } catch (error) {
            console.error('Document generation error:', error);
            this.showError('Document generation failed: ' + error.message);
            document.getElementById('progressSection').classList.add('hidden');
        }
    }

    async runDocumentGeneration(selectedPanels) {
        const progressBar = document.getElementById('progressBar');
        const progressLabel = document.getElementById('progressLabel');
        const progressPercent = document.getElementById('progressPercent');
        const progressLog = document.getElementById('progressLog');

        // Simulate document generation steps
        const steps = [
            { label: 'Initializing document generation...', percent: 10 },
            { label: 'Loading panel configurations...', percent: 20 },
            { label: 'Retrieving paragraphs...', percent: 40 },
            { label: 'Building document structure...', percent: 60 },
            { label: 'Applying formatting and styles...', percent: 80 },
            { label: 'Finalizing document...', percent: 95 },
            { label: 'Document generation complete!', percent: 100 }
        ];

        for (let i = 0; i < steps.length; i++) {
            const step = steps[i];
            
            // Update progress
            progressBar.style.width = `${step.percent}%`;
            progressLabel.textContent = step.label;
            progressPercent.textContent = `${step.percent}%`;
            
            // Add to log
            const logEntry = document.createElement('div');
            logEntry.className = 'text-gray-600 mb-1';
            logEntry.innerHTML = `<i class="fas fa-arrow-right text-indigo-500 mr-2"></i>${step.label}`;
            progressLog.appendChild(logEntry);
            progressLog.scrollTop = progressLog.scrollHeight;

            // Simulate processing time
            await this.sleep(800);

            // For demonstration, call the actual document generation service
            if (i === 2) { // At "Retrieving paragraphs" step
                await this.callDocumentService(selectedPanels);
            }
        }

        // Show results
        setTimeout(() => {
            document.getElementById('progressSection').classList.add('hidden');
            document.getElementById('resultsSection').classList.remove('hidden');
            
            // Update stats
            const currentCount = parseInt(document.getElementById('documentsGenerated').textContent);
            document.getElementById('documentsGenerated').textContent = currentCount + 1;
        }, 1000);
    }

    async callDocumentService(selectedPanels) {
        try {
            // Create a simple document generation request
            const projectConfig = {
                project_name: `Fire_Alarm_Spec_${new Date().getTime()}`,
                selected_panels: selectedPanels.map(panel => ({
                    id: panel.id,
                    panel_id: panel.panel_id,
                    name: panel.name
                })),
                format: 'docx',
                include_images: true,
                include_cover_page: true
            };

            // Log the generation request
            console.log('Generating document with config:', projectConfig);

            // In a real implementation, this would call the Python document generation service
            // For now, we'll simulate success
            return {
                success: true,
                document_path: `/tmp/Fire_Alarm_Specification_${Date.now()}.docx`,
                generation_time: '3.2 seconds',
                paragraph_count: selectedPanels.reduce((sum, panel) => sum + (panel.paragraph_count || 0), 0)
            };
        } catch (error) {
            console.error('Document service error:', error);
            throw error;
        }
    }

    downloadDocument() {
        // In a real implementation, this would download the generated document
        const link = document.createElement('a');
        link.href = '#'; // Would be the actual document URL
        link.download = 'Fire_Alarm_Specification.docx';
        
        // For demonstration, show an alert
        alert('In a full implementation, this would download the generated Word document.');
        
        // Reset UI for next generation
        this.clearSelection();
        document.getElementById('resultsSection').classList.add('hidden');
    }

    async updateStats() {
        try {
            // Get paragraph count
            const paragraphResponse = await fetch(`${this.apiBase}/items/paragraphs?aggregate[count]=*`, {
                headers: {
                    'Authorization': `Bearer ${this.token}`,
                    'Content-Type': 'application/json'
                }
            });

            if (paragraphResponse.ok) {
                const paragraphData = await paragraphResponse.json();
                const count = paragraphData.data?.[0]?.count || 0;
                document.getElementById('totalParagraphs').textContent = count.toLocaleString();
            }

            // Get media count
            const mediaResponse = await fetch(`${this.apiBase}/items/media_assets?aggregate[count]=*`, {
                headers: {
                    'Authorization': `Bearer ${this.token}`,
                    'Content-Type': 'application/json'
                }
            });

            if (mediaResponse.ok) {
                const mediaData = await mediaResponse.json();
                const count = mediaData.data?.[0]?.count || 0;
                document.getElementById('totalMedia').textContent = count.toLocaleString();
            }

        } catch (error) {
            console.error('Error updating stats:', error);
        }
    }

    showError(message) {
        // Simple error display - in a real app you'd have a better notification system
        alert(message);
    }

    sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }
}

// Initialize the application
document.addEventListener('DOMContentLoaded', () => {
    new SpecGenApp();
});

// Handle browser back/forward
window.addEventListener('popstate', () => {
    // Handle navigation if needed
});