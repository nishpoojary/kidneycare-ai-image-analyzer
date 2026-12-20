from app.rag.rag_service import KidneyRAGService

rag = KidneyRAGService()

for category in ["normal", "cyst", "stone", "tumor"]:
    print("\n" + "=" * 20, category.upper(), "=" * 20)

    result = rag.generate_context(category, 0.90)

    print("Information available:", result["information_available"])
    print("Retrieved sections:", len(result["medical_information"]))
    print("Sources:", len(result["sources"]))
