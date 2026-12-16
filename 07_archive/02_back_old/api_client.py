# API-2 : API 만들기
# ==============================================================================
import time
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pathlib import Path
from fastapi.responses import FileResponse

app = FastAPI(title="반려돌봄단 API", description="강아지·고양이·관상어 RAG 챗봇 API")

# PDF 경로
PDF_ROOT = Path(
    "/content/drive/MyDrive/1차프로젝트/자료"
).resolve()

# 요청 형식 : 질문과 함께 보낼 수 있는 값들
class ChatRequest(BaseModel):
    question: str               # 질문 (필수)
    history: list = []          # 이전 대화 [{"role": "user", "content": "..."}, ...]
    before_pets: list = []      # 직전 질문의 동물 (동물을 모를 때 이어받기용)
    pets: list = []             # 동물을 이미 알고 있으면 넣기 (넣으면 분류를 건너뜀)
    pet_info: dict = {}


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

PDF_ROOT = Path("/content/drive/MyDrive/1차프로젝트/자료").resolve()


@app.get("/pdf")
def get_pdf(path: str):

    pdf_path = Path(path).resolve()

    # 지정된 자료 폴더 안의 PDF만 허용
    try:
        pdf_path.relative_to(PDF_ROOT)
    except ValueError:
        raise HTTPException(status_code=403, detail="접근할 수 없는 파일입니다.")

    if not pdf_path.is_file() or pdf_path.suffix.lower() != ".pdf":
        raise HTTPException(status_code=404, detail="PDF 파일을 찾을 수 없습니다.")

    return FileResponse(pdf_path, media_type="application/pdf")


# 2) 질문하고 답변 받기

ASK_TEXT = "어떤 동물에 대한 질문인가요? 강아지, 고양이, 관상어 중에서 알려주세요."
@app.post("/chat")
def chat(req: ChatRequest):

    start_time = time.time()

    # 빈 질문은 400 오류로 돌려주기
    if req.question.strip() == "":
        raise HTTPException(status_code=400, detail="질문이 비어 있습니다.")

    # ==========================================
    print("[1] 동물 분류 시작", flush=True)

    if len(req.pets) > 0:
        pets = req.pets
    else:
        pets = llm_pet_type(req.question, req.before_pets)

    print("[1] 동물 분류 완료:", pets, flush=True)
    # ==========================================

    # 동물을 모르면 되묻기 문구를 돌려줌 (답변은 만들지 않음)
    if pets == ["모름"]:
        return {"status": "need_pet",
                "pets": pets,
                "message": ASK_TEXT}

    # ==========================================
    print("[2] RAG 답변 생성 시작", flush=True)
    # ==========================================

    print("========== API 수신 정보 확인 ==========", flush=True)
    print("질문:", req.question, flush=True)
    print("반려동물 정보:", req.pet_info, flush=True)
    print("반려동물 정보 자료형:", type(req.pet_info), flush=True)

    # 답변 만들기 (Gradio와 같은 함수)
    full_answer = ask_llm_rag(lora_model,
                              req.question,
                              history=req.history,
                              pet_type=pets,
                              pet_info=req.pet_info)

    # ==========================================
    print("[2] RAG 답변 생성 완료", flush=True)
    # ==========================================
    print("[3] 출처 추출 시작", flush=True)
    # ==========================================

    # 답변 본문과 출처 나누기
    parts = full_answer.split("\n\n**📚 참고 자료**")
    answer = parts[0]

    if len(parts) > 1:
        sources = read_sources(parts[1])
        # ==========================================
        print("[3] 출처 추출 완료", flush=True)
        # ==========================================
    else:
        sources = []

    return {"status": "ok",
            "pets": pets,
            "answer": answer,                  # 답변 본문
            "sources": sources,                # 출처 목록
            "answer_markdown": full_answer,    # 출처 링크까지 포함된 답변 (Gradio 표시용)
            "time": round(time.time() - start_time, 2)}

print("API 준비 완료")