# ==============================================================================
# api_server.py : 챗봇 API 서버 (원래 API-2, API-3, API-4)
# ------------------------------------------------------------------------------
#   GET  /health : 서버 상태 확인
#   GET  /pdf    : 출처 PDF 파일 열기
#   POST /chat   : 질문하고 답변 받기 (응급 감지 에이전트를 거침 - 261215 수정)
#
#   start_server()     : 서버를 Colab 뒤에서 계속 돌아가게 실행
#   open_ngrok(token)  : 인터넷에서 접속할 수 있는 주소(ngrok) 만들기
# ※ 모델과 벡터 DB를 먼저 불러온 뒤에 서버를 실행하세요.
# ==============================================================================

import time
import threading
from pathlib import Path

import requests
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

import config
from agent import run_agent
from generator import SOURCE_MARK


app = FastAPI(title="반려돌봄단 API",
              description="강아지·고양이·관상어 RAG 챗봇 API")

PDF_ROOT = Path(config.PDF_FOLDER).resolve()


# 요청 형식 : 질문과 함께 보낼 수 있는 값들
class ChatRequest(BaseModel):
    question: str            # 질문 (필수)
    history: list = []       # 이전 대화 [{"role": "user", "content": "..."}, ...]
    before_pets: list = []   # 직전 질문의 동물 (동물을 모를 때 이어받기용)
    pets: list = []          # 동물을 이미 알고 있으면 넣기 (넣으면 분류를 건너뜀)
    pet_info: dict = {}      # 사용자가 입력한 반려동물 정보 (이름, 나이, 품종 등)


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


# 2) 출처 PDF 열기
@app.get("/pdf")
def get_pdf(path: str):

    pdf_path = Path(path).resolve()

    # 자료 폴더 안의 PDF만 허용 (다른 파일을 함부로 열지 못하게)
    try:
        pdf_path.relative_to(PDF_ROOT)
    except ValueError:
        raise HTTPException(status_code=403, detail="접근할 수 없는 파일입니다.")

    if not pdf_path.is_file() or pdf_path.suffix.lower() != ".pdf":
        raise HTTPException(status_code=404, detail="PDF 파일을 찾을 수 없습니다.")

    return FileResponse(pdf_path, media_type="application/pdf")


# 3) 질문하고 답변 받기
@app.post("/chat")
def chat(req: ChatRequest):

    start_time = time.time()

    # 빈 질문은 400 오류로 돌려주기
    if req.question.strip() == "":
        raise HTTPException(status_code=400, detail="질문이 비어 있습니다.")

    # 에이전트에게 맡기기 : 응급 판단 → 동물 판단 → 답변 (agent.py)
    full_answer, info = run_agent(req.question,
                                  history=req.history,
                                  before_pets=req.before_pets,
                                  pets=req.pets,
                                  pet_info=req.pet_info)

    # 응급이면 병원 안내 문구를 돌려줌 (답변은 만들지 않음)
    if info["응급"]:
        return {"status": "emergency",
                "pets": [],
                "reason": info["이유"],          # 키워드로 잡혔는지, 모델이 잡았는지
                "answer": full_answer,
                "sources": [],
                "answer_markdown": full_answer,
                "time": round(time.time() - start_time, 2)}

    pets = info["동물"]

    # 동물을 모르면 되묻기 문구를 돌려줌 (답변은 만들지 않음)
    if pets == ["모름"]:
        return {"status": "need_pet",
                "pets": pets,
                "message": config.ASK_TEXT}

    # 답변 본문과 출처 나누기
    parts = full_answer.split(SOURCE_MARK)
    answer = parts[0]

    if len(parts) > 1:
        sources = read_sources(parts[1])
    else:
        sources = []

    return {"status": "ok",
            "pets": pets,
            "answer": answer,                  # 답변 본문
            "sources": sources,                # 출처 목록
            "answer_markdown": full_answer,    # 출처 링크까지 포함된 답변 (화면 표시용)
            "time": round(time.time() - start_time, 2)}


# ------------------------------------------------------------------------------
# 서버 실행
# ------------------------------------------------------------------------------
# ※ 한 번만 실행하세요. 다시 실행하면 "address already in use" 오류가 나요.
def start_server(port=None):

    if port is None:
        port = config.API_PORT

    def run():
        uvicorn.run(app, host="0.0.0.0", port=port)

    # daemon=True : 노트북이 꺼지면 서버도 같이 꺼짐
    server_thread = threading.Thread(target=run, daemon=True)
    server_thread.start()

    time.sleep(3)   # 서버가 켜질 때까지 잠깐 기다리기

    # 같은 Colab 안에서 접속해 보기 → {'status': 'ok'} 가 나오면 성공
    print(requests.get(f"http://127.0.0.1:{port}/health").json())


# ngrok으로 인터넷 주소 만들기
# token : 노트북에서 꺼낸 ngrok 토큰 (보안 비밀은 노트북 셀에서 꺼내서 넘겨주기)
def open_ngrok(token, port=None):

    from pyngrok import ngrok, conf

    if port is None:
        port = config.API_PORT

    # 🔑 연결하기 "전에" 토큰 설정
    conf.get_default().auth_token = token.strip()

    # 혹시 열려 있는 터널이 있으면 닫기 (무료 계정은 터널 1개만 가능)
    ngrok.kill()

    public_url = ngrok.connect(port).public_url

    print("API 주소 :", public_url)
    print("API 문서 :", public_url + "/docs")
    print("→ 01_frontend/.env 파일의 API_URL에 위 주소를 넣으세요.")

    return public_url
