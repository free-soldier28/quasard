"""Фолбэк ASR: engine=tinyasr, пустой результат уходит в openai (Vosk через шим).

Запуск из корня репозитория (нужен numpy, как в боевом окружении):
    python tests/test_asr_tinyasr_fallback.py
"""
from __future__ import annotations

import numpy as np

from alice_server.asr import Recognizer
from alice_server.config import AsrCfg


class FakeTiny:
    def __init__(self, out: str) -> None:
        self.out = out
        self.calls = 0

    def transcribe(self, pcm, lang="ru", beam=4) -> str:
        self.calls += 1
        return self.out


def _run(tiny_out: str, fallback_out: str, fallback: bool = True):
    r = Recognizer(AsrCfg(engine="tinyasr", base_url="http://x/v1", tinyasr_fallback=fallback))
    r._tiny = FakeTiny(tiny_out)
    calls = []
    r._transcribe_openai = lambda pcm: (calls.append(1), fallback_out)[1]
    x = np.zeros(4000, dtype=np.float32)
    x[10] = 0.1
    return r.transcribe_sync(x), len(calls), r._tiny.calls


def main() -> None:
    assert _run("Привет", "vosk") == ("Привет", 0, 1)
    assert _run("", "vosk") == ("vosk", 1, 1)
    assert _run("", "vosk", fallback=False) == ("", 0, 1)
    print("OK: tinyasr fallback")


if __name__ == "__main__":
    main()
