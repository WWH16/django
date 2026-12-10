@echo off
set ROOTDIR=%~dp0

start "Django Server" cmd /k "call "%ROOTDIR%venv312\Scripts\activate" && cd /d "%ROOTDIR%." && python manage.py runserver"
start "Celery Worker" cmd /k "call "%ROOTDIR%venv312\Scripts\activate" && cd /d "%ROOTDIR%." && python -m celery -A UFP.celery worker -l info --pool=solo"
start "Celery Beat" cmd /k "call "%ROOTDIR%venv312\Scripts\activate" && cd /d "%ROOTDIR%." && python -m celery -A UFP.celery beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler --max-interval 10"

echo All services launched!
exit /b
