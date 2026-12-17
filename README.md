# 🐾 반려돌봄단

강아지·고양이·관상어 RAG 챗봇 (Qwen2.5 + FAISS + 리랭커)

```
[내 컴퓨터] Streamlit 화면 (01_front/app.py)
        │  질문 보내기 (ngrok 주소)
        ▼
[Colab]  FastAPI 서버 (02_back/api_server.py) → 동물 분류 → 자료 검색 → 답변 생성
```

## 폴더 구조

| 폴더 | 내용 | 실행 위치 |
|---|---|---|
| `01_front/` | `app.py` Streamlit 화면, `gradio_app.py` 예전 Gradio 화면(보관용) | 내 컴퓨터 |
| `02_back/` | 모델·검색·답변·API 서버 코드 | Colab |
| `03_data/` | 데이터 (PDF·CSV는 드라이브에서 관리, GitHub에는 올리지 않음) | - |
| `04_assets/` | 이미지 등 | - |
| `05_config/` | `config.py` : 경로·모델·검색 설정을 한 곳에 모은 파일 | Colab |
| `06_notebooks/` | `run_chatbot.ipynb` : 챗봇 실행 노트북 | Colab |
| `07_archive/` | 정리 전 원본 코드 보관 | - |

### 02_back 파일 설명

| 파일 | 하는 일 | 원래 셀 |
|---|---|---|
| `utils.py` | 알림음(`ding`), GPU 확인 | # 1, # 4 |
| `model_loader.py` | 모델·토크나이저·LoRA 불러오기 | # 5, # 11, # 12, # 23 |
| `vector_db.py` | 저장된 벡터 DB·조각 정보·임베딩·리랭커 불러오기 | # 27-3, # 28 |
| `retriever.py` | 자료 검색 (벡터 검색 → 동물 필터 → 리랭커) | # 28, # 29 |
| `generator.py` | 모델 답변 생성, 출처 링크 붙이기 | # 30, # 31, # 34 |
| `classifier.py` | 질문의 동물 판별 | # 36.5 |
| `api_server.py` | FastAPI 서버, ngrok 연결 | API-2 ~ API-4 |
| `evaluate.py` | 동물 분류 정확도, API 테스트 결과표, 답변 비교 | # 35, # 36.5, API-5 |
| `build_vector_db.py` | PDF 읽기 → 정제 → 청킹 → 벡터 DB 저장 (자료 추가 시만) | # 24 ~ # 27-2 |
| `train_lora.py` | LoRA 재학습 (필요할 때만) | # 8 ~ # 22 |

## 실행 방법

### 1. 백엔드 (Colab)
1. 이 프로젝트 폴더를 구글 드라이브에 올리기 (또는 GitHub에서 clone)
2. 내 드라이브에 `1차프로젝트` 공유 폴더 바로가기 만들기 (PDF·벡터 DB가 있는 곳)
3. `06_notebooks/run_chatbot.ipynb`를 Colab에서 열고 R-1부터 차례로 실행
4. R-9에서 나온 ngrok 주소 복사

### 2. 프론트엔드 (내 컴퓨터, VS Code 터미널)
```bash
# 처음 한 번만
python -m venv .venv
.venv\Scripts\activate          # Mac : source .venv/bin/activate
pip install -r 01_frontend/requirements.txt

# 01_front/.env.example 을 복사해서 01_front/.env 로 이름을 바꾸고 API_URL에 ngrok 주소 넣기

# 실행 (프로젝트 폴더에서)
python -m streamlit run 01_frontend/app.py
```

> Colab 런타임을 다시 시작하면 ngrok 주소가 바뀌어요. 그때마다 `01_front/.env`의 `API_URL`만 바꾸면 됩니다.

## 설정 바꾸기 (`05_config/config.py`)

- 모델 크기 : `MODEL_ID` (T4는 7B, L4는 14B까지 가능)
- LoRA : `USE_LORA`, `LORA_PATH` (학습한 모델과 같은 크기여야 함)
- 검색 : `SEARCH_K`, `TOP_K`, `MIN_SCORE`
- 드라이브 경로 : `DRIVE_FOLDER`

## 팀 규칙

- ngrok 토큰, `.env` 같은 비밀 값은 GitHub에 올리지 않기 (`.gitignore`에 등록됨)
- 수정 기록은 커밋 메시지에 남기기 (예: `retriever: SEARCH_K 30 → 100`)
