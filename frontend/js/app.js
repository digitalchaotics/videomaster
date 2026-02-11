/**
 * VideoMaster - Main Application
 */

class VideoMasterApp {
    constructor() {
        this.currentView = 'generate';
        this.init();
    }

    async init() {
        this.setupNavigation();
        this.setupModals();
        this.checkHealth();

        // Initialize queue manager first
        if (window.QueueManager && !window.queueManager) {
            window.queueManager = new QueueManager();
        }

        // Initialize sub-modules
        if (window.GeneratorsModule) await window.GeneratorsModule.init();
        if (window.StoryboardModule) await window.StoryboardModule.init();
        if (window.StorytellerModule) await window.StorytellerModule.init();
        if (window.GalleryModule) await window.GalleryModule.init();
        if (window.SettingsModule) await window.SettingsModule.init();
    }

    setupNavigation() {
        const navItems = document.querySelectorAll('.nav-item');
        navItems.forEach(item => {
            item.addEventListener('click', (e) => {
                e.preventDefault();
                const view = item.dataset.view;
                this.switchView(view);
            });
        });
    }

    switchView(viewName) {
        // Update nav
        document.querySelectorAll('.nav-item').forEach(item => {
            item.classList.toggle('active', item.dataset.view === viewName);
        });

        // Update views
        document.querySelectorAll('.view').forEach(view => {
            view.classList.toggle('active', view.id === `view-${viewName}`);
        });

        this.currentView = viewName;

        // Trigger view-specific refresh
        if (viewName === 'gallery' && window.GalleryModule) {
            window.GalleryModule.refresh();
        }
    }

    setupModals() {
        // Close modal on backdrop click
        document.querySelectorAll('.modal').forEach(modal => {
            modal.addEventListener('click', (e) => {
                if (e.target === modal) this.closeModal(modal.id);
            });
        });

        // Close buttons
        document.querySelectorAll('.modal-close, .modal-cancel').forEach(btn => {
            btn.addEventListener('click', () => {
                const modal = btn.closest('.modal');
                if (modal) this.closeModal(modal.id);
            });
        });
    }

    openModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) modal.classList.add('active');
    }

    closeModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) modal.classList.remove('active');
    }

    async checkHealth() {
        try {
            const health = await api.getHealth();
            const status = document.getElementById('gpu-status');
            const dot = status.querySelector('.status-dot');
            const text = status.querySelector('.status-text');

            if (health.cuda_available) {
                dot.classList.remove('error');
                text.textContent = health.cuda_device || 'GPU Ready';
            } else {
                dot.classList.add('error');
                text.textContent = 'No GPU';
            }
        } catch (error) {
            console.error('Health check failed:', error);
            const status = document.getElementById('gpu-status');
            status.querySelector('.status-dot').classList.add('error');
            status.querySelector('.status-text').textContent = 'Offline';
        }
    }

    toast(message, type = 'info') {
        const container = document.getElementById('toast-container');
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;
        container.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, 4000);
    }
}

// Initialize app when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.app = new VideoMasterApp();
});

// Utility function for showing toasts
window.showToast = (message, type) => {
    if (window.app) window.app.toast(message, type);
};
