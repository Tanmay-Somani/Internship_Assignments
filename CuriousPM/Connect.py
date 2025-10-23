import streamlit as st
import requests
from moviepy.editor import VideoFileClip, AudioFileClip
import pyttsx3
import wave
import vosk
import json
from pydub import AudioSegment

def main():
    st.title("Video Audio Replacement PoC")

    azure_openai_key = st.secrets["azure_openai_key"]
    azure_openai_endpoint = st.secrets["azure_openai_endpoint"]

    def extract_audio_from_video(video_path):
        video = VideoFileClip(video_path)
        audio = video.audio
        audio_file = "extracted_audio.wav"
        audio.write_audiofile(audio_file)
        sound = AudioSegment.from_file(audio_file, format="wav")
        sound = sound.set_channels(1).set_frame_rate(16000)  # Mono and 16kHz
        converted_audio_file = "converted_audio.wav"
        sound.export(converted_audio_file, format="wav")
        return converted_audio_file

    def transcribe_audio(audio_path):
        model = vosk.Model("vosk-model-small-en-us-0.15")
        wf = wave.open(audio_path, "rb")

        if wf.getnchannels() != 1 or wf.getsampwidth() != 2 or wf.getcomptype() != "NONE":
            raise ValueError("Audio file must be WAV format mono PCM.")

        rec = vosk.KaldiRecognizer(model, wf.getframerate())

        transcription = ""
        while True:
            data = wf.readframes(4000)
            if len(data) == 0:
                break
            if rec.AcceptWaveform(data):
                result = rec.Result()
                transcription += json.loads(result)["text"] + " "
        return transcription.strip()

    def correct_transcription_with_gpt(transcription, azure_openai_key, azure_openai_endpoint):
        headers = {
            "Content-Type": "application/json",
            "api-key": azure_openai_key
        }
        data = {
            "messages": [{"role": "user", "content": f"Correct the following transcription by removing filler words like 'ums', 'ahs', and fix grammatical mistakes: {transcription}, just give me the transcription and nothing else"}],
            "max_tokens": 500
        }
        response = requests.post(azure_openai_endpoint, headers=headers, json=data)
        if response.status_code == 200:
            return response.json()["choices"][0]["message"]["content"].strip()
        else:
            return None

    def generate_audio_with_pyttsx3(text):
        engine = pyttsx3.init()
        audio_file = 'generated_audio_pyttsx3.wav'
        engine.save_to_file(text, audio_file)
        engine.runAndWait()
        return audio_file

    def replace_audio_in_video(video_path, new_audio_path):
        video = VideoFileClip(video_path)
        new_audio = AudioFileClip(new_audio_path)

        # Sync video duration with audio duration
        if new_audio.duration < video.duration:
            video = video.subclip(0, new_audio.duration)  # Trim video to audio length

        final_video = video.set_audio(new_audio)
        final_output_path = "final_output_video.mp4"
        final_video.write_videofile(final_output_path, codec="libx264")
        return final_output_path

    uploaded_video = st.file_uploader("Upload a video file", type=["mp4", "mov"])

    if uploaded_video and azure_openai_key and azure_openai_endpoint:
        video_path = uploaded_video.name
        with open(video_path, "wb") as f:
            f.write(uploaded_video.getbuffer())

        audio_path = extract_audio_from_video(video_path)
        st.write("Audio extracted from video.")

        transcription = transcribe_audio(audio_path)
        st.write("Transcription of audio:")
        st.text(transcription)

        corrected_transcription = correct_transcription_with_gpt(transcription, azure_openai_key, azure_openai_endpoint)
        st.write("Corrected transcription:")
        st.text(corrected_transcription)

        new_audio_path = generate_audio_with_pyttsx3(corrected_transcription)
        st.write("Generated new audio from corrected transcription.")

        final_video_path = replace_audio_in_video(video_path, new_audio_path)
        st.video(final_video_path)
        st.write("Final video with new audio generated.")

    if st.button("Test GPT-4o Connectivity"):
        if azure_openai_key and azure_openai_endpoint:
            try:
                headers = {
                    "Content-Type": "application/json",
                    "api-key": azure_openai_key
                }
                data = {
                    "messages": [{"role": "user", "content": "Hello, Azure OpenAI!"}],
                    "max_tokens": 50
                }
                response = requests.post(azure_openai_endpoint, headers=headers, json=data)
                if response.status_code == 200:
                    result = response.json()
                    st.success(result["choices"][0]["message"]["content"].strip())
                else:
                    st.error(f"Error {response.status_code}: {response.text}")
            except Exception as e:
                st.error(f"Failed to connect or retrieve response: {str(e)}")
        else:
            st.warning("Please provide both the Azure OpenAI Key and Endpoint.")

if __name__ == "__main__":
        main()
