# 無音カットくん

Silero VADを使用した高精度な無音検出・除去Webアプリケーション

## 🎯 機能

- **高精度無音検出**: Silero VAD v5によるAI無音検出
- **リアルタイム処理**: プログレスバー付きの処理状況表示
- **設定可能**: 閾値や最小無音時間を調整可能
- **プレビュー機能**: 処理結果を即座にプレビュー
- **ワンクリックダウンロード**: 無音除去動画を簡単ダウンロード

## 🚀 クイックスタート

### 1. リポジトリをクローン

```bash
git clone https://github.com/hikarushoji-hub/silence-cut.git
cd silence-cut
```

### 2. 仮想環境を作成・有効化

```bash
python3.11 -m venv venv
source venv/bin/activate  # macOS/Linux
# または
venv\Scripts\activate     # Windows
```

### 3. 依存関係をインストール

```bash
pip install -r requirements.txt
```

### 4. アプリを起動

```bash
streamlit run streamlit_app.py
```

### 5. ブラウザでアクセス

自動的にブラウザが開き、`http://localhost:8501` でアクセスできます。

## 📋 使用方法

1. **動画をアップロード**: 対応形式（MP4, MOV, MKV, AVI, M4V, MPEG4）の動画をドラッグ&ドロップ
2. **設定を調整**: 必要に応じて無音検出の設定を調整
3. **実行**: 「無音カットを実行」ボタンをクリック
4. **プレビュー**: 処理結果をプレビューで確認
5. **ダウンロード**: 無音除去動画をダウンロード

## ⚙️ 設定オプション

- **最小無音時間**: 検出する最小の無音時間（0.1-2.0秒）
- **最小音声時間**: 音声として認識する最小時間（50-500ms）
- **ウィンドウサイズ**: VADの分析ウィンドウサイズ（512-2048）
- **音声パディング**: 音声区間の前後の余白時間（50-300ms）

## 📁 ファイル構成

```
silence-cut/
├── streamlit_app.py              # メインStreamlitアプリ
├── requirements.txt              # 依存関係
├── run.sh                       # 起動スクリプト（macOS/Linux）
├── silero_silence_detector.py   # Silero VAD実装
├── assets/
│   └── style.css                # CSSスタイル
└── handlers/
    └── silence_runner.py        # 無音カット処理ロジック
```

## 🔧 技術スタック

- **Streamlit**: Web UIフレームワーク
- **Silero VAD**: 高精度無音検出AI
- **FFmpeg**: 動画処理
- **Python 3.11**: バックエンド処理

## 📊 対応形式

- **入力**: MP4, MOV, MKV, AVI, M4V, MPEG4
- **出力**: MP4（H.264/AAC）
- **最大ファイルサイズ**: 300MB

## 🐛 トラブルシューティング

### Python 3.11が必要
このアプリはPython 3.11で動作します。他のバージョンでは依存関係の競合が発生する可能性があります。

### FFmpegが見つからない
```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt update && sudo apt install ffmpeg

# Windows
choco install ffmpeg
```

### NumPyの警告について
NumPy 2.xとの互換性警告が表示される場合がありますが、動作には影響ありません。

## 📝 ライセンス

MIT License

## 🤝 コントリビューション

プルリクエストを歓迎します！

## 📞 サポート

問題が発生した場合は、GitHubのIssuesで報告してください。