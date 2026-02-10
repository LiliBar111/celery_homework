import os
from app import celery, app

if __name__ == '__main__':
    with app.app_context():
        worker = celery.Worker(
            loglevel='INFO',
            hostname='worker@%h'
        )
        worker.start()