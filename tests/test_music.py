import numpy as np
import pytest

from tucli.errors import TucliError
from tucli.music import MusicFrames, audio_blocks


def sine(freq, seconds=0.05, samplerate=44100, amplitude=0.8):
    t = np.arange(int(samplerate * seconds)) / samplerate
    return (amplitude * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def test_bass_drives_value():
    frames = MusicFrames()
    _, _, quiet = frames.frame(sine(60, amplitude=0.01))
    _, _, loud = frames.frame(sine(60, amplitude=0.9))
    assert loud > quiet


def test_silence_is_dark():
    frames = MusicFrames()
    hue, saturation, value = frames.frame(np.zeros(2048, dtype=np.float32))
    assert value == 0
    assert 0 <= hue <= 360
    assert 0 <= saturation <= 1000


def test_unknown_source():
    with pytest.raises(TucliError):
        list(audio_blocks("carrier-pigeon"))
