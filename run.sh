#!/bin/bash
# 無音カットくん - Streamlitアプリ起動スクリプト

echo "🎬 無音カットくんを起動中..."

# 依存関係をインストール
echo "📦 依存関係をインストール中..."
pip install -r requirements_app.txt

# Streamlitアプリを起動
echo "🚀 Streamlitアプリを起動中..."
streamlit run streamlit_app.py
