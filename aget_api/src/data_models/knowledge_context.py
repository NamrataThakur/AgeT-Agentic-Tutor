#This context contains the Question related information loaded from MongoDB.

from typing import Dict, List
from pydantic import BaseModel, Field

class KnowledgeContext(BaseModel):
    topic : str | None = Field(default=None, description="Topic for Qs Bank")
    question_bank : List[Dict] | None = Field(default=None, description="Global Question Bank on the topic chosen")
    bucket_bank : List[Dict] | None = Field(default=None, description="Global Bucket Information")
    current_qs_bank_version : int | None = Field(default=None, description="Current Version of the Gloabl Question Bank")
