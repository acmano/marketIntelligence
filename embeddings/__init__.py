"""Pipeline de geração de embeddings vetoriais (local, multilingual-e5-small, 384 dimensões)."""
from .generator import (
    gerar_embedding, gerar_embedding_artigo, gerar_embedding_consulta, gerar_embeddings,
)
__all__ = ["gerar_embedding", "gerar_embedding_artigo", "gerar_embedding_consulta",
           "gerar_embeddings"]
