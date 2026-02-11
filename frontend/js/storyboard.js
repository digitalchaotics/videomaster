/**
 * VideoMaster - Storyboard Module
 */

window.StoryboardModule = {
    stories: [],
    currentStory: null,
    currentScene: null,

    async init() {
        await this.loadStories();
        this.setupEventListeners();
    },

    async loadStories() {
        try {
            this.stories = await api.listStories();
            this.updateStorySelect();
        } catch (error) {
            console.error('Failed to load stories:', error);
        }
    },

    updateStorySelect() {
        const select = document.getElementById('story-select');
        select.innerHTML = '<option value="">Select a story...</option>' +
            this.stories.map(s => `<option value="${s.id}">${s.title}</option>`).join('');
    },

    setupEventListeners() {
        // Story select
        document.getElementById('story-select').addEventListener('change', async (e) => {
            const storyId = e.target.value;
            if (storyId) {
                await this.loadStory(storyId);
            } else {
                this.currentStory = null;
                this.renderEmpty();
            }
        });

        // New story button
        document.getElementById('new-story-btn').addEventListener('click', () => {
            window.app.openModal('new-story-modal');
        });

        // Create story confirm
        document.getElementById('create-story-confirm').addEventListener('click', async () => {
            await this.createStory();
        });
    },

    async loadStory(storyId) {
        try {
            this.currentStory = await api.getStory(storyId);
            this.render();
        } catch (error) {
            showToast('Failed to load story', 'error');
        }
    },

    async createStory() {
        const title = document.getElementById('new-story-title').value.trim();
        const synopsis = document.getElementById('new-story-synopsis').value.trim();
        const genre = document.getElementById('new-story-genre').value.trim();

        if (!title) {
            showToast('Enter a title', 'warning');
            return;
        }

        try {
            const story = await api.createStory({ title, synopsis, genre });
            this.stories.unshift({ id: story.id, title: story.title });
            this.updateStorySelect();
            document.getElementById('story-select').value = story.id;
            await this.loadStory(story.id);
            window.app.closeModal('new-story-modal');
            showToast('Story created!', 'success');

            // Clear form
            document.getElementById('new-story-title').value = '';
            document.getElementById('new-story-synopsis').value = '';
            document.getElementById('new-story-genre').value = '';
        } catch (error) {
            showToast('Failed to create story', 'error');
        }
    },

    renderEmpty() {
        const content = document.getElementById('storyboard-content');
        content.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">📋</div>
                <h3>No Story Selected</h3>
                <p>Select a story or create a new one to start storyboarding</p>
            </div>
        `;
    },

    render() {
        if (!this.currentStory) {
            this.renderEmpty();
            return;
        }

        const content = document.getElementById('storyboard-content');
        const story = this.currentStory;

        content.innerHTML = `
            <div class="story-editor">
                <div class="story-sidebar">
                    <div class="card">
                        <h3>Story Info</h3>
                        <p><strong>${story.title}</strong></p>
                        <p class="card-description">${story.synopsis || 'No synopsis'}</p>
                        <p style="font-size: 0.75rem; color: var(--text-muted);">
                            Genre: ${story.genre || 'Unspecified'}<br>
                            Status: ${story.status}
                        </p>
                    </div>
                    
                    <div class="card">
                        <h3>Characters (${story.characters?.length || 0})</h3>
                        <div class="character-list">
                            ${(story.characters || []).map(c => `
                                <div class="character-item">${c.name}</div>
                            `).join('') || '<p class="text-muted">No characters yet</p>'}
                        </div>
                        <button class="btn btn-secondary btn-small" id="add-character-btn">+ Add Character</button>
                    </div>
                    
                    <div class="card">
                        <h3>Scenes</h3>
                        <div class="scene-timeline" id="scene-timeline">
                            ${(story.scenes || []).map((s, i) => `
                                <div class="scene-card ${this.currentScene?.id === s.id ? 'active' : ''}" data-id="${s.id}">
                                    <div class="scene-title">${i + 1}. ${s.title}</div>
                                    <div class="scene-desc">${s.description || 'No description'}</div>
                                </div>
                            `).join('') || '<p class="text-muted">No scenes yet</p>'}
                        </div>
                        <button class="btn btn-secondary btn-small" id="add-scene-btn" style="margin-top: 12px;">+ Add Scene</button>
                        <button class="btn btn-secondary btn-small" id="generate-scenes-btn">✨ AI Generate Scenes</button>
                    </div>
                </div>
                
                <div class="story-main">
                    ${this.currentScene ? this.renderScene(this.currentScene) : `
                        <div class="empty-state">
                            <p>Select a scene to view its shots</p>
                        </div>
                    `}
                </div>
            </div>
        `;

        this.setupStoryEventListeners();
    },

    renderScene(scene) {
        return `
            <h3>${scene.title}</h3>
            <p class="card-description">${scene.description}</p>
            <p style="font-size: 0.75rem; color: var(--text-muted);">
                Location: ${scene.location || 'Unspecified'} | 
                Time: ${scene.time_of_day || 'Day'} | 
                Mood: ${scene.mood || 'Neutral'}
            </p>
            
            <div class="shot-grid" id="shot-grid">
                ${(scene.shots || []).map((shot, i) => `
                    <div class="shot-card" data-id="${shot.id}">
                        <div class="shot-preview">
                            ${shot.selected_variant ?
                `<img src="/artifacts/thumbnails/${shot.selected_variant}.jpg">` :
                '🎬'
            }
                        </div>
                        <div class="shot-info">
                            <div class="shot-type">${shot.shot_type} | ${shot.camera_behavior}</div>
                            <div class="shot-desc">${shot.description}</div>
                        </div>
                    </div>
                `).join('') || '<p class="text-muted">No shots yet</p>'}
            </div>
            
            <div style="margin-top: 16px;">
                <button class="btn btn-secondary" id="add-shot-btn">+ Add Shot</button>
                <button class="btn btn-secondary" id="generate-shots-btn">✨ AI Generate Shots</button>
                <button class="btn btn-primary" id="generate-scene-btn">🎬 Generate All Shots</button>
            </div>
        `;
    },

    setupStoryEventListeners() {
        // Scene cards
        document.querySelectorAll('.scene-card').forEach(card => {
            card.addEventListener('click', async () => {
                const sceneId = card.dataset.id;
                this.currentScene = this.currentStory.scenes.find(s => s.id === sceneId);
                this.render();
            });
        });

        // Add scene button
        const addSceneBtn = document.getElementById('add-scene-btn');
        if (addSceneBtn) {
            addSceneBtn.addEventListener('click', () => this.showAddSceneDialog());
        }

        // Generate scenes button
        const genScenesBtn = document.getElementById('generate-scenes-btn');
        if (genScenesBtn) {
            genScenesBtn.addEventListener('click', () => this.generateScenes());
        }

        // Generate shots button
        const genShotsBtn = document.getElementById('generate-shots-btn');
        if (genShotsBtn) {
            genShotsBtn.addEventListener('click', () => this.generateShots());
        }
    },

    showAddSceneDialog() {
        const title = prompt('Scene title:');
        if (!title) return;

        const description = prompt('Scene description:');

        this.addScene({ title, description: description || '' });
    },

    async addScene(data) {
        try {
            const scene = await api.createScene(this.currentStory.id, data);
            this.currentStory.scenes.push(scene);
            this.render();
            showToast('Scene added!', 'success');
        } catch (error) {
            showToast('Failed to add scene', 'error');
        }
    },

    async generateScenes() {
        const btn = document.getElementById('generate-scenes-btn');
        btn.disabled = true;
        btn.textContent = '⏳ Generating...';

        try {
            const result = await api.generateScenes(this.currentStory.id, 5);

            // Add each generated scene
            for (const sceneData of result.scenes) {
                await api.createScene(this.currentStory.id, sceneData);
            }

            // Reload story
            await this.loadStory(this.currentStory.id);
            showToast(`Generated ${result.scenes.length} scenes!`, 'success');
        } catch (error) {
            showToast('Failed to generate scenes', 'error');
        } finally {
            btn.disabled = false;
            btn.textContent = '✨ AI Generate Scenes';
        }
    },

    async generateShots() {
        if (!this.currentScene) {
            showToast('Select a scene first', 'warning');
            return;
        }

        const btn = document.getElementById('generate-shots-btn');
        btn.disabled = true;
        btn.textContent = '⏳ Generating...';

        try {
            const result = await api.generateShots(this.currentStory.id, this.currentScene.id, 4);

            // Add each generated shot
            for (const shotData of result.shots) {
                await api.createShot(this.currentStory.id, this.currentScene.id, shotData);
            }

            // Reload story
            await this.loadStory(this.currentStory.id);
            showToast(`Generated ${result.shots.length} shots!`, 'success');
        } catch (error) {
            showToast('Failed to generate shots', 'error');
        } finally {
            btn.disabled = false;
            btn.textContent = '✨ AI Generate Shots';
        }
    }
};
