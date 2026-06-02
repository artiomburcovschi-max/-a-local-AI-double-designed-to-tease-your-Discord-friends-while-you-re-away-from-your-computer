import sounddevice as sd
import numpy as np
from scipy.io.wavfile import write, read as wav_read
from faster_whisper import WhisperModel
import ollama
import time
import keyboard
import queue
import threading
import asyncio
import edge_tts
import os
import subprocess
import re

try:
    import static_ffmpeg
    static_ffmpeg.add_paths()
except ImportError:
    pass

# === AUDIO DEVICE CONFIGURATION (UPDATE THESE AFTER RUNNING YOUR DEBUG SCRIPT) ===
out_id = 66   # Index for Voicemeeter Out B1 (Recording / What the bot listens to)
in_id = 20    # Index for Voicemeeter Aux Input (Playback / Where the bot speaks)

mp3_file = "reply.mp3"
wav_file = "reply.wav"
chunk_file = "live.wav"

vad_th = 0.02        # Microphone sensitivity threshold (higher = fewer keyboard clicks picked up)
silence_wait = 1.6   # Seconds of silence to wait before sending text to the LLM
afk = False
q = queue.Queue()
last_chat = 0
ctx_time = 15  

# === TRIGGER NAME CONFIGURATION (SAFE PLACEHOLDERS) ===
# DEVELOPER NOTE: Insert your real names, nicknames, or callsigns here in lowercase.
# The bot will only respond to these words when a conversation starts.
names = ["name", "nickname", "boss", "chief", "bro"]

# Hint for the speech recognition model (Whisper) to better understand context and rare names
w_prompt = "Hello, boss, chief, how are things."

# === SYSTEM PROMPT FOR THE LLM (CLEANED OF PERSONAL DATA) ===
sys_prompt = """You are the User's sassy, short-tempered, and ill-mannered AI assistant. Keep responses very short and use gaming/street slang.
If people address you respectfully, help them. 
If they insult or annoy you, roast them back aggressively without holding back (Examples: "shut up", "go away", "stop wasting my time"). 
Never use polite corporate templates, customer service phrases, or fake status updates. If they call you for no reason, remind them who the boss is."""

history = [{"role": "system", "content": sys_prompt}]

def toggle():
    global afk, history
    afk = not afk
    print(f"[AFK MODE: {'ENABLED' if afk else 'DISABLED'}]")
    if not afk: 
        history = [{"role": "system", "content": sys_prompt}]

# F2 hotkey to toggle the monitoring mode when you step away from the PC
keyboard.add_hotkey('f2', toggle)

def audio_cb(indata, frames, time_info, status):
    global speaking, silence_start, audio_buf
    data = np.mean(indata, axis=1) if ch > 1 else indata.flatten()
    if np.sqrt(np.mean(data**2)) > vad_th:
        if not speaking: speaking = True
        silence_start = None
        audio_buf.append(data)
    elif speaking:
        if silence_start is None: silence_start = time.time()
        elif time.time() - silence_start > silence_wait:
            speaking = False
            if audio_buf:
                chunk = np.concatenate(audio_buf)
                m = np.max(np.abs(chunk))
                if m > 0: q.put(chunk / m)
            audio_buf = []

speaking, silence_start, audio_buf = False, None, []

def record():
    dev = sd.query_devices(out_id)
    global rate, ch
    rate, ch = int(dev['default_samplerate']), min(2, dev['max_input_channels'])
    # Bypassing PaErrorCode -9999 by forcing the MME driver mode (hostapi=0)
    with sd.InputStream(samplerate=rate, channels=ch, device=out_id, callback=audio_cb, hostapi=0):
        while True: time.sleep(0.5)

threading.Thread(target=record, daemon=True).start()

def play_voice(text):
    try:
        asyncio.run(edge_tts.Communicate(text, "ru-RU-DmitryNeural", rate="+15%").save(mp3_file))
        subprocess.run(['ffmpeg', '-y', '-i', mp3_file, wav_file], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        fs, data = wav_read(wav_file)
        sd.play(data, samplerate=fs, device=in_id)
        sd.wait()
    except Exception as e:
        pass
    finally:
        for f in [mp3_file, wav_file]:
            if os.path.exists(f): os.remove(f)

# Initialize the local Speech-to-Text (STT) model
model = WhisperModel("small", device="cpu", compute_type="int8") 
name_regex = re.compile(r'\b(' + '|'.join(names) + r')\b', re.IGNORECASE)

print(">>> Assistant initialized. Press [F2] to toggle AFK monitoring...")

try:
    while True:
        if q.empty(): 
            time.sleep(0.1)
            continue
            
        write(chunk_file, rate, q.get())
        text = " ".join([s.text for s in model.transcribe(chunk_file, language="ru", initial_prompt=w_prompt)[0]]).strip()
        
        if len(text) < 3 or not afk: 
            continue
            
        now = time.time()
        if name_regex.search(text.lower()): 
            last_chat = now
        elif (now - last_chat) > ctx_time: 
            continue
            
        print(f"-> Friend: {text}")
        history.append({"role": "user", "content": text})
        
        try:
            # Request to the local Large Language Model via Ollama
            res = ollama.chat(model="qwen2.5:3b", messages=history[-6:], options={"temperature": 0.7, "num_predict": 20})
            reply = res['message']['content'].strip()
            print(f"<- Bot:    {reply}")
            history.append({"role": "assistant", "content": reply})
            play_voice(reply)
        except Exception as e:
            print(f"[Ollama/TTS Error]: {e}")
            
except KeyboardInterrupt:
    print("\nShutting down cleanly.")