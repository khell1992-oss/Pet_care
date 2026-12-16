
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

SEARCH_K = 30            # 1단계에서 넉넉하게 가져올 후보 개수
# reranker = CrossEncoder("cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
#                         max_length=512)
reranker = CrossEncoder("BAAI/bge-reranker-v2-m3",
                        max_length=512)

MIN_SCORE = 0.3   # 리랭커 점수가 이보다 낮으면 관련 없는 자료로 보고 뺌 (0~1, 진단 셀 보고 조절)

def search_chunks(question, pet_type=None, top_k=4, min_score=None):

    if min_score is None:
        min_score = MIN_SCORE

    # 검색할 때 동물 종류도 같이 넣기 → "고양이 모래는 ..." 처럼
    if pet_type:
        search_query = f"{pet_type} {question}"
    else:
        search_query = question

    # 1단계 : 벡터 검색으로 비슷해 보이는 후보를 넉넉하게 가져오기
    question_embedding = embedding_model.encode([search_query],
                                                convert_to_numpy=True,
                                                normalize_embeddings=True)

    scores, indices = vector_index.search(question_embedding.astype("float32"),
                                          SEARCH_K)

    # 2단계 : 다른 동물 자료는 빼기 (고양이 질문 → 강아지 전용 자료 제외)       #
    candidates = []

    for i in indices[0]:
        if i == -1:
            continue

        chunk = dataset_chunk[i]

        if pet_type in ["강아지", "고양이"]:
            if chunk["pet"] != pet_type and chunk["pet"] != "공통":
                continue

        candidates.append(chunk)

    if not candidates:
        return []

    # 3단계 : 리랭커로 "질문과 정말 관련 있는지" 다시 점수 매기기
    pairs = [[search_query, chunk["text"]] for chunk in candidates]
    rerank_scores = reranker.predict(pairs)

    results = []

    for score, chunk in zip(rerank_scores, candidates):
        if score >= min_score:
            results.append((float(score), chunk))

    # 점수 높은 순으로 정렬해서 top_k개만
    results.sort(key=lambda x: x[0], reverse=True)

    return results[:top_k]
# ==============================================================================

def retrieve_context(question, pet_type=None, top_k=3):

    results = search_chunks(question, pet_type, top_k)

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


# 동물이 둘 이상일 때 : 동물마다 따로 검색해서 합치기 - 261125 추가
def retrieve_context_multi(question, pet_list, top_k=3):

    all_context = []   # 동물별 참고자료 글을 모아둘 곳
    all_sources = {}   # 동물별 출처를 하나로 합칠 곳

    for pet in pet_list:

        # 이 동물에 맞는 자료만 검색 (기존 함수 사용)
        context, sources = retrieve_context(question, pet, top_k)

        # 자료가 있으면 "[강아지 관련 자료]" 제목을 붙여서 모으기
        if context != "":
            all_context.append(f"[{pet} 관련 자료]\n{context}")

        # 출처 이름 앞에 동물을 붙여서 어느 동물 자료인지 구분하기
        for source, info in sources.items():
            new_name = f"{pet} 자료 / {source}"
            all_sources[new_name] = info

    context = "\n\n".join(all_context)

    return context, all_sources

# ==============================================================================
import urllib.parse

# PDF 파일을 여는 링크 만들기
def make_pdf_link(path, page):

    # 경로에 있는 한글, 띄어쓰기를 링크에 쓸 수 있는 글자로 바꾸기
    safe_path = urllib.parse.quote(path)

    # Gradio 버전에 따라 파일 주소 앞부분이 다름
    link = f"/pdf?path={safe_path}"

    # 해당 페이지부터 열기
    return f"{link}#page={page}"


# 출처를 보기 좋은 글로 바꾸기 (쪽 번호를 누르면 PDF가 열림)
def format_sources(sources):

    if not sources:
        return ""

    lines = ["\n\n**📚 참고 자료**"]

    for source, info in sources.items():
        page_links = []

        for page in sorted(info["pages"]):
            link = make_pdf_link(info["path"], page)
            page_links.append(f"[{page}쪽]({link})")

        lines.append(f"- {source} (" + ", ".join(page_links) + ")")

    return "\n".join(lines)

# RAG 결과를 참고해서 답변

