import os
import sys
os.pardir

parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))

# 2. Append this parent directory to Python's search paths
if parent_dir not in sys.path:
    sys.path.append(parent_dir)


from knowledge_mcp.schema import BucketGeneratorRequest, BucketGeneratorResponse, QSBankStatus
from infrastructure.background.job_manager import JobManager
from infrastructure.background.executor import BackgroundExecutor
from infrastructure.background.job_model import BackgroundJob
from aget_api.src.bucket_generator.bucket_regeneration_pipeline import BucketRegenerationPipeline


class BucketGeneratorTool:
    def __init__(self, 
                    bucket_pipeline : BucketRegenerationPipeline,
                    job_manager : JobManager,
                    executor : BackgroundExecutor):

        self.job_manager = job_manager
        self.background_executor = executor


    async def regenerate_bucket(self, request : BucketGeneratorRequest) -> BucketGeneratorResponse:
        """
        
        """
        bucket_details = request.bucket_info
        bucket_id_list = [buc["bucket_id"] for buc in bucket_details]
        bucket_ids = "-".join(bucket_id_list)

        job = BackgroundJob(
                                topic=request.topic_id,
                                task_name="bucket-regeneration",
                                bucket=bucket_ids,
                                eta_secs=180
                            )

        job = await self.job_manager.create_job(job=job)

        await self.background_executor.submit(
            task_name="bucket-regeneration",
            payload={
                "topic_id" : request.topic_id,
                "bucket_info" : request.bucket_info,
                "job_id" : job.get("job_id"),
                "user_id" : request.user_id,
                "interview_id" : request.interview_id
            }
        )

        return BucketGeneratorResponse(topic_id=request.topic_id,
                                       status=QSBankStatus.REGENERATING,
                                       qs_bank=None,
                                       bucket_bank=None,
                                       job_id=job.get("job_id"),
                                       eta_in_secs=job.get("eta_seconds"),
                                       message=(
                                           "Bucket Regeneration Started in the background."
                                       ),
                                       qs_bank_version=None
                                    )