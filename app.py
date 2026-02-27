import warnings
warnings.filterwarnings('ignore')

import streamlit as st
from layouts import show_dashboard
import sys
import os

def run_server():
    """Запуск Streamlit сервера"""
    show_dashboard()

def main():
    """Точка входа для продакшн"""
    # Проверяем аргументы командной строки
    if len(sys.argv) > 1 and sys.argv[1] == 'serve':
        # Запускаем сервер
        os.system(f'streamlit run {__file__} --server.port=8501')
    else:
        # Обычный запуск приложения
        run_server()

if __name__ == '__main__':
    main()
