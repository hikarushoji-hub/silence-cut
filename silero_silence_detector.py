#!/usr/bin/env python3
"""
Video Silence Detection Tool using Silero VAD
Detects silence regions in video files using Silero VAD and exports to Premiere Pro XML format
"""

import os
import sys
import argparse
import tempfile
from pathlib import Path
from typing import List, Tuple
import xml.etree.ElementTree as ET
from xml.dom import minidom
import imageio_ffmpeg as ffmpeg
import subprocess

from silero_vad import load_silero_vad, read_audio, get_speech_timestamps


def convert_video_to_wav(video_path: str, output_wav: str, sample_rate: int = 16000) -> bool:
    """
    Convert video file to WAV format with specified sample rate

    Args:
        video_path: Path to input video file
        output_wav: Path to output WAV file
        sample_rate: Target sample rate (default: 16000 Hz)

    Returns:
        Boolean indicating success
    """
    ffmpeg_path = ffmpeg.get_ffmpeg_exe()
    try:
        cmd = [
            ffmpeg_path,
            '-i', video_path,
            '-vn',  # No video
            '-acodec', 'pcm_s16le',  # PCM 16-bit little-endian
            '-ar', str(sample_rate),  # Sample rate
            '-ac', '1',  # Mono channel
            '-y',  # Overwrite output
            output_wav
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            print(f"FFmpeg error: {result.stderr}")
            return False

        return True

    except Exception as e:
        print(f"Error converting video to WAV: {e}")
        return False


def detect_silence_regions_silero(wav_path: str, min_silence_duration: float = 0.3) -> List[Tuple[float, float]]:
    """
    Detect silence regions in WAV file using Silero VAD

    Args:
        wav_path: Path to WAV file
        min_silence_duration: Minimum silence duration in seconds

    Returns:
        List of tuples containing (start, end) timestamps of silence regions
    """
    # Load Silero VAD model
    model = load_silero_vad()

    # Read audio file
    wav = read_audio(wav_path)

    # Get speech timestamps
    speech_timestamps = get_speech_timestamps(
        wav,
        model,
        return_seconds=True,  # Return speech timestamps in seconds
        min_speech_duration_ms=100,  # Minimum speech duration
        min_silence_duration_ms=int(min_silence_duration * 1000),  # Minimum silence duration
        window_size_samples=1536,  # Window size for VAD
        speech_pad_ms=100,  # Padding around speech segments
    )

    # Calculate total audio duration
    sample_rate = 16000  # Silero VAD expects 16kHz
    duration = len(wav) / sample_rate

    print(f"Total duration: {duration:.3f} seconds")
    print(f"Speech segments detected by Silero VAD:")
    for i, segment in enumerate(speech_timestamps, 1):
        start, end = segment['start'], segment['end']
        print(f"  Speech {i}: {start:.3f}s - {end:.3f}s (duration: {end-start:.3f}s)")

    # Calculate silence regions (inverse of speech regions)
    silence_regions = []

    # Add silence at the beginning if speech doesn't start at 0
    if len(speech_timestamps) > 0 and speech_timestamps[0]['start'] > 0.1:
        silence_regions.append((0.0, speech_timestamps[0]['start']))

    # Add silence between speech segments
    for i in range(len(speech_timestamps) - 1):
        silence_start = speech_timestamps[i]['end']
        silence_end = speech_timestamps[i + 1]['start']

        # Only add if silence duration is significant
        if silence_end - silence_start >= min_silence_duration:
            silence_regions.append((silence_start, silence_end))

    # Add silence at the end if speech doesn't end at duration
    if len(speech_timestamps) > 0 and speech_timestamps[-1]['end'] < duration - 0.1:
        silence_regions.append((speech_timestamps[-1]['end'], duration))

    return silence_regions


def seconds_to_timecode(seconds: float, fps: float = 30.0) -> str:
    """
    Convert seconds to timecode format (HH:MM:SS:FF)

    Args:
        seconds: Time in seconds
        fps: Frames per second (default: 30.0)

    Returns:
        Timecode string
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    frames = int((seconds % 1) * fps)

    return f"{hours:02d}:{minutes:02d}:{secs:02d}:{frames:02d}"


def create_premiere_xml(silence_regions: List[Tuple[float, float]],
                       video_path: str,
                       output_xml: str,
                       fps: float = 30.0) -> None:
    """
    Create Premiere Pro compatible XML with silence region markers

    Args:
        silence_regions: List of (start, end) tuples for silence regions
        video_path: Path to original video file
        output_xml: Path to output XML file
        fps: Frames per second (default: 30.0)
    """
    # Create root element
    root = ET.Element("xmeml", version="5")

    # Create sequence
    sequence = ET.SubElement(root, "sequence")

    # Add sequence name
    name = ET.SubElement(sequence, "name")
    name.text = Path(video_path).stem + "_silero_silence_markers"

    # Add rate information
    rate = ET.SubElement(sequence, "rate")
    timebase = ET.SubElement(rate, "timebase")
    timebase.text = str(int(fps))
    ntsc = ET.SubElement(rate, "ntsc")
    ntsc.text = "FALSE"

    # Add media
    media = ET.SubElement(sequence, "media")
    video = ET.SubElement(media, "video")

    # Add format
    format_elem = ET.SubElement(video, "format")
    sample_characteristics = ET.SubElement(format_elem, "samplecharacteristics")
    width = ET.SubElement(sample_characteristics, "width")
    width.text = "1920"
    height = ET.SubElement(sample_characteristics, "height")
    height.text = "1080"

    # Add track
    track = ET.SubElement(video, "track")

    # Add markers for each silence region
    for i, (start, end) in enumerate(silence_regions, 1):
        clipitem = ET.SubElement(track, "clipitem")

        name = ET.SubElement(clipitem, "name")
        name.text = f"Silero_Silence_{i:03d}"

        enabled = ET.SubElement(clipitem, "enabled")
        enabled.text = "TRUE"

        start_elem = ET.SubElement(clipitem, "start")
        start_elem.text = str(int(start * fps))

        end_elem = ET.SubElement(clipitem, "end")
        end_elem.text = str(int(end * fps))

        in_elem = ET.SubElement(clipitem, "in")
        in_elem.text = "0"

        out_elem = ET.SubElement(clipitem, "out")
        out_elem.text = str(int((end - start) * fps))

        # Add marker
        marker = ET.SubElement(clipitem, "marker")
        marker_name = ET.SubElement(marker, "name")
        marker_name.text = f"Silero Silence Region {i}"

        marker_comment = ET.SubElement(marker, "comment")
        marker_comment.text = f"Silence from {seconds_to_timecode(start, fps)} to {seconds_to_timecode(end, fps)}"

        marker_in = ET.SubElement(marker, "in")
        marker_in.text = str(int(start * fps))

        marker_out = ET.SubElement(marker, "out")
        marker_out.text = str(int(end * fps))

    # Convert to pretty XML string
    xml_str = ET.tostring(root, encoding='unicode')
    dom = minidom.parseString(xml_str)
    pretty_xml = dom.toprettyxml(indent="  ")

    # Save to file
    with open(output_xml, 'w', encoding='utf-8') as f:
        f.write(pretty_xml)


def extract_speech_segments(speech_timestamps: List[dict], video_path: str, output_video: str) -> bool:
    """
    Extract speech segments from video and create a new video without silence

    Args:
        speech_timestamps: List of speech segments with 'start' and 'end' keys
        video_path: Path to input video file
        output_video: Path to output video file

    Returns:
        Boolean indicating success
    """
    if not speech_timestamps:
        print("No speech segments found, cannot create output video")
        return False

    ffmpeg_path = ffmpeg.get_ffmpeg_exe()

    try:
        # Create filter_complex string for concatenating segments
        filter_parts = []
        input_parts = []

        for i, segment in enumerate(speech_timestamps):
            start = segment['start']
            duration = segment['end'] - segment['start']

            # Add input with trim filter for each segment
            filter_parts.append(f"[0:v]trim=start={start}:duration={duration},setpts=PTS-STARTPTS[v{i}]")
            filter_parts.append(f"[0:a]atrim=start={start}:duration={duration},asetpts=PTS-STARTPTS[a{i}]")
            input_parts.extend([f"[v{i}][a{i}]"])

        # Concatenate all segments
        filter_complex = ";".join(filter_parts)
        filter_complex += f";{''.join(input_parts)}concat=n={len(speech_timestamps)}:v=1:a=1[outv][outa]"

        cmd = [
            ffmpeg_path,
            '-i', video_path,
            '-filter_complex', filter_complex,
            '-map', '[outv]',
            '-map', '[outa]',
            '-c:v', 'libx264',  # H.264 video codec
            '-c:a', 'aac',      # AAC audio codec
            '-y',               # Overwrite output
            output_video
        ]

        print(f"Creating silence-removed video: {output_video}")
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            print(f"FFmpeg error: {result.stderr}")
            return False

        print(f"Successfully created video without silence: {output_video}")
        return True

    except Exception as e:
        print(f"Error creating silence-removed video: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description='Detect silence regions in video using Silero VAD and export to Premiere Pro XML'
    )
    parser.add_argument('input_video', help='Path to input video file')
    parser.add_argument('-o', '--output', help='Output XML file path', default=None)
    parser.add_argument('--fps', type=float, default=30.0,
                       help='Video frame rate (default: 30.0)')
    parser.add_argument('--min-silence', type=float, default=0.3,
                       help='Minimum silence duration in seconds (default: 0.3)')
    parser.add_argument('--save-boundaries', action='store_true',
                       help='Save VAD boundaries to text file')
    parser.add_argument('--save-wav', action='store_true',
                       help='Keep the converted WAV file')
    parser.add_argument('--remove-silence', action='store_true',
                       help='Create output video with silence regions removed')
    parser.add_argument('--output-video', help='Output video file path (for silence removal)')

    args = parser.parse_args()

    # Check if input video exists
    if not os.path.exists(args.input_video):
        print(f"Error: Input video '{args.input_video}' not found")
        sys.exit(1)

    # Set output path if not specified
    if args.output is None:
        input_path = Path(args.input_video)
        args.output = str(input_path.parent / f"{input_path.stem}_silero_silence_markers.xml")

    print(f"Processing video: {args.input_video}")
    print(f"Using Silero VAD for silence detection")

    # Create temporary WAV file
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=not args.save_wav) as temp_wav:
        wav_path = temp_wav.name if not args.save_wav else f"{Path(args.input_video).stem}_silero_16khz.wav"

        # Convert video to WAV
        print(f"Converting video to WAV (16kHz)...")
        if not convert_video_to_wav(args.input_video, wav_path):
            print("Error: Failed to convert video to WAV")
            sys.exit(1)

        print(f"WAV file created: {wav_path}")

        # Detect silence regions
        print("Detecting silence regions using Silero VAD...")
        try:
            # Store speech timestamps for video processing
            model = load_silero_vad()
            wav = read_audio(wav_path)
            speech_timestamps = get_speech_timestamps(
                wav,
                model,
                return_seconds=True,
                min_speech_duration_ms=100,
                min_silence_duration_ms=int(args.min_silence * 1000),
                window_size_samples=1536,
                speech_pad_ms=100,
            )

            silence_regions = detect_silence_regions_silero(wav_path, args.min_silence)

            if not silence_regions:
                print("No significant silence regions detected")
            else:
                print(f"\nFound {len(silence_regions)} silence regions:")
                for i, (start, end) in enumerate(silence_regions, 1):
                    duration = end - start
                    print(f"  {i}. {seconds_to_timecode(start, args.fps)} - "
                          f"{seconds_to_timecode(end, args.fps)} "
                          f"(duration: {duration:.2f}s)")

                # Create Premiere Pro XML
                print(f"\nCreating Premiere Pro XML: {args.output}")
                create_premiere_xml(silence_regions, args.input_video,
                                  args.output, args.fps)

                print(f"XML file saved successfully: {args.output}")

                # Optionally save boundaries to text file
                if args.save_boundaries:
                    boundaries_file = f"{Path(args.input_video).stem}_silero_silence_boundaries.txt"
                    with open(boundaries_file, 'w') as f:
                        for i, (start, end) in enumerate(silence_regions, 1):
                            f.write(f"{i}\t{start:.3f}\t{end:.3f}\n")
                    print(f"Boundaries saved to: {boundaries_file}")

                # Optionally create video with silence removed
                if args.remove_silence:
                    if not speech_timestamps:
                        print("No speech segments found, cannot create silence-removed video")
                    else:
                        output_video_path = args.output_video
                        if output_video_path is None:
                            input_path = Path(args.input_video)
                            output_video_path = str(input_path.parent / f"{input_path.stem}_no_silence.mp4")

                        print(f"\nRemoving silence from video...")
                        if extract_speech_segments(speech_timestamps, args.input_video, output_video_path):
                            # Calculate compression ratio
                            original_duration = sum(segment['end'] - segment['start'] for segment in speech_timestamps) + sum(end - start for start, end in silence_regions)
                            new_duration = sum(segment['end'] - segment['start'] for segment in speech_timestamps)
                            compression_ratio = new_duration / original_duration * 100

                            print(f"Original duration: {original_duration:.2f}s")
                            print(f"New duration: {new_duration:.2f}s")
                            print(f"Compression ratio: {compression_ratio:.1f}%")
                        else:
                            print("Failed to create silence-removed video")

        except Exception as e:
            print(f"Error during silence detection: {e}")
            sys.exit(1)

    print("\nProcessing complete!")


if __name__ == "__main__":
    main()