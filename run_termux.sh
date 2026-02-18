#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"

pkg update -y >/dev/null 2>&1 || true
pkg install -y python >/dev/null 2>&1 || true

python -m venv .venv || true
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt

python app.py
