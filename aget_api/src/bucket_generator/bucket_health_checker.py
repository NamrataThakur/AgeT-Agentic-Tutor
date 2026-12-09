from collections import defaultdict
import pandas as pd
from typing import List, Dict
import json
import os
import sys
os.pardir

parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))

# 2. Append this parent directory to Python's search paths
if parent_dir not in sys.path:
    sys.path.append(parent_dir)

from data_models.concept_bucket_global import GlobalConcepBucket
from config.settings import settings

class BucketHealthChecker:
    def __init__(self, threshold = settings.BUCKET_MIN_THRESHOLD ):
        self.threshold = threshold

    async def get_bucket_health_report(self, bucket_details : Dict):

        buckets_list = bucket_details["buckets"]

        healthy_bucket = []
        unhealthy_bucket = []

        for bucket in buckets_list:
            b_name = bucket["bucket_name"]
            b_id = bucket["bucket_id"]
            unhealthy_level = {k: v for k,v in bucket["count"].items() if v <= self.threshold}
            healthy_level = {k:v for k,v in bucket["count"].items() if v > self.threshold}

            if unhealthy_level:
                obj = {
                    "bucket_id" : b_id,
                    "bucket_name" : b_name,
                    "count" : unhealthy_level
                }
                unhealthy_bucket.append(obj)


            if healthy_level:
                obj = {
                    "bucket_id" : b_id,
                    "bucket_name" : b_name,
                    "count" : healthy_level
                }
                healthy_bucket.append(obj)


        health_report = {
            "healthy_buckets" : healthy_bucket,
            "unhealthy_buckets" : unhealthy_bucket
        }
        return health_report