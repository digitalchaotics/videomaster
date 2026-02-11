/**
 * VideoMaster - Storyteller Module
 */

window.StorytellerModule = {
    ollamaModels: [],
    expandedStory: null,

    async init() {
        await this.loadOllamaModels();
        this.setupEventListeners();
    },

    async loadOllamaModels() {
        try {
            const result = await api.listOllamaModels();
            this.ollamaModels = result.models || [];
            this.updateModelSelect();
        } catch (error) {
            console.warn('Failed to load Ollama models:', error);
        }
    },

    updateModelSelect() {
        const select = document.getElementById('ollama-model');
        if (this.ollamaModels.length === 0) {
            select.innerHTML = '<option value="">No models available</option>';
        } else {
            select.innerHTML = this.ollamaModels.map(m =>
                `<option value="${m}">${m}</option>`
            ).join('');
        }
    },

    setupEventListeners() {
        // Expand story button
        document.getElementById('expand-story-btn').addEventListener('click', () => this.expandStory());

        // Create from expansion
        document.getElementById('create-from-expansion').addEventListener('click', () => this.createFromExpansion());
    },

    async expandStory() {
        const concept = document.getElementById('story-concept').value.trim();
        const genre = document.getElementById('story-genre').value.trim();
        const tone = document.getElementById('story-tone').value.trim();

        if (!concept) {
            showToast('Enter a story concept', 'warning');
            return;
        }

        const btn = document.getElementById('expand-story-btn');
        btn.disabled = true;
        btn.textContent = '⏳ Expanding...';

        try {
            const result = await api.expandConcept(concept, genre, tone);
            this.expandedStory = result;
            this.showExpansionResult(result);
            showToast('Story expanded!', 'success');
        } catch (error) {
            showToast('Failed to expand story', 'error');
        } finally {
            btn.disabled = false;
            btn.textContent = '✨ Expand Story';
        }
    },

    showExpansionResult(result) {
        const container = document.getElementById('expanded-story');
        const output = document.getElementById('story-output');

        if (result.error) {
            output.innerHTML = `<p style="color: var(--error);">Error: ${result.error}</p><pre>${result.raw || ''}</pre>`;
        } else {
            output.innerHTML = `
                <h4>📖 ${result.title || 'Untitled'}</h4>
                <p><strong>Logline:</strong> ${result.logline || 'N/A'}</p>
                
                <h4>📝 Synopsis</h4>
                <p>${result.synopsis || 'No synopsis generated'}</p>
                
                ${result.themes ? `
                    <h4>🎭 Themes</h4>
                    <p>${result.themes.join(', ')}</p>
                ` : ''}
                
                ${result.suggested_characters ? `
                    <h4>👥 Suggested Characters</h4>
                    ${result.suggested_characters.map(c => `
                        <p><strong>${c.name}</strong> (${c.role}): ${c.description}</p>
                    `).join('')}
                ` : ''}
                
                ${result.suggested_scenes ? `
                    <h4>🎬 Suggested Scenes</h4>
                    ${result.suggested_scenes.map((s, i) => `
                        <p><strong>${i + 1}. ${s.title}</strong>: ${s.description} <em>(${s.mood})</em></p>
                    `).join('')}
                ` : ''}
            `;
        }

        container.style.display = 'block';
    },

    async createFromExpansion() {
        if (!this.expandedStory || this.expandedStory.error) {
            showToast('No valid expansion to create from', 'warning');
            return;
        }

        try {
            // Create story
            const story = await api.createStory({
                title: this.expandedStory.title || 'Untitled Story',
                synopsis: this.expandedStory.synopsis || '',
                genre: document.getElementById('story-genre').value || ''
            });

            showToast('Story created! Go to Storyboard to continue.', 'success');

            // Switch to storyboard view
            if (window.app) {
                window.app.switchView('storyboard');
                if (window.StoryboardModule) {
                    await window.StoryboardModule.loadStories();
                    document.getElementById('story-select').value = story.id;
                    await window.StoryboardModule.loadStory(story.id);
                }
            }
        } catch (error) {
            showToast('Failed to create story', 'error');
        }
    }
};
