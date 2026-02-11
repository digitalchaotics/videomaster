/**
 * VideoMaster - Settings Module
 */

window.SettingsModule = {
    async init() {
        await this.loadSettings();
        await this.checkHealth();
        await this.loadOllamaModels();
        this.setupEventListeners();
    },

    async loadSettings() {
        try {
            const settings = await api.getSettings();

            // Update fal.ai status
            const falStatus = document.getElementById('fal-key-status');
            if (settings.fal.has_key) {
                falStatus.className = 'key-status success';
                falStatus.textContent = '✓ API key configured';
            } else {
                falStatus.className = 'key-status error';
                falStatus.textContent = '✗ No API key configured';
            }

            // Update Ollama host
            document.getElementById('ollama-host').value = settings.ollama.host;
        } catch (error) {
            console.error('Failed to load settings:', error);
        }
    },

    async checkHealth() {
        try {
            const health = await api.getHealth();

            document.getElementById('gpu-name').textContent = health.cuda_device || 'Not available';
            document.getElementById('gpu-vram').textContent = health.cuda_memory_gb ? `${health.cuda_memory_gb} GB` : 'N/A';
            document.getElementById('cuda-status').textContent = health.cuda_available ? 'Available' : 'Not available';
        } catch (error) {
            document.getElementById('gpu-name').textContent = 'Error checking';
            document.getElementById('cuda-status').textContent = 'Error';
        }
    },

    async loadOllamaModels() {
        try {
            const result = await api.listOllamaModels();
            const select = document.getElementById('ollama-default-model');

            if (result.models && result.models.length > 0) {
                select.innerHTML = result.models.map(m =>
                    `<option value="${m}">${m}</option>`
                ).join('');
            } else {
                select.innerHTML = '<option value="">No models found</option>';
            }
        } catch (error) {
            console.warn('Failed to load Ollama models:', error);
        }
    },

    setupEventListeners() {
        // Save fal.ai key
        document.getElementById('save-fal-key').addEventListener('click', async () => {
            const key = document.getElementById('fal-api-key').value.trim();

            if (!key) {
                showToast('Enter an API key', 'warning');
                return;
            }

            try {
                await api.updateSettings({ fal_api_key: key });
                document.getElementById('fal-api-key').value = '';

                const falStatus = document.getElementById('fal-key-status');
                falStatus.className = 'key-status success';
                falStatus.textContent = '✓ API key saved';

                showToast('fal.ai API key saved!', 'success');
            } catch (error) {
                showToast('Failed to save API key', 'error');
            }
        });

        // Save Ollama settings
        document.getElementById('save-ollama-settings').addEventListener('click', async () => {
            const host = document.getElementById('ollama-host').value.trim();
            const model = document.getElementById('ollama-default-model').value;

            try {
                await api.updateSettings({
                    ollama: { host, default_model: model }
                });
                showToast('Ollama settings saved!', 'success');
            } catch (error) {
                showToast('Failed to save settings', 'error');
            }
        });
    }
};