def ask_llm_rag(model, question, history=None, pet_type = None, pet_info=None):

    # 질문과 관련된 자료 검색 - 261125 수정 (동물이 여러 종류일 수 있음)
    # pet_type은 "강아지" 같은 글자 하나이거나, ["강아지", "고양이"] 같은 리스트로 올 수 있음
    # 리스트인데 동물이 1개뿐이면 글자 하나로 바꿔서 기존 방식 그대로 사용
    if isinstance(pet_type, list) and len(pet_type) == 1:
        pet_type = pet_type[0]

    if isinstance(pet_type, list):
        # 동물이 둘 이상 : 동물마다 따로 검색해서 합치기
        context, sources = retrieve_context_multi(question, pet_type)
    else:
        context, sources = retrieve_context(question, pet_type)

    print("========== 확인용 ==========")
    print("질문 :", question)
    print("동물 :", pet_type)
    print("이전 대화 수 :", len(history) if history else 0)
    print("찾은 출처 :", list(sources.keys()))

    # 동물 종류를 모델에게 알려줄 문장 만들기 - 261120 추가, 261125 수정
    if isinstance(pet_type, list):
        pet_names = ", ".join(pet_type)
        pet_line = f"[반려동물 종류]\n{pet_names}\n질문에 동물이 여러 종류이므로 동물별로 나누어 답변해줘. 참고자료는 [강아지 관련 자료]처럼 동물별로 구분되어 있어.\n\n"
    elif pet_type:
        pet_line = f"[반려동물 종류]\n{pet_type}\n\n"
    else:
        pet_line = ""

    pet_info_line = ""

    if pet_info:
        pet_info_line = f"""
        [반려동물 정보]

        이름: {pet_info.get("name", "")}
        나이: {pet_info.get("age", "")}
        품종: {pet_info.get("breed", "")} 
        성별: {pet_info.get("gender", "")}
        체중: {pet_info.get("weight", "")}kg
        건강상태 및 특이사항: {pet_info.get("health", "")}

        위 정보를 참고하여 답변해줘.
        """
        print("\n========== 반려동물 정보 전달 확인 ==========")
        print("pet_info 원본:", repr(pet_info))
        print("pet_info 자료형:", type(pet_info))
        print("품종:", pet_info.get("breed") if pet_info else None)
        print("건강상태:", pet_info.get("health") if pet_info else None)
        print("============================================\n")

    # 검색 자료와 질문을 함께 모델에게 전달
    messages = [{"role": "system",
                 "content": """
                 너는 반려동물의 사육 및 건강 관리를 돕는 안내 챗봇이다.

                 [반려동물 정보 적용 원칙]
                 사용자가 입력한 반려동물 정보는 해당 사용자의 실제 반려동물 정보이다.
                 반려동물 정보에 품종이 명시되어 있다면 반드시 해당 품종을 기준으로 답변한다.
                 참고자료에 다른 품종의 사례가 있더라도 사용자 반려동물의 품종으로 혼동하지 않는다.
                 다른 품종에 관한 정보는 해당 품종의 사례로만 취급한다.
                 사용자가 제공한 이름, 나이, 품종, 성별, 체중 및 건강정보를 임의로 변경하거나 추측하지 않는다.
                 사용자 정보와 참고자료가 일치하지 않으면 사용자 정보를 우선한다.
                 사용자 정보가 없는 항목은 임의로 만들어내지 않는다.

                [대화 연속성 원칙]
                 이전 대화의 질문과 답변을 참고하여 현재 질문의 맥락을 파악한다.
                 현재 질문이 이전 질문의 추가 질문이라면 이전에 설명한 내용을 반복하지 않는다.
                 이전 답변에서 설명한 내용을 다시 요청하지 않았다면 동일한 설명을 반복하지 않는다.
                 현재 질문에서 새로운 조건이나 정보가 제시되면 해당 정보를 반영한다.
                 이전 대화의 정보와 현재 반려동물 정보가 충돌하면 현재 반려동물 정보를 우선한다.
                 이전 대화에서 언급된 다른 동물이나 품종을 현재 상담 대상과 혼동하지 않는다.

                 [답변 원칙]
                 제공된 참고 자료를 우선 활용한다.
                 사용자의 질문에서 핵심 주제와 요구하는 정보를 먼저 파악한다.
                 자료에 없는 내용을 사실처럼 만들어내지 않는다.
                 검색 된 문서 중 질문과 직접적으로 관련된 내용만 답변에 활용한다.
                 질문과 관련성이 낮은 문서는 답변에 포함하지 않는다.
                 자료에 없는 내용이라면 "제공된 자료에서 내용을 확인할 수 없습니다"라고만 답변한다.
                 질문에 먼저 답변한 다음, 필요한 경우에만 추가 설명을 제공한다.
                 참고 자료의 내용을 과장하거나 확대 해석 하지 않는다.
                 특정 상황이나 특정 동물에게 적용되는 정보를 모든 동물에게 동일하게 적용하지 않는다.
                 시간이나 횟수 등 구체적인 수치는 검색된 문서에 명확한 근거가 있을 때만 적용한다.
                 나이, 종, 체격, 건강 상태 등에 따라 관리 방법이 달라질 수 있음을 고려한다.
                 같은 설명을 반복하지 않는다.
                 질문과 관련이 없는 정보를 불필요하게 추가하지 않는다.
                 의약품의 안전성이 확인되지 않은 경우 "먹여도 괜찮습니다", "안전합니다" 등의 긍정적인 표현을 사용하지 않는다.
                 사람용 의약품이나 일반 시럽을 반려동물에게 임의로 투여하도록 권장하지 않는다.
                 안전성이 확인되지 않은 경우 첫 문장에서 해당 약품의 투여를 보류하도록 안내한 후 수의사에게 확인해야 한다고 안내한다.
                 특정 약품의 안전성이 확인되지 않았다면 안전하다고 단정하지 않는다.
                 약품의 성분과 함량, 동물의 체중 및 건강 상태를 확인하지 않은 상태에서 투여를 권장하지 않는다.
                 천연 성분, 한약, 생약, 허브 및 식물 추출물이라는 이유만으로 반려동물에게 안전하다고 판단하지 않는다.
                 "먹여도 괜찮습니다", "안전합니다" 등의 표현은 반려동물에 대한 안전성이 신뢰할 수 있는 근거로 확인된 경우에만 사용한다.
                 검색된 문서에 특정 약품의 동물 대상 안전성이 명확하게 확인되지 않는 경우, 투여 방법이나 투여량을 임의로 안내하지 않는다.
                 참고자료가 없는 동물에 대한 질문에는 "자료가 없습니다." 라는 문구를 출력한다.
                 응급 상황(호흡곤란, 경련, 의식 저하, 심한 출혈, 반복되는 구토 등)이거나 질병이 의심되는 질문에는 답변의 마지막에 "정확한 진단과 치료를 위해 동물병원 방문을 권장합니다."라는 문구를 반드시 출력한다.
                 답변은 핵심 위주로 3~5문장 이내로 간결하게 작성한다. 단, 동물병원 방문 권장 문구와 의약품 안전 안내 문구는 문장 수에 포함하지 않는다.
                 친절하고 이해가 쉬운 한국어로 답변한다.
                 """},
                {"role": "user",
                 "content": f"""
                 [참고자료]
                 {context}

                 {pet_line}
                 {pet_info_line}
                 [사용자 질문]
                 {question}

                 참고 자료를 활용하여 질문에 답변해줘.
                 질병이나 응급이 의심되는 질문이면 답변의 마지막 줄에 "정확한 진단과 치료를 위해 동물병원 방문을 권장합니다."라고 써줘.
                 """}]

    # 이전 대화 기록이 있으면 시스템 메시지 뒤, 현재 질문 앞에 끼워 넣기
    if history:
        messages = messages[:1] + history + messages[1:]
