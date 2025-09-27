"""無音カット処理のランナー"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple, Optional
import streamlit as st

# 既存のSilero VAD実装をインポート
current_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(current_dir))

try:
    from silero_silence_detector import (
        convert_video_to_wav,
        detect_silence_regions_silero,
        extract_speech_segments
    )
    from silero_vad import load_silero_vad, read_audio, get_speech_timestamps
except ImportError as e:
    st.error(f"Silero VADモジュールのインポートに失敗しました: {e}")
    st.stop()


class SilenceCutResult(NamedTuple):
    """無音カット結果"""
    video_bytes: bytes
    output_filename: str
    original_duration: float
    speech_duration: float
    silence_duration: float
    compression_ratio: float
    silence_regions: list
    speech_timestamps: list


def run_silence_cutting(
    file_bytes: bytes,
    original_filename: str,
    min_silence_duration: float = 0.3,
    min_speech_duration_ms: int = 100,
    window_size_samples: int = 1536,
    speech_pad_ms: int = 100
) -> Optional[SilenceCutResult]:
    """
    無音カット処理を実行
    
    Args:
        file_bytes: 動画ファイルのバイトデータ
        original_filename: 元のファイル名
        min_silence_duration: 最小無音時間（秒）
        min_speech_duration_ms: 最小音声時間（ミリ秒）
        window_size_samples: ウィンドウサイズ
        speech_pad_ms: 音声パディング（ミリ秒）
        
    Returns:
        処理結果またはNone
    """
    temp_video_path = None
    temp_wav_path = None
    
    try:
        # 1. 一時ファイルに動画を保存
        temp_video_path = tempfile.NamedTemporaryFile(
            suffix=Path(original_filename).suffix, 
            delete=False
        )
        temp_video_path.write(file_bytes)
        temp_video_path.flush()
        temp_video_path.close()
        
        # 2. 動画をWAVに変換
        temp_wav_path = tempfile.NamedTemporaryFile(suffix='.wav', delete=False)
        wav_path = temp_wav_path.name
        temp_wav_path.close()
        
        success = convert_video_to_wav(
            temp_video_path.name, 
            wav_path, 
            sample_rate=16000
        )
        
        if not success:
            raise Exception("動画のWAV変換に失敗しました")
        
        # 3. Silero VADで無音区間を検出
        silence_regions = detect_silence_regions_silero(
            wav_path, 
            min_silence_duration=min_silence_duration
        )
        
        # 4. 音声区間を取得
        model = load_silero_vad()
        wav = read_audio(wav_path)
        speech_timestamps = get_speech_timestamps(
            wav,
            model,
            return_seconds=True,
            min_speech_duration_ms=min_speech_duration_ms,
            min_silence_duration_ms=int(min_silence_duration * 1000),
            window_size_samples=window_size_samples,
            speech_pad_ms=speech_pad_ms,
        )
        
        # 5. 無音除去動画を作成
        output_filename = f"{Path(original_filename).stem}_no_silence{Path(original_filename).suffix}"
        output_path = tempfile.NamedTemporaryFile(
            suffix=Path(original_filename).suffix, 
            delete=False
        )
        output_path.close()
        
        success = extract_speech_segments(
            speech_timestamps, 
            temp_video_path.name, 
            output_path.name
        )
        
        if not success:
            raise Exception("無音除去動画の作成に失敗しました")
        
        # 6. 結果を読み込み
        with open(output_path.name, 'rb') as f:
            video_bytes = f.read()
        
        # 7. 統計情報を計算
        total_duration = len(wav) / 16000
        speech_duration = sum(seg['end'] - seg['start'] for seg in speech_timestamps)
        silence_duration = sum(end - start for start, end in silence_regions)
        compression_ratio = (speech_duration / total_duration) * 100
        
        return SilenceCutResult(
            video_bytes=video_bytes,
            output_filename=output_filename,
            original_duration=total_duration,
            speech_duration=speech_duration,
            silence_duration=silence_duration,
            compression_ratio=compression_ratio,
            silence_regions=silence_regions,
            speech_timestamps=speech_timestamps
        )
        
    except Exception as e:
        st.error(f"無音カット処理中にエラーが発生しました: {e}")
        return None
    finally:
        # 一時ファイルをクリーンアップ
        for path in [temp_video_path, temp_wav_path]:
            if path and os.path.exists(path.name):
                os.unlink(path.name)
        if 'output_path' in locals() and os.path.exists(output_path.name):
            os.unlink(output_path.name)
