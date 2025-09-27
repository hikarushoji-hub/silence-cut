"""無音カットくん - Streamlit UI"""
from __future__ import annotations

import sys, tempfile
from pathlib import Path
from typing import Tuple
import streamlit as st

# ---- import path & runner ----
APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))
from handlers.silence_runner import SilenceCutResult, run_silence_cutting  # noqa: E402

# ---- page config ----
st.set_page_config(
    page_title="無音カットくん",
    page_icon="🎬",
    layout="wide",
)

# ---- Hide GitHub icon in top right ----
hide_github_style = """
<style>
/* Hide all GitHub links and icons */
a[href*="github.com"] {display: none !important;}
/* Hide Streamlit viewer badges */
.viewerBadge_container__1QSob,
.styles_viewerBadge__1yB5_,
.viewerBadge_link__1S137,
.viewerBadge_text__1JaDK {
  display: none !important;
}
/* Hide top right corner elements */
.stApp > div:first-child > div:last-child {display: none !important;}
</style>
"""
st.markdown(hide_github_style, unsafe_allow_html=True)

# ---- CSS (安全に注入: st.html が無い場合は markdown にフォールバック) ----
def inject_css(path: Path) -> None:
    if not path.exists():
        return
    css = path.read_text(encoding="utf-8")
    try:
        st.html(f"<style>{css}</style>")
    except Exception:
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

inject_css(APP_DIR / "assets" / "style.css")

# ---- Hero ----
st.markdown(
    '<div class="hero"><h1>無音カットくん</h1>'
    '<p>AIが自動で無音部分を検出・除去。高品質な動画を簡単に作成</p></div>',
    unsafe_allow_html=True
)

# ---- 設定オプション ----
def render_settings() -> Tuple[float, int, int, int]:
    """設定パネルをレンダリング"""
    st.markdown("### 無音検出設定")
    
    with st.expander("詳細設定", expanded=False):
        min_silence_duration = st.slider(
            "最小無音時間（秒）",
            min_value=0.1,
            max_value=2.0,
            value=0.3,
            step=0.1,
            help="これより短い無音は検出されません"
        )
        
        min_speech_duration_ms = st.slider(
            "最小音声時間（ミリ秒）",
            min_value=50,
            max_value=500,
            value=100,
            step=10,
            help="これより短い音声は無音として扱われます"
        )
        
        window_size_samples = st.selectbox(
            "ウィンドウサイズ",
            options=[512, 1024, 1536, 2048],
            index=2,  # 1536をデフォルト
            help="VADの分析ウィンドウサイズ（大きいほど精度が高いが処理が重い）"
        )
        
        speech_pad_ms = st.slider(
            "音声パディング（ミリ秒）",
            min_value=50,
            max_value=300,
            value=100,
            step=10,
            help="音声区間の前後に追加する余白時間"
        )
    
    # デフォルト値（expanderが閉じている場合）
    if 'min_silence_duration' not in locals():
        min_silence_duration = 0.3
        min_speech_duration_ms = 100
        window_size_samples = 1536
        speech_pad_ms = 100
    
    return min_silence_duration, min_speech_duration_ms, window_size_samples, speech_pad_ms

# 結果の保持（再実行でもプレビューを維持）
if "result_data" not in st.session_state:
    st.session_state.result_data = None

# ======================================================================
# ① 初期：結果なし → 1カラム（主導線をひとつに集約）
# ======================================================================
if st.session_state.result_data is None:

    with st.container(border=True):
        st.markdown("### 動画を選ぶ", unsafe_allow_html=True)

        # 日本語の強い説明を先に出す（uploader内の英語をカバー）
        st.caption("**ここに動画をドラッグ＆ドロップ** するか、**「ファイルを選ぶ」** をクリック")
        st.caption('推奨形式: MP4 / MOV / MKV / AVI / M4V / MPEG4　'
                   '<span class="badge">最大 300MB</span>',
                   unsafe_allow_html=True)

        uploaded_file = st.file_uploader(
            label="動画ファイル（〜300MB）",
            type=["mp4", "mov", "mkv", "avi", "m4v", "mpeg4"],
            label_visibility="collapsed",
            help="対応形式: MP4 / MOV / MKV / AVI / M4V / MPEG4。サイズが大きいほど処理に時間がかかります。"
        )

        # 設定パネル
        st.markdown("---")
        settings = render_settings()

        # Convert ボタンはアップロードされるまで無効化
        run = st.button(
            "🚀 無音カットを実行",
            type="primary",
            use_container_width=True,
            disabled=(uploaded_file is None),
        )

    with st.container(border=True):
        st.markdown("### プレビュー")
        st.markdown(
            '<div class="video-placeholder">動画を選択して「無音カットを実行」すると、ここにプレビューが表示されます</div>',
            unsafe_allow_html=True,
        )

    if run and uploaded_file is None:
        st.toast("先に動画を選択してください。", icon="⚠️")

    if run and uploaded_file is not None:
        # 長処理は status で段階表示（折りたたみ可能）
        with st.status("無音カット実行中…", expanded=False) as status:
            try:
                status.update(label="アップロード処理", state="running")
                video_bytes = uploaded_file.getvalue()
                filename = uploaded_file.name

                status.update(label="無音検出・除去", state="running")
                result: SilenceCutResult = run_silence_cutting(
                    file_bytes=video_bytes,
                    original_filename=filename,
                    min_silence_duration=settings[0],
                    min_speech_duration_ms=settings[1],
                    window_size_samples=settings[2],
                    speech_pad_ms=settings[3]
                )

                if result:
                    status.update(label="完了！", state="complete")
                    st.success("無音カットが完了しました")
                    st.session_state.result_data = result
                    st.rerun()
                else:
                    status.update(label="失敗", state="error")
                    st.error("処理に失敗しました")

            except Exception as exc:
                status.update(label="失敗", state="error")
                st.error(f"処理に失敗しました: {exc}")

