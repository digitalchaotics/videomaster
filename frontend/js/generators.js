/**
 * VideoMaster - Generators Module
 */

window.GeneratorsModule = {
    generators: [],
    falModels: [],
    currentType: 'local',
    selectedImage: null, // Store selected image file
    isBusy: false, // Track if any AI operation is in progress

    async init() {
        await this.loadGenerators();
        this.loadSettings();  // Load saved settings first
        this.setupEventListeners();
        this.updateRangeDisplays();
        this.setupImageUpload();
        this.updateImageUploadVisibility();
    },

    saveSettings() {
        const settings = {
            generatorType: this.currentType,
            selectedGenerator: document.getElementById('generator-select')?.value,
            prompt: document.getElementById('prompt-input')?.value,
            negativePrompt: document.getElementById('negative-prompt')?.value,
            duration: document.getElementById('duration')?.value,
            fps: document.getElementById('fps')?.value,
            resolution: document.getElementById('resolution')?.value,
            steps: document.getElementById('steps')?.value,
            guidance: document.getElementById('guidance')?.value,
            seed: document.getElementById('seed')?.value,
        };
        localStorage.setItem('videomaster_settings', JSON.stringify(settings));
    },

    loadSettings() {
        try {
            const saved = localStorage.getItem('videomaster_settings');
            if (!saved) return;

            const settings = JSON.parse(saved);

            // Restore generator type
            if (settings.generatorType) {
                this.currentType = settings.generatorType;
                document.querySelectorAll('.generator-tabs .tab-btn').forEach(btn => {
                    btn.classList.toggle('active', btn.dataset.type === settings.generatorType);
                });
            }

            // Wait a tick for generators to load, then restore values
            setTimeout(() => {
                if (settings.selectedGenerator) {
                    const select = document.getElementById('generator-select');
                    if (select) select.value = settings.selectedGenerator;
                }
                if (settings.prompt) document.getElementById('prompt-input').value = settings.prompt;
                if (settings.negativePrompt) document.getElementById('negative-prompt').value = settings.negativePrompt;
                if (settings.duration) document.getElementById('duration').value = settings.duration;
                if (settings.fps) document.getElementById('fps').value = settings.fps;
                if (settings.resolution) document.getElementById('resolution').value = settings.resolution;
                if (settings.steps) document.getElementById('steps').value = settings.steps;
                if (settings.guidance) document.getElementById('guidance').value = settings.guidance;
                if (settings.seed) document.getElementById('seed').value = settings.seed;

                this.updateGeneratorInfo();
                this.updateRangeDisplays();
            }, 100);
        } catch (e) {
            console.error('Failed to load settings:', e);
        }
    },

    async loadGenerators() {
        try {
            this.generators = await api.listGenerators();
            this.updateGeneratorSelect();

            try {
                this.falModels = await api.listFalModels();
            } catch (e) {
                console.log('fal.ai models not available');
            }
        } catch (error) {
            console.error('Failed to load generators:', error);
            showToast('Failed to load generators', 'error');
        }
    },

    updateGeneratorSelect() {
        const select = document.getElementById('generator-select');
        const filtered = this.generators.filter(g =>
            this.currentType === 'local' ? g.type === 'local' : g.type === 'cloud'
        );

        select.innerHTML = filtered.map(g =>
            `<option value="${g.id}">${g.name}</option>`
        ).join('');

        if (this.currentType === 'cloud' && this.falModels.length > 0) {
            select.innerHTML = this.falModels.map(m =>
                `<option value="fal:${m.id}">${m.name}</option>`
            ).join('');
        }

        this.updateGeneratorInfo();
    },

    updateGeneratorInfo() {
        const select = document.getElementById('generator-select');
        const value = select.value;
        const info = document.getElementById('generator-info');

        if (value.startsWith('fal:')) {
            const modelId = value.replace('fal:', '');
            const model = this.falModels.find(m => m.id === modelId);
            if (model) {
                const duration = parseFloat(document.getElementById('duration')?.value || 5);
                const estimatedCost = (model.cost_per_second * duration).toFixed(2);

                info.innerHTML = `
                    <strong>${model.name}</strong><br>
                    Max Duration: ${model.max_duration}s<br>
                    ${model.text_to_video ? '✓ Text-to-Video' : ''} 
                    ${model.image_to_video ? '✓ Image-to-Video' : ''}<br>
                    <strong style="color: var(--warning);">💰 Est. Cost: $${estimatedCost} (${duration}s @ $${model.cost_per_second}/s)</strong>
                `;
                // Apply fal.ai constraints
                this.applyGeneratorConstraints({
                    min_duration: 1,
                    max_duration: model.max_duration,
                    min_steps: 20,
                    max_steps: 100,
                    default_steps: 50,
                    cost_per_second: model.cost_per_second,
                    image_to_video: model.image_to_video,
                });
            }
        } else {
            const gen = this.generators.find(g => g.id === value);
            if (gen) {
                info.innerHTML = `
                    <strong>${gen.name}</strong><br>
                    VRAM: ${gen.vram_required_gb}GB | Max: ${gen.max_resolution[0]}×${gen.max_resolution[1]}<br>
                    Duration: ${gen.min_duration}s - ${gen.max_duration}s
                `;
                // Apply generator constraints
                this.applyGeneratorConstraints(gen);
            }
        }
        this.updateImageUploadVisibility();
    },

    applyGeneratorConstraints(gen) {
        // Update duration slider
        const durationSlider = document.getElementById('duration');
        if (durationSlider && gen.min_duration !== undefined) {
            durationSlider.min = gen.min_duration;
            durationSlider.max = gen.max_duration;
            durationSlider.step = 0.5;
            // Clamp current value
            const currentVal = parseFloat(durationSlider.value);
            if (currentVal < gen.min_duration) durationSlider.value = gen.min_duration;
            if (currentVal > gen.max_duration) durationSlider.value = gen.max_duration;
        }

        // Update steps slider
        const stepsSlider = document.getElementById('steps');
        if (stepsSlider && gen.min_steps !== undefined) {
            stepsSlider.min = gen.min_steps;
            stepsSlider.max = gen.max_steps;
            stepsSlider.step = 5;
            stepsSlider.value = gen.default_steps;
        }

        // Update guidance slider
        const guidanceSlider = document.getElementById('guidance');
        if (guidanceSlider && gen.min_guidance !== undefined) {
            guidanceSlider.min = gen.min_guidance;
            guidanceSlider.max = gen.max_guidance;
            guidanceSlider.step = 0.5;
            guidanceSlider.value = gen.default_guidance;
        }

        // Update resolution dropdown based on max resolution
        this.updateResolutionOptions(gen);

        // Update displays
        this.updateRangeDisplays();
    },

    updateResolutionOptions(gen) {
        const resSelect = document.getElementById('resolution');
        if (!resSelect || !gen.max_resolution) return;

        const maxW = gen.max_resolution[0];
        const maxH = gen.max_resolution[1];

        // Available resolution options
        const allResolutions = [
            { value: '512x512', label: '512 × 512 (1:1)', w: 512, h: 512 },
            { value: '768x512', label: '768 × 512 (3:2)', w: 768, h: 512 },
            { value: '832x480', label: '832 × 480 (16:9)', w: 832, h: 480 },
            { value: '480x832', label: '480 × 832 (9:16)', w: 480, h: 832 },
            { value: '1280x720', label: '1280 × 720 (HD)', w: 1280, h: 720 },
            { value: '1920x1080', label: '1920 × 1080 (FHD)', w: 1920, h: 1080 },
        ];

        // Filter based on generator's max resolution
        const validResolutions = allResolutions.filter(r => r.w <= maxW && r.h <= maxH);

        // Update dropdown
        const currentValue = resSelect.value;
        resSelect.innerHTML = validResolutions.map(r =>
            `<option value="${r.value}">${r.label}</option>`
        ).join('');

        // Try to keep current selection if valid, otherwise pick middle option
        if (validResolutions.find(r => r.value === currentValue)) {
            resSelect.value = currentValue;
        } else {
            resSelect.value = validResolutions[Math.floor(validResolutions.length / 2)].value;
        }
    },

    setupEventListeners() {
        // Tab switching
        document.querySelectorAll('.generator-tabs .tab-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.generator-tabs .tab-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                this.currentType = btn.dataset.type;
                this.updateGeneratorSelect();
                this.saveSettings();
            });
        });

        // Generator select change
        document.getElementById('generator-select').addEventListener('change', () => {
            this.updateGeneratorInfo();
            this.saveSettings();
        });

        // Range inputs
        ['duration', 'fps', 'steps', 'guidance'].forEach(id => {
            const input = document.getElementById(id);
            if (input) {
                input.addEventListener('input', () => {
                    this.updateRangeDisplays();
                    this.saveSettings();
                });
            }
        });

        // Other inputs
        ['prompt-input', 'negative-prompt', 'resolution', 'seed'].forEach(id => {
            const input = document.getElementById(id);
            if (input) {
                input.addEventListener('input', () => this.saveSettings());
                input.addEventListener('change', () => this.saveSettings());
            }
        });

        // Enhance prompt button
        document.getElementById('enhance-prompt-btn').addEventListener('click', () => this.enhancePrompt());

        // Generate button
        document.getElementById('generate-btn').addEventListener('click', () => this.generate());
    },

    setupImageUpload() {
        const dropzone = document.getElementById('image-dropzone');
        const imageInput = document.getElementById('image-input');
        const removeBtn = document.getElementById('remove-image-btn');

        // Click to upload
        dropzone.addEventListener('click', (e) => {
            if (!e.target.closest('.btn-remove-image')) {
                imageInput.click();
            }
        });

        // File input change
        imageInput.addEventListener('change', (e) => {
            if (e.target.files && e.target.files[0]) {
                this.handleImageSelect(e.target.files[0]);
            }
        });

        // Drag and drop
        dropzone.addEventListener('dragover', (e) => {
            e.preventDefault();
            dropzone.classList.add('drag-over');
        });

        dropzone.addEventListener('dragleave', () => {
            dropzone.classList.remove('drag-over');
        });

        dropzone.addEventListener('drop', (e) => {
            e.preventDefault();
            dropzone.classList.remove('drag-over');
            if (e.dataTransfer.files && e.dataTransfer.files[0]) {
                this.handleImageSelect(e.dataTransfer.files[0]);
            }
        });

        // Remove image
        removeBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            this.clearImage();
        });
    },

    handleImageSelect(file) {
        if (!file.type.startsWith('image/')) {
            showToast('Please select an image file', 'error');
            return;
        }

        this.selectedImage = file;

        // Show preview
        const reader = new FileReader();
        reader.onload = (e) => {
            document.getElementById('preview-img').src = e.target.result;
            document.getElementById('dropzone-content').style.display = 'none';
            document.getElementById('image-preview').style.display = 'block';
        };
        reader.readAsDataURL(file);
    },

    clearImage() {
        this.selectedImage = null;
        document.getElementById('image-input').value = '';
        document.getElementById('dropzone-content').style.display = 'block';
        document.getElementById('image-preview').style.display = 'none';
    },

    updateImageUploadVisibility() {
        const select = document.getElementById('generator-select');
        const value = select.value;
        const uploadSection = document.getElementById('image-upload-section');

        let supportsI2V = false;

        if (value.startsWith('fal:')) {
            const modelId = value.replace('fal:', '');
            const model = this.falModels.find(m => m.id === modelId);
            supportsI2V = model?.image_to_video || false;
        } else {
            const gen = this.generators.find(g => g.id === value);
            // Fix: image_to_video is at top level in API response, not in capabilities object
            supportsI2V = gen?.image_to_video || false;
        }

        uploadSection.style.display = supportsI2V ? 'block' : 'none';
        if (!supportsI2V) {
            this.clearImage();
        }
    },

    updateRangeDisplays() {
        const duration = document.getElementById('duration');
        const fps = document.getElementById('fps');
        const steps = document.getElementById('steps');
        const guidance = document.getElementById('guidance');

        if (duration) document.getElementById('duration-value').textContent = `${duration.value}s`;
        if (fps) {
            document.getElementById('fps-value').textContent = fps.value;
            // Calculate and display total frames
            const totalFrames = Math.round(parseFloat(duration?.value || 5) * parseInt(fps.value));
            const totalFramesEl = document.getElementById('total-frames');
            if (totalFramesEl) totalFramesEl.textContent = totalFrames;
        }
        if (steps) document.getElementById('steps-value').textContent = steps.value;
        if (guidance) document.getElementById('guidance-value').textContent = guidance.value;

        // Update cost estimate for fal.ai when duration changes
        const select = document.getElementById('generator-select');
        if (select && select.value.startsWith('fal:')) {
            this.updateGeneratorInfo();
            this.updateImageUploadVisibility();
        }
    },

    async enhancePrompt() {
        const promptInput = document.getElementById('prompt-input');
        const prompt = promptInput.value.trim();

        if (!prompt) {
            showToast('Enter a prompt first', 'warning');
            return;
        }

        const btn = document.getElementById('enhance-prompt-btn');
        btn.disabled = true;
        btn.textContent = '⏳ Enhancing...';

        try {
            const result = await api.enhancePrompt(prompt, '', '');
            promptInput.value = result.enhanced;
            showToast('Prompt enhanced!', 'success');
        } catch (error) {
            showToast('Failed to enhance prompt', 'error');
        } finally {
            btn.disabled = false;
            btn.textContent = '✨ Enhance with AI';
        }
    },

    async generate() {
        const generatorSelect = document.getElementById('generator-select');
        const prompt = document.getElementById('prompt-input').value.trim();

        if (!prompt) {
            showToast('Please enter a prompt', 'warning');
            return;
        }

        // Check if image is required for I2V
        const value = generatorSelect.value;
        let requiresImage = false;
        if (value.startsWith('fal:')) {
            const modelId = value.replace('fal:', '');
            const model = this.falModels.find(m => m.id === modelId);
            requiresImage = model?.image_to_video && !model?.text_to_video;
        }

        if (requiresImage && !this.selectedImage) {
            showToast('This generator requires a source image', 'warning');
            return;
        }

        try {
            const duration = parseFloat(document.getElementById('duration').value);
            const resolution = document.getElementById('resolution').value;
            const [width, height] = resolution.split('x').map(Number);

            const params = {
                generator: generatorSelect.value,
                prompt,
                negative_prompt: document.getElementById('negative-prompt').value,
                duration,
                width,
                height,
                steps: parseInt(document.getElementById('steps').value),
                guidance: parseFloat(document.getElementById('guidance').value),
                seed: parseInt(document.getElementById('seed').value)
            };

            // Handle image upload if present
            if (this.selectedImage) {
                // Convert image to base64
                const reader = new FileReader();
                const imageData = await new Promise((resolve) => {
                    reader.onload = (e) => resolve(e.target.result);
                    reader.readAsDataURL(this.selectedImage);
                });
                params.image_data = imageData;
            }

            showToast('Generation queued...', 'info');
            const response = await api.generate(params);
            const jobId = response.job_id; // API returns {job_id: "...", status: "..."}
            showToast('Video generation started!', 'success');

            // Add job to queue manager
            if (window.queueManager) {
                window.queueManager.jobs.set(jobId, {
                    params,
                    progress: 0,
                    status: 'queued',
                    message: 'Job queued'
                });
                window.queueManager.renderQueue();
            }

            // Show queue panel
            document.getElementById('queue-panel').style.display = 'block';

            // Poll for completion to show result
            this.watchJob(jobId);

        } catch (error) {
            console.error('Generation error:', error);
            showToast(error.message || 'Failed to start generation', 'error');
        } finally {
            generateBtn.textContent = originalText;
            generateBtn.disabled = false;
            enhanceBtn.disabled = false;
            this.isBusy = false;
        }
    },

    async watchJob(jobId) {
        // Watch job until completion
        const checkStatus = async () => {
            try {
                const job = await API.getJobStatus(jobId);

                if (job.status === 'completed' && job.result) {
                    this.showResult(job.result);
                    showToast('Video generated!', 'success');
                    return true;
                } else if (job.status === 'failed') {
                    showToast(job.error || 'Generation failed', 'error');
                    return true;
                } else if (job.status === 'cancelled') {
                    return true;
                }
                return false;
            } catch (e) {
                return false;
            }
        };

        // Poll every 2 seconds
        const interval = setInterval(async () => {
            const done = await checkStatus();
            if (done) clearInterval(interval);
        }, 2000);
    },

    showResult(result) {
        const previewArea = document.getElementById('preview-area');

        if (result.video_path) {
            // Convert path to URL
            const videoUrl = result.video_path.replace(/\\/g, '/').replace(/^.*\/artifacts\//, '/artifacts/');

            previewArea.innerHTML = `
                <video controls autoplay>
                    <source src="${videoUrl}" type="video/mp4">
                </video>
            `;
        }

        // Update recent generations
        this.refreshRecent();
    },

    async refreshRecent() {
        try {
            const artifacts = await api.listArtifacts({ limit: 8 });
            const grid = document.getElementById('recent-grid');

            grid.innerHTML = artifacts.map(a => {
                if (!a.thumbnail_path) return '';
                const thumbUrl = a.thumbnail_path.replace(/\\/g, '/').replace(/^.*\/artifacts\//, '/artifacts/');
                return `
                    <div class="recent-item" data-id="${a.id}">
                        <img src="${thumbUrl}" alt="${a.prompt.substring(0, 50)}">
                    </div>
                `;
            }).join('');

            // Click handlers
            grid.querySelectorAll('.recent-item').forEach(item => {
                item.addEventListener('click', () => {
                    const id = item.dataset.id;
                    if (window.GalleryModule) {
                        window.GalleryModule.showArtifact(id);
                    }
                });
            });
        } catch (error) {
            console.error('Failed to load recent generations:', error);
        }
    }
};