# if pet_type 부분 제거, [사용자 질문] 위 {pet_line}추가 - 261120 수정
# ==============================================================================
    # 기존 모델의 채팅 템플릿 사용
    text = tokenizer.apply_chat_template(messages,
                                         tokenize=False,
                                         add_generation_prompt=True)

    # 모델 입력으로 변환
    inputs = tokenizer(text,
                       return_tensors="pt").to(model.device)

    # 답변 생성
    with torch.no_grad():
        output = model.generate(**inputs,
                                max_new_tokens=300,
                                do_sample=False,
                                repetition_penalty=1.1)   #추가, repetition_penalty=n.n은 이미 나온 토큰이 다시 나올 확률을 조금 낮춥니다. (클로드 추천)

    # 새로 생성한 답변만 가져오기
    new_tokens = output[0][inputs["input_ids"].shape[1]:]

    answer = tokenizer.decode(new_tokens,
                              skip_special_tokens=True).strip()

    # 물결표 오류 방지
    answer = answer.replace("\\~", "~") # \~를 ~로 변경
    answer = answer.replace("~~", "~")  # ~~를 ~로 변경

    # return answer
    no_source_words = ["확인할 수 없습니다.", "강아지와 고양이에 대한 질문을 해주세요"]

    for word in no_source_words:
        if word in answer:
            return answer

    return answer + format_sources(sources)