import streamlit as st
import pandas as pd
from pathlib import Path
import sys

# 백엔드 폴더 경로 설정
BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "02_backend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# 사료 데이터 필터링 함수 가져오기
from food_db import get_recommend_foods

# 기본 정보 저장
def save_recommend_pet_info(pet_fields):
    st.session_state.pet_info = {"name": st.session_state.recommend_name,
                                 "age": st.session_state.recommend_age,
                                 "breed": st.session_state.recommend_breed,
                                 "gender": st.session_state.recommend_gender,
                                 "weight": st.session_state.recommend_weight,
                                 "health": st.session_state.recommend_health_text}

    # 상단 프로필과 왼쪽 입력창 동기화
    for key in pet_fields:
        value = st.session_state.pet_info.get(key, "")
        st.session_state[f"top_{key}"] = value
        st.session_state[f"left_{key}"] = value

    st.session_state.recommend_pet_info_saved = True

# 건강 및 생활 정보 저장
def save_recommend_health():
    health = st.session_state.pet_info.get("health", "")

    st.session_state.recommend_health = {"neutered": st.session_state.recommend_neutered,
                                         "activity": st.session_state.recommend_activity,
                                         "health": health}

    st.session_state.recommend_info["health"] = {"name": st.session_state.pet_info.get("name", ""),
                                                 "age": st.session_state.pet_info.get("age", ""),
                                                 "breed": st.session_state.pet_info.get("breed", ""),
                                                 "gender": st.session_state.pet_info.get("gender", ""),
                                                 "weight": st.session_state.pet_info.get("weight", ""),
                                                 "animal_type": st.session_state.animal_type,
                                                 "neutered": st.session_state.recommend_neutered,
                                                 "activity": st.session_state.recommend_activity,
                                                 "health": health}

    st.session_state.recommend_health_saved = True

# STEP 1. 기본정보 및 건강·생활 정보 저장 후 다음 단계로 이동
def go_to_recommend_step2(pet_fields):

    # 반려동물 기본정보 저장
    st.session_state.pet_info = {"name": st.session_state.recommend_name,
                                 "age": st.session_state.recommend_age,
                                 "breed": st.session_state.recommend_breed,
                                 "gender": st.session_state.recommend_gender,
                                 "weight": st.session_state.recommend_weight,
                                 "health": st.session_state.recommend_health_text}

    # 상단 프로필과 AI 상담 입력창 동기화
    for key in pet_fields:
        value = st.session_state.pet_info.get(key, "")
        st.session_state[f"top_{key}"] = value
        st.session_state[f"left_{key}"] = value

    # 건강 및 생활 정보 저장
    st.session_state.recommend_health = {"neutered": st.session_state.recommend_neutered,
                                         "activity": st.session_state.recommend_activity,
                                         "health": st.session_state.pet_info.get("health", "")}

    st.session_state.recommend_info["health"] = {**st.session_state.pet_info,
                                                 "animal_type": st.session_state.animal_type,
                                                 "neutered": st.session_state.recommend_neutered,
                                                 "activity": st.session_state.recommend_activity}

    # STEP 2로 이동
    st.session_state.recommend_step = 2

# 알레르기 및 제외 성분 저장 후 STEP 3 이동
def save_recommend_allergy():

    st.session_state.recommend_info["allergy"] = {"allergy_status": st.session_state.recommend_allergy_status,
                                                  "allergens": st.session_state.recommend_allergens,
                                                  "excluded_ingredients": st.session_state.recommend_excluded_ingredients}

    # STEP 3으로 이동
    st.session_state.recommend_step = 3

# 사료 예산 및 기호 정보 저장
def save_recommend_preference():

    st.session_state.recommend_info["preference"] = {"budget": st.session_state.recommend_budget,
                                                     "food_type": st.session_state.recommend_food_type,
                                                     "preferred_ingredients": st.session_state.recommend_preferred_ingredients,
                                                     "food_preference": st.session_state.recommend_food_preference}

    # STEP 4로 이동
    st.session_state.recommend_step = 4



