//! Минимальная C-обёртка над TinyASR для Python/ctypes:
//! загрузка модели и распознавание целой фразы (16 кГц моно float32) -> UTF-8 текст.
use std::ffi::{CStr, CString};
use std::os::raw::c_char;
use std::slice;

pub struct TzModels(tinyasr::Models);

fn cstr<'a>(p: *const c_char) -> &'a str {
    if p.is_null() {
        return "";
    }
    unsafe { CStr::from_ptr(p) }.to_str().unwrap_or("")
}

fn join_words(words: &[tinyasr::Word]) -> String {
    let mut s = String::new();
    for w in words {
        if !s.is_empty() && !w.join {
            s.push(' ');
        }
        s.push_str(&w.text);
    }
    s
}

#[no_mangle]
pub extern "C" fn tz_load(asr_path: *const c_char, vad_path: *const c_char) -> *mut TzModels {
    let asr = cstr(asr_path);
    let vad = cstr(vad_path);
    match tinyasr::Models::load_file(asr, vad) {
        Ok(m) => Box::into_raw(Box::new(TzModels(m))),
        Err(_) => std::ptr::null_mut(),
    }
}

#[no_mangle]
pub extern "C" fn tz_set_threads(m: *mut TzModels, threads: u32) {
    if m.is_null() {
        return;
    }
    if threads > 0 {
        unsafe { &mut (*m).0 }.set_threads(threads as usize);
    }
}

#[no_mangle]
pub extern "C" fn tz_free(m: *mut TzModels) {
    if !m.is_null() {
        unsafe { drop(Box::from_raw(m)) };
    }
}

/// Распознать фразу. Возвращает длину текста (без нуля) или -1 при ошибке.
/// out — буфер UTF-8; текст обрезается по его размеру cap.
#[no_mangle]
pub extern "C" fn tz_transcribe(
    m: *mut TzModels,
    pcm: *const f32,
    n: usize,
    lang: *const c_char,
    beam: u32,
    out: *mut c_char,
    cap: usize,
) -> i32 {
    if m.is_null() || pcm.is_null() || out.is_null() || cap == 0 {
        return -1;
    }
    let models = unsafe { &(*m).0 };
    let pcm = unsafe { slice::from_raw_parts(pcm, n) };
    let lang = cstr(lang);
    let beam = if beam == 0 { 4 } else { beam as usize };
    let mut tr = match tinyasr::Transcription::new(models, lang, beam) {
        Ok(t) => t,
        Err(_) => return -1,
    };
    let mut all: Vec<tinyasr::Word> = Vec::new();
    for chunk in pcm.chunks(5120) {
        tr.push(chunk);
        while let Some(words) = tr.next() {
            all.extend(words);
        }
    }
    tr.finish();
    while let Some(words) = tr.next() {
        all.extend(words);
    }
    let text = join_words(&all);
    let bytes = text.as_bytes();
    let len = bytes.len().min(cap - 1);
    unsafe {
        std::ptr::copy_nonoverlapping(bytes.as_ptr() as *const c_char, out, len);
        *out.add(len) = 0;
    }
    len as i32
}
