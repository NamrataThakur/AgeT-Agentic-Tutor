from dataclasses import dataclass
from typing import List, Dict, Any
import os
import sys
os.pardir

parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))

# 2. Append this parent directory to Python's search paths
if parent_dir not in sys.path:
    sys.path.append(parent_dir)


from db.mongo import MongoDb


class BucketFetchRequisites:
    def __init__(self, db: MongoDb):

        self.db = db


    async def fetch_bucket_bank(self, topic:str) -> List[Dict]:
        """
        Fetch the persisted global bucket inventory.
        Bucket details fetch from DB will happen along with fetching the question bank:
        """

        global_bucket_list = []

        cursor = self.db.global_bucket_collection.find_one(
                                                            {
                                                                "topic_id" : topic 
                                                            },
                                                            {
                                                                "_id" : 0,
                                                                "topic_id" : 1,
                                                                "buckets" : 1
                                                            }
                                                        )

        if cursor is None:
            raise ValueError(
                f"No bucket details found for topic='{topic}'."
            )

        global_bucket_list.append(cursor)
        return global_bucket_list


    def fetch_topic_packet(self, topic:str) -> Dict:
        """
        Fetch the persisted global bucket inventory.
        Bucket details fetch from DB will happen along with fetching the question bank:
        """

        global_topic_packet = self.db.topic_packet_collection.find_one(
                                                            {
                                                                "topic_id" : topic 
                                                            },
                                                            {
                                                                "_id" : 0,
                                                                "topic_id" : 1,
                                                                "knowledge_hash" : 1,
                                                                "core_concepts" : 1,
                                                                "supporting_chunks" : 1,
                                                                "concept_paths" : 1,
                                                                "retrieved_equations" : 1,
                                                                "related_equations" : 1,
                                                                "concept_buckets" : 1,
                                                                "created_at" : 1
                                                            },
                                                            sort=
                                                                [
                                                                    (
                                                                        "created_at" , -1
                                                                    )
                                                                ]
                                                        )

        if global_topic_packet is None:
            raise ValueError(
                f"No topic packet details found for topic='{topic}'."
            )

        return global_topic_packet

    