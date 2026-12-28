"""Тесты закрытия голосового потока станцией (streamcontrol close).

Запуск из корня репозитория (нужны зависимости alice_server, как в бою):
    python tests/test_uniproxy_close.py
"""
from __future__ import annotations

import asyncio

from alice_server import uniproxy


class FakeDetector:
    def __init__(self, speech_started: bool) -> None:
        self.speech_started = speech_started


class FakeReq:
    def __init__(self, speech_started: bool) -> None:
        self.detector = FakeDetector(speech_started)
        self.finalized = False
        self.stream_id = 1


def _session(req: FakeReq):
    s = object.__new__(uniproxy.UniproxySession)
    s._voice = {req.stream_id: req}
    calls = []

    async def finalize(r, reason):
        calls.append((r, reason))

    s._finalize_voice = finalize
    return s, calls


def test_no_speech_keeps_vad_speech_detected():
    """Станция закрыла поток по NO_SPEECH, но наш VAD услышал речь — её не выбрасываем."""
    req = FakeReq(speech_started=True)
    s, calls = _session(req)
    asyncio.run(s._on_stream_control({"action": 0, "reason": uniproxy.REASON_NO_SPEECH, "streamId": 1}))
    assert len(calls) == 1 and calls[0][1] == "client_no_speech"
    assert req.detector.speech_started is True


def test_no_speech_without_vad_speech_stays_empty():
    req = FakeReq(speech_started=False)
    s, calls = _session(req)
    asyncio.run(s._on_stream_control({"action": 0, "reason": uniproxy.REASON_NO_SPEECH, "streamId": 1}))
    assert len(calls) == 1 and calls[0][1] == "client_no_speech"
    assert req.detector.speech_started is False


def test_cancel_does_not_answer():
    req = FakeReq(speech_started=True)
    s, calls = _session(req)
    asyncio.run(s._on_stream_control({"action": 0, "reason": uniproxy.REASON_CANCEL, "streamId": 1}))
    assert calls == []
    assert req.finalized is True


if __name__ == "__main__":
    test_no_speech_keeps_vad_speech_detected()
    test_no_speech_without_vad_speech_stays_empty()
    test_cancel_does_not_answer()
    print("OK: streamcontrol close")
