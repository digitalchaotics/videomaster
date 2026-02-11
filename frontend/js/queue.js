// Queue Manager - handles generation job queue UI

class QueueManager {
    constructor() {
        this.jobs = new Map();
        this.ws = null;
        this.pollInterval = null;
        this.connectWebSocket();
        this.loadJobs(); // Load existing jobs on page load
    }

    async loadJobs() {
        try {
            const jobs = await API.listJobs();
            // Only load active jobs (queued or running)
            for (const job of jobs) {
                if (job.status === 'queued' || job.status === 'running') {
                    this.jobs.set(job.job_id, {
                        params: {
                            generator: job.generator_id,
                            prompt: job.prompt
                        },
                        progress: job.progress,
                        status: job.status,
                        message: job.progress_message || 'Processing...'
                    });
                }
            }
            this.renderQueue();
        } catch (e) {
            console.error('Failed to load jobs:', e);
        }
    }

    connectWebSocket() {
        const wsUrl = `ws://${window.location.host}/api/generators/ws/queue`;
        this.ws = new WebSocket(wsUrl);

        this.ws.onopen = () => {
            console.log('Queue WebSocket connected');
        };

        this.ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleProgressUpdate(data.job_id, data.progress, data.message);
        };

        this.ws.onerror = () => {
            console.warn('WebSocket error, falling back to polling');
            this.startPolling();
        };

        this.ws.onclose = () => {
            console.log('WebSocket closed, reconnecting in 3s...');
            setTimeout(() => this.connectWebSocket(), 3000);
        };
    }

    startPolling() {
        if (this.pollInterval) return;

        this.pollInterval = setInterval(async () => {
            for (const jobId of this.jobs.keys()) {
                try {
                    const job = await API.getJobStatus(jobId);
                    this.handleProgressUpdate(jobId, job.progress, job.progress_message);

                    if (job.status === 'completed' || job.status === 'failed' || job.status === 'cancelled') {
                        this.jobs.delete(jobId);
                    }
                } catch (e) {
                    console.error('Failed to poll job:', e);
                }
            }

            if (this.jobs.size === 0 && this.pollInterval) {
                clearInterval(this.pollInterval);
                this.pollInterval = null;
            }
        }, 2000);
    }

    async submitJob(params) {
        // Call API to submit job
        const response = await API.generate(params);
        const jobId = response.job_id;

        // Track this job
        this.jobs.set(jobId, {
            params,
            progress: 0,
            status: 'queued',
            message: 'Job queued'
        });

        this.renderQueue();
        return jobId;
    }

    handleProgressUpdate(jobId, progress, message) {
        const job = this.jobs.get(jobId);
        if (job) {
            job.progress = progress;
            job.message = message;
            this.renderQueue();
        }
    }

    async cancelJob(jobId) {
        try {
            await API.cancelJob(jobId);
            this.jobs.delete(jobId);
            this.renderQueue();
            showToast('Job cancelled', 'info');
        } catch (e) {
            showToast('Failed to cancel job', 'error');
        }
    }

    renderQueue() {
        const queueList = document.getElementById('queue-list');
        const queuePanel = document.getElementById('queue-panel');

        if (!queueList) return;

        if (this.jobs.size === 0) {
            queueList.innerHTML = '<div class="queue-empty">No active jobs</div>';
            if (queuePanel) queuePanel.style.display = 'none';
            return;
        }

        // Show panel when there are jobs
        if (queuePanel) queuePanel.style.display = 'block';

        const items = Array.from(this.jobs.entries()).map(([jobId, job]) => {
            const progressPercent = Math.round(job.progress * 100);

            return `
                <div class="queue-item" data-job-id="${jobId}">
                    <div class="queue-item-header">
                        <div class="queue-item-title">${job.params.generator} - ${job.params.prompt.substring(0, 40)}...</div>
                        <button class="queue-item-cancel" onclick="queueManager.cancelJob('${jobId}')">✕</button>
                    </div>
                    <div class="queue-item-progress">
                        <div class="progress-bar">
                            <div class="progress-fill" style="width: ${progressPercent}%"></div>
                        </div>
                        <div class="progress-text">${progressPercent}%</div>
                    </div>
                    <div class="queue-item-message">${job.message}</div>
                </div>
            `;
        }).join('');

        queueList.innerHTML = items;
    }
}

// Create global instance
window.QueueManager = QueueManager;
window.queueManager = new QueueManager();

// Global instance
const queueManager = new QueueManager();
