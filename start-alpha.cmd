@echo off
cd /d C:\Users\Admin\alpha
if not exist ".venv\Scripts\activate.bat" (
    echo Creating virtual environment...
    python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -e "." -q
uvicorn alpha_engine.main:app --host 0.0.0.0 --port 8101
