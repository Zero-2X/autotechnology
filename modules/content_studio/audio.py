"""Import operator-supplied narration; no voice generation or credentials."""
import base64
import binascii
from hashlib import sha256
from pathlib import Path
import os
import shutil
import subprocess
import wave
from uuid import uuid4
from .video import VideoAssemblyError


def audio_metadata(path):
    try:
        with wave.open(str(path) if isinstance(path, (str, Path)) else path, 'rb') as audio:
            duration = audio.getnframes() / audio.getframerate()
            if audio.getnchannels() not in (1, 2) or audio.getsampwidth() != 2 or not 0.25 <= duration <= 120:
                raise ValueError('invalid PCM narration')
            if len(audio.readframes(audio.getnframes())) != audio.getnframes() * audio.getnchannels() * audio.getsampwidth():
                raise ValueError('truncated narration')
            return {'duration_seconds': duration, 'sample_rate': audio.getframerate(), 'channels': audio.getnchannels()}
    except (wave.Error, EOFError, OSError, ValueError, ZeroDivisionError) as exc:
        raise VideoAssemblyError('INVALID_NARRATION', '旁白需为 0.25–120 秒的 16 位 PCM WAV') from exc


def import_narration(payload, directory):
    mime = payload.get('mime_type')
    if mime not in {'audio/wav', 'audio/mpeg'}:
        raise VideoAssemblyError('INVALID_NARRATION', '目前支持 WAV 或 MP3 旁白')
    encoded = payload.get('data_base64')
    if not isinstance(encoded, str) or not 0 < len(encoded) <= 16_000_000:
        raise VideoAssemblyError('INVALID_NARRATION', '旁白文件必须小于 12 MB')
    try: data = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise VideoAssemblyError('INVALID_NARRATION', '旁白文件编码无效') from exc
    directory = Path(directory);directory.mkdir(parents=True, exist_ok=True)
    audio_id = 'voice-' + uuid4().hex[:16]
    output = directory / (audio_id + '.wav')
    if mime == 'audio/wav':
        # Parse PCM directly rather than letting a playlist or arbitrary local
        # path enter ffmpeg's automatic format probing.
        from io import BytesIO
        audio_metadata(BytesIO(data))
        output.write_bytes(data)
    else:
        executable = os.getenv('FFMPEG_EXECUTABLE') or shutil.which('ffmpeg')
        if not executable: raise VideoAssemblyError('FFMPEG_UNAVAILABLE', '导入 MP3 需要 ffmpeg')
        source = directory / (audio_id + '.mp3');source.write_bytes(data)
        try:
            result = subprocess.run([executable, '-hide_banner', '-loglevel', 'error', '-nostdin', '-y',
                '-protocol_whitelist', 'file,pipe', '-f', 'mp3', '-i', str(source.resolve()),
                '-t', '121', '-vn', '-ac', '1', '-ar', '48000', '-c:a', 'pcm_s16le', str(output.resolve())],
                capture_output=True, timeout=60, check=False)
            if result.returncode: raise VideoAssemblyError('INVALID_NARRATION', '无法解码该 MP3 旁白')
        except (OSError, subprocess.SubprocessError) as exc:
            raise VideoAssemblyError('INVALID_NARRATION', '无法解码该 MP3 旁白') from exc
    metadata = audio_metadata(output)
    origin = payload.get('origin') if payload.get('origin') in {'human_recording', 'synthetic_speech'} else 'unspecified'
    return {'audio_id': audio_id, 'source': 'operator_audio_import', 'origin': origin,
        'input_sha256': sha256(data).hexdigest(), 'sha256': sha256(output.read_bytes()).hexdigest(), **metadata}
