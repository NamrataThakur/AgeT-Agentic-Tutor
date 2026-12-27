from typing import Dict, List
from pydantic import BaseModel, Field

class InputVerificationLLM(BaseModel):
    verification_response : bool
    justification : str