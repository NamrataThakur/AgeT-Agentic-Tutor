from io import BytesIO
import numpy as np
import chainlit as cl
import tempfile
from pathlib import Path
import uuid
import httpx
from dotenv import load_dotenv

load_dotenv()

import os
import sys
import wave
os.pardir

parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))

# 2. Append this parent directory to Python's search paths
if parent_dir not in sys.path:
    sys.path.append(parent_dir)

from graph.workflow import create_workflow_graph
import bridge

graph = create_workflow_graph().compile()

FASTAPI_URL = os.getenv("FASTAPI_URL", "http://localhost:8000")


@cl.on_chat_start
async def on_chat_start():
    """
    On chat start, below are the responsibilities:
    1. Get/Create User Id
    2. Create Unique Interview id
    3. Start SSE Connection using the interview id
    """

    user_id = "namrata"
    interview_id = str(uuid.uuid4())

    cl.user_session.set("user_id",user_id)
    cl.user_session.set("interview_id", interview_id)

    print("USER ID      :", user_id)
    print("INTERVIEW ID :", interview_id)

    # ------------------------------------------------------------
    # Tell browser to establish SSE
    # ------------------------------------------------------------
    await cl.send_window_message({
        "type" : "aget-connect-sse",
        "interview_id" : interview_id
    })

    await cl.Message(
            content=("Interview Started. " 
                    "You can begin by sending a text message or speaking to the microphone. "
                )
        ).send()



@cl.on_audio_start
async def on_audio_start():
    print("Audio recording started")

    # New buffer for this recording
    cl.user_session.set("audio_buffer", bytearray())
    return True


@cl.on_audio_chunk
async def on_audio_chunk(chunk: cl.InputAudioChunk):

    print("Received audio chunk")

    audio = np.frombuffer(chunk.data, dtype=np.int16)

    print(
        "mime:", chunk.mimeType,"| samples:",len(audio),"| min:", audio.min(),"| max:",audio.max(),"| RMS:",
        np.sqrt(np.mean(audio.astype(np.float32) ** 2))
        )

    # Get/create the audio buffer
    audio_buffer = cl.user_session.get("audio_buffer")

    if audio_buffer is None:
        audio_buffer = bytearray()
        cl.user_session.set("audio_buffer", audio_buffer)

    audio_buffer.extend(chunk.data)
    cl.user_session.set("audio_buffer", audio_buffer)


@cl.on_audio_end
async def on_audio_end():
    """Process completed audio input"""

    # Get audio data
    audio_buffer = cl.user_session.get("audio_buffer")

    if not audio_buffer:
        await cl.Message(content="Audio not captured").send()
        return
    
    # audio_buffer.seek(0)
    # audio_data = audio_buffer.read()
    pcm_data = bytes(audio_buffer)

    print("PCM bytes:", len(pcm_data))

    # -----------------------------------------
    # Convert raw PCM -> valid WAV
    # -----------------------------------------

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

    # -----------------------------------------
    # Send actual WAV to graph
    # -----------------------------------------

    user_id = cl.user_session.get("user_id")
    interview_id = cl.user_session.get("interview_id")

    if not interview_id:
        await cl.Message(content="Interview ID not found").send()
        return


    async with httpx.AsyncClient() as client:
        response = await client.post(url=f"{FASTAPI_URL}/interview/audio",
                                     json={
                                         "user_id" : user_id,
                                        "interview_id" : interview_id,
                                        "user_audio" : str(audio_path)
                                    }
                                )
    
    
    response.raise_for_status()
    result = response.json()

    context = result.get("response", None)

    if context is None :
        await cl.Message(content="No response came from the backend.")
        return
    else:
        await cl.Message(
                        content=str(context) #result.get("topic", "No response")
                    ).send()

    # Clear buffer
    cl.user_session.set("audio_buffer", None)


@cl.on_message
async def on_message(message: cl.Message):

    # --------------------------------------------------
    # TEXT INPUT
    # This handles normal user text and NOT the resume interview logic.
    # --------------------------------------------------
    user_id = cl.user_session.get("user_id")
    interview_id = cl.user_session.get("interview_id")

    if not interview_id:
        await cl.Message(content="Interview ID not found").send()
        return

    print(message.content)

    async with httpx.AsyncClient() as client:
         response = await client.post(url=f"{FASTAPI_URL}/interview/text",
                                    json={
                                        "user_id" : user_id,
                                        "interview_id" : interview_id,
                                        "user_input" : message.content
                                    }
                                )

    response.raise_for_status()
    result = response.json()

    context = result.get("response", None)

    if context is None :
        await cl.Message(content="No response came from the backend.")
        return
    
    else:
        await cl.Message(
                content=str(context) #result.get("topic", "No response")
            ).send()

    


# ================================================================
# RESUME WORKFLOW
# This is the ONLY place where the resume workflow starts.
# After this returns, future text/audio input automatically
# goes through on_message/on_audio_* again.
# ================================================================
@cl.action_callback(name="continue_interview")
async def continue_interview(actions : cl.Action):

    interview_id= cl.user_session.get("interview_id")
    user_id = cl.user_session.get("user_id")

    callback_interview_id = actions.payload.get("interview_id")
    callback_user_id = actions.payload.get("user_id")
    job_id = actions.payload.get("job_id")

    if callback_interview_id != interview_id or callback_user_id != user_id:
        print(f"SSE result received is NOT for the current interview and user.")
        return

    if not callback_interview_id:
        await cl.Message(content="Interview Id NOT found.")
        return

    async with httpx.AsyncClient() as client:
        response = await client.post(url=f"{FASTAPI_URL}/interview/resume",
                               json={
                                   "user_id" : user_id,
                                    "interview_id" : interview_id,
                                    "user_input" : "Continue Interview"
                               }
                            )

    response.raise_for_status()

    result = response.json()
    
    await actions.remove()

    context = result.get("response", None)
    
    if context is None :
        await cl.Message(content="No response came from the backend.")
        return
    
    else:
        await cl.Message(
                content=str(context) #result.get("topic", "No response")
            ).send()

    





    
    
