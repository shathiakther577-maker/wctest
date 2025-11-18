#!/usr/bin/env python3
"""Wrapper для запуска telegram polling"""
import sys
import os

# Добавляем путь к проекту
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Импортируем и запускаем telegram_polling
from handlers.telegram_polling import telegram_polling
import asyncio

if __name__ == "__main__":
    asyncio.run(telegram_polling())

