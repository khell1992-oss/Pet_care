# ==============================================================================
# vector_db.py : 저장해 둔 벡터 DB와 조각 정보 불러오기 (원래 # 27 - 3, # 28 앞부분)
# ------------------------------------------------------------------------------
# PDF를 새로 추가했거나 정제 방식을 바꿨다면, 먼저 build_vector_db.py 로
# 벡터 DB를 다시 만든 뒤 이 파일로 불러오세요.
# ==============================================================================

import faiss
import pandas as pd
from sentence_transformers import SentenceTransformer, CrossEncoder

import config
import bm25_search  # 키워드 검색(BM25) - 261221추가

# 불러온 것을 담아 둘 곳 (처음에는 비어 있음)
vector_index = None      # FAISS 벡터 DB
dataset_chunk = []       # 조각 정보 [{"text", "source", "path", "page", "pet"}, ...]
embedding_model = None   # 질문을 벡터로 바꾸는 모델
reranker = None          # 검색 결과를 다시 채점하는 모델


def load_vector_db():

    global vector_index, dataset_chunk, embedding_model, reranker

    # 1) 벡터 DB 불러오기
    vector_index = faiss.read_index(config.VECTOR_PATH)

    # 2) 조각 정보 불러오기 → 표를 원래 모양(딕셔너리 리스트)으로 되돌리기
    chunk_df = pd.read_csv(config.CHUNK_PATH, encoding="utf-8-sig")
    dataset_chunk = chunk_df.to_dict("records")

    # 3) 임베딩 모델 / 리랭커 불러오기 (처음 한 번은 다운로드에 몇 분 걸림)
    embedding_model = SentenceTransformer(config.EMBEDDING_MODEL)
    reranker = CrossEncoder(config.RERANKER_MODEL, max_length=512)

    # 4) 확인 : 벡터 수와 조각 수가 같아야 정상
    print("벡터 수 :", vector_index.ntotal)
    print("조각 수 :", len(dataset_chunk))

    if vector_index.ntotal == len(dataset_chunk):
        print("확인 완료 : 벡터 수와 조각 수가 같아요")
    else:
        print("주의 : 벡터 수와 조각 수가 달라요. 저장한 파일을 다시 확인하세요")

    # 5) 키워드 검색(BM25) 준비 : 조각 글을 단어로 나눠서 검색 사전 만들기 (261221 추가)
    if config.USE_BM25:
        bm25_search.build_bm25(dataset_chunk)