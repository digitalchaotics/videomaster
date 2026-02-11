/**
 * VideoMaster API Client
 */

const API_BASE = '';

class VideoMasterAPI {
    async request(method, endpoint, data = null) {
        const options = {
            method,
            headers: { 'Content-Type': 'application/json' },
        };

        if (data) {
            options.body = JSON.stringify(data);
        }

        try {
            const response = await fetch(`${API_BASE}${endpoint}`, options);

            if (!response.ok) {
                const error = await response.json().catch(() => ({ detail: response.statusText }));
                throw new Error(error.detail || 'Request failed');
            }

            return await response.json();
        } catch (error) {
            console.error(`API Error: ${method} ${endpoint}`, error);
            throw error;
        }
    }

    get(endpoint) { return this.request('GET', endpoint); }
    post(endpoint, data) { return this.request('POST', endpoint, data); }
    put(endpoint, data) { return this.request('PUT', endpoint, data); }
    patch(endpoint, data) { return this.request('PATCH', endpoint, data); }
    delete(endpoint) { return this.request('DELETE', endpoint); }

    // === Generators ===
    async listGenerators() {
        return this.get('/api/generators');
    }

    async getGenerator(id) {
        return this.get(`/api/generators/${id}`);
    }

    async listFalModels() {
        return this.get('/api/generators/fal/models');
    }

    async generate(params) {
        return this.post('/api/generators/generate', params);
    }

    // Queue management
    async getJobStatus(jobId) {
        return this.get(`/api/generators/jobs/${jobId}`);
    }

    async listJobs(status = null, limit = 100) {
        const params = status ? `?status=${status}&limit=${limit}` : `?limit=${limit}`;
        return this.get(`/api/generators/jobs${params}`);
    }

    async cancelJob(jobId) {
        return this.delete(`/api/generators/jobs/${jobId}`);
    }

    async batchGenerate(params) {
        return this.post('/api/generators/batch', params);
    }

    async estimateTime(generatorId, duration, width, height, steps) {
        return this.get(`/api/generators/estimate/${generatorId}?duration=${duration}&width=${width}&height=${height}&steps=${steps}`);
    }

    // === Storyboard ===
    async listStories() {
        return this.get('/api/storyboard/stories');
    }

    async getStory(id) {
        return this.get(`/api/storyboard/stories/${id}`);
    }

    async createStory(data) {
        return this.post('/api/storyboard/stories', data);
    }

    async updateStory(id, data) {
        return this.put(`/api/storyboard/stories/${id}`, data);
    }

    async deleteStory(id) {
        return this.delete(`/api/storyboard/stories/${id}`);
    }

    async createScene(storyId, data) {
        return this.post(`/api/storyboard/stories/${storyId}/scenes`, data);
    }

    async createShot(storyId, sceneId, data) {
        return this.post(`/api/storyboard/stories/${storyId}/scenes/${sceneId}/shots`, data);
    }

    async getShotTypes() {
        return this.get('/api/storyboard/enums/shot-types');
    }

    async getCameraBehaviors() {
        return this.get('/api/storyboard/enums/camera-behaviors');
    }

    // === Storyteller ===
    async listOllamaModels() {
        return this.get('/api/storyteller/models');
    }

    async expandConcept(concept, genre, tone) {
        return this.post('/api/storyteller/expand', { concept, genre, tone });
    }

    async generateScenes(storyId, sceneCount) {
        return this.post('/api/storyteller/generate-scenes', { story_id: storyId, scene_count: sceneCount });
    }

    async generateShots(storyId, sceneId, shotCount) {
        return this.post('/api/storyteller/generate-shots', { story_id: storyId, scene_id: sceneId, shot_count: shotCount });
    }

    async enhancePrompt(prompt, style, context) {
        return this.post('/api/storyteller/enhance-prompt', { prompt, style, context });
    }

    async composeShotPrompt(storyId, sceneId, shotId) {
        return this.post(`/api/storyteller/compose-prompt/${storyId}/${sceneId}/${shotId}`);
    }

    async critiqueStory(storyId) {
        return this.post(`/api/storyteller/critique/${storyId}`);
    }

    // === Artifacts ===
    async listArtifacts(filters = {}) {
        const params = new URLSearchParams(filters);
        return this.get(`/api/artifacts?${params}`);
    }

    async getArtifact(id) {
        return this.get(`/api/artifacts/${id}`);
    }

    async getRecreationParams(id) {
        return this.get(`/api/artifacts/${id}/recreate`);
    }

    async updateArtifact(id, data) {
        return this.patch(`/api/artifacts/${id}`, data);
    }

    async deleteArtifact(id) {
        return this.delete(`/api/artifacts/${id}`);
    }

    async searchArtifacts(query) {
        return this.get(`/api/artifacts/search?q=${encodeURIComponent(query)}`);
    }

    async getArtifactStats() {
        return this.get('/api/artifacts/stats');
    }

    // === Settings ===
    async getSettings() {
        return this.get('/api/settings');
    }

    async updateSettings(data) {
        return this.post('/api/settings', data);
    }

    async getHealth() {
        return this.get('/api/health');
    }
}

// Global API instance
window.API = new VideoMasterAPI();
// Alias for backwards compatibility
window.api = window.API;
