# TinyASR как локальный ASR quasard (CT 118)

Модель [TinyASR](https://github.com/dkaraush/tinyasr) (Telegram Messenger, GPL-3.0):
INT4-модель `en-ru-uk.tzf` (~38 МиБ, ru/en/uk) + `silero_vad.onnx`. Грузится в процесс
quasard через ctypes-обёртку `alice_server/tinyasr_engine.py` (`engine = "tinyasr"`
в `[asr]` config.toml; при пустом результате — фолбэк `openai` = Vosk через шим).
На x86_64 распознавание фразы ~40–60 мс (Vosk через CT 142 — 1.5–3 с).

## Сборка libtinyasr_capi.so (x86_64)

```sh
mkdir -p /tmp/tzbuild
git clone --depth 1 --filter=blob:none --sparse https://github.com/dkaraush/tinyasr.git /tmp/tzbuild/tinyasr
git -C /tmp/tzbuild/tinyasr sparse-checkout set src include
cp -r tools/tinyasr/cdylib /tmp/tzbuild/cdylib
# в Cargo.toml cdylib путь tinyasr = { path = "../tinyasr" } — уже так
docker run --rm -v /tmp/tzbuild:/b -w /b/cdylib rust:1-bookworm cargo build --release
# результат: /tmp/tzbuild/cdylib/target/release/libtinyasr_capi.so
```

## Модели

```sh
curl -sL -o /tmp/en-ru-uk.tzf.gz https://raw.githubusercontent.com/dkaraush/tinyasr/main/models/en-ru-uk.tzf.gz
curl -sL -o /tmp/silero_vad.onnx.gz https://raw.githubusercontent.com/dkaraush/tinyasr/main/models/silero_vad.onnx.gz
gunzip /tmp/en-ru-uk.tzf.gz /tmp/silero_vad.onnx.gz
```

## Установка на CT 118

```sh
pct exec 118 -- mkdir -p /opt/quasard/tinyasr
pct push 118 libtinyasr_capi.so /opt/quasard/tinyasr/libtinyasr_capi.so
pct push 118 en-ru-uk.tzf     /opt/quasard/tinyasr/en-ru-uk.tzf
pct push 118 silero_vad.onnx  /opt/quasard/tinyasr/silero_vad.onnx
# затем в /opt/quasard/config.toml: [asr] engine = "tinyasr" и systemctl restart quasard
```

Для станции (plum, aarch64) собирается статический бинарь так же
(`rustup target add aarch64-unknown-linux-musl`, линковка через `rust-lld`),
но на A53/4 потока файловый режим ~1 с на фразу и ~57 МБ RAM — на CT 118 быстрее.
