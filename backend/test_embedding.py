"""测试 Embedding API"""
from app.core.llm import embedding_client

try:
    embedding = embedding_client.embed("Hello world")
    print(f"Embedding dimension: {len(embedding)}")
    print(f"First 5 values: {embedding[:5]}")
except Exception as e:
    print(f"Error: {e}")