def render_recommend(pet_fields):
    # ===================================================================================================
    # 맞춤사료추천 화면

    if st.session_state.current_menu == "맞춤사료추천":

        # 추천 화면 상태 초기화
        if "recommend_page" not in st.session_state:
            st.session_state.recommend_page = "input"

        if "recommend_results" not in st.session_state:
            st.session_state.recommend_results = None

        st.header("🐾 맞춤 사료 추천")
        st.write("반려동물에게 적합한 사료를 찾아볼게요.")

        st.divider()

        # ==========================================
        # 추천 결과 화면
        if st.session_state.recommend_page == "result":
            st.header("🥣 맞춤 사료 추천 결과")
            st.caption("입력한 반려동물 정보와 사료 선호 조건을 "
                       "바탕으로 추린 제품입니다.")

            recommended_foods = st.session_state.recommend_results

            if recommended_foods is None or recommended_foods.empty:
                st.warning("추천할 수 있는 제품이 없습니다.")

            else:
                top_foods = recommended_foods.head(3)

                st.success(f"추천 가능한 제품 후보 "
                           f"{len(recommended_foods)}개를 찾았습니다.")

                for rank, (_, food) in enumerate(top_foods.iterrows(),
                                                 start=1):

                    with st.container(border=True):
                        st.markdown(f"### 🏅 {rank}위")
                        st.subheader(str(food.get("제품명", "제품명 미확인")))

                        st.caption(str(food.get("브랜드(제조사)", "브랜드 미확인")))

                        info_col1, info_col2 = st.columns(2)

                        with info_col1:
                            st.write(f"**사료 유형**\n"
                                     f"{food.get('사료 유형', '미확인')}")

                        with info_col2:

                            price = pd.to_numeric(food.get("가격"), errors="coerce")

                            # 포장중량과 포장단위 가져오기
                            package_weight = food.get("포장 중량", "미확인")
                            package_unit = food.get("포장 단위", "")

                            # 판매가격 표시
                            price_text = (f"{price:,.0f}원"
                                          if pd.notna(price)
                                          else "미확인")

                            # 포장중량 표시
                            if pd.notna(package_weight) and str(package_weight).strip():
                                weight_text = f"{package_weight}{package_unit}"
                            else:
                                weight_text = "미확인"

                            st.write(f"**판매 가격**\n{price_text} ({weight_text})")

                        st.divider()

                        st.markdown("**주요 영양성분**")

                        nutrient_col1, nutrient_col2 = st.columns(2)

                        with nutrient_col1:
                            st.write(f"조단백질: {food.get('조단백질(%)', '미확인')}")
                            st.write(f"조지방: {food.get('조지방(%)', '미확인')}")

                        with nutrient_col2:
                            st.write(f"조섬유: {food.get('조섬유(%)', '미확인')}")
                            st.write(f"조회분: {food.get('조회분(%)', '미확인')}")

                        st.divider()

                        st.markdown("**추천 근거**")

                        st.write(f"선호 원료 일치: "
                                 f"{food.get('일치한 선호 원료', '미확인')}")

                        st.caption(f"선호 원료 일치 점수: "
                                   f"{food.get('추천 점수', 0)}점")

                        with st.expander("전체 원재료 확인"):
                            st.write(food.get("원재료", "미확인"))

                        st.warning("알레르기 안전성이 확인된 제품은 아닙니다. "
                                   "급여 전 원재료와 제조사의 알레르기 정보를 "
                                   "추가로 확인해 주세요.")

            st.divider()

            if st.button(
                "← 입력 정보 다시 확인",
                use_container_width=True
            ):
                st.session_state.recommend_page = "input"
                st.session_state.recommend_step = 4
                st.rerun()

            st.stop()


        # ==========================================
        # STEP 1. 기본정보 및 건강·생활 정보
        if st.session_state.recommend_step == 1:
            st.subheader("STEP 1. 건강 및 생활 정보")
            st.progress(0.25)
            st.caption("반려동물의 기본정보와 건강 상태, 생활 습관을 알려주세요.")

            pet_info = st.session_state.pet_info

            with st.form("recommend_step1_form"):

                # 기본 정보
                st.markdown("#### 🐶 반려동물 기본 정보")

                col1, col2 = st.columns(2)

                with col1:
                    st.text_input("이름",
                                  value=pet_info.get("name", ""),
                                  key="recommend_name")

                    st.text_input("나이",
                                  value=pet_info.get("age", ""),
                                  key="recommend_age")

                    st.text_input("품종",
                                  value=pet_info.get("breed", ""),
                                  key="recommend_breed")

                with col2:
                    gender_options = ["선택하세요", "수컷", "암컷", "모름"]
                    current_gender = pet_info.get("gender", "선택하세요")

                    st.selectbox("성별",
                                 gender_options,
                                 index=(gender_options.index(current_gender)
                                        if current_gender in gender_options else 0),
                                        key="recommend_gender")

                    st.text_input("체중(kg)",
                                  value=pet_info.get("weight", ""),
                                  key="recommend_weight")

                st.text_area("건강 상태 및 특이사항",
                             value=pet_info.get("health", ""),
                             key="recommend_health_text")

                st.divider()

                # 건강 및 생활 정보
                st.markdown("#### 🩺 건강 및 생활 정보")

                st.selectbox("중성화 여부",
                             ["선택하세요", "중성화 완료", "중성화 안 함", "모름"],
                             key="recommend_neutered")

                st.selectbox("평소 활동량",
                             ["선택하세요", "낮음", "보통", "높음"],
                             key="recommend_activity")

                st.divider()

                # 다음 단계 버튼
                st.form_submit_button("다음 →",
                                      use_container_width=True,
                                      on_click=go_to_recommend_step2,
                                  args=(pet_fields,))

        # ==========================================
        # STEP 2. 알레르기 및 제외 성분
        elif st.session_state.recommend_step == 2:

            st.subheader("STEP 2. 알레르기 및 제외 성분")
            st.progress(0.5)

            st.caption("반려동물이 먹으면 안 되는 식품이나 피하고 싶은 원료를 알려주세요.")

            with st.form("recommend_allergy_form"):

                st.selectbox(
                    "알레르기가 있나요?",
                    ["선택하세요", "없음", "있음", "잘 모르겠어요"],
                    key="recommend_allergy_status"
                )

                st.text_area(
                    "알레르기 유발 식품",
                    placeholder="예: 닭고기, 소고기, 유제품 등",
                    key="recommend_allergens"
                )

                st.text_area(
                    "피하고 싶은 원료 및 성분",
                    placeholder="예: 특정 곡물, 인공색소 등",
                    key="recommend_excluded_ingredients"
                )

                st.divider()

                st.form_submit_button(
                    "다음 →",
                    use_container_width=True,
                    on_click=save_recommend_allergy
                )

            if st.button("← 이전 단계", use_container_width=True):
                st.session_state.recommend_step = 1
                st.rerun()

        # ==========================================
        # STEP 3. 사료 예산 및 기호 정보
        elif st.session_state.recommend_step == 3:

            st.subheader("STEP 3. 사료 예산 및 기호")
            st.progress(0.75)
            st.caption("보호자의 예산과 반려동물의 사료 선호도를 알려주세요.")

            with st.form("recommend_preference_form"):

                # 사료 예산
                st.markdown("#### 💰 사료 구매 예산")
                st.selectbox("한 달 사료 예산",
                             ["선택하세요",
                              "3만 원 미만",
                              "3만 원 이상 ~ 5만 원 미만",
                              "5만 원 이상 ~ 10만 원 미만",
                              "10만 원 이상 ~ 15만 원 미만",
                              "15만 원 이상",
                              "예산 제한 없음"],
                              key="recommend_budget")

                st.divider()

                # 사료 형태
                st.markdown("#### 🍚 선호하는 사료 형태")

                st.selectbox("어떤 형태의 사료를 선호하나요?",
                             ["선택하세요",
                              "건식 사료",
                              "습식 사료",
                              "반습식 사료",
                              "건식 + 습식 혼합",
                              "상관없음"],
                              key="recommend_food_type")

                st.divider()

                # 선호 원료
                st.markdown("#### 🥩 선호하는 원료")

                st.text_area("반려동물이 좋아하거나 선호하는 원료가 있나요?",
                             placeholder="예: 연어, 닭고기, 고구마 등",
                             key="recommend_preferred_ingredients")

                st.divider()

                # 사료 기호
                st.markdown("#### ❤️ 사료 기호 및 특이사항")

                st.text_area("사료를 선택할 때 고려할 사항이 있나요?",
                             placeholder="예: 입자가 작은 사료, 냄새가 강하지 않은 사료 등",
                             key="recommend_food_preference")

                st.divider()

                st.form_submit_button("다음 →",
                                      use_container_width=True,
                                      on_click=save_recommend_preference)

            if st.button("← 이전 단계", use_container_width=True):
                st.session_state.recommend_step = 2
                st.rerun()

        
        # ==========================================
        # STEP 4. 입력 정보 확인 및 사료 추천
        elif st.session_state.recommend_step == 4:
            st.subheader("STEP 4. 입력 정보 확인")
            st.progress(1.0)

            st.caption("입력한 정보를 확인해 주세요. "
                       "내용을 수정하려면 이전 단계로 돌아갈 수 있습니다.")

            # 저장된 입력 정보 가져오기
            health_info = st.session_state.recommend_info["health"]
            allergy_info = st.session_state.recommend_info["allergy"]
            preference_info = st.session_state.recommend_info["preference"]

            # 기본 정보
            st.markdown("### 🐾 반려동물 정보")

            st.write(f"이름: {health_info.get('name') or '미입력'}")
            st.write(f"동물 종류: {health_info.get('animal_type') or '미입력'}")
            st.write(f"나이: {health_info.get('age') or '미입력'}")
            st.write(f"품종: {health_info.get('breed') or '미입력'}")
            st.write(f"성별: {health_info.get('gender') or '미입력'}")
            st.write(f"체중: {health_info.get('weight') or '미입력'}kg")

            # 건강 및 생활 정보
            st.markdown("### 🩺 건강 및 생활 정보")

            st.write(f"중성화 여부: {health_info.get('neutered', '미입력')}")
            st.write(f"활동량: {health_info.get('activity', '미입력')}")
            st.write(f"건강 상태: {health_info.get('health') or '미입력'}")

            # 알레르기 및 제외 성분
            st.markdown("### ⚠️ 알레르기 및 제외 성분")

            st.write(f"알레르기 여부: "
                     f"{allergy_info.get('allergy_status', '미입력')}")
            st.write(f"알레르기 유발 식품: "
                     f"{allergy_info.get('allergens') or '미입력'}")
            st.write(f"제외 성분: "
                     f"{allergy_info.get('excluded_ingredients') or '미입력'}")

            # 예산 및 기호
            st.markdown("### 🍚 예산 및 사료 선호도")

            st.write(f"월 예산: {preference_info.get('budget', '미입력')}")
            st.write(f"선호 사료 형태: "
                     f"{preference_info.get('food_type', '미입력')}")
            st.write(f"선호 원료: "
                     f"{preference_info.get('preferred_ingredients') or '미입력'}")
            st.write(f"기타 선호사항: "
                     f"{preference_info.get('food_preference') or '미입력'}")

            st.divider()

            # 이전 단계 및 추천 시작 버튼
            col1, col2 = st.columns(2)

            with col1:
                if st.button("← 이전 단계",
                             use_container_width=True):
                    st.session_state.recommend_step = 3
                    st.rerun()

            with col2:
                start_recommend = st.button("사료 추천 시작",
                                            type="primary",
                                            use_container_width=True)

            
            # 추천 시작
            if start_recommend:

                animal_type = health_info.get("animal_type", "")

                try:
                    recommended_foods = get_recommend_foods(animal_type=animal_type,
                                                            allergens=allergy_info.get("allergens", ""),
                                                            excluded_ingredients=allergy_info.get("excluded_ingredients", ""),
                                                            allergy_status=allergy_info.get("allergy_status", "선택하세요"),
                                                            food_type=preference_info.get("food_type", "상관없음"),
                                                            preferred_ingredients=preference_info.get("preferred_ingredients", ""))

                    # 추천 결과 저장
                    st.session_state.recommend_results = (recommended_foods)

                    # 결과 화면으로 이동
                    st.session_state.recommend_page = "result"

                    st.rerun()

                except Exception as e:
                    st.error(f"사료 추천 처리 중 오류가 발생했습니다: {e}")


        st.stop()
