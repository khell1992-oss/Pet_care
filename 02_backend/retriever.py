# ==============================================================================
# retriever.py : 질문과 관련된 자료 검색 (원래 # 28, # 29)
# ------------------------------------------------------------------------------
# 1단계 : 벡터 검색으로 비슷해 보이는 후보를 넉넉하게 가져오기
# 2단계 : 다른 동물 자료는 빼기
# 3단계 : 리랭커로 "질문과 정말 관련 있는지" 다시 점수 매기기
# ※ vector_db.load_vector_db() 를 먼저 실행해야 합니다.
# ==============================================================================

import config
import vector_db
import bm25_search  # 키워드 검색(BM25) - 261221 추가

def search_chunks(question, pet_type=None, top_k=None, min_score=None, pet_info=None):

    if top_k is None:
        top_k = config.TOP_K

    if min_score is None:
        min_score = config.MIN_SCORE

    # 1. 검색어 만들기 : 동물 종류도 같이 넣기 → "고양이 모래는 ..." 처럼
    if pet_type:
        search_query = f"{pet_type} {question}"
    else:
        search_query = question

    # 2. 질문을 벡터로 바꿔서 비슷한 후보 찾기
    question_embedding = vector_db.embedding_model.encode([search_query],
                                                          convert_to_numpy=True,
                                                          normalize_embeddings=True)

    scores, indices = vector_db.vector_index.search(question_embedding.astype("float32"),
                                                    config.SEARCH_K)

    scores, indices = vector_db.vector_index.search(question_embedding.astype("float32"),
                                                    config.SEARCH_K)

    # 벡터 검색으로 찾은 조각 번호 모으기 (-1은 "못 찾음"이라 빼기)
    candidate_ids = []

    for i in indices[0]:
        if i != -1:
            candidate_ids.append(int(i))

    # 2-1. 키워드 검색(BM25)으로 찾은 조각 번호도 추가 (261221 추가)
    #      벡터 검색에 이미 있는 번호는 건너뛰고, 새로 찾은 것만 더하기
    if config.USE_BM25:

        vector_count = len(candidate_ids)
        bm25_ids = bm25_search.search_bm25(search_query, config.BM25_K)
        new_count = 0

        for i in bm25_ids:
            if i not in candidate_ids:
                candidate_ids.append(i)
                new_count = new_count + 1

        print(f"[검색] 벡터 후보 {vector_count}개 + BM25로 새로 찾은 후보 {new_count}개", flush=True)

    # 3. 다른 동물 자료는 빼기 (고양이 질문 → 강아지 전용 자료 제외)
    candidates = []

    for i in candidate_ids:

        chunk = vector_db.dataset_chunk[i]

        # 동물이 정해진 질문이면 (모름 제외) 그 동물 자료와 공통 자료만 남기기  261221
        if pet_type in config.PET_TYPES and pet_type != "모름":
            if chunk["pet"] != pet_type and chunk["pet"] != "공통":
                continue

        candidates.append(chunk)

    if not candidates:
        return []

    # 4. 사용자가 입력한 반려동물 정보(품종, 건강 상태)를 리랭커 검색어에 추가
    rerank_query = search_query

    if pet_info:
        breed = str(pet_info.get("breed", "")).strip()
        health = str(pet_info.get("health", "")).strip()

        if breed:
            rerank_query += f"\n품종: {breed}"

        if health:
            rerank_query += f"\n건강 상태: {health}"

    # 5. 리랭커로 질문과 자료의 관련성 다시 채점
    pairs = [[rerank_query, chunk["text"]] for chunk in candidates]
    rerank_scores = vector_db.reranker.predict(pairs)

    # 6. 최소 점수 이상인 자료만 남기기
    results = []

    for score, chunk in zip(rerank_scores, candidates):
        if score >= min_score:
            results.append((float(score), chunk))

    # 7. 점수 높은 순으로 정렬해서 top_k개만
    results.sort(key=lambda x: x[0], reverse=True)

    return results[:top_k]


# 검색 결과를 "모델에게 줄 참고자료 글"과 "출처 목록"으로 정리
def retrieve_context(question, pet_type=None, top_k=None, pet_info=None):

    results = search_chunks(question, pet_type, top_k, pet_info=pet_info)

    retrieved_docs = []  # 모델에게 줄 참고자료
    sources = {}         # {"파일이름": {"path": 파일경로, "pages": [쪽번호, ...]}}

    for score, chunk in results:

        # 참고자료 앞에 출처를 붙여서 모델도 볼 수 있게
        retrieved_docs.append(f"[출처: {chunk['source']} {chunk['page']}쪽]\n{chunk['text']}")

        # 같은 파일은 한 줄로 모으기
        if chunk["source"] not in sources:
            sources[chunk["source"]] = {"path": chunk["path"],
                                        "pages": []}

        if chunk["page"] not in sources[chunk["source"]]["pages"]:
            sources[chunk["source"]]["pages"].append(chunk["page"])

    context = "\n\n".join(retrieved_docs)

    return context, sources


# 동물이 둘 이상일 때 : 동물마다 따로 검색해서 합치기
def retrieve_context_multi(question, pet_list, top_k=None, pet_info=None):

    all_context = []   # 동물별 참고자료 글을 모아둘 곳
    all_sources = {}   # 동물별 출처를 하나로 합칠 곳

    for pet in pet_list:

        context, sources = retrieve_context(question, pet, top_k, pet_info=pet_info)

        # 자료가 있으면 "[강아지 관련 자료]" 제목을 붙여서 모으기
        if context != "":
            all_context.append(f"[{pet} 관련 자료]\n{context}")

        # 출처 이름 앞에 동물을 붙여서 어느 동물 자료인지 구분하기
        for source, info in sources.items():
            all_sources[f"{pet} 자료 / {source}"] = info

    context = "\n\n".join(all_context)

    return context, all_sources
