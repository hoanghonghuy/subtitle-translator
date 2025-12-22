from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import uuid
import threading
import traceback
from pathlib import Path

# Thêm đường dẫn src vào sys.path để có thể import các module hiện có
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

# Import các module từ dự án hiện tại
try:
    import app_config
    import i18n
    import translate_app
    import split_srt
    import merge_srt
    import smart_batch_translator
    from cli import _quick_translate
except Exception as e:
    print(f"Error importing modules: {e}")
    print(f"Current path: {sys.path}")
    raise

app = Flask(__name__)
CORS(app)

# Cấu hình
UPLOAD_FOLDER = 'web_app/static/uploads'
DOWNLOAD_FOLDER = 'web_app/static/downloads'
ALLOWED_EXTENSIONS = {'srt'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['DOWNLOAD_FOLDER'] = DOWNLOAD_FOLDER

# Đảm bảo các thư mục tồn tại
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

# Trạng thái dịch
translation_jobs = {}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_config():
    """Lấy cấu hình hiện tại từ file config"""
    cfg = app_config.load_config()
    # Đảm bảo trả về tất cả các trường với giá trị mặc định nếu không tồn tại
    return {
        'provider': cfg.get('provider', 'openai-compatible'),
        'base_url': cfg.get('base_url', 'http://localhost:8317/v1'),
        'model': cfg.get('model', 'gpt-5.2'),
        'target_language': cfg.get('target_language', 'Vietnamese'),
        'language': cfg.get('language', 'en'),
        'api_key': cfg.get('api_key', '')
    }

def update_config(config_data):
    """Cập nhật cấu hình và lưu vào file"""
    # Lọc bỏ các trường rỗng hoặc không hợp lệ
    valid_config = {}
    for key in ['provider', 'base_url', 'model', 'target_language', 'language', 'api_key']:
        if key in config_data and config_data[key] is not None and config_data[key] != '':
            valid_config[key] = config_data[key]
    
    # Cập nhật cấu hình
    app_config.update_config(**valid_config)
    
    # Trả về cấu hình đã cập nhật
    return get_config()

def perform_translation(job_id, file_path, target_language, lines_per_chunk=2000):
    """Thực hiện dịch phụ đề"""
    try:
        # Tạo thư mục làm việc
        work_dir = f"web_app/temp_work_{job_id}"
        os.makedirs(work_dir, exist_ok=True)
        
        # Tạo đường dẫn đầu ra
        output_filename = f"translated_{os.path.basename(file_path)}"
        output_path = os.path.join(DOWNLOAD_FOLDER, output_filename)
        
        # Cập nhật trạng thái
        translation_jobs[job_id]['status'] = 'processing'
        translation_jobs[job_id]['progress'] = 0
        
        # Gọi hàm dịch từ cli
        result = _quick_translate(
            selected_path=file_path,
            lines_per_chunk=lines_per_chunk,
            keep_temp=False,
            output_file=output_path,
            reset=False
        )
        
        if result == 0:
            translation_jobs[job_id]['status'] = 'completed'
            translation_jobs[job_id]['result_file'] = output_filename
            translation_jobs[job_id]['progress'] = 100
        else:
            translation_jobs[job_id]['status'] = 'failed'
            translation_jobs[job_id]['error'] = f"Translation failed with code: {result}"
            
    except Exception as e:
        translation_jobs[job_id]['status'] = 'failed'
        translation_jobs[job_id]['error'] = str(e)
        translation_jobs[job_id]['traceback'] = traceback.format_exc()
    finally:
        # Dọn dẹp
        if 'work_dir' in locals():
            try:
                import shutil
                shutil.rmtree(work_dir, ignore_errors=True)
            except:
                pass

@app.route('/')
def index():
    """Trang chủ"""
    # Đảm bảo đọc cấu hình từ file trước khi render
    config = get_config()
    return render_template('index.html', config=config)

@app.route('/api/config', methods=['GET', 'POST'])
def api_config():
    """API để lấy và cập nhật cấu hình"""
    if request.method == 'POST':
        config_data = request.json
        updated_config = update_config(config_data)
        return jsonify(updated_config)
    else:
        return jsonify(get_config())

@app.route('/api/upload', methods=['POST'])
def upload_file():
    """API để upload file SRT"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    
    if file and allowed_file(file.filename):
        # Tạo tên file duy nhất
        filename = str(uuid.uuid4()) + '_' + file.filename
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        return jsonify({
            'filename': filename,
            'filepath': filepath
        })
    
    return jsonify({'error': 'File type not allowed'}), 400

@app.route('/api/translate', methods=['POST'])
def start_translation():
    """Bắt đầu quá trình dịch"""
    data = request.json
    filename = data.get('filename')
    target_language = data.get('target_language', 'Vietnamese')
    lines_per_chunk = data.get('lines_per_chunk', 2000)
    
    if not filename:
        return jsonify({'error': 'No filename provided'}), 400
    
    # Tạo job ID
    job_id = str(uuid.uuid4())
    
    # Tạo bản ghi job
    translation_jobs[job_id] = {
        'status': 'pending',
        'progress': 0,
        'filename': filename,
        'target_language': target_language,
        'started_at': os.times()[4],
        'result_file': None,
        'error': None
    }
    
    # Lấy đường dẫn file
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    
    # Bắt đầu thread dịch
    thread = threading.Thread(
        target=perform_translation,
        args=(job_id, filepath, target_language, lines_per_chunk)
    )
    thread.start()
    
    return jsonify({'job_id': job_id})

@app.route('/api/status/<job_id>')
def get_status(job_id):
    """Lấy trạng thái dịch"""
    if job_id not in translation_jobs:
        return jsonify({'error': 'Job not found'}), 404
    
    return jsonify(translation_jobs[job_id])

@app.route('/api/download/<filename>')
def download_file(filename):
    """Tải file đã dịch"""
    return send_from_directory(app.config['DOWNLOAD_FOLDER'], filename)

@app.route('/api/test_connection', methods=['POST'])
def test_connection():
    """Kiểm tra kết nối đến API dịch"""
    try:
        # Reuse logic from cli._cmd_doctor
        cfg = app_config.load_config()
        provider = cfg.get("provider")
        
        if provider == "openai-compatible":
            base_url = cfg.get("base_url")
            api_key = cfg.get("api_key")
            
            if not base_url:
                return jsonify({'success': False, 'message': i18n.t('missing_base_url')})
            
            import urllib.request
            import json
            
            url = base_url.rstrip("/") + "/models"
            req = urllib.request.Request(url, method="GET")
            
            if api_key:
                req.add_header("Authorization", f"Bearer {api_key}")
            
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    if resp.status == 200:
                        data = json.loads(resp.read().decode("utf-8"))
                        model_count = len(data.get("data", []))
                        return jsonify({
                            'success': True, 
                            'message': f"{i18n.t('doctor_ok')}! {i18n.t('doctor_models_title')}: {model_count}"
                        })
            except Exception as e:
                return jsonify({'success': False, 'message': f"{i18n.t('connection_failed')}: {str(e)}"})
        else:
            return jsonify({
                'success': True, 
                'message': i18n.t('provider_gemini_selected')
            })
            
    except Exception as e:
        return jsonify({'success': False, 'message': f"{i18n.t('error_label')}: {str(e)}"})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)