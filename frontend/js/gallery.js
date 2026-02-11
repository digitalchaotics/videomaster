/**
 * VideoMaster - Gallery Module
 */

window.GalleryModule = {
    artifacts: [],
    filters: {},

    async init() {
        await this.loadArtifacts();
        await this.loadStats();
        this.setupEventListeners();
    },

    async loadArtifacts() {
        try {
            this.artifacts = await api.listArtifacts(this.filters);
            this.render();
        } catch (error) {
            console.error('Failed to load artifacts:', error);
        }
    },

    async loadStats() {
        try {
            const stats = await api.getArtifactStats();
            this.renderStats(stats);
        } catch (error) {
            console.error('Failed to load stats:', error);
        }
    },

    renderStats(stats) {
        const container = document.getElementById('gallery-stats');
        container.innerHTML = `
            <div class="stat-item">
                <div class="stat-value">${stats.total_artifacts}</div>
                <div class="stat-label">Total Videos</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">${Math.round(stats.total_video_duration)}s</div>
                <div class="stat-label">Total Duration</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">${Math.round(stats.total_generation_time / 60)}m</div>
                <div class="stat-label">Generation Time</div>
            </div>
        `;
    },

    render() {
        const grid = document.getElementById('gallery-grid');

        if (this.artifacts.length === 0) {
            grid.innerHTML = `
                <div class="empty-state" style="grid-column: 1 / -1;">
                    <div class="empty-icon">🎞️</div>
                    <h3>No Videos Yet</h3>
                    <p>Generate some videos to see them here</p>
                </div>
            `;
            return;
        }

        grid.innerHTML = this.artifacts.map(a => {
            const thumbUrl = a.thumbnail_path ?
                a.thumbnail_path.replace(/\\/g, '/').replace(/^.*\/artifacts\//, '/artifacts/') : '';

            return `
                <div class="gallery-item" data-id="${a.id}">
                    <div class="gallery-thumbnail">
                        ${thumbUrl ? `<img src="${thumbUrl}" alt="Thumbnail">` : '<div style="padding: 40px;">🎬</div>'}
                    </div>
                    <div class="gallery-info">
                        <div class="gallery-prompt">${a.prompt}</div>
                        <div class="gallery-meta">
                            <span>${a.generator}</span>
                            <span>${a.duration.toFixed(1)}s</span>
                        </div>
                    </div>
                </div>
            `;
        }).join('');

        // Click handlers
        grid.querySelectorAll('.gallery-item').forEach(item => {
            item.addEventListener('click', () => this.showArtifact(item.dataset.id));
        });
    },

    setupEventListeners() {
        // Search
        const searchInput = document.getElementById('gallery-search');
        let searchTimeout;
        searchInput.addEventListener('input', () => {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => this.search(searchInput.value), 300);
        });

        // Favorites filter
        document.getElementById('favorites-only').addEventListener('change', (e) => {
            this.filters.favorites_only = e.target.checked;
            this.loadArtifacts();
        });
    },

    async search(query) {
        if (!query.trim()) {
            this.filters = {};
            await this.loadArtifacts();
            return;
        }

        try {
            this.artifacts = await api.searchArtifacts(query);
            this.render();
        } catch (error) {
            console.error('Search failed:', error);
        }
    },

    async refresh() {
        await this.loadArtifacts();
        await this.loadStats();
    },

    async showArtifact(id) {
        try {
            const artifact = await api.getArtifact(id);
            const params = await api.getRecreationParams(id);

            const modal = document.getElementById('artifact-modal');
            const content = document.getElementById('artifact-modal-content');

            const videoUrl = artifact.file_path ?
                artifact.file_path.replace(/\\/g, '/').replace(/^.*\/artifacts\//, '/artifacts/') : '';

            content.innerHTML = `
                <div style="display: grid; grid-template-columns: 1fr 300px; gap: 24px;">
                    <div>
                        <div style="aspect-ratio: 16/9; background: var(--bg-tertiary); border-radius: var(--radius-md); overflow: hidden;">
                            ${videoUrl ? `<video controls autoplay style="width: 100%; height: 100%;"><source src="${videoUrl}" type="video/mp4"></video>` : '<p>Video not available</p>'}
                        </div>
                        <div style="margin-top: 16px;">
                            <h4>Prompt</h4>
                            <p style="color: var(--text-secondary);">${artifact.prompt}</p>
                            ${artifact.negative_prompt ? `
                                <h4 style="margin-top: 16px;">Negative Prompt</h4>
                                <p style="color: var(--text-secondary);">${artifact.negative_prompt}</p>
                            ` : ''}
                        </div>
                    </div>
                    <div>
                        <h4>Metadata</h4>
                        <table style="font-size: 0.875rem; width: 100%;">
                            <tr><td style="color: var(--text-muted);">Generator</td><td>${artifact.generator}</td></tr>
                            <tr><td style="color: var(--text-muted);">Duration</td><td>${artifact.duration}s</td></tr>
                            <tr><td style="color: var(--text-muted);">Resolution</td><td>${artifact.width}×${artifact.height}</td></tr>
                            <tr><td style="color: var(--text-muted);">Steps</td><td>${artifact.steps}</td></tr>
                            <tr><td style="color: var(--text-muted);">Guidance</td><td>${artifact.guidance}</td></tr>
                            <tr><td style="color: var(--text-muted);">Seed</td><td>${artifact.seed}</td></tr>
                            <tr><td style="color: var(--text-muted);">Gen. Time</td><td>${artifact.generation_time.toFixed(1)}s</td></tr>
                            <tr><td style="color: var(--text-muted);">Created</td><td>${new Date(artifact.created_at).toLocaleString()}</td></tr>
                        </table>
                        
                        <div style="margin-top: 24px;">
                            <button class="btn btn-primary" id="recreate-btn" style="width: 100%;">🔄 Recreate</button>
                            <button class="btn btn-secondary" id="delete-artifact-btn" style="width: 100%; margin-top: 8px;">🗑️ Delete</button>
                        </div>
                    </div>
                </div>
            `;

            // Recreate button
            content.querySelector('#recreate-btn').addEventListener('click', async () => {
                // Populate generation form
                document.getElementById('prompt-input').value = params.prompt;
                document.getElementById('negative-prompt').value = params.negative_prompt || '';
                document.getElementById('duration').value = params.duration;
                document.getElementById('steps').value = params.steps;
                document.getElementById('guidance').value = params.guidance;
                document.getElementById('seed').value = params.seed;

                window.app.closeModal('artifact-modal');
                window.app.switchView('generate');
                showToast('Settings loaded. Click Generate to recreate.', 'success');
            });

            // Delete button
            content.querySelector('#delete-artifact-btn').addEventListener('click', async () => {
                if (confirm('Delete this artifact?')) {
                    await api.deleteArtifact(id);
                    window.app.closeModal('artifact-modal');
                    await this.refresh();
                    showToast('Artifact deleted', 'success');
                }
            });

            window.app.openModal('artifact-modal');
        } catch (error) {
            showToast('Failed to load artifact', 'error');
        }
    }
};
