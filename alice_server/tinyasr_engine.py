"""Локальный ASR TinyASR (Telegram Messenger, GPL-3.0) через C-обёртку libtinyasr_capi.so.

Модель `en-ru-uk.tzf` (~38 МиБ, INT4) + `silero_vad.onnx`; распознаётся целая фраза
после VAD (файловый API, полный проход). На x86_64 — десятки миллисекунд на фразу;
на колонке (A53) — ~1 с, поэтому здесь, в quasard на CT118.
"""
from __future__ import annotations

import ctypes
import logging

import numpy as np

log = logging.getLogger("tinyasr")

_C_CHAR_BUF = 4096


class TinyAsr:
    """Загруженная модель TinyASR; transcribe() потокобезопасен по отдельным фразам."""

    def __init__(self, lib_path: str, model_path: str, vad_path: str, threads: int = 4) -> None:
        lib = ctypes.CDLL(lib_path)
        lib.tz_load.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        lib.tz_load.restype = ctypes.c_void_p
        lib.tz_set_threads.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        lib.tz_set_threads.restype = None
        lib.tz_free.argtypes = [ctypes.c_void_p]
        lib.tz_free.restype = None
        lib.tz_transcribe.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_float),
            ctypes.c_size_t,
            ctypes.c_char_p,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_size_t,
        ]
        lib.tz_transcribe.restype = ctypes.c_int
        models = lib.tz_load(str(model_path).encode(), str(vad_path).encode())
        if not models:
            raise RuntimeError(f"tinyasr: не удалось загрузить модель {model_path} / {vad_path}")
        self._lib = lib
        self._models = models
        if threads > 0:
            lib.tz_set_threads(models, int(threads))

    def transcribe(self, pcm: np.ndarray, lang: str = "ru", beam: int = 4) -> str:
        x = np.ascontiguousarray(pcm, dtype=np.float32)
        if x.size == 0:
            return ""
        out = ctypes.create_string_buffer(_C_CHAR_BUF)
        ptr = x.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
        n = self._lib.tz_transcribe(
            self._models, ptr, x.size, lang.encode(), int(beam),
            ctypes.cast(out, ctypes.c_void_p), _C_CHAR_BUF,
        )
        if n < 0:
            raise RuntimeError("tinyasr: ошибка распознавания")
        return out.value.decode("utf-8", "replace").strip()

    def close(self) -> None:
        if getattr(self, "_models", None):
            self._lib.tz_free(self._models)
            self._models = None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:  # noqa: BLE001
            pass
