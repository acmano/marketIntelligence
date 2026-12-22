"""
Gerador de embeddings vetoriais, LOCAL e gratuito.

Modelo: multilingual-e5-small (384 dimensões), o mesmo do Nexus (Xenova/multilingual-e5-small,
versão quantizada q8). Roda em CPU via onnxruntime + tokenizers, sem torch, sem chave e sem
custo; nada sai da empresa. O modelo (~120 MB) é baixado uma vez do Hugging Face para
MI_EMBEDDING_CACHE_DIR e reaproveitado. Se a pasta já tiver o modelo (ex.: a do Nexus,
nexusApi/data/modelos), nenhum download é feito.

Prefixos do e5 (obrigatórios para a qualidade da busca):
- "passage: " para os artigos (gerar_embedding_artigo / gerar_embedding com tipo="passage")
- "query: "   para as perguntas do chat (gerar_embedding_consulta)

Variáveis de ambiente: MI_EMBEDDING_MODELO (padrão Xenova/multilingual-e5-small),
MI_EMBEDDING_CACHE_DIR (padrão ~/.cache/mi-embeddings), MI_EMBEDDING_MAX_TOKENS (padrão 512),
MI_EMBEDDING_THREADS (padrão 2).

Compatível com Python 3.8+
"""

import os
import threading
from typing import Any, List, Optional, Sequence

REPO_PADRAO = "Xenova/multilingual-e5-small"
ARQUIVO_MODELO = "onnx/model_quantized.onnx"
ARQUIVOS = [ARQUIVO_MODELO, "tokenizer.json", "config.json", "tokenizer_config.json"]
DIMENSOES = 384
NOME_MODELO = "multilingual-e5-small"  # gravado em mi.embeddings.modelo
PREFIXOS = {"passage": "passage: ", "query": "query: "}

_trava = threading.Lock()
_estado: Any = None  # (tokenizer, sessão onnx, nomes dos inputs)


def _pasta_modelo() -> str:
    repo = (os.getenv("MI_EMBEDDING_MODELO") or "").strip() or REPO_PADRAO
    base = (os.getenv("MI_EMBEDDING_CACHE_DIR") or "").strip() or os.path.join(
        os.path.expanduser("~"), ".cache", "mi-embeddings")
    pasta = os.path.join(base, *repo.split("/"))
    faltando = [a for a in ARQUIVOS if not os.path.exists(os.path.join(pasta, a))]
    if faltando:
        from huggingface_hub import hf_hub_download
        for arq in faltando:
            hf_hub_download(repo_id=repo, filename=arq, local_dir=pasta)
    return pasta


def _carregar() -> Any:
    global _estado
    with _trava:
        if _estado is None:
            import onnxruntime as ort
            from tokenizers import Tokenizer

            pasta = _pasta_modelo()
            tok = Tokenizer.from_file(os.path.join(pasta, "tokenizer.json"))
            maximo = int(os.getenv("MI_EMBEDDING_MAX_TOKENS") or 512)
            tok.enable_truncation(max_length=maximo)
            tok.enable_padding()
            opcoes = ort.SessionOptions()
            opcoes.intra_op_num_threads = int(os.getenv("MI_EMBEDDING_THREADS") or 2)
            sessao = ort.InferenceSession(os.path.join(pasta, ARQUIVO_MODELO), opcoes,
                                          providers=["CPUExecutionProvider"])
            _estado = (tok, sessao, [i.name for i in sessao.get_inputs()])
        return _estado


def _vetorizar(textos: Sequence[str]) -> List[List[float]]:
    """Média ponderada pela máscara (mean pooling) + normalização L2, como o transformers.js."""
    import numpy as np

    tok, sessao, nomes = _carregar()
    enc = tok.encode_batch(list(textos))
    ids = np.array([e.ids for e in enc], dtype=np.int64)
    mascara = np.array([e.attention_mask for e in enc], dtype=np.int64)
    entradas = {"input_ids": ids, "attention_mask": mascara}
    if "token_type_ids" in nomes:
        entradas["token_type_ids"] = np.zeros_like(ids)
    saida = sessao.run(None, {k: v for k, v in entradas.items() if k in nomes})[0]
    m = mascara[:, :, None].astype(np.float32)
    media = (saida * m).sum(axis=1) / np.clip(m.sum(axis=1), 1e-9, None)
    norma = np.clip(np.linalg.norm(media, axis=1, keepdims=True), 1e-12, None)
    return (media / norma).astype(float).tolist()


def _limpar(texto: str) -> str:
    return (texto or "").encode("utf-8", errors="ignore").decode("utf-8").strip()


def gerar_embeddings(textos: Sequence[str], tipo: str = "passage", lote: int = 16) -> List[List[float]]:
    """Vetores (384 dim) de vários textos, em lotes. `tipo`: "passage" (artigo) ou "query" (pergunta)."""
    if tipo not in PREFIXOS:
        raise ValueError("tipo deve ser 'passage' ou 'query'")
    prefixados = [PREFIXOS[tipo] + _limpar(t) for t in textos]
    saida: List[List[float]] = []
    for i in range(0, len(prefixados), max(1, lote)):
        saida.extend(_vetorizar(prefixados[i:i + lote]))
    return saida


def gerar_embedding(texto: str, tipo: str = "passage") -> List[float]:
    """Vetor de 384 dimensões do texto informado."""
    return gerar_embeddings([texto], tipo)[0]


def gerar_embedding_consulta(pergunta: str) -> List[float]:
    """Vetor da pergunta do chat (prefixo "query: ")."""
    if not (pergunta or "").strip():
        raise ValueError("A pergunta não pode ser vazia.")
    return gerar_embedding(pergunta, "query")


def texto_artigo(titulo: Optional[str], resumo_pt: Optional[str]) -> str:
    """Título + resumo separados por parágrafo, o mesmo texto de antes."""
    if not titulo and not resumo_pt:
        raise ValueError("Título e resumo não podem ser ambos vazios.")
    return f"{titulo or ''}\n\n{resumo_pt or ''}".strip()


def gerar_embedding_artigo(titulo: str, resumo_pt: str) -> List[float]:
    """Embedding do artigo (título + resumo) com o prefixo "passage: "."""
    return gerar_embedding(texto_artigo(titulo, resumo_pt), "passage")