# ======================================================================
# ② 結果あり：2カラム（右＝プレビュー／左＝再変換）
# ======================================================================
else:
    left, right = st.columns([0.9, 1.1], gap="large")

    with right:
        with st.container(border=True):
            st.markdown("### プレビュー")
            st.markdown('<div class="video-ready">', unsafe_allow_html=True)

            # 親幅に追従（既定 "stretch"）。固定したい場合は width=<px>
            tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
            tmp.write(st.session_state.result_data.video_bytes)
            tmp.flush()
            st.video(tmp.name, format="video/mp4")

            st.markdown("</div>", unsafe_allow_html=True)

            st.download_button(
                "⬇️ 動画をダウンロード",
                data=st.session_state.result_data.video_bytes,
                file_name=st.session_state.result_data.output_filename,
                mime="video/mp4",
                use_container_width=True,
            )

    with left:
        with st.container(border=True):
            st.markdown("### 別の動画で試す")

            st.caption("**ここに動画をドラッグ＆ドロップ** または クリックして選択")
            st.caption('<span class="badge">最大 300MB</span>　推奨: MP4 / MOV',
                       unsafe_allow_html=True)

            uploaded_file = st.file_uploader(
                label="動画ファイル（〜300MB）",
                type=["mp4", "mov", "mkv", "avi", "m4v", "mpeg4"],
                label_visibility="collapsed",
                help="別の動画を選ぶと再度無音カットを実行します"
            )

            # 設定パネル
            st.markdown("---")
            settings = render_settings()

            col_a, col_b = st.columns(2)
            with col_a:
                run_again = st.button(
                    "🔁 この設定で再実行",
                    type="primary",
                    use_container_width=True,
                    disabled=(uploaded_file is None),
                )
            with col_b:
                reset = st.button("🗑 プレビューをクリア", use_container_width=True)

            if reset:
                st.session_state.result_data = None
                st.rerun()

            if run_again and uploaded_file is not None:
                with st.status("無音カット実行中…", expanded=False) as status:
                    try:
                        status.update(label="アップロード処理", state="running")
                        video_bytes = uploaded_file.getvalue()
                        filename = uploaded_file.name

                        status.update(label="無音検出・除去", state="running")
                        result: SilenceCutResult = run_silence_cutting(
                            file_bytes=video_bytes,
                            original_filename=filename,
                            min_silence_duration=settings[0],
                            min_speech_duration_ms=settings[1],
                            window_size_samples=settings[2],
                            speech_pad_ms=settings[3]
                        )

                        if result:
                            status.update(label="完了！", state="complete")
                            st.success("無音カットが完了しました")
                            st.session_state.result_data = result
                            st.rerun()
                        else:
                            status.update(label="失敗", state="error")
                            st.error("処理に失敗しました")

                    except Exception as exc:
                        status.update(label="失敗", state="error")
                        st.error(f"処理に失敗しました: {exc}")

    # 処理結果の詳細表示
    with st.container(border=True):
        st.markdown("### 処理結果")
        
        # 基本情報
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric(
                "元の動画時間", 
                f"{st.session_state.result_data.original_duration:.1f}秒"
            )
        
        with col2:
            st.metric(
                "音声時間", 
                f"{st.session_state.result_data.speech_duration:.1f}秒"
            )
        
        with col3:
            st.metric(
                "圧縮率", 
                f"{st.session_state.result_data.compression_ratio:.1f}%"
            )
        
        # 無音区間の詳細
        if st.session_state.result_data.silence_regions:
            st.markdown("#### 検出された無音区間")
            
            # テーブル形式で表示
            silence_data = []
            for i, (start, end) in enumerate(st.session_state.result_data.silence_regions, 1):
                duration = end - start
                silence_data.append({
                    "区間": i,
                    "開始時間": f"{start:.2f}秒",
                    "終了時間": f"{end:.2f}秒",
                    "長さ": f"{duration:.2f}秒"
                })
            
            st.table(silence_data)
        else:
            st.info("無音区間は検出されませんでした")

# ---- CTA (一本に集約) ----
st.divider()
with st.container(border=True):
    st.markdown("### 技術情報")
    st.markdown(
        '<div class="cta-meta">Silero VADを使用した高精度な無音検出技術で、自然な動画編集を実現します。</div>',
        unsafe_allow_html=True
    )
