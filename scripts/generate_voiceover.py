#!/usr/bin/env python3
"""
Simple voiceover generation using pyttsx3.
Install: pip install pyttsx3
Note: pyttsx3 depends on platform TTS engines and may require additional system packages on some platforms.
"""
import pathlib
import pyttsx3

input_path = pathlib.Path('video/voiceover.txt')
output_path = pathlib.Path('video/voiceover.wav')

if not input_path.exists():
    print(f"Input file {input_path} not found. Create it first.")
    raise SystemExit(1)

text = input_path.read_text(encoding='utf-8')
engine = pyttsx3.init()
# Adjust rate or voice if desired
rate = engine.getProperty('rate')
engine.setProperty('rate', rate - 20)

engine.save_to_file(text, str(output_path))
engine.runAndWait()
print(f"Saved voiceover to {output_path}")
