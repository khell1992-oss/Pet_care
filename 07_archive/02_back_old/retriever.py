# RAG 검색기

from sentence_transformers import SentenceTransformer
import faiss
import numpy as np

# 문장을 숫자벡터로 변환해주는 모델
# embedding_model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
# 한국어 검색 성능이 더 좋은 모델로 교체 (처음 한 번은 다운로드에 몇 분 걸림)
embedding_model = SentenceTransformer("BAAI/bge-m3")

# 문서들을 벡터로 변환
# 조각에서 텍스트만 꺼내기 (출처 정보는 dataset_chunk에 그대로 남아 있음)
chunk_texts = [chunk["text"] for chunk in dataset_chunk]              # 기존 dataset_chunk에 source, path, page, pet이 들어가서 text만 뽑아서 씀.

doc_embeddings = embedding_model.encode(chunk_texts,
                                        convert_to_numpy=True,
                                        normalize_embeddings=True,
                                        batch_size=32,
                                        show_progress_bar=True)

# 벡터 검색 공간 생성
dimension = doc_embeddings.shape[1]

vector_index = faiss.IndexFlatIP(dimension)

# 검색할 문서 벡터 등록
vector_index.add(doc_embeddings.astype("float32"))

print("RAG 검색기 준비 완료")

# ==============================================================================
# 단어 하나만 맞아도 출처로 불러오는 문제 해결을 위한 코드
# 리랭커 : 질문과 자료를 함께 읽고 "정말 관련 있는지" 0~1 점수로 다시 매기는 모델
# (단어 몇 개만 겹치는 자료를 걸러내는 역할)
from sentence_transformers import CrossEncoder

SEARCH_K = 100            # 1단계에서 넉넉하게 가져올 후보 개수
# reranker = CrossEncoder("cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
#                         max_length=512)
reranker = CrossEncoder("BAAI/bge-reranker-v2-m3",
                        max_length=512)

MIN_SCORE = 0.3   # 리랭커 점수가 이보다 낮으면 관련 없는 자료로 보고 뺌 (0~1, 진단 셀 보고 조절)


def search_chunks(question, pet_type=None, top_k=4,
                  min_score=None, pet_info=None):

    if min_score is None:
        min_score = MIN_SCORE

    # 1. 검색어 구성
    if pet_type:
        search_query = f"{pet_type} {question}"
    else:
        search_query = question

    # 2. 질문을 벡터로 변환
    question_embedding = embedding_model.encode(
        [search_query],
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    # 3. FAISS에서 검색 후보 확보
    scores, indices = vector_index.search(
        question_embedding.astype("float32"),
        SEARCH_K
    )

    # 4. 동물 종류에 맞는 자료만 필터링
    candidates = []

    for i in indices[0]:

        if i == -1:
            continue

        chunk = dataset_chunk[i]

        if pet_type in ["강아지", "고양이"]:
            if chunk["pet"] != pet_type and chunk["pet"] != "공통":
                continue

        candidates.append(chunk)

    # 필터링 후 자료가 없으면 빈 결과 반환
    if not candidates:
        return []

    
    # 3. 사용자 프로필 정보를 리랭커 검색어에 추가
    rerank_query = search_query

    if pet_info:
        breed = str(pet_info.get("breed", "")).strip()
        health = str(pet_info.get("health", "")).strip()

        profile_details = []

        if breed:
            profile_details.append(f"품종: {breed}")

        if health:
            profile_details.append(f"건강 상태: {health}")

        if profile_details:
            rerank_query += "\n" + "\n".join(profile_details)

    # 4. 질문과 자료의 관련성 재평가
    pairs = [
        [rerank_query, chunk["text"]]
        for chunk in candidates
    ]

    rerank_scores = reranker.predict(pairs)


    # 6. 최소 점수 이상인 자료만 결과에 추가
    results = []

    for score, chunk in zip(rerank_scores, candidates):
        if score >= min_score:
            results.append((float(score), chunk))

    # 7. 관련성 점수 내림차순 정렬
    results.sort(key=lambda x: x[0], reverse=True)

    # 8. 상위 결과 반환
    return results[:top_k]


# def search_chunks(question, pet_type=None, top_k=4, min_score=None):

#     if min_score is None:
#         min_score = MIN_SCORE

#     # 검색할 때 동물 종류도 같이 넣기 → "고양이 모래는 ..." 처럼
#     if pet_type:
#         search_query = f"{pet_type} {question}"
#     else:
#         search_query = question

#     # 1단계 : 벡터 검색으로 비슷해 보이는 후보를 넉넉하게 가져오기
#     question_embedding = embedding_model.encode([search_query],
#                                                 convert_to_numpy=True,
#                                                 normalize_embeddings=True)

#     scores, indices = vector_index.search(question_embedding.astype("float32"),
#                                           SEARCH_K)

#     # 2단계 : 다른 동물 자료는 빼기 (고양이 질문 → 강아지 전용 자료 제외)       #
#     candidates = []

#     for i in indices[0]:
#         if i == -1:
#             continue

#         chunk = dataset_chunk[i]

#         # 강아지 질문에는 강아지와 공통 자료만 사용
#         # 고양이 질문에는 고양이와 공통 자료만 사용
#         if pet_type in ["강아지", "고양이"]:
#             if chunk["pet"] != pet_type and chunk["pet"] != "공통":
#                 continue
#     # if i == -1:
#     #     continue

#     # chunk = dataset_chunk[i]

#     # # 강아지 질문에는 강아지와 공통 자료만 사용
#     # # 고양이 질문에는 고양이와 공통 자료만 사용
#     # if pet_type in ["강아지", "고양이"]:
#     #     if chunk["pet"] != pet_type and chunk["pet"] != "공통":
#     #         continue

#         candidates.append(chunk)

#     if not candidates:
#         return []

#     # 3단계 : 리랭커로 "질문과 정말 관련 있는지" 다시 점수 매기기
#     pairs = [[search_query, chunk["text"]] for chunk in candidates]
#     rerank_scores = reranker.predict(pairs)

#     results = []

#     for score, chunk in zip(rerank_scores, candidates):
#         if score >= min_score:
#             results.append((float(score), chunk))

#     # 점수 높은 순으로 정렬해서 top_k개만
#     results.sort(key=lambda x: x[0], reverse=True)

#     return results[:top_k]


def retrieve_context(question, pet_type=None, top_k=3,
                     pet_info=None):

    results = search_chunks(question,
                            pet_type,
                            top_k,
                            pet_info=pet_info)

    retrieved_docs = []
    sources = {}

    for score, chunk in results:

        retrieved_docs.append(f"[출처: {chunk['source']} {chunk['page']}쪽]\n{chunk['text']}")

        if chunk["source"] not in sources:
            sources[chunk["source"]] = {
                "path": chunk["path"],
                "pages": []
            }

        if chunk["page"] not in sources[chunk["source"]]["pages"]:
            sources[chunk["source"]]["pages"].append(chunk["page"])

    context = "\n\n".join(retrieved_docs)

    return context, sources


# 동물이 둘 이상일 때 동물마다 따로 검색
def retrieve_context_multi(question, pet_list, top_k=3,
                           pet_info=None):

    all_context = []
    all_sources = {}

    for pet in pet_list:

        context, sources = retrieve_context(question,
                                            pet,
                                            top_k,
                                            pet_info=pet_info)

        if context != "":
            all_context.append(f"[{pet} 관련 자료]\n{context}")

        for source, info in sources.items():
            new_name = f"{pet} 자료 / {source}"
            all_sources[new_name] = info

    context = "\n\n".join(all_context)

    return context, all_sources

# ==============================================================================