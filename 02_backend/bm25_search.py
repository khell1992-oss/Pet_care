# ==============================================================================
# bm25_search.py : 키워드 검색 (BM25) - 261221 추가
# ------------------------------------------------------------------------------
# 벡터 검색(FAISS) : "뜻이 비슷한" 자료를 찾아요.
# BM25 검색        : "같은 단어가 들어 있는" 자료를 찾아요. (약 이름, 성분, 질병명에 강함)
# → 두 검색 결과를 합쳐서 리랭커에게 넘기면, 리랭커가 최종 순위를 정해요.
#
# 한국어는 "강아지가", "강아지는"처럼 조사가 붙어서 띄어쓰기로 나누면 단어가 안 맞아요.
# 그래서 형태소 분석기(kiwipiepy)로 "강아지" + "가"처럼 나눈 뒤 중요한 단어만 써요.
#
# 설치 : rank-bm25, kiwipiepy (02_backend/requirements.txt 에 포함)
# ※ vector_db.load_vector_db() 안에서 build_bm25()가 자동으로 실행돼요.
# ==============================================================================

from kiwipiepy import Kiwi
from rank_bm25 import BM25Okapi


kiwi = Kiwi()   # 한국어 형태소 분석기
bm25 = None     # BM25 검색 사전 (build_bm25를 실행하면 채워짐)

# 검색에 쓸 품사 : 일반명사, 고유명사, 동사, 형용사, 영어, 숫자, 어근
# (조사 "가/는/를", 어미 "~요/~습니다" 같은 것은 빼기)
KEEP_TAGS = ("NNG", "NNP", "VV", "VA", "SL", "SN", "XR")


# 글을 검색용 단어 리스트로 바꾸기
# 예) "강아지가 자일리톨 껌을 먹었어요" → ["강아지", "자일리톨", "껌", "먹"]
def tokenize(text):

    words = []

    for token in kiwi.tokenize(str(text)):

        # startswith : 품사가 "VV-R"처럼 뒤에 글자가 붙어 있어도 "VV"로 인정
        if token.tag.startswith(KEEP_TAGS):
            words.append(token.form.lower())   # 영어는 소문자로 맞추기

    return words


# 모든 조각을 단어로 나눠서 BM25 검색 사전 만들기
def build_bm25(chunks):

    global bm25

    print("BM25 준비 중... (조각이 많으면 1~2분 걸려요)")

    all_words = []

    for i, chunk in enumerate(chunks):
        all_words.append(tokenize(chunk["text"]))

        # 1000개마다 진행 상황 출력
        if (i + 1) % 1000 == 0:
            print(f"  {i + 1} / {len(chunks)} 조각 완료")

    bm25 = BM25Okapi(all_words)

    print("BM25 준비 완료 :", len(all_words), "조각")


# 질문과 같은 단어가 많이 들어 있는 조각의 "번호"를 top_k개 돌려주기
def search_bm25(question, top_k=30):

    # 사전을 아직 안 만들었으면 빈 결과
    if bm25 is None:
        return []

    words = tokenize(question)

    if not words:
        return []

    # 모든 조각의 점수 (같은 단어가 많을수록, 드문 단어일수록 점수가 높음)
    scores = bm25.get_scores(words)

    # 점수가 높은 순서로 조각 번호 정렬
    ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

    results = []

    for i in ranked[:top_k]:
        # 점수가 0이면 같은 단어가 하나도 없다는 뜻 → 빼기
        if scores[i] > 0:
            results.append(i)

    return results
