from typing import List, Dict
from pydantic import BaseModel, Field
from datetime import datetime

class GLobalQuestionBankVersion(BaseModel):

    topic : str = Field(default=None, description="Topic for the question bank.")
    question_bank_version : int = Field(default=None, description="Latest version of the question bank.")
    knowledge_hash : str = Field(default=None, description="Hash for the question bank.")
    easy_prompt_hash : str = Field(default=None, description="Hash for the prompt for easy questions of the question bank.")
    medium_prompt_hash : str = Field(default=None, description="Hash for the prompt for medium questions of the question bank.")
    hard_prompt_hash : str = Field(default=None, description="Hash for the prompt for hard questions of the question bank.")
    updated_at : datetime = Field(description="Date of updation")