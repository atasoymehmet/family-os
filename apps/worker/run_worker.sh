#!/usr/bin/env bash
celery -A apps.worker.app.celery_app.celery_app worker --loglevel=info
