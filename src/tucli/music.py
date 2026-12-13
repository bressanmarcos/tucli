"""Audio capture and analysis for lamp music mode.

Every source yields the same thing: mono float32 blocks. The frame
generator turns each block into an HSV frame, bass driving the value
and beats stepping the hue. Capture libraries live in the ``music``
extra and are imported lazily, so the base install stays light.
"""

from __future__ import annotations

import contextlib
import queue
import shutil
import subprocess
from typing import TYPE_CHECKING, Any

from tucli.errors import TucliError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

_INSTALL_HINT = "music mode needs the extra: pip install 'tucli[music]'"


def audio_blocks(
    source: str,
    *,
    path: Path | None = None,
    device: str | None = None,
    samplerate: int = 44100,
    blocksize: int = 2048,
) -> Iterator[Any]:
    """Yield mono float32 audio blocks from a source.

    Args:
        source: ``mic``, ``file``, ``monitor`` (what the computer
            is playing, through PipeWire/PulseAudio) or ``stdin``
            (raw float32 PCM piped in, for example from ffmpeg).
        path: Audio file, for the ``file`` source.
        device: Input device name, for the ``mic`` source.
        samplerate: Samples per second.
        blocksize: Samples per block.

    Yields:
        Mono float32 blocks with samples in [-1, 1].

    Raises:
        TucliError: When the source is unknown or its library or
            helper program is missing.
    """
    if source == "mic":
        yield from _mic_blocks(device, samplerate, blocksize)
    elif source == "file":
        if path is None:
            raise TucliError("file source needs --file")
        yield from _file_blocks(path, blocksize)
    elif source == "monitor":
        yield from _monitor_blocks(samplerate, blocksize)
    elif source == "stdin":
        yield from _stdin_blocks(blocksize)
    else:
        raise TucliError(f"unknown audio source: {source}")


class MusicFrames:
    """Turn audio blocks into HSV frames for the lamp.

    Bass energy drives the value with a fast attack and slow decay,
    a bass spike over the recent average steps the hue, and treble
    energy desaturates.
    """

    def __init__(self, samplerate: int = 44100, sensitivity: float = 1.0) -> None:
        """Initialize the generator.

        Args:
            samplerate: Samples per second of the incoming blocks.
            sensitivity: Multiplier on the bass level.
        """
        self.samplerate = samplerate
        self.sensitivity = sensitivity
        self.hue = 0.0
        self.level = 0.0
        self._bass_history: list[float] = []

    def frame(self, block: Any) -> tuple[int, int, int]:
        """Compute the HSV frame for one audio block.

        Args:
            block: Mono float32 samples.

        Returns:
            Hue (0-360), saturation (0-1000) and value (0-1000).
        """
        np = _numpy()
        spectrum = np.abs(np.fft.rfft(block * np.hanning(len(block))))
        spectrum /= max(len(block) / 2, 1)
        freqs = np.fft.rfftfreq(len(block), 1 / self.samplerate)
        bass = _band_mean(spectrum, freqs, 20, 250)
        treble = _band_mean(spectrum, freqs, 4000, 12000)

        self._bass_history.append(bass)
        recent = sum(self._bass_history[-30:]) / len(self._bass_history[-30:])
        if bass > recent * 1.6 and bass > 0.01:
            self.hue = (self.hue + 40) % 360

        target = min(1.0, bass * 4 * self.sensitivity)
        if target > self.level:
            self.level = target
        else:
            self.level = self.level * 0.85 + target * 0.15

        saturation = 1000 - int(min(1.0, treble * 4) * 400)
        return int(self.hue), saturation, int(self.level * 1000)


def _mic_blocks(
    device: str | None,
    samplerate: int,
    blocksize: int,
) -> Iterator[Any]:
    try:
        import sounddevice as sd  # ty: ignore[import-not-found]
    except ImportError as exc:
        raise TucliError(_INSTALL_HINT) from exc
    blocks: queue.Queue[Any] = queue.Queue(maxsize=2)

    def callback(indata: Any, frames: int, time: Any, status: Any) -> None:
        # Drop stale audio instead of accumulating latency.
        with contextlib.suppress(queue.Full):
            blocks.put_nowait(indata[:, 0].copy())

    with sd.InputStream(
        device=device,
        channels=1,
        samplerate=samplerate,
        blocksize=blocksize,
        callback=callback,
    ):
        while True:
            yield blocks.get()


def _file_blocks(path: Path, blocksize: int) -> Iterator[Any]:
    try:
        import soundfile as sf  # ty: ignore[import-not-found]
    except ImportError as exc:
        raise TucliError(_INSTALL_HINT) from exc
    with sf.SoundFile(path) as audio:
        for block in audio.blocks(
            blocksize=blocksize,
            dtype="float32",
            always_2d=True,
        ):
            yield block.mean(axis=1)


def _monitor_blocks(samplerate: int, blocksize: int) -> Iterator[Any]:
    np = _numpy()
    parecord = shutil.which("parecord")
    if parecord is None:
        raise TucliError("monitor source needs parecord (PipeWire/PulseAudio)")
    proc = subprocess.Popen(
        [
            parecord,
            "--format=float32le",
            f"--rate={samplerate}",
            "--channels=1",
            "-d",
            "@DEFAULT_MONITOR@",
        ],
        stdout=subprocess.PIPE,
    )
    try:
        assert proc.stdout is not None
        while raw := proc.stdout.read(blocksize * 4):
            yield np.frombuffer(raw, dtype=np.float32)
    finally:
        proc.terminate()


def _numpy() -> Any:
    try:
        import numpy as np
    except ImportError as exc:
        raise TucliError(_INSTALL_HINT) from exc
    return np


def _band_mean(spectrum: Any, freqs: Any, low: float, high: float) -> float:
    """Mean spectrum magnitude between two frequencies."""
    band = spectrum[(freqs >= low) & (freqs < high)]
    return float(band.mean()) if band.size else 0.0


def _stdin_blocks(blocksize: int) -> Iterator[Any]:
    """Yield blocks from raw float32 PCM on standard input."""
    import sys

    np = _numpy()
    stream = sys.stdin.buffer
    while raw := stream.read(blocksize * 4):
        yield np.frombuffer(raw, dtype=np.float32)
