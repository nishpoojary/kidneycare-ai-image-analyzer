
from app.rag.retrieval_service import KidneyKnowledgeRetriever


CATEGORY_QUERIES = {
    "normal": (
        "kidney anatomy, normal kidney structure, "
        "kidney function, filtering blood, urine production"
    ),
    "cyst": (
        "simple kidney cysts, fluid-filled sacs in kidneys, "
        "kidney cyst characteristics, symptoms, complications, "
        "causes, evaluation and follow-up"
    ),
    "stone": (
        "kidney stones, stone formation, symptoms, causes, "
        "complications, diagnosis and evaluation"
    ),
    "tumor": (
        "kidney cancer, renal cell carcinoma, kidney tumor, "
        "symptoms, risk factors, diagnosis, evaluation "
        "and treatment information"
    )
}


class KidneyRAGService:

    def __init__(self):
        self.retriever = KidneyKnowledgeRetriever()

    def generate_context(self, prediction, confidence, top_k=3):

        category = str(prediction).strip().lower()

        if category not in CATEGORY_QUERIES:
            raise ValueError("Invalid kidney prediction category.")

        confidence = float(confidence)

        if not 0 <= confidence <= 1:
            raise ValueError("Confidence must be between 0 and 1.")

        query = CATEGORY_QUERIES[category]

        documents = self.retriever.search(
            query=query,
            category=category,
            top_k=top_k
        )

        medical_information = []
        sources = []
        seen_sources = set()

        for document in documents:

            source = {
                "title": document["title"],
                "organization": document["organization"],
                "url": document["url"]
            }

            medical_information.append({
                "content": document["text"],
                "source": source,
                "similarity_score": round(
                    float(document["similarity_score"]), 4
                )
            })

            source_key = document["url"]

            if source_key not in seen_sources:
                sources.append({
                    **source,
                    "similarity_score": round(
                        float(document["similarity_score"]), 4
                    )
                })
                seen_sources.add(source_key)

        return {
            "prediction": category,
            "model_confidence": round(confidence, 4),
            "confidence_note": (
                "Model confidence is a classifier score. "
                "It is not a confirmed diagnosis, a calibrated "
                "probability, or a measure of clinical certainty."
            ),
            "medical_information": medical_information,
            "sources": sources,
            "retrieved_passage_count": len(medical_information),
            "information_available": bool(medical_information),
            "disclaimer": (
                "Educational information only. Retrieved passages "
                "describe general medical knowledge and do not "
                "confirm findings in the uploaded CT image. "
                "This system does not provide a medical diagnosis. "
                "Consult a qualified healthcare professional."
            )
        }


if __name__ == "__main__":

    rag = KidneyRAGService()

    for category in ["normal", "cyst", "stone", "tumor"]:

        result = rag.generate_context(
            prediction=category,
            confidence=0.90
        )

        print("\n" + "=" * 50)
        print("CATEGORY:", result["prediction"])
        print("RETRIEVED PASSAGES:", result["retrieved_passage_count"])

        for item in result["medical_information"]:
            print("\nSimilarity:", item["similarity_score"])
            print("Text:", item["content"][:500])
            print("Source:", item["source"]["title"])
