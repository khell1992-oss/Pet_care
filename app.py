import streamlit as st
import random
import requests
from pathlib import Path
import os
from dotenv import load_dotenv

API_URL = "https://rocking-little-unbridle.ngrok-free.dev" # 코랩 런타임 종료시 주소가 변경될수있음

# 페이지 기본 설정
st.set_page_config(page_title="반려돌봄단",
                   page_icon="🐾",
                   layout="wide")

# ===================================================================================================
# 세션 상태 초기화
if "animal_type" not in st.session_state:
    st.session_state.animal_type = "강아지"

if "messages" not in st.session_state:
    st.session_state.messages = []

if "pet_info" not in st.session_state:
    st.session_state.pet_info = {}

# 현재 선택된 메뉴
if "current_menu" not in st.session_state:
    st.session_state.current_menu = "AI 상담"

# 프로필 수정 창 상태
if "profile_edit_open" not in st.session_state:
    st.session_state.profile_edit_open = False

# 맞춤사료추천 화면 단계
if "recommend_step" not in st.session_state:
    st.session_state.recommend_step = 1

# 맞춤사료추천 입력 정보
if "recommend_info" not in st.session_state:
    st.session_state.recommend_info = {"health": {},
                                       "allergy": {},
                                       "preference": {}}

# 건강 및 생활 정보 입력값 초기화
if "recommend_health" not in st.session_state:
    st.session_state.recommend_health = {"neutered": "선택하세요",
                                         "activity": "선택하세요"}

# 프로필 입력창 초기값 설정
pet_fields = {"name": "",
              "age": "",
              "breed": "",
              "gender": "",
              "weight": "",
              "health": ""}

for key, default_value in pet_fields.items():

    value = st.session_state.pet_info.get(key, default_value)

    if f"top_{key}" not in st.session_state:
        st.session_state[f"top_{key}"] = value

    if f"left_{key}" not in st.session_state:
        st.session_state[f"left_{key}"] = value

# 기능별 화면 파일을 불러오기 위한 경로 설정
import sys

FRONTEND_DIR = Path(__file__).resolve().parent / "01_frontend"
BACKEND_DIR = Path(__file__).resolve().parent / "02_backend"

if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from pet_profile import render_profile, save_left_profile
from recommend import render_recommend
from chat import render_chat
from compare import render_compare

# 선택된 메뉴 버튼 스타일
st.markdown("""
<style>
/* 선택된 메뉴 버튼 */
div.stButton > button[kind="primary"] {
    background-color: #DDF2DF !important;
    color: #285C35 !important;
    border: 1px solid #B9DDBF !important;
}

/* 선택된 메뉴 버튼에 마우스를 올렸을 때 */
div.stButton > button[kind="primary"]:hover {
    background-color: #CDE9D1 !important;
    color: #285C35 !important;
    border-color: #A8D2AF !important;
}
</style>
""", unsafe_allow_html=True)

# ===================================================================================================
# 메인 화면 제목
st.title("반려돌봄단🐾")

# 상단 메뉴
menu1, menu2, menu3 = st.columns(3)

# AI 상담 메뉴
with menu1:
    if st.button("AI 상담", 
                 use_container_width=True,
                 type="primary" if st.session_state.current_menu == "AI 상담" else "secondary"):
        st.session_state.current_menu = "AI 상담"
        st.rerun()

# 맞춤 사료 추천 메뉴
with menu2:
    if st.button("맞춤사료추천",
                 use_container_width=True,
                 type="primary" if st.session_state.current_menu == "맞춤사료추천" else "secondary"):
        st.session_state.current_menu = "맞춤사료추천"
        st.rerun()

# 사료 비교 메뉴
with menu3:
    if st.button("사료성분비교",
                 use_container_width=True,
                 type="primary" if st.session_state.current_menu == "사료성분비교" else "secondary"):
        st.session_state.current_menu = "사료성분비교"
        st.rerun()

# 메뉴와 본문 구분선
st.divider()

# 공통 프로필 영역
render_profile(pet_fields)

# 기능별 화면 연결
if st.session_state.current_menu == "맞춤사료추천":
    render_recommend(pet_fields)

# ===================================================================================================
# 사료성분비교 화면
# 사료성분비교 화면
if st.session_state.current_menu == "사료성분비교":

    render_compare()

    st.stop()

# AI 상담 화면
render_chat(API_URL, pet_fields, save_left_profile)

# 테스트
