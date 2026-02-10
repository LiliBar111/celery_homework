import os
import uuid
from io import BytesIO
from flask import Flask, request, jsonify, send_file
from werkzeug.utils import secure_filename
from celery import Celery
from upscale import upscale_bytes

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get('SECRET_KEY', 'dev-secret-key'),
    UPLOAD_FOLDER=os.environ.get('UPLOAD_FOLDER', 'uploads'),
    PROCESSED_FOLDER=os.environ.get('PROCESSED_FOLDER', 'processed'),
    MAX_CONTENT_LENGTH=16 * 1024 * 1024,  # 16MB max file
    CELERY_BROKER_URL=os.environ.get('REDIS_URL', 'redis://localhost:6379/0'),
    CELERY_RESULT_BACKEND=os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['PROCESSED_FOLDER'], exist_ok=True)

celery = Celery(
    app.name,
    broker=app.config['CELERY_BROKER_URL'],
    backend=app.config['CELERY_RESULT_BACKEND']
)
celery.conf.update(app.config)

tasks_store = {}


@celery.task(bind=True)
def process_image_task(self, image_data: bytes, filename: str):
    try:
        processed_bytes = upscale_bytes(image_data)

        processed_filename = f"{uuid.uuid4().hex}_{filename}"
        processed_path = os.path.join(
            app.config['PROCESSED_FOLDER'],
            processed_filename
        )

        with open(processed_path, 'wb') as f:
            f.write(processed_bytes)

        return {
            'status': 'SUCCESS',
            'filename': processed_filename,
            'message': 'Image processed successfully'
        }
    except Exception as e:
        return {
            'status': 'FAILURE',
            'filename': None,
            'message': str(e)
        }


@app.route('/upscale', methods=['POST'])
def upscale_image():
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400

    file = request.files['image']

    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not file.content_type.startswith('image/'):
        return jsonify({'error': 'File must be an image'}), 400

    filename = secure_filename(file.filename)
    image_data = file.read()

    task = process_image_task.apply_async(args=[image_data, filename])

    tasks_store[task.id] = {
        'status': task.status,
        'filename': filename,
        'result': None
    }

    return jsonify({'task_id': task.id}), 202


@app.route('/tasks/<task_id>', methods=['GET'])
def get_task_status(task_id):
    task = process_image_task.AsyncResult(task_id)

    if task.state == 'PENDING':
        response = {
            'status': 'PENDING',
            'message': 'Task is pending'
        }
    elif task.state == 'SUCCESS':
        result = task.result
        if result['status'] == 'SUCCESS':
            response = {
                'status': 'SUCCESS',
                'message': result['message'],
                'processed_file': f"/processed/{result['filename']}"
            }
            tasks_store[task_id]['result'] = result
            tasks_store[task_id]['status'] = 'SUCCESS'
        else:
            response = {
                'status': 'FAILURE',
                'message': result['message']
            }
    elif task.state == 'FAILURE':
        response = {
            'status': 'FAILURE',
            'message': str(task.info)
        }
    else:
        response = {
            'status': task.state,
            'message': 'Task is still processing'
        }

    return jsonify(response)


@app.route('/processed/<filename>', methods=['GET'])
def get_processed_file(filename):
    filename = secure_filename(filename)
    filepath = os.path.join(app.config['PROCESSED_FOLDER'], filename)

    if not os.path.exists(filepath):
        return jsonify({'error': 'File not found'}), 404

    return send_file(
        filepath,
        mimetype='image/png',
        as_attachment=True,
        download_name=filename
    )


@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy'})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)