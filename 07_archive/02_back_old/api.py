# API-2 : API 만들기
# ==============================================================================
import time
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="반려돌봄단 API", description="강아지·고양이·관상어 RAG 챗봇 API")


# 요청 형식 : 질문과 함께 보낼 수 있는 값들
class ChatRequest(BaseModel):
    question: str               # 질문 (필수)
    history: list = []          # 이전 대화 [{"role": "user", "content": "..."}, ...]
    before_pets: list = []      # 직전 질문의 동물 (동물을 모를 때 이어받기용)
    pets: list = []             # 동물을 이미 알고 있으면 넣기 (넣으면 분류를 건너뜀)


# 출처 글("- 파일이름 ([3쪽](링크))")에서 목록만 꺼내기
def read_sources(source_text):

    sources = []

    for line in source_text.split("\n"):
        if line.startswith("- "):
            sources.append(line[2:])

    return sources


# 1) 서버 상태 확인
@app.get("/health")
def health():
    return {"status": "ok"}


# 2) 질문하고 답변 받기
@app.post("/chat")
def chat(req: ChatRequest):

    start_time = time.time()

    # 빈 질문은 400 오류로 돌려주기
    if req.question.strip() == "":
        raise HTTPException(status_code=400, detail="질문이 비어 있습니다.")

    # 동물 정하기 : 보내준 동물이 있으면 그대로, 없으면 분류 함수 사용
    if len(req.pets) > 0:
        pets = req.pets
    else:
        pets = llm_pet_type(req.question, req.before_pets)

    # 동물을 모르면 되묻기 문구를 돌려줌 (답변은 만들지 않음)
    if pets == ["모름"]:
        return {"status": "need_pet",
                "pets": pets,
                "message": ASK_TEXT}

    # 답변 만들기 (Gradio와 같은 함수)
    full_answer = ask_llm_rag(lora_model,
                              req.question,
                              history=req.history,
                              pet_type=pets)

    # 답변 본문과 출처 나누기
    parts = full_answer.split("\n\n**📚 참고 자료**")
    answer = parts[0]

    if len(parts) > 1:
        sources = read_sources(parts[1])
    else:
        sources = []

    return {"status": "ok",
            "pets": pets,
            "answer": answer,                  # 답변 본문
            "sources": sources,                # 출처 목록
            "answer_markdown": full_answer,    # 출처 링크까지 포함된 답변 (Gradio 표시용)
            "time": round(time.time() - start_time, 2)}

print("API 준비 완료")