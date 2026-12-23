# ==============================================================================
# agent.py : 응급 감지 에이전트 (LangGraph)
# ------------------------------------------------------------------------------
# 흐름 : 질문 → 응급 판단 (① 키워드 → ② 모델)
#              → (응급) 동물병원 안내 후 바로 종료   ← 동물 판단·답변 생성을 건너뜀
#              → (일반) 동물 판단 → (모름) 되묻기
#                                 → 질문에 답변 (기존 RAG)
#
# 왜 응급 판단이 맨 앞인가?
#   - "잇몸이 하얘졌어요"처럼 동물 이름이 없는 응급 질문도 되묻지 않고 바로 안내하기 위해
#   - 응급이면 동물 판단·답변 생성(모델 호출 2번)을 건너뛰어 더 빨리 안내하기 위해
#
# 사용 : from agent import run_agent
#        answer, info = run_agent("강아지가 초콜릿을 먹었어요")
#        info → {"응급": True, "이유": "키워드 : 초콜릿을 먹", "동물": []}
#
# 설치 : langgraph (02_back/requirements.txt 에 포함)
# ※ model_loader.load_model() 과 vector_db.load_vector_db() 를 먼저 실행해야 합니다.
# ==============================================================================

from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END

import config
from classifier import llm_pet_type
from generator import ask_llm, ask_llm_rag


# 에이전트(모델)에게 줄 응급 판단 지시문
EMERGENCY_PROMPT = """너는 반려동물 질문이 응급 상황인지 판단하는 분류기이다.
바로 동물병원에 가야 하는 상황이면 "응급", 아니면 "일반"이라고 한 단어로만 답한다.

응급의 예 : 숨쉬기 힘들어함, 경련·발작, 쓰러짐·의식 저하, 멈추지 않는 출혈,
           독성 물질 섭취, 사고·추락, 반복되는 구토·설사, 배가 갑자기 부풀어 오름, 소변을 못 봄
일반의 예 : 훈련 방법, 사료 고르기, 목욕 주기, 행동의 이유, 평소 관리 방법

질문에 증상이 나와 있는데 심각한지 애매하면 "응급"으로 답한다.
증상 없이 정보만 묻는 질문(예 : 고양이는요?, 산책 시간, 사료 양)은 "일반"으로 답한다.
이전 질문이 함께 주어지면 참고하되, 판단은 현재 질문을 기준으로 한다."""


# ------------------------------------------------------------------------------
# 1. 메모장 (State) : 노드들이 같이 보고 쓰는 값
# ------------------------------------------------------------------------------
class ChatState(TypedDict):
    question: str        # 사용자 질문
    history: list        # 이전 대화
    before_pets: list    # 직전 질문의 동물
    pets: list           # 동물 (화면에서 보내 주면 그대로, 없으면 판단)
    pet_info: dict       # 사용자가 입력한 반려동물 정보
    is_emergency: bool   # 응급이면 True
    reason: str          # 응급 판단 이유 (키워드 이름 또는 "모델 판단")
    answer: str          # 최종 답변


# ------------------------------------------------------------------------------
# 2. 노드 : 각 단계에서 할 일 (바꾼 값만 돌려주면 메모장에 저장됨)
# ------------------------------------------------------------------------------

# 1단계 : 응급 판단 (① 키워드 → ② 모델)
def emergency_node(state):

    question = state["question"]

    # ① 키워드가 있으면 바로 응급 (모델을 부르지 않음)
    for word in config.EMERGENCY_WORDS:
        if word in question:
            print("[0] 응급 판단 : 키워드 -", word, flush=True)
            return {"is_emergency": True, "reason": "키워드 : " + word}

    # ② 키워드가 없으면 모델에게 물어보기
    #    "고양이는요?"처럼 이어지는 질문은 직전 질문을 같이 보여줘야 판단이 정확함
    before_question = ""

    # 이전 대화를 뒤에서부터 보면서 가장 최근 사용자 질문 찾기
    for message in reversed(state["history"]):
        if message.get("role") == "user":
            before_question = message.get("content", "")
            break

    check_text = question
    if before_question:
        check_text = f"이전 질문 : {before_question}\n현재 질문 : {question}"

    result = ask_llm(check_text, system=EMERGENCY_PROMPT, max_new_tokens=5)
    
    print("[0] 응급 판단 : 모델 -", result, flush=True)

    if "응급" in result:
        return {"is_emergency": True, "reason": "모델 판단"}

    return {"is_emergency": False, "reason": ""}


# 응급이면 : 동물병원 안내
def hospital_node(state):
    return {"answer": config.EMERGENCY_ANSWER}


# 2단계 : 어떤 동물인지 판단 (응급이 아닐 때만)
def pet_node(state):

    # 화면에서 동물을 이미 정해서 보냈으면 판단을 건너뜀
    if len(state["pets"]) > 0:
        print("[1] 동물 분류 : 받은 동물 -", state["pets"], flush=True)
        return {}

    pets = llm_pet_type(state["question"], state["before_pets"])
    print("[1] 동물 분류 :", pets, flush=True)

    return {"pets": pets}


# 동물을 모르면 : 되묻기
def ask_pet_node(state):
    return {"answer": config.ASK_TEXT}


# 3단계 : 질문에 답변 (기존 RAG, LoRA가 있으면 LoRA 모델이 자동으로 사용됨)
def answer_node(state):

    answer = ask_llm_rag(state["question"],
                         history=state["history"],
                         pet_type=state["pets"],
                         pet_info=state["pet_info"])

    print("[2] 답변 생성 완료", flush=True)

    return {"answer": answer}


# ------------------------------------------------------------------------------
# 3. 갈림길 : 다음에 갈 노드 이름을 돌려주는 함수
# ------------------------------------------------------------------------------
def after_emergency(state):
    if state["is_emergency"]:
        return "hospital"
    return "pet"


def after_pet(state):
    if state["pets"] == ["모름"]:
        return "ask_pet"
    return "answer"


# ------------------------------------------------------------------------------
# 4. 그래프 조립
# ------------------------------------------------------------------------------
builder = StateGraph(ChatState)

builder.add_node("emergency", emergency_node)
builder.add_node("hospital", hospital_node)
builder.add_node("pet", pet_node)
builder.add_node("ask_pet", ask_pet_node)
builder.add_node("answer", answer_node)

builder.add_edge(START, "emergency")                        # 시작 → 응급 판단
builder.add_conditional_edges("emergency", after_emergency) # 응급 → 병원 / 일반 → 동물 판단
builder.add_conditional_edges("pet", after_pet)             # 모름 → 되묻기 / 그 외 → 답변
builder.add_edge("hospital", END)
builder.add_edge("ask_pet", END)
builder.add_edge("answer", END)

chat_graph = builder.compile()


# ------------------------------------------------------------------------------
# 5. 실행 함수
# ------------------------------------------------------------------------------
# pets : 동물을 이미 알고 있으면 넣기 (넣으면 동물 판단을 건너뜀)
def run_agent(question, history=None, before_pets=None, pets=None, pet_info=None):

    result = chat_graph.invoke({"question": question,
                                "history": history or [],
                                "before_pets": before_pets or [],
                                "pets": pets or [],
                                "pet_info": pet_info or {}})

    # 답변과 함께 판단 정보도 돌려주기 (API 응답·평가용)
    info = {"응급": result["is_emergency"],
            "이유": result["reason"],
            "동물": result.get("pets", [])}

    return result["answer"], info
