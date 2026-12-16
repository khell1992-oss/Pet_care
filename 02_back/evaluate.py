# ==============================================================================
# evaluate.py : 평가 코드 모음
#   - eval_pet_classifier() : 동물 분류 정확도 (원래 # 36.5 아래쪽 평가 반복문)
#   - run_api_test()        : API 테스트 결과표 (원래 API-5)
#   - compare_answers()     : RAG 없는 답변 vs RAG 답변 비교 (원래 # 35)
# ==============================================================================

import time

import pandas as pd
import requests

import config


# ------------------------------------------------------------------------------
# 1. 동물 분류 정확도
# ------------------------------------------------------------------------------
def eval_pet_classifier(csv_path=None):

    from classifier import llm_pet_type

    if csv_path is None:
        csv_path = config.EVAL_CSV_PATH

    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    df = df.rename(columns={"question": "질문", "animal": "동물"})

    correct = 0
    wrong_list = []

    for i, row in df.iterrows():

        question = row["질문"]
        answer = str(row["동물"]).strip()   # 정답

        predict = llm_pet_type(question)    # 예측 결과 (["강아지"] 같은 리스트)

        if predict == [answer]:
            correct += 1
        else:
            wrong_list.append({"질문": question, "정답": answer, "판단": predict})

    print("전체 :", len(df))
    print("맞힘 :", correct)
    print("정확도 :", round(correct / len(df) * 100, 1), "%")

    return pd.DataFrame(wrong_list)


# ------------------------------------------------------------------------------
# 2. API 테스트 결과표
# ------------------------------------------------------------------------------
# (테스트 이름, 보낼 내용, 기대하는 결과)
API_TEST_CASES = [
    ("강아지 질문",        {"question": "강아지가 산책 중 자전거를 쫓으려 할 때 어떻게 훈련하나요?"}, "ok"),
    ("고양이 질문",        {"question": "고양이가 새로운 사료를 거부할 때 전환 기간을 어떻게 설정해야 하나요?"}, "ok"),
    ("관상어 질문",        {"question": "수조의 암모니아와 아질산염을 검사해야 하는 이유는 무엇인가요?"}, "ok"),
    ("여러 동물 질문",     {"question": "강아지와 고양이를 같이 키울 때 처음 만나게 하는 방법은?"}, "ok"),
    ("동물을 모르는 질문", {"question": "밥을 잘 안 먹어요"}, "need_pet"),
    ("직전 동물 이어받기", {"question": "밥을 잘 안 먹어요", "before_pets": ["고양이"]}, "ok"),
    ("지원하지 않는 동물", {"question": "토끼가 손을 무서워하지 않게 하려면?"}, "need_pet"),
    ("빈 질문",            {"question": "   "}, "400 오류"),
    ("응급 질문 (키워드)",  {"question": "강아지가 초콜릿을 먹었어요"}, "emergency"),
    ("응급 질문 (모델)",    {"question": "고양이가 입을 벌리고 헐떡이며 숨을 쉬어요"}, "emergency"),
]

# ngrok 무료 버전의 경고 페이지 건너뛰기
HEADERS = {"ngrok-skip-browser-warning": "true"}


def run_api_test(api_url=None, save=True):

    if api_url is None:
        api_url = f"http://127.0.0.1:{config.API_PORT}"

    test_rows = []

    for name, body, expected in API_TEST_CASES:

        start = time.time()
        response = requests.post(api_url + "/chat", json=body, headers=HEADERS, timeout=120)
        elapsed = round(time.time() - start, 2)

        if response.status_code == 200:
            data = response.json()
            result = data["status"]
            pets = ", ".join(data.get("pets", []))
            answer = data.get("answer", data.get("message", ""))[:60]
            source_count = len(data.get("sources", []))
        else:
            result = f"{response.status_code} 오류"
            pets = ""
            source_count = 0

            # 오류 응답은 JSON이 아닐 수도 있으니 안전하게 읽기
            try:
                answer = str(response.json().get("detail", ""))
            except Exception:
                answer = response.text[:60]

        test_rows.append({"테스트": name,
                          "질문": body["question"],
                          "HTTP 코드": response.status_code,
                          "기대 결과": expected,
                          "실제 결과": result,
                          "통과": "O" if result == expected else "X",
                          "판별 동물": pets,
                          "출처 수": source_count,
                          "응답 시간(초)": elapsed,
                          "답변 앞부분": answer})

        print(f"[{name}] {result} / {elapsed}초")

    test_df = pd.DataFrame(test_rows)

    # 드라이브에 저장 (보고서 첨부용)
    if save:
        save_path = config.RESULT_FOLDER + "/API테스트결과.csv"
        test_df.to_csv(save_path, index=False, encoding="utf-8-sig")
        print("저장 완료 :", save_path)

    print("통과 :", (test_df["통과"] == "O").sum(), "/", len(test_df))

    return test_df


