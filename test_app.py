import pytest
import io
import json
from PIL import Image
from app import app as flask_app


@pytest.fixture
def app():
    flask_app.config['TESTING'] = True
    flask_app.config['UPLOAD_FOLDER'] = 'test_uploads'
    flask_app.config['PROCESSED_FOLDER'] = 'test_processed'
    return flask_app


@pytest.fixture
def client(app):
    return app.test_client()


def create_test_image():
    img = Image.new('RGB', (100, 100), color='red')
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='PNG')
    img_byte_arr.seek(0)
    return img_byte_arr


def test_health_check(client):
    response = client.get('/health')
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['status'] == 'healthy'


def test_upscale_no_file(client):
    response = client.post('/upscale')
    assert response.status_code == 400
    data = json.loads(response.data)
    assert 'error' in data


def test_upscale_invalid_file(client):
    data = {
        'image': (io.BytesIO(b'not an image'), 'test.txt')
    }
    response = client.post('/upscale', data=data)
    assert response.status_code == 400


def test_get_nonexistent_task(client):
    response = client.get('/tasks/nonexistent')
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['status'] in ['PENDING', 'FAILURE']


def test_get_nonexistent_file(client):
    response = client.get('/processed/nonexistent.png')
    assert response.status_code == 404


if __name__ == '__main__':
    pytest.main()