import chainlit as cl
import numpy as np
import wave
import uuid
from pathlib import Path

@cl.on_chat_start
async def start():
    await cl.Message(
        content="Click the microphone and speak."
    ).send()


@cl.on_audio_start
async def audio_start():
    print("AUDIO START")
    cl.user_session.set("audio_buffer", bytearray())
    return True


@cl.on_audio_chunk
async def audio_chunk(chunk: cl.InputAudioChunk):
    print(
        "AUDIO CHUNK:",
        len(chunk.data),
        chunk.mimeType,
    )
    audio = np.frombuffer(
            chunk.data,
            dtype=np.int16
        )
    
    print(
        "mime:",
        chunk.mimeType,
        "| samples:",
        len(audio),
        "| min:",
        audio.min(),
        "| max:",
        audio.max(),
        "| RMS:",
        np.sqrt(
            np.mean(
                audio.astype(np.float32) ** 2
            )
        )
    )

    audio_buffer = cl.user_session.get("audio_buffer")
    
    if audio_buffer is None:
        audio_buffer = bytearray()
        cl.user_session.set("audio_buffer", audio_buffer)

    audio_buffer.extend(chunk.data)
    cl.user_session.set("audio_buffer", audio_buffer)


@cl.on_audio_end
async def audio_end():
    print("AUDIO END")
    audio_buffer = cl.user_session.get("audio_buffer")
    pcm_data = bytes(audio_buffer)
    
    print("PCM bytes:", len(pcm_data))

    audio_path = (
            Path("temp_audio")
            / f"{uuid.uuid4()}.wav"
        )
    
    audio_path.parent.mkdir(exist_ok=True)

    with wave.open(str(audio_path), "wb") as wav_file:

        wav_file.setnchannels(1)      # mono
        wav_file.setsampwidth(2)      # PCM16 = 2 bytes
        wav_file.setframerate(24000)  # Chainlit audio sample rate

        wav_file.writeframes(pcm_data)

    print("Audio file:", audio_path)
    print("PCM bytes:", len(pcm_data))