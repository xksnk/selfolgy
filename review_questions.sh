#!/bin/bash

# Скрипт для запуска ручной проверки вопросов программ Selfology
# Использование: ./review_questions.sh

cd /home/ksnk/platforms/selfology-bot
source venv/bin/activate
python scripts/manual_question_review.py
