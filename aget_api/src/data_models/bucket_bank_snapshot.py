from typing import List, Literal, Dict
from pydantic import BaseModel, Field


class BucketBankSnapshot(BaseModel):

    """
    A class representing a snapshot of the bucket bank specific to an user and an interview
    """

    user_id : str = Field(default=None, description="Unique ID for the user")
    interview_id : str = Field(description="Interview Id of the paused graph")
    buckets : List[Dict] = Field(default=None, description="Current Snapshot of the Bucket Bank for this user and this interview")