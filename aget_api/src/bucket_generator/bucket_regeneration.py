from typing import Dict, List
import os
import sys
os.pardir

parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))

# 2. Append this parent directory to Python's search paths
if parent_dir not in sys.path:
    sys.path.append(parent_dir)

openai_api_key = os.getenv("OPENAI_API_KEY")

from bucket_generator.bucket_topic_packet_filter import BucketTopicPacketFilter
from config.settings import settings
from db.mongo import MongoDb
from data_models.question import QuestionAllBatch
from question_generator.question_bank_generation import QuestionGenerator



class BucketRegenerator: 
    def __init__(self, db: MongoDb):
       self.max_bucket_count = settings.BUCKET_MAX_COUNT
       self.min_bucket_count = settings.BUCKET_MIN_THRESHOLD
       self.db = db

       self.topic_packet_filtering = BucketTopicPacketFilter()       
       self.qs_generator = QuestionGenerator()


    def get_prompt(self, difficulty: str, status : str) -> List[dict]:
    
        prompt_hash = []

        cursor = self.db.prompt_hash_collection.find_one(
                                                            {
                                                                "difficulty" : difficulty,
                                                                "status" : status
                                                            },
                                                            {
                                                                "_id" : 0,
                                                                "system_prompt" : 1,
                                                                "user_prompt" : 1,
                                                                "prompt_hash" : 1,
                                                                "difficulty" : 1,
                                                                "prompt_id" : 1,
                                                                "version" : 1
                                                            },
                                                            sort=
                                                                [
                                                                    (
                                                                        "version" , -1
                                                                    )
                                                                ]
                                                        )

        if cursor is None:
            raise ValueError(
                f"No prompt found for difficulty='{difficulty}', status='{status}'"
            )
        
        prompt_hash.append(cursor)

        return prompt_hash


    def add_qs_buckets(self, questions_bank : List[Dict], bucket_info : List[Dict]) -> List[Dict]:
    
        #---- Concept -> Bucket Name
        concept_to_bucket = dict()

        for bucket in bucket_info:
            for concept in bucket["primary_concepts"]:
                concept_to_bucket[concept] = {
                        "bucket_name" : bucket["bucket_name"],
                        "bucket_id" : bucket["bucket_id"]
                    }

            #If the primary concept not found, then use seconday concept
            for concept in bucket["secondary_concepts"]:
                if concept not in concept_to_bucket:
                    concept_to_bucket[concept] = {
                            "bucket_name" : bucket["bucket_name"],
                            "bucket_id" : bucket["bucket_id"]
                        }
                    
        
        #--- Assign bucket name to each question ----
        for question in questions_bank:
            primary_concept = question["question"]["primary_concept"]
            bucket_details = concept_to_bucket.get(primary_concept, "Uncategorized")
            question["bucket_name"] = bucket_details["bucket_name"]
            question["bucket_id"] = bucket_details["bucket_id"]


        return questions_bank
    
    
    async def bucket_regeneration_pipeline(self, topic_packets : Dict, bucket_info : List[Dict]):

        actual_added_counts = []

        for bucket in bucket_info:
            print(f"Bucket regeneration pipeline started for {bucket["bucket_name"]}..!")
            
            #Step 1: Get the distinct unhealthy levels:
            unhealthy_levels = list(bucket["level"].keys())

            #Step 2: Fetch the bucket information from topic packet:
            entity_buckets = topic_packets["concept_buckets"]

            # for buc in bucket_tp_list:
            #     if bucket["bucket_id"] == buc["bucket_id"]:
            #         bucket_concept_info = buc

            bucket_concept_info = [buc for buc in entity_buckets if buc["bucket_id"] == bucket["bucket_id"]]

            filtered_topic_packet = await self.topic_packet_filtering.filter_topic_packet(topic_packets=topic_packets,
                                                                                    bucket=bucket_concept_info[0],
                                                                                    difficulty=unhealthy_levels)

            bucket_dict = dict()
            level_count_dict = dict()
            #Step 3: For each of the unhealthy levels, fetch the prompt and start the question generation:
            for level in unhealthy_levels:
                
                print(f"Question generation pipeline started for {level} level..!")

                #Step 3a: Get the appropiate prompt considering the difficulty level from the MongoDB:
                prompt = self.get_prompt(difficulty=level, status="test")
                print(f"{level} Prompt Version Selected : {prompt[0]['version']}")

                #Step  3b: Total questions to generate depends on the existing question count and the max count for all levels:
                num_qs_to_generate = self.max_bucket_count - bucket["level"][level]
                print(f"Total questions to generate for {level} level : {num_qs_to_generate}")

                #Step 3c: Question generation pipeline triggered for this level:
                new_qsBank = self.qs_generator.generate_question_bank(prompt = prompt, 
                                                                        topic_info = filtered_topic_packet, 
                                                                        num_questions=num_qs_to_generate)
                
                #Step 3d: Update QS Bank with Bucket info:
                # new_qsBucket = self.add_qs_buckets(questions_bank=new_qsBank, bucket_info = entity_buckets)
                # print(f"Total {level} Questions Generated : {len(new_qsBucket)}")
                for question in new_qsBank:
                    question["bucket_name"] = bucket["bucket_name"]
                    question["bucket_id"] = bucket["bucket_id"]
                print(f"Total {level} Questions Generated : {len(new_qsBank)}")  
                level_count_dict[level] = len(new_qsBank)

                #Step 3e: Insert into DB:
                qs_model = QuestionAllBatch.model_validate(obj={"question_batch" : new_qsBank})
                self.db.ingest_question_bank(qs_bank=qs_model.question_batch)
                print(f"Question Bank for {level} Questions Inserted in MongoDB Successfully..!")
                print("------------------------------------------------------------------------")

            bucket_dict["bucket_id"] = bucket["bucket_id"]
            bucket_dict["count"] = level_count_dict
            actual_added_counts.append(bucket_dict)
            print(f"Bucket regeneration pipeline completed for {bucket["bucket_name"]}..!")

        return ("Bucket Regeneration Completed", actual_added_counts)