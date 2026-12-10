from typing  import Dict, List, Any
import numpy as np
import re
from sklearn.metrics.pairwise import cosine_similarity
import unicodedata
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

        value = unicodedata.normalize("NFKC", value)
        value = value.lower().strip()
        value = value.replace("_", "").replace("-", "")
        value = re.sub(r"[^\w\s]", " ", value)
        value = re.sub(r"\s+", " ", value).strip()
        return value


    @staticmethod   
    def get_text(item : Any) -> str:

        if isinstance(item, str):
            return item

        if isinstance(item, dict):

            #Check the keys:
            for key in ("concept", "entity", "name", "text", "content"): 

                if item.get(key):
                    val = str(item[key])
                    return val
        
        return ""


    def get_embedding(self, texts : List[str] ) -> np.ndarray:

        if not texts:
            return np.empty((0,0))

        embeddings = np.asarray(self.embedders.get_query_embeddings(query=texts))

        if embeddings.ndim == 1:
            embeddings = embeddings.reshape(1, -1)

        return embeddings


    def get_semantic_scores(self, candidates : List[str], anchors : List[str]) -> np.ndarray:

        if not candidates or not anchors:
            return np.zeros(len(candidates))

        candidate_embeddings = self.get_embedding(texts=candidates)
        anchor_embeddings = self.get_embedding(texts=anchors)

        #X.shape --> N * 768, Y.shape = 768 * M
        #Similarity Matrix Shape --> (N*768) X (768*M) = N * M where N = n of candidates and M = no of anchors
        similarity_matrix = cosine_similarity(X=candidate_embeddings, Y=anchor_embeddings)

        #Get the max score for each candidates against any anchor
        scores = similarity_matrix.max(1)

        return scores

    
    async def filter_concepts(self, 
                              core_concepts : List[Any], 
                              primary_concepts : List[Any], 
                              secondary_concepts : List[Any]
                              ):

        
        #Step 1: Normalize the Primary and Secondary Concepts:
        primary_concepts_normalized = [
                                        self.normalize(value=concept)
                                        for concept in primary_concepts
                                    ]

        secondary_concepts_normalized = [
                                            self.normalize(value=concept) 
                                            for concept in secondary_concepts
                                        ]


        #Step 2: Keep primary concepts as a part of final extended concepts:
        #Extended Concepts --> Original Primary Concepts + Selected Candidate Concepts (from overall core concepts)
        extended_concepts ={
                            self.normalize(value=concept) : concept
                                for concept in core_concepts
                                    if self.normalize(concept) in primary_concepts_normalized
                        }

        #Step 3: Select the remaning concepts from core concepts as candidate concepts:
        candidate_concepts = [
                                concept 
                                    for concept in core_concepts
                                        if self.normalize(value=concept) not in primary_concepts_normalized
                            ]

        candidate_concepts_normalized = [
                                            self.normalize(value=concept)
                                            for concept in candidate_concepts
                                        ]

        candidate_concepts_dict = {
                                    self.normalize(value=concept) : concept 
                                    for concept in candidate_concepts
                                }
        
        #Step 4: Compute the semantic score between candidate concepts and primary concepts:
        primary_scores = self.get_semantic_scores(candidates=candidate_concepts_normalized,
                                                  anchors=primary_concepts_normalized)

        #Step 5: Compute the semantic score between candidate concepts and secondary concepts:
        secondary_scores = self.get_semantic_scores(candidates=candidate_concepts,
                                                    anchors=secondary_concepts_normalized)

        
        #Step 6: For every candidate concept, compute weighted overall score:
        for i, concept in enumerate(candidate_concepts_normalized):

            overall_semantic_score = (
                                        self.primary_concept_weight * primary_scores[i] 
                                        +
                                        self.secondary_concept_weight * secondary_scores[i] 
                                    )
            #Step 7: If the weighted overall score exceeds the threshold, that candidate concept is then finalized as extended concepts:
            if overall_semantic_score >= self.concept_threshold:

                extended_concepts[concept] = candidate_concepts_dict[concept]


        #Step 8: Return the final list of extended concepts:
        return list(extended_concepts.values())

    
    
    async def filter_chunks(self,
                            chunks : List[str],
                            primary_concepts : List[Any], 
                            extended_concepts : List[Any]
                        ):

        filtered_chunks = []

        #Step 1: From the extended concepts, first filter out the secondary concepts (everything other than primary concepts from the extended concept list):
        secondary_concepts = [
                                concept 
                                    for concept in extended_concepts
                                        if concept not in primary_concepts
                            ]
        
        #Step 2: Compute the semantic score between chunk texts and primary concepts:
        primary_scores = self.get_semantic_scores(candidates=chunks,
                                                  anchors=primary_concepts)

        #Step 3: Compute the semantic score between candidate concepts and secondary concepts:
        secondary_scores = self.get_semantic_scores(candidates=chunks,
                                                    anchors=secondary_concepts)

        #Step 4: For every chunks, compute weighted overall score:
        for i, chunk in enumerate(chunks):

            overall_semantic_score = (
                                        self.primary_concept_weight * primary_scores[i]
                                        + 
                                        self.secondary_concept_weight * secondary_scores[i]
                                    )

            #Step 5: If the weighted overall score exceeds the threshold, that chunk is then finalized as extended filtered chunks:
            if overall_semantic_score >= self.chunk_threshold:

                filtered_chunks.append(chunk)


        #Step 6: Return the final list of extended chunks:
        return filtered_chunks

    
    async def filter_paths(self,
                           paths : Dict,
                           extended_concepts : List[str]
                           ):

        filtered_paths = dict()

        for concept in extended_concepts:
            if concept in list(paths.keys()):
                filtered_paths[concept] = paths[concept]


        return filtered_paths


    
    async def filter_topic_packet(self, topic_packets : Dict, 
                                  bucket : Dict, 
                                  difficulty : List[str]) -> Dict:


        filtered_topic_packet = dict()
        filtered_topic_packet["topic_id"] = topic_packets["topic_id"]
        filtered_topic_packet["created_at"] = topic_packets["created_at"]
        
        core_concepts = topic_packets["core_concepts"]
        chunk_texts = topic_packets["supporting_chunks"]

        primary_concepts = bucket["primary_concepts"]
        secondary_concepts = bucket["secondary_concepts"]

        # 1. Filter concepts.
        extended_concepts = self.filter_concepts(core_concepts=core_concepts,
                                                 primary_concepts=primary_concepts,
                                                 secondary_concepts=secondary_concepts)

        filtered_topic_packet["core_concepts"] = extended_concepts


        # 2. Filter supporting chunks based on filtered concepts:
        filtered_chunks = self.filter_chunks(chunks=chunk_texts,
                                             primary_concepts=primary_concepts,
                                             extended_concepts=extended_concepts)

        filtered_topic_packet["supporting_chunks"] = filtered_chunks

        path_dict = dict()

        # 3. Difficulty-specific path and equation filtering based on filtered concepts:
        for diff_level in difficulty:
            if diff_level == "medium":

                paths = topic_packets["concept_paths"]["2_hop"]

                filtered_medium_paths = self.filter_paths(paths=paths,
                                                   extended_concepts=extended_concepts)
                
                path_dict["2_hop"] = filtered_medium_paths
                
                filtered_topic_packet["retrieved_equations"] = topic_packets["retrieved_equations"]

            
            if diff_level == "hard":

                paths = topic_packets["concept_paths"]["3_hop"]

                filtered_hard_paths = self.filter_paths(paths=paths,
                                                        extended_concepts=extended_concepts)
                
                path_dict["3_hop"] = filtered_hard_paths

                filtered_topic_packet["related_equations"] = topic_packets["related_equations"]
                
        filtered_topic_packet["concept_paths"] = path_dict

        return filtered_topic_packet