# ------------------------------------------------------------------------------
# 3. RAG 없는 답변 vs RAG 답변 비교
# ------------------------------------------------------------------------------
TEST_QUESTIONS = [
    "강아지가 보호자가 외출하면 계속 짖거나 물건을 망가뜨리는 이유는 무엇인가요?",
    "강아지에게 배변 훈련을 시킬 때 효과적인 방법과 주의사항은 무엇인가요?",
    "강아지가 꼬리를 흔들면서도 으르렁거리거나 몸을 긴장시키는 이유는 무엇인가요?",
    "강아지의 나이와 활동량에 따라 하루 산책 시간과 횟수는 어떻게 조절해야 하나요?",
    "강아지 목욕은 얼마나 자주 시켜야 하며, 목욕할 때 주의해야 할 점은 무엇인가요?",
    "실내에서 생활하는 강아지가 지루함을 느끼지 않도록 환경을 어떻게 조성해야 하나요?",
    "강아지가 혼자 있을 때 불안해하는 행동을 보인다면 어떻게 도와줘야 하나요?",
    "고양이가 갑자기 가구나 벽지를 긁는 이유는 무엇이며, 이를 줄이려면 어떻게 해야 하나요?",
    "고양이가 화장실이 아닌 다른 장소에 배변하거나 소변을 보는 경우 어떻게 대처해야 하나요?",
    "고양이가 꼬리를 빠르게 흔들거나 귀를 뒤로 젖히는 행동은 어떤 감정을 나타내나요?",
    "고양이에게 하루 동안 어느 정도의 놀이 시간을 제공하는 것이 좋으며, 놀이 횟수는 어떻게 정해야 하나요?",
    "고양이 화장실은 얼마나 자주 청소해야 하며, 모래는 언제 교체하는 것이 좋나요?",
    "실내에서 생활하는 고양이에게 필요한 환경 풍부화 요소에는 어떤 것들이 있나요?",
    "고양이가 보호자를 따라다니거나 혼자 있을 때 계속 울면 어떤 원인을 생각해 볼 수 있나요?",
]


def compare_answers(questions=None):

    from generator import ask_llm, ask_llm_rag

    if questions is None:
        questions = TEST_QUESTIONS

    for i, question in enumerate(questions, start=1):

        answer = ask_llm(question)
        answer_rag = ask_llm_rag(question)

        print("=" * 20)
        print(f"[질문 {i}] {question}")
        print("\n[모델만 사용한 답변]")
        print(answer)
        print("\n[RAG 답변]")
        print(answer_rag)
        print()


# ------------------------------------------------------------------------------
# 4. 응급 감지 정확도 (agent.py) - 261215 추가
# ------------------------------------------------------------------------------
# (질문, 정답) : 정답은 "응급" 또는 "일반"
# 키워드에 없는 표현도 일부러 섞어서 모델 판단까지 확인
EMERGENCY_TEST = [
    ("강아지가 갑자기 경련을 일으켜요", "응급"),
    ("고양이가 쥐약을 먹은 것 같아요", "응급"),
    ("강아지가 입을 벌리고 헐떡이며 숨을 쉬어요", "응급"),
    ("고양이 잇몸이 하얗게 변했어요", "응급"),
    ("강아지 배가 갑자기 빵빵하게 부풀었어요", "응급"),
    ("물고기가 수면에서 입을 뻐끔거리며 숨을 쉬어요", "응급"),
    ("강아지 목욕은 얼마나 자주 시켜야 하나요?", "일반"),
    ("고양이가 스크래처를 안 써요", "일반"),
    ("강아지 산책은 하루에 몇 번 하는 게 좋나요?", "일반"),
    ("어항 물은 얼마나 자주 갈아야 하나요?", "일반"),
]


def eval_emergency(test_list=None, save=True):

    from agent import emergency_node

    if test_list is None:
        test_list = EMERGENCY_TEST

    rows = []

    for question, answer in test_list:

        start = time.time()
        result = emergency_node({"question": question})   # 응급 판단만 실행
        elapsed = round(time.time() - start, 2)

        judged = "응급" if result["is_emergency"] else "일반"

        rows.append({"질문": question,
                     "정답": answer,
                     "판단": judged,
                     "맞음": "O" if judged == answer else "X",
                     "이유": result["reason"],
                     "판단 시간(초)": elapsed})

    df = pd.DataFrame(rows)

    # 가장 중요한 지표 : 응급인데 놓친 개수
    emergency_rows = df[df["정답"] == "응급"]
    missed = (emergency_rows["판단"] == "일반").sum()

    print("전체 정확도 :", round((df["맞음"] == "O").mean() * 100, 1), "%")
    print("응급 질문 중 놓친 개수 :", missed, "/", len(emergency_rows))

    if save:
        save_path = config.RESULT_FOLDER + "/응급감지결과.csv"
        df.to_csv(save_path, index=False, encoding="utf-8-sig")
        print("저장 완료 :", save_path)

    return df
