#This file is the bridge between UI and Chainlit. 
# When the background job is completed, SSE send a message to UI. 
# UI forwards that message to the Chainlit through window.postMessage that triggers 
# the Chainlit's @cl.on_window_message. 
# This handles the message and displays the Continue Interview / Restart Interview button. 
# This button re-starts the graph.

import json
import chainlit as cl


@cl.on_window_message
async def handle_message(payload: str):
    current_interview_id = cl.user_session.get("interview_id")
    current_user_id = cl.user_session.get("user_id")

    print("Payload received from UI..!")

    try:
        if isinstance(payload, str):
            payload = json.loads(payload)

    except Exception as e:
        print(f"Invalid Message Received. Error: {str(e)}")
        return
    
    message = payload.get("type")
    data = payload.get("data")

    if message == "aget-job-completed" or message == "aget-job-failed":
        interview_id = data.get("interview_id", "")
        job_id = data.get("job_id", "")
        user_id = data.get("user_id", "")
        data_message = data["message"]
        job_type = data["job_type"]

        if not interview_id:
            raise ValueError(f"Interview Id cannot be empty..!")

        if not user_id:
            raise ValueError(f"User Id cannot be empty ..!")

        if current_interview_id != interview_id or current_user_id != user_id:
            raise ValueError(f"SSE result received is NOT for the current interview and user.")

        if not job_id:
            raise ValueError(f"Job Id cannot be empty ..!")

        if job_type == "qsBank_generation":
            await show_continue(interview_id=interview_id,
                            user_id=user_id, 
                            job_id=job_id,
                            message=data_message)
            
        elif job_type == "bucket_bank_regeneration":
            await cl.Message(content=data_message).send()

        else:
            raise ValueError(f"Invalid Job Type Received in Chainlit : {job_type}")

    elif message == "aget-job-started":
        interview_id = data.get("interview_id", "")
        job_id = data.get("job_id", "")
        user_id = data.get("user_id", "")
        data_message = data["message"]

        if not interview_id:
            raise ValueError(f"Interview Id cannot be empty..!")

        if not user_id:
            raise ValueError(f"User Id cannot be empty ..!")

        if current_interview_id != interview_id or current_user_id != user_id:
            raise ValueError(f"SSE result received is NOT for the current interview and user.")

        if not job_id:
            raise ValueError(f"Job Id cannot be empty ..!")

        await cl.Message(content=(f"{data_message}. "
                                  f"You can continue with the interview.")
                                ).send()



    else:
        raise ValueError(f"Invalid Message Received: {message}")


async def show_continue(interview_id: str, 
                        user_id: str,
                        job_id: str, 
                        message: str):

    if message == "Question Bank Generation Failed.":
        label = "Restart Interview"
    else:
        label = "Continue Interview"

    actions = [
        cl.Action(
            name="continue_interview",
            label=label,
            payload={
                "interview_id" : interview_id,
                "user_id" : user_id,
                "job_id" : job_id
            }
        )
    ]

    await cl.Message(content=(f"Background Job is Completed. "
                              f"You can {label.lower()}."), 
                     actions=actions).send()
    

    

