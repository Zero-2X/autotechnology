import base64
from io import BytesIO
from pathlib import Path
import wave
import pytest
from modules.content_studio.audio import import_narration, audio_metadata
from modules.content_studio.video import assemble_image_video, VideoAssemblyError


def wav_bytes(seconds=1):
    stream=BytesIO()
    with wave.open(stream,'wb') as audio:
        audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(16000);audio.writeframes(b'\x00\x01'*int(seconds*16000))
    return stream.getvalue()


def test_narration_import_preserves_origin_and_rejects_truncated_pcm(tmp_path):
    data=wav_bytes()
    result=import_narration({'mime_type':'audio/wav','data_base64':base64.b64encode(data).decode(),'origin':'synthetic_speech'},tmp_path)
    assert result['origin']=='synthetic_speech' and result['duration_seconds']==1
    assert audio_metadata(tmp_path/(result['audio_id']+'.wav'))['duration_seconds']==1
    for invalid in (b'not a wave file',data[:100]):
        with pytest.raises(VideoAssemblyError):
            import_narration({'mime_type':'audio/wav','data_base64':base64.b64encode(invalid).decode()},tmp_path)


def test_narration_must_fit_video_and_audio_is_mapped_as_audio(tmp_path,monkeypatch):
    image=tmp_path/'scene.png';image.write_bytes(b'fixture')
    audio=tmp_path/'voice.wav';audio.write_bytes(wav_bytes(3))
    with pytest.raises(VideoAssemblyError,match='旁白长于视频'):
        assemble_image_video([image],tmp_path/'short.mp4',duration_seconds=2,audio_path=audio,ffmpeg='fixture')
    calls=[]
    def run(command,**kwargs):
        calls.append(command);Path(command[-1]).write_bytes(b'fixture-video')
        return type('Completed',(),{'returncode':0,'stderr':'','stdout':''})()
    monkeypatch.setattr('modules.content_studio.video.subprocess.run',run)
    record=assemble_image_video([image],tmp_path/'voiced.mp4',duration_seconds=4,audio_path=audio,ffmpeg='fixture')
    assert '1:a:0' in calls[0] and '-an' not in calls[0] and 'aac' in calls[0]
    assert record['audio_present'] is True and record['audio']['duration_seconds']==3
