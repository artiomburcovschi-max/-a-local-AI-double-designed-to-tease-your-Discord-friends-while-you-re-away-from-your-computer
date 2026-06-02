#  Archival Project: Local Sassy AI Assistant (Discord + Voicemeeter + Ollama)

###  Project Description
This repository is a technical archive for the development of a local AI-powered voice assistant (in the style of a cheeky Jarvis) for automating responses in Discord while the user is AFK.

The project's goal was to create a closed-loop local system: intercepting the audio stream from a voice channel via a virtual mixer, recognizing speech, generating a contextual, sarcastic response using LLM, and then transmitting it back to Discord as a synthesized voice.

At this time, **active development of the project is suspended**. The main reason is the insurmountable infrastructure limitations of the Windows operating system, related to unstable audio routing through the 'sounddevice' library, dynamic device ID changes, and audio driver conflicts. The project has been saved as a complete architectural framework and knowledge base for working with audio in Python.

---

##  Tech Stack
* **Logic and Orchestration:** Python 3.10+
* **Speech Recognition (STT):** `faster-whisper` (`base` model on CPU)
* **Language Model (LLM):** `Ollama` (`qwen2.5:3b` local model)
* **Speech Synthesis (TTS):** `edge-tts` (`ru-RU-DmitryNeural` voice)
* **Recording and Playback:** `sounddevice`, `scipy`, `soundfile`
* **Audio Conversion:** `FFmpeg` / `static-ffmpeg`
* **Virtual Audio Mixer:** `Voicemeeter Banana`

---

##  Architectural Concept (How It Works)

1. **Audio Capture:** Discord outputs the participants' audio stream to the `Voicemeeter VAIO` virtual cable.
2. **Stream Processing:** A Python script connects to the `Voicemeeter Out B1` bus via `sounddevice`. A dynamic VAD (voice activity detector) with preroll buffering extracts speaker lines and passes them to `faster-whisper`.
3. **Context Analysis:** If the recognized text contains a keyword (*Artem, Tyoma, Burik, etc.*) or a trigger, the script sends the conversation context to **Ollama**.
4. **Response Synthesis:** The language model generates a sarcastic response according to the system prompt, `edge-tts` compiles it to MP3, and `FFmpeg` resaves it on the fly to WAV. 5. **Output to Channel:** The script plays a WAV file to the `Voicemeeter Aux Input` device, which is assigned as a virtual microphone in Discord. Friends hear the AI's response.

---

##  Technical Issues and Solutions (Development Experience)

If you decide to deploy this code to your system, please note the key hardware and software issues the project encountered:

### 1. Critical error `PaErrorCode -9999` (WDM-KS)
On Windows, the `sounddevice` library by default attempts to monopolize audio streams via Kernel Streaming mode. This caused the script to constantly crash due to conflicts with Voicemeeter.
* **Solution:** The code has forced the `hostapi=0` parameter inside `sd.InputStream`. This switches the system to the older, but stable **MME** driver, eliminating conflicts.

### 2. Dynamic Indexing (Floating Device IDs)
The main problem with audio automation in Windows is that the OS recalculates and changes the system IDs of audio devices every time you reboot, reconnect headphones, or change sound settings. The built-in variables `out_id` and `in_id` were constantly out of date.
* **Solution:** Before running the main script, you need to call the `sd.query_devices()` utility command, manually find the current IDs for `Voicemeeter Out` and `Voicemeeter Aux`, and update them in the code.

### 3. Sensitivity to Background Noise (Whisper Hallucinations)
The sensitive microphone and clicks of the mechanical keyboard were perceived by Whisper as low-frequency noise. When silence was present, the model began generating hallucinations and system phrases (e.g., *"Subtitles"*, *"Thank you for watching"*, *"Music"*).
* **Solution:** A strict filtering list for text hallucinations (`bad_phrases`) was implemented, and the voice detector threshold was programmatically raised to `vad_th = 0.025`.

---

##  Setup and Installation

1. **Installing External Software:**
* Install [Ollama](https://ollama.com) and download the model via the terminal: `ollama run qwen2.5:3b`.
* Install [Voicemeeter Banana](https://vb-audio.com/Voicemeeter/banana.htm) to split audio streams.
* Check that FFmpeg is installed on your system (or use the built-in static-ffmpeg package).

2. **Audio Configuration on Windows:**
* Default playback device: VoiceMeeter Input.
* In Discord settings (Output Device): VoiceMeeter Aux Input.

3. **Install Python dependencies:**
```bash
pip install sounddevice numpy faster-whisper ollama keyboard edge-tts scipy soundfile static-ffmpeg
```

---

## 📄 Source Code (`main.py`)
