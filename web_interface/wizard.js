/**
 * SpecGen V3 Configuration Wizard
 * Multi-step wizard for fire alarm system configuration
 */

class SpecGenWizard {
    constructor() {
        this.apiBase = 'http://localhost:8055';
        this.token = localStorage.getItem('specgen_token');
        this.currentStep = 1;
        this.totalSteps = 5;
        
        this.configuration = {
            selectedPanel: null,
            features: {
                firefighter_phone: false,
                city_tie: false,
                audio_type: null,
                amplifiers: [],
                supervision: 'constant'
            },
            detection: {
                addressable_detection: [],
                addressable_modules: [],
                addressable_notification: [],
                addressable_extensions: [],
                conventional_detection: []
            },
            notification: {
                nac_type: [],
                notification_devices: [],
                voice_systems: []
            },
            interfaces: {
                annunciators: [],
                command_centers: [],
                building_interfaces: [],
                security_interfaces: []
            }
        };

        this.panels = [];
        this.init();
    }

    async init() {
        // Try to get token from localStorage, if not available, get a fresh one
        if (!this.token) {
            await this.getToken();
        }

        this.bindEvents();
        this.loadPanels();
        this.updateStepDisplay();
    }

    async getToken() {
        try {
            const response = await fetch(`${this.apiBase}/auth/login`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    email: 'admin@example.com',
                    password: 'password123'
                })
            });

            if (!response.ok) {
                throw new Error('Authentication failed');
            }

            const data = await response.json();
            if (data.data?.access_token) {
                this.token = data.data.access_token;
                localStorage.setItem('specgen_token', this.token);
            } else {
                throw new Error('No access token received');
            }
        } catch (error) {
            console.error('Auto-login failed:', error);
            window.location.href = '/';
        }
    }

    bindEvents() {
        // Navigation buttons
        document.getElementById('nextBtn').addEventListener('click', () => this.nextStep());
        document.getElementById('prevBtn').addEventListener('click', () => this.prevStep());
        document.getElementById('generateBtn').addEventListener('click', () => this.generateDocument());
        document.getElementById('backToMain').addEventListener('click', () => {
            window.location.href = '/';
        });

        // Form change handlers for real-time validation
        document.addEventListener('change', (e) => {
            if (e.target.type === 'checkbox' || e.target.type === 'radio') {
                this.handleFormChange(e);
            }
        });
    }

    handleFormChange(event) {
        const { target } = event;
        const { name, value, checked, type } = target;

        // Update visual selection state
        const card = target.closest('.option-card');
        if (card) {
            if (type === 'checkbox') {
                if (checked) {
                    card.classList.add('option-selected');
                } else {
                    card.classList.remove('option-selected');
                }
            } else if (type === 'radio') {
                // Remove selection from all radio options in the same group
                document.querySelectorAll(`input[name="${name}"]`).forEach(radio => {
                    radio.closest('.option-card').classList.remove('option-selected');
                });
                if (checked) {
                    card.classList.add('option-selected');
                }
            }
        }

        // Update configuration object
        this.updateConfiguration(name, value, checked, type);
    }

    updateConfiguration(name, value, checked, type) {
        switch (this.currentStep) {
            case 2: // Panel Features
                if (name === 'features') {
                    this.configuration.features[value] = checked;
                } else if (name === 'audio_type') {
                    this.configuration.features.audio_type = value;
                } else if (name === 'amplifiers') {
                    if (checked) {
                        this.configuration.features.amplifiers.push(value);
                    } else {
                        const index = this.configuration.features.amplifiers.indexOf(value);
                        if (index > -1) {
                            this.configuration.features.amplifiers.splice(index, 1);
                        }
                    }
                } else if (name === 'supervision') {
                    this.configuration.features.supervision = value;
                }
                break;

            case 3: // Detection Devices
                if (name === 'addressable_detection') {
                    this.updateArrayField(this.configuration.detection.addressable_detection, value, checked);
                } else if (name === 'addressable_modules') {
                    this.updateArrayField(this.configuration.detection.addressable_modules, value, checked);
                } else if (name === 'addressable_notification') {
                    this.updateArrayField(this.configuration.detection.addressable_notification, value, checked);
                } else if (name === 'addressable_extensions') {
                    this.updateArrayField(this.configuration.detection.addressable_extensions, value, checked);
                } else if (name === 'conventional_detection') {
                    this.updateArrayField(this.configuration.detection.conventional_detection, value, checked);
                }
                break;

            case 4: // Notification
                if (name === 'nac_type') {
                    this.updateArrayField(this.configuration.notification.nac_type, value, checked);
                } else if (name === 'notification_devices') {
                    this.updateArrayField(this.configuration.notification.notification_devices, value, checked);
                } else if (name === 'voice_systems') {
                    this.updateArrayField(this.configuration.notification.voice_systems, value, checked);
                }
                break;

            case 5: // Interfaces
                if (name === 'annunciators') {
                    this.updateArrayField(this.configuration.interfaces.annunciators, value, checked);
                } else if (name === 'command_centers') {
                    this.updateArrayField(this.configuration.interfaces.command_centers, value, checked);
                } else if (name === 'building_interfaces') {
                    this.updateArrayField(this.configuration.interfaces.building_interfaces, value, checked);
                } else if (name === 'security_interfaces') {
                    this.updateArrayField(this.configuration.interfaces.security_interfaces, value, checked);
                }
                break;
        }

        console.log('Configuration updated:', this.configuration);
    }

    updateArrayField(array, value, checked) {
        if (checked) {
            if (!array.includes(value)) {
                array.push(value);
            }
        } else {
            const index = array.indexOf(value);
            if (index > -1) {
                array.splice(index, 1);
            }
        }
    }

    async loadPanels() {
        try {
            const response = await fetch(`${this.apiBase}/items/panels?sort=panel_id&limit=100`, {
                headers: {
                    'Authorization': `Bearer ${this.token}`,
                    'Content-Type': 'application/json'
                }
            });

            if (response.status === 403 || response.status === 401) {
                // Token might be expired, get a fresh one and retry
                console.log('Token appears to be expired, getting fresh token...');
                await this.getToken();
                return this.loadPanels(); // Retry with new token
            }

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: Failed to load panels`);
            }

            const data = await response.json();
            this.panels = data.data || [];
            this.renderPanels();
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
            panelCard.className = 'option-card border border-gray-200 rounded-lg p-6 cursor-pointer hover:border-indigo-300 transition';
            panelCard.dataset.panelId = panel.id;
            
            panelCard.innerHTML = `
                <div class="text-center">
                    <div class="w-16 h-16 mx-auto mb-4 bg-indigo-100 rounded-full flex items-center justify-center">
                        <i class="fas fa-microchip text-2xl text-indigo-600"></i>
                    </div>
                    <h3 class="font-semibold text-lg mb-2">${panel.panel_id}</h3>
                    <p class="text-gray-600 text-sm mb-4">${panel.name || 'Fire Alarm Control Panel'}</p>
                    
                    <div class="flex flex-wrap justify-center gap-2 mb-4">
                        ${panel.has_suppression ? '<span class="text-xs px-2 py-1 bg-red-100 text-red-800 rounded">Suppression</span>' : ''}
                        ${panel.has_network ? '<span class="text-xs px-2 py-1 bg-blue-100 text-blue-800 rounded">Network</span>' : ''}
                        ${panel.has_hybrid ? '<span class="text-xs px-2 py-1 bg-green-100 text-green-800 rounded">Hybrid</span>' : ''}
                    </div>
                    
                    <div class="text-sm text-gray-500">
                        <i class="fas fa-list-ol mr-1"></i>${panel.paragraph_count || 0} paragraphs
                    </div>
                    
                    <input type="radio" name="selectedPanel" value="${panel.id}" class="hidden" />
                </div>
            `;

            panelCard.addEventListener('click', () => {
                this.selectPanel(panel.id, panelCard);
            });

            panelGrid.appendChild(panelCard);
        });
    }

    selectPanel(panelId, panelCard) {
        // Remove selection from all panels
        document.querySelectorAll('#panelGrid .option-card').forEach(card => {
            card.classList.remove('option-selected');
        });

        // Select this panel
        panelCard.classList.add('option-selected');
        panelCard.querySelector('input[type="radio"]').checked = true;

        // Store in configuration
        this.configuration.selectedPanel = this.panels.find(p => p.id === panelId);
        
        console.log('Panel selected:', this.configuration.selectedPanel);
    }

    nextStep() {
        if (!this.validateCurrentStep()) {
            return;
        }

        if (this.currentStep < this.totalSteps) {
            this.currentStep++;
            this.updateStepDisplay();
        }
    }

    prevStep() {
        if (this.currentStep > 1) {
            this.currentStep--;
            this.updateStepDisplay();
        }
    }

    validateCurrentStep() {
        switch (this.currentStep) {
            case 1: // Panel Selection
                if (!this.configuration.selectedPanel) {
                    alert('Please select a fire alarm panel to continue.');
                    return false;
                }
                break;

            case 2: // Panel Features
                // Optional validation - user can skip features
                break;

            case 3: // Detection Devices
                const hasDetection = this.configuration.detection.addressable_detection.length > 0 ||
                                   this.configuration.detection.addressable_modules.length > 0 ||
                                   this.configuration.detection.addressable_notification.length > 0 ||
                                   this.configuration.detection.addressable_extensions.length > 0 ||
                                   this.configuration.detection.conventional_detection.length > 0;
                
                if (!hasDetection) {
                    const proceed = confirm('No detection devices selected. This is unusual for a fire alarm system. Continue anyway?');
                    if (!proceed) return false;
                }
                break;

            case 4: // Notification
                const hasNotification = this.configuration.notification.nac_type.length > 0 ||
                                      this.configuration.notification.notification_devices.length > 0 ||
                                      this.configuration.notification.voice_systems.length > 0;
                
                if (!hasNotification) {
                    const proceed = confirm('No notification appliances selected. This may not meet fire codes. Continue anyway?');
                    if (!proceed) return false;
                }
                break;

            case 5: // Interfaces
                // Optional - can have minimal interfaces
                break;
        }
        return true;
    }

    updateStepDisplay() {
        // Hide all step content
        for (let i = 1; i <= this.totalSteps; i++) {
            document.getElementById(`stepContent${i}`).classList.add('hidden');
        }

        // Show current step content
        document.getElementById(`stepContent${this.currentStep}`).classList.remove('hidden');

        // Update step indicators
        for (let i = 1; i <= this.totalSteps; i++) {
            const stepElement = document.getElementById(`step${i}`);
            const progressElement = document.getElementById(`progress${i}`);
            
            if (i < this.currentStep) {
                // Completed step
                stepElement.className = 'step-indicator step-completed w-12 h-12 rounded-full flex items-center justify-center font-semibold';
                stepElement.querySelector('.step-number').classList.add('hidden');
                stepElement.querySelector('.step-check').classList.remove('hidden');
                if (progressElement) {
                    progressElement.className = 'w-16 h-1 bg-green-500';
                }
            } else if (i === this.currentStep) {
                // Current step
                stepElement.className = 'step-indicator step-active w-12 h-12 rounded-full flex items-center justify-center font-semibold';
                stepElement.querySelector('.step-number').classList.remove('hidden');
                stepElement.querySelector('.step-check').classList.add('hidden');
                if (progressElement) {
                    progressElement.className = 'w-16 h-1 bg-gray-300';
                }
            } else {
                // Future step
                stepElement.className = 'step-indicator step-inactive w-12 h-12 rounded-full flex items-center justify-center font-semibold';
                stepElement.querySelector('.step-number').classList.remove('hidden');
                stepElement.querySelector('.step-check').classList.add('hidden');
                if (progressElement) {
                    progressElement.className = 'w-16 h-1 bg-gray-300';
                }
            }
        }

        // Update navigation buttons
        document.getElementById('prevBtn').disabled = this.currentStep === 1;
        
        if (this.currentStep === this.totalSteps) {
            document.getElementById('nextBtn').classList.add('hidden');
            document.getElementById('generateBtn').classList.remove('hidden');
        } else {
            document.getElementById('nextBtn').classList.remove('hidden');
            document.getElementById('generateBtn').classList.add('hidden');
        }

        // Update step info
        const stepNames = [
            'Panel Selection',
            'Panel Features', 
            'Detection Devices',
            'Notification Appliances',
            'Interfaces & Peripherals'
        ];
        
        document.getElementById('stepInfo').textContent = 
            `Step ${this.currentStep} of ${this.totalSteps} - ${stepNames[this.currentStep - 1]}`;
    }

    async generateDocument() {
        console.log('Generating document with configuration:', this.configuration);
        
        // Show progress
        this.showGenerationProgress();
        
        // Prepare configuration for document generation
        const documentConfig = {
            panel: this.configuration.selectedPanel,
            features: this.configuration.features,
            detection: this.configuration.detection,
            notification: this.configuration.notification,
            interfaces: this.configuration.interfaces,
            timestamp: new Date().toISOString(),
            project_name: `Fire_Alarm_Spec_${Date.now()}`
        };

        try {
            // Call document generation API
            const response = await fetch('/api/generate-document', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(documentConfig)
            });

            const result = await response.json();

            if (result.success) {
                this.showGenerationSuccess(result.result);
            } else {
                throw new Error(result.error || 'Document generation failed');
            }
        } catch (error) {
            console.error('Document generation error:', error);
            this.showGenerationError(error.message);
        }
    }

    showGenerationProgress() {
        // Hide wizard content
        document.querySelector('.fade-in').style.display = 'none';
        document.querySelector('.px-8.py-6').style.display = 'none';
        
        // Show progress
        const progressHtml = `
            <div class="text-center py-16">
                <div class="animate-spin rounded-full h-16 w-16 border-b-2 border-indigo-600 mx-auto mb-6"></div>
                <h3 class="text-xl font-semibold text-gray-800 mb-4">Generating Your Specification Document</h3>
                <p class="text-gray-600 mb-2">Processing your configuration...</p>
                <div class="w-64 mx-auto bg-gray-200 rounded-full h-2">
                    <div class="bg-indigo-600 h-2 rounded-full animate-pulse" style="width: 70%"></div>
                </div>
            </div>
        `;
        
        document.querySelector('#stepContent5').innerHTML = progressHtml;
    }

    showGenerationSuccess(result) {
        const successHtml = `
            <div class="text-center py-16">
                <div class="w-16 h-16 mx-auto mb-6 bg-green-100 rounded-full flex items-center justify-center">
                    <i class="fas fa-check text-2xl text-green-600"></i>
                </div>
                <h3 class="text-xl font-semibold text-gray-800 mb-4">Document Generated Successfully!</h3>
                
                <div class="bg-green-50 border border-green-200 rounded-lg p-6 max-w-md mx-auto mb-6">
                    <div class="text-sm text-green-800">
                        <p><strong>File:</strong> ${result.filename}</p>
                        <p><strong>Size:</strong> ${result.file_size}</p>
                        <p><strong>Generation Time:</strong> ${result.generation_time}</p>
                    </div>
                </div>
                
                <div class="space-y-3">
                    <a href="/api/download/${result.filename}" download="${result.filename}" class="inline-block bg-green-600 text-white px-6 py-3 rounded hover:bg-green-700 transition text-decoration-none">
                        <i class="fas fa-download mr-2"></i>Download Document
                    </a>
                    <br>
                    <button onclick="window.location.href='/'" class="bg-gray-200 text-gray-700 px-6 py-3 rounded hover:bg-gray-300 transition">
                        <i class="fas fa-home mr-2"></i>Back to Main
                    </button>
                </div>
            </div>
        `;
        
        document.querySelector('#stepContent5').innerHTML = successHtml;
    }

    showGenerationError(error) {
        const errorHtml = `
            <div class="text-center py-16">
                <div class="w-16 h-16 mx-auto mb-6 bg-red-100 rounded-full flex items-center justify-center">
                    <i class="fas fa-times text-2xl text-red-600"></i>
                </div>
                <h3 class="text-xl font-semibold text-gray-800 mb-4">Document Generation Failed</h3>
                
                <div class="bg-red-50 border border-red-200 rounded-lg p-6 max-w-md mx-auto mb-6">
                    <p class="text-sm text-red-800">${error}</p>
                </div>
                
                <div class="space-y-3">
                    <button onclick="location.reload()" class="bg-red-600 text-white px-6 py-3 rounded hover:bg-red-700 transition">
                        <i class="fas fa-redo mr-2"></i>Try Again
                    </button>
                    <br>
                    <button onclick="window.location.href='/'" class="bg-gray-200 text-gray-700 px-6 py-3 rounded hover:bg-gray-300 transition">
                        <i class="fas fa-home mr-2"></i>Back to Main
                    </button>
                </div>
            </div>
        `;
        
        document.querySelector('#stepContent5').innerHTML = errorHtml;
    }

    showError(message) {
        alert(message); // Simple error display - could be enhanced with better UI
    }
}

// Initialize the wizard
document.addEventListener('DOMContentLoaded', () => {
    new SpecGenWizard();
});

// Handle browser back/forward
window.addEventListener('popstate', () => {
    // Handle navigation if needed
});