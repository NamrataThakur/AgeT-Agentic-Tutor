from typing  import Dict, List, Any
import numpy as np
import re
from sklearn.metrics.pairwise import cosine_similarity
import os
import sys
os.pardir

parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))

# 2. Append this parent directory to Python's search paths
if parent_dir not in sys.path:
    sys.path.append(parent_dir)

from embeddings.embedders import EmbeddingsCreator
from config.settings import settings


openai_api_key = os.getenv("OPENAI_ API_KEY")

class BucketTopicPacketFilter:
    def __init__(self):
        self.embedders = EmbeddingsCreator(embed_model_type=settings.MODEL_TYPE)
        self.concept_threshold = settings.CONCEPT_FILTERING_THRESHOLD
        self.chunk_threshold = settings.CHUNK_THRESHOLD
        self.primary_concept_weight = settings.PC_WEIGHTAGE
        self.secondary_concept_weight = settings.SC_WEIGHTAGE

    
    @staticmethod
    def normalize(value : str) -> str:
        
        return

    @staticmethod   
    def get_text(item : Any) -> str:
        return


    def get_embedding(self, texts : List[str] ) -> np.ndarray:
        return


    def get_semantic_scores(self, candidates : List[str], anchors : List[str]) -> np.ndarray:
        return

    
    async def filter_concepts(self, 
                              core_concepts : List[Any], 
                              primary_concept : List[Any], 
                              secondary_concepts : List[Any]
                              ):


        
        return 
    
    async def filter_chunks(self):
        return
    
    async def filter_paths(self):
        return

    async def filter_equations(self):
        return


    
    async def filter_topic_packet(self, topic_packets : Dict, bucket : Dict, difficulty : List[str]) -> Dict:
        return