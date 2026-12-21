from typing import Dict, List
import os
import sys
os.pardir

parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))

# 2. Append this parent directory to Python's search paths
if parent_dir not in sys.path:
    sys.path.append(parent_dir)


from bucket_generator.bucket_prequisites import BucketFetchRequisites
from bucket_generator.bucket_health_checker import BucketHealthChecker
from bucket_generator.bucket_regeneration import BucketRegenerator
from bucket_generator.global_bucket_creation import GlobalBucketCreation
from question_generator.save_question_bank import QuestionBankSave
from db.mongo import MongoDb
from data_models.concept_bucket_global import GlobalConcepBucket



class BucketRegenerationPipeline:
    def __init__(self, db: MongoDb,
                    bucket_creator : GlobalBucketCreation,
                    question_saver : QuestionBankSave,
                    health_checker : BucketHealthChecker
                ):

        self.db = db
        self.health_checker = health_checker
        self.qs_save = question_saver
        self.bucket_creator = bucket_creator

        self.bucket_regenerator = BucketRegenerator(db = self.db)
        self.bucket_prequisites = BucketFetchRequisites(db = self.db)


    async def bucket_level_regeneration_pipeline(self, topic_id : str, bucket_info : List[Dict]):

        print("Topic Packet is not provided. Fetching from DB..!")
        topic_packets = self.bucket_prequisites.fetch_topic_packet(topic=topic_id)

        #Step 18: Trigger bucket regeneration for them: This will update the Question Bank:
        message, actual_added_counts = await self.bucket_regenerator.bucket_regeneration_pipeline(topic_packets=topic_packets,
                                                                                           bucket_info=bucket_info)

        if message == "Bucket Regeneration Completed":
            print(message)

            #Step 19: Update Global Bucket Collection with the qs generated for each bucket-level count:
            #Step 22 - 23: Fetch from DB the latest updated question bank:
            full_qs_bank = self.qs_save.save_qs_bank()

            #Step 24: Update Question Bank Versioning in MongoDB:
            await self.qs_save.update_question_bank_version(topic=topic_id)

            #Step 19a: Compute the global bucket on this updated question bank:
            global_bucket = await self.bucket_creator.create_update_global_bucket(topic_id=topic_packets["topic_id"],
                                                                                    bucket_info=topic_packets["concept_buckets"],
                                                                                    question_bank = full_qs_bank
                                                                                )

            #Step 19b: Updating global bucket collection:
            global_bucket_model = GlobalConcepBucket.model_validate(global_bucket)
            self.db.update_global_bucket(topic_id=topic_packets["topic_id"],
                                            global_buckets=[global_bucket_model])
            
            global_bucket_dict = global_bucket.model_dump()

            #Step 20: Check Bucket Health by fetching from DB: Validate that all buckets are healthy:
            persisted_bucket = await self.bucket_prequisites.fetch_bucket_bank(topic=topic_packets["topic_id"])
            global_bucket_health = await self.health_checker.get_bucket_health_report(bucket_details=persisted_bucket[0])

            if not global_bucket_health["unhealthy_buckets"]:
                print("All Global Buckets are Healthy Now..!!")
            else:
                print("Some buckets remain unhealthy after regeneration..!")

        else:
            raise RuntimeError("Bucket regeneration failed.")


        #Step 21: Return this validated global bucket collection:
        regenerated_buckets = {
                                "question_bank": full_qs_bank,
                                "global_bucket": persisted_bucket,
                                "actual_added_counts" : actual_added_counts,
                                "health_report": global_bucket_health,
                                "message" : message,
                                "fully_healthy": not global_bucket_health["unhealthy_buckets"]
                            }
        return regenerated_buckets
                


    


    

    