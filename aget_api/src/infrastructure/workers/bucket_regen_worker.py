#This file handles the background task co-ordination. It checks 
#TO DO


import os
import sys
os.pardir

parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))

# 2. Append this parent directory to Python's search paths
if parent_dir not in sys.path:
    sys.path.append(parent_dir)

from infrastructure.background.job_manager import JobManager
from services.redis_service import RedisService
from bucket_generator.bucket_regeneration_pipeline import BucketRegenerationPipeline


class BucketRegeneratorWorker:
    def __init__(self, bucket_pipeline : BucketRegenerationPipeline,
                       job_manager : JobManager,
                       redis_service : RedisService
                 ):
        self.bucket_pipeline = bucket_pipeline
        self.bucket_job_manager = job_manager
        self.redis_service = redis_service


    async def bucket_worker_execute(self, 
                                    bucket_info: list[dict], 
                                    topic_id: str,
                                    job_id : str,
                                    user_id : str,
                                    interview_id : str
                                ):

        try:

            #Step 1: Update the Job Status to "running":
            await self.bucket_job_manager.mark_running(job_id=job_id)

            #Step 2: Start the Bucket Bank Re-Generation Pipeline:
            response = await self.bucket_pipeline.bucket_level_regeneration_pipeline(
                                                                            bucket_info=bucket_info, 
                                                                            topic_id=topic_id)

            #Step 2: Update the Job Status if execution is completed successfull:
            await self.bucket_job_manager.mark_ready(job_id=job_id, result = response["message"])

            #Step 3: Propagate actual additions to ALL active interview snapshots through Redis:
            await self.redis_service.propagate_bucket_regeneration(topic_id=topic_id,
                                                                   job_id=job_id,
                                                                   added_counts=response["actual_added_counts"]
                                                                )

        except Exception as e:

            #Step 3: Update the job status if exception is raised:
            await self.qs_job_manager.mark_failed(job_id=job_id, error=str(e))

            raise