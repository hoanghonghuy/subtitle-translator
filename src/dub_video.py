# file: dub_video.py
import os
import argparse
import sys
from tqdm import tqdm
import pysrt
from gtts import gTTS
from pydub import AudioSegment
from moviepy.editor import VideoFileClip, AudioFileClip

def create_dubbed_video(video_path, srt_path, output_path, keep_original_audio_level=-20):
    # --- KIỂM TRA ĐẦU VÀO ---
    if not os.path.exists(video_path):
        print(f"Lỗi: Không tìm thấy file video tại '{video_path}'", file=sys.stderr)
        sys.exit(1)
    if not os.path.exists(srt_path):
        print(f"Lỗi: Không tìm thấy file SRT tại '{srt_path}'", file=sys.stderr)
        sys.exit(1)

    # Tạo thư mục tạm để chứa các file âm thanh nhỏ
    temp_audio_dir = "temp_audio_snippets"
    os.makedirs(temp_audio_dir, exist_ok=True)

    # --- BƯỚC 1: ĐỌC SRT VÀ TẠO CÁC ĐOẠN ÂM THANH (TTS) ---
    print("Bước 1: Đang đọc file SRT và tạo các đoạn âm thanh lồng tiếng...")
    subs = pysrt.open(srt_path, encoding='utf-8-sig')
    
    audio_snippets = []
    for i, sub in enumerate(tqdm(subs, desc="Tạo file âm thanh TTS", unit="dòng")):
        text = sub.text_without_tags
        if not text.strip():
            continue

        snippet_path = os.path.join(temp_audio_dir, f"snippet_{i:05d}.mp3")
        
        try:
            # Sử dụng gTTS để chuyển văn bản thành âm thanh
            tts = gTTS(text=text, lang='vi', slow=False)
            tts.save(snippet_path)
            audio_snippets.append({
                "path": snippet_path,
                "start_ms": sub.start.to_time().hour * 3600000 + sub.start.to_time().minute * 60000 + sub.start.to_time().second * 1000 + sub.start.to_time().microsecond // 1000
            })
        except Exception as e:
            tqdm.write(f"Lỗi khi tạo âm thanh cho dòng {i+1}: {e}")
            continue

    # --- BƯỚC 2: GHÉP CÁC ĐOẠN ÂM THANH THÀNH MỘT BẢN LỒNG TIẾNG HOÀN CHỈNH ---
    print("\nBước 2: Đang ghép các đoạn âm thanh thành một bản lồng tiếng hoàn chỉnh...")
    
    # Lấy thời lượng của video gốc để tạo một bản âm thanh câm có cùng độ dài
    video_clip = VideoFileClip(video_path)
    video_duration_ms = int(video_clip.duration * 1000)
    
    dub_track = AudioSegment.silent(duration=video_duration_ms)

    for snippet in tqdm(audio_snippets, desc="Ghép các đoạn âm thanh", unit="đoạn"):
        try:
            segment = AudioSegment.from_mp3(snippet["path"])
            # Đặt đoạn âm thanh vào đúng vị trí trên bản âm thanh câm
            dub_track = dub_track.overlay(segment, position=snippet["start_ms"])
        except Exception as e:
            tqdm.write(f"Lỗi khi ghép đoạn {snippet['path']}: {e}")
            continue
            
    dub_track_path = "dub_track.mp3"
    dub_track.export(dub_track_path, format="mp3")
    print(f"Đã tạo thành công bản lồng tiếng tại: {dub_track_path}")

    # --- BƯỚC 3: GHÉP BẢN LỒNG TIẾNG VÀO VIDEO GỐC ---
    print("\nBước 3: Đang ghép bản lồng tiếng vào video gốc...")
    
    # Tải bản lồng tiếng đã tạo
    dub_audio_clip = AudioFileClip(dub_track_path)
    
    # Giảm âm lượng của âm thanh gốc (nếu có)
    if video_clip.audio:
        original_audio = video_clip.audio.volumex(10**(keep_original_audio_level / 20))
        # Kết hợp âm thanh gốc đã giảm âm lượng với âm thanh lồng tiếng
        from moviepy.editor import CompositeAudioClip
        final_audio = CompositeAudioClip([original_audio, dub_audio_clip])
    else:
        final_audio = dub_audio_clip

    # Gán bản âm thanh cuối cùng cho video
    final_clip = video_clip.set_audio(final_audio)
    
    # Xuất video cuối cùng
    final_clip.write_videofile(output_path, codec='libx264', audio_codec='aac')
    print(f"\nHoàn tất! Video đã được lồng tiếng và lưu tại: {output_path}")

    # --- DỌN DẸP ---
    print("\nĐang dọn dẹp các file tạm...")
    os.remove(dub_track_path)
    for snippet in audio_snippets:
        os.remove(snippet["path"])
    os.rmdir(temp_audio_dir)
    print("Đã dọn dẹp xong.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Tạo video lồng tiếng từ video gốc và file SRT đã dịch.",
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("video_file", help="Đường dẫn đến file video gốc (ví dụ: 'video.mp4').")
    parser.add_argument("srt_file", help="Đường dẫn đến file phụ đề đã dịch (ví dụ: 'final_translation.srt').")
    parser.add_argument("-o", "--output_file", default="video_dubbed.mp4", help="Tên file video đầu ra.\n(Mặc định: video_dubbed.mp4)")
    parser.add_argument(
        "-k", "--keep-original-level", type=int, default=-20,
        help="Giữ lại âm thanh gốc ở mức decibel (dB) này. \nVí dụ: 0 để giữ nguyên, -20 để giảm nhỏ, -100 để gần như tắt tiếng.\n(Mặc định: -20)"
    )
    
    args = parser.parse_args()
    create_dubbed_video(args.video_file, args.srt_file, args.output_file, args.keep_original_level)