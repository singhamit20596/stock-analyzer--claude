#!/bin/bash
# Forgot your password? Double-click this file to set a new one.
cd "$(dirname "$0")/backend" || exit 1
./venv/bin/python reset_password.py
echo
read -r -p "Press Return to close..." _
