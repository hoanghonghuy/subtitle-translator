document.addEventListener('DOMContentLoaded', function() {
    // Load configuration
    loadConfig();
    
    // Set up event listeners
    document.getElementById('configForm').addEventListener('submit', saveConfig);
    document.getElementById('uploadForm').addEventListener('submit', uploadFile);
    document.getElementById('testConnection').addEventListener('click', testConnection);
    
    // Load configuration from server
    function loadConfig() {
        fetch('/api/config')
            .then(response => response.json())
            .then(config => {
                // Cập nhật các trường form với giá trị từ config
                if (config.provider) document.getElementById('provider').value = config.provider;
                if (config.base_url) document.getElementById('base_url').value = config.base_url;
                if (config.model) document.getElementById('model').value = config.model;
                if (config.target_language) document.getElementById('target_language').value = config.target_language;
                if (config.language) document.getElementById('language').value = config.language;
                if (config.api_key) {
                    // Không hiển thị API key hoàn toàn, chỉ hiển thị phần đầu và dấu *
                    const apiKeyInput = document.getElementById('api_key');
                    if (apiKeyInput) {
                        if (config.api_key.length > 4) {
                            apiKeyInput.value = config.api_key.substring(0, 4) + '*'.repeat(Math.max(0, config.api_key.length - 4));
                        } else {
                            apiKeyInput.value = '*'.repeat(config.api_key.length);
                        }
                    }
                }
            })
            .catch(error => {
                showConfigStatus('Error loading configuration: ' + error, 'danger');
            });
    }

    // Thêm API key field vào form nếu chưa tồn tại
    window.addEventListener('DOMContentLoaded', function() {
        const configForm = document.getElementById('configForm');
        if (configForm && !document.getElementById('api_key')) {
            // Tạo trường nhập API key
            const apiKeyDiv = document.createElement('div');
            apiKeyDiv.className = 'mb-3';
            apiKeyDiv.innerHTML = `
                <label for="api_key" class="form-label">API Key</label>
                <input type="password" class="form-control" id="api_key" name="api_key" placeholder="Enter your API key">
                <div class="form-text">Your API key is stored securely and only used for translation requests</div>
            `;
            
            // Chèn trước nút submit
            const submitButtons = configForm.querySelector('.d-grid');
            if (submitButtons) {
                configForm.insertBefore(apiKeyDiv, submitButtons);
            } else {
                configForm.appendChild(apiKeyDiv);
            }
        }
    });
    
    // Save configuration
    function saveConfig(e) {
        e.preventDefault();
        
        const config = {
            provider: document.getElementById('provider').value,
            base_url: document.getElementById('base_url').value,
            model: document.getElementById('model').value,
            target_language: document.getElementById('target_language').value,
            language: document.getElementById('language').value,
            api_key: document.getElementById('api_key').value
        };
        
        fetch('/api/config', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(config)
        })
        .then(response => response.json())
        .then(data => {
            showConfigStatus('Configuration saved successfully!', 'success');
        })
        .catch(error => {
            showConfigStatus('Error saving configuration: ' + error, 'danger');
        });
    }
    
    // Test connection
    function testConnection() {
        document.getElementById('testConnection').disabled = true;
        document.getElementById('testConnection').textContent = 'Testing...';
        
        fetch('/api/test_connection', {
            method: 'POST'
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                showConfigStatus(data.message, 'success');
            } else {
                showConfigStatus(data.message, 'danger');
            }
        })
        .catch(error => {
            showConfigStatus('Connection test failed: ' + error, 'danger');
        })
        .finally(() => {
            document.getElementById('testConnection').disabled = false;
            document.getElementById('testConnection').textContent = 'Test Connection';
        });
    }
    
    // Upload file and start translation
    function uploadFile(e) {
        e.preventDefault();
        
        const fileInput = document.getElementById('srtFile');
        const file = fileInput.files[0];
        
        if (!file) {
            showUploadStatus('Please select a file to upload', 'danger');
            return;
        }
        
        const formData = new FormData();
        formData.append('file', file);
        
        showUploadStatus('Uploading file...', 'info');
        
        fetch('/api/upload', {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                showUploadStatus(data.error, 'danger');
                return;
            }
            
            showUploadStatus('File uploaded successfully. Starting translation...', 'success');
            startTranslation(data.filename);
        })
        .catch(error => {
            showUploadStatus('Upload failed: ' + error, 'danger');
        });
    }
    
    // Start translation process
    function startTranslation(filename) {
        const targetLanguage = document.getElementById('target_language').value;
        const linesPerChunk = document.getElementById('linesPerChunk').value;
        
        const data = {
            filename: filename,
            target_language: targetLanguage,
            lines_per_chunk: parseInt(linesPerChunk)
        };
        
        fetch('/api/translate', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        })
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                showUploadStatus('Failed to start translation: ' + data.error, 'danger');
                return;
            }
            
            // Show status panel
            document.getElementById('statusPanel').style.display = 'block';
            document.getElementById('statusText').textContent = 'Translation started. Processing...';
            document.getElementById('progressBar').style.width = '10%';
            
            // Start polling for status
            const jobId = data.job_id;
            pollStatus(jobId);
        })
        .catch(error => {
            showUploadStatus('Failed to start translation: ' + error, 'danger');
        });
    }
    
    // Poll for translation status
    function pollStatus(jobId) {
        fetch(`/api/status/${jobId}`)
            .then(response => response.json())
            .then(data => {
                if (data.error) {
                    document.getElementById('statusText').textContent = 'Error: ' + data.error;
                    document.getElementById('progressBar').style.width = '100%';
                    document.getElementById('progressBar').classList.add('bg-danger');
                    return;
                }
                
                document.getElementById('statusText').textContent = `Status: ${data.status}`;
                
                // Update progress bar
                let progress = 0;
                if (data.status === 'pending') {
                    progress = 10;
                } else if (data.status === 'processing') {
                    progress = 50;
                } else if (data.status === 'completed') {
                    progress = 100;
                    document.getElementById('progressBar').classList.add('bg-success');
                    document.getElementById('statusText').textContent = 'Translation completed successfully!';
                    
                    // Show download link
                    const downloadLink = document.getElementById('downloadLink');
                    downloadLink.href = `/api/download/${data.result_file}`;
                    downloadLink.textContent = `Download ${data.result_file}`;
                    document.getElementById('resultArea').style.display = 'block';
                } else if (data.status === 'failed') {
                    progress = 100;
                    document.getElementById('progressBar').classList.add('bg-danger');
                    document.getElementById('statusText').textContent = `Translation failed: ${data.error}`;
                }
                
                document.getElementById('progressBar').style.width = `${progress}%`;
                
                // Continue polling if not completed or failed
                if (data.status !== 'completed' && data.status !== 'failed') {
                    setTimeout(() => pollStatus(jobId), 2000);
                }
            })
            .catch(error => {
                document.getElementById('statusText').textContent = 'Error checking status: ' + error;
            });
    }
    
    // Show configuration status message
    function showConfigStatus(message, type) {
        const statusDiv = document.getElementById('configStatus');
        statusDiv.className = `alert alert-${type} mt-3`;
        statusDiv.textContent = message;
        
        // Auto-hide success messages
        if (type === 'success') {
            setTimeout(() => {
                statusDiv.style.display = 'none';
            }, 3000);
        } else {
            statusDiv.style.display = 'block';
        }
    }
    
    // Show upload status message
    function showUploadStatus(message, type) {
        const statusDiv = document.getElementById('uploadStatus');
        statusDiv.className = `alert alert-${type} mt-3`;
        statusDiv.textContent = message;
        statusDiv.style.display = 'block';
    }
});