# ==============================================================================
# app.py : 반려돌봄단 챗봇 화면 (Streamlit, 내 컴퓨터에서 실행)
# ------------------------------------------------------------------------------
# 실행 : 프로젝트 폴더에서 → python -m streamlit run 01_frontend/app.py
# API 주소는 01_frontend/.env 파일의 API_URL 에 적어 두세요.
#   (Colab 런타임을 다시 시작하면 ngrok 주소가 바뀌니까 그때마다 .env만 고치면 됨)
# ==============================================================================
import os
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv

# 이 파일과 같은 폴더의 .env 읽기
load_dotenv(Path(__file__).parent / ".env")

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")

# ngrok 무료 버전의 경고 페이지 건너뛰기
HEADERS = {"ngrok-skip-browser-warning": "true"}

# 페이지 기본 설정
st.set_page_config(page_title="반려돌봄단",
                   page_icon="🐾",
                   layout="wide")

# 세션 상태 초기화
if "animal_type" not in st.session_state:
    st.session_state.animal_type = "강아지"

if "messages" not in st.session_state:
    st.session_state.messages = []

if "pet_info" not in st.session_state:
    st.session_state.pet_info = {}

# 메인 화면 제목
st.title("반려돌봄단🐾")

# 화면 좌우 분할
left_col, right_col = st.columns([1, 1], gap="large")

# 왼쪽 화면
with left_col:

    # 상담중인 반려동물 종류
    st.subheader("상담중인 반려동물")
    animal_type = st.session_state.animal_type

    if isinstance(animal_type, list):
        animal_type = animal_type[0] if len(animal_type) == 1 else animal_type

    if animal_type == "강아지":
        st.success("🐶 강아지")

    elif animal_type == "고양이":
        st.success("🐱 고양이")

    elif animal_type == "관상어":
        st.success("🐠 관상어")

    elif animal_type == "공통":
        st.success("🐶🐱 공통")

    else:
        st.info("강아지, 고양이, 물고기에 대한 질문만 가능합니다.")

    st.divider()

    # 반려동물 정보 입력
    st.subheader("나의 반려동물 정보")

    with st.form("pet_info_form"):

        pet_name = st.text_input("이름")
        pet_age = st.text_input("나이")
        pet_breed = st.text_input("품종")
        pet_gender = st.selectbox("성별",
                                  ["선택하세요", "수컷", "암컷", "모름"])
        pet_weight = st.text_input("체중(kg)")
        pet_health = st.text_input("건강상태 및 특이사항")

        save_button = st.form_submit_button("정보저장")

        if save_button:
            st.session_state.pet_info = {"name": pet_name,
                                         "age": pet_age,
                                         "breed": pet_breed,
                                         "gender": pet_gender,
                                         "weight": pet_weight,
                                         "health": pet_health}
            st.success("저장되었습니다")

    # 저장된 정보 표시
    if st.session_state.pet_info:
        with st.expander("저장된 정보 보기"):
            for key, value in st.session_state.pet_info.items():
                st.write(f"**{key}:** {value}")

    st.divider()

# 오른쪽 채팅 화면
with right_col:

    title_col, button_col = st.columns([5, 1])

    with title_col:
        st.subheader("채팅상담")

    with button_col:
        if st.button("+ 새로운 채팅"):
            st.session_state.messages = []
            st.rerun()


    # 채팅 내역 표시 영역
    chat_container = st.container(height=500)

    with chat_container:
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.write(message["content"])

    # 질문 입력
    user_question = st.chat_input("무엇이 궁금하신가요?")

    if user_question:
        try:
            # 사용자 질문 저장
            st.session_state.messages.append({"role": "user",
                                            "content": user_question})
            # 사용자 질문 즉시 화면에 표시
            with chat_container:
                with st.chat_message("user"):
                    st.write(user_question)

                # AI 답변 생성 중 표시
            with chat_container:
                with st.chat_message("assistant"):
                    with st.spinner("답변을 생성하고 있어요..."):

                        # 직전에 인식된 동물을 리스트로 맞추기 (예: "강아지" → ["강아지"])
                        before_pets = st.session_state.animal_type

                        if not before_pets:
                            before_pets = []
                        elif not isinstance(before_pets, list):
                            before_pets = [before_pets]

                        # Colab API에 질문 보내기
                        response = requests.post(f"{API_URL}/chat",
                                                 json={"question": user_question,
                                                       "history": st.session_state.messages[:-1],
                                                       "before_pets": before_pets,
                                                       "pets": [],
                                                       "pet_info": st.session_state.pet_info},
                                                 headers=HEADERS,
                                                 timeout=120)

            # API 응답 확인
            if response.status_code != 200:
                st.error(f"서버 오류 내용: {response.text}")

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": f"서버 오류가 발생했습니다. 상태 코드: {response.status_code}"
                })

                st.rerun()

            result = response.json()

            if result["status"] == "ok":
                pets = result["pets"]
                st.session_state.animal_type = pets

                answer = result["answer_markdown"].replace("](/pdf?", f"]({API_URL}/pdf?")

            elif result["status"] == "need_pet":
                answer = result["message"]

            # 응급이면 병원 안내 문구 (261215 추가 : 응급 감지 에이전트)
            elif result["status"] == "emergency":
                answer = "🚨 " + result["answer_markdown"]

            # 그 밖의 경우 (예상하지 못한 응답)
            else:
                answer = result.get("message", "답변을 만들지 못했습니다. 다시 질문해 주세요.")

            # AI 답변 저장
            st.session_state.messages.append({"role": "assistant",
                                              "content": answer})

        except requests.exceptions.RequestException as e:
            st.session_state.messages.append({"role": "assistant",
                                              "content": f"서버 연결 오류가 발생했습니다: {e}"})

        st.rerun()