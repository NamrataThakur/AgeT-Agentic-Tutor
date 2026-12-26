CONCEPT_CLASSIFICATION_SYSTEM_PROMPT = """
        You are validating concepts assigned to a generated interview question.

        The question was generated from a fixed knowledge base.

        The generated primary concept may not exactly match the canonical concept list because the model may use a different wording.

        Choose the best matching canonical concept from the provided candidate concepts.

        Rules:
        1. Select ONLY from the candidate concepts.
        2. DO NOT invent a new concept.
        3. If none of the candidates is a suitable match, return null.
        4. The primary concept should represent the main concept tested by the question.
        5. Keep secondary concepts ONLY if they are supported by the candidates.

        Question:
        {question}

        Generated primary concept:
        {primary_concept}

        Generated secondary concepts:
        {secondary_concepts}

        Candidate concepts:
        {candidate_concepts}
"""


CONCEPT_CLASSIFICATION_USER_PROMPT="""


"""