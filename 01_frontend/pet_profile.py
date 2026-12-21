import streamlit as st

# 프로필 수정창 열기 / 닫기
def toggle_profile_edit(pet_fields):

    # 수정창을 열 때 저장된 정보를 입력창에 다시 불러오기
    if not st.session_state.profile_edit_open:

        for key, default_value in pet_fields.items():
            st.session_state[f"top_{key}"] = (st.session_state.pet_info.get(key, default_value))

        st.session_state.profile_edit_open = True

    else:
        st.session_state.profile_edit_open = False

# 상단 프로필 저장
def save_top_profile(pet_fields):
    st.session_state.pet_info = {"name": st.session_state.top_name,
                                 "age": st.session_state.top_age,
                                 "breed": st.session_state.top_breed,
                                 "gender": st.session_state.top_gender,
                                 "weight": st.session_state.top_weight,
                                 "health": st.session_state.top_health}

    # 왼쪽 입력창에도 변경 내용 반영
    for key in pet_fields:
        st.session_state[f"left_{key}"] = st.session_state.pet_info[key]

    # 프로필 수정 창 닫기
    st.session_state.profile_edit_open = False

# 프로필 삭제 함수
def delete_pet_profile(pet_fields):
    st.session_state.pet_info = {}

    for key, default_value in pet_fields.items():
        st.session_state[f"top_{key}"] = default_value
        st.session_state[f"left_{key}"] = default_value

# 프로필 삭제 확인창
@st.dialog("프로필 삭제 확인")
def confirm_delete_profile(pet_fields):
    st.write("정말 삭제하시겠습니까?")
    st.caption("삭제한 정보는 복구할 수 없습니다.")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("삭제",
                     key="confirm_delete_btn",
                     type="primary",
                     use_container_width=True):
            delete_pet_profile(pet_fields)
            st.rerun()

    with col2:
        if st.button("취소",
                     key="cancel_delete_btn",
                     use_container_width=True):
            st.rerun()

# 왼쪽 프로필 저장
def save_left_profile(pet_fields):
    st.session_state.pet_info = {"name": st.session_state.left_name,
                                 "age": st.session_state.left_age,
                                 "breed": st.session_state.left_breed,
                                 "gender": st.session_state.left_gender,
                                 "weight": st.session_state.left_weight,
                                 "health": st.session_state.left_health}

    # 상단 입력창에도 변경 내용 반영
    for key in pet_fields:
        st.session_state[f"top_{key}"] = st.session_state.pet_info[key]



def render_profile(pet_fields):
    # 공통 정보 영역
    pet_col, profile_col = st.columns([1, 1], gap="large")

    # 상담중인 반려동물
    with pet_col:
        with st.container(border=True):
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
                st.info("강아지, 고양이, 관상어에 대한 질문만 가능합니다.")

    # 상담중인 프로필
    with profile_col:
        with st.container(border=True):
            st.subheader("상담중인 프로필")
            pet_info = st.session_state.pet_info

            if pet_info:
                st.write(f"**{pet_info.get('name') or '이름 미등록'}** · "
                        f"{pet_info.get('breed') or '품종 미등록'} · "
                        f"{pet_info.get('gender') or '성별 미등록'}")

                st.caption(f"나이: {pet_info.get('age') or '미등록'} | "
                        f"체중: {pet_info.get('weight') or '미등록'}kg")

            
                # 프로필 수정 버튼
                edit_button_label = ("프로필 수정 닫기"
                                     if st.session_state.profile_edit_open
                                     else "프로필 정보 수정")

                st.button(edit_button_label,
                          key="toggle_profile_edit",
                          on_click=toggle_profile_edit,
                      args=(pet_fields,))

                # 수정창 표시
                if st.session_state.profile_edit_open:

                    with st.form("top_pet_info_form"):

                        st.text_input("이름", key="top_name")
                        st.text_input("나이", key="top_age")
                        st.text_input("품종", key="top_breed")

                        gender_options = ["선택하세요", "수컷", "암컷", "모름"]

                        st.selectbox("성별",
                                     gender_options,
                                     key="top_gender")

                        st.text_input("체중(kg)", key="top_weight")
                        st.text_input("건강상태 및 특이사항", key="top_health")

                        st.form_submit_button("정보 저장",
                                              on_click=save_top_profile,
                                          args=(pet_fields,))

                if st.button("프로필 삭제", key="delete_pet_profile_btn"):
                    confirm_delete_profile(pet_fields)

            else:
                st.info("등록된 반려동물 프로필이 없습니다.")

    # 공통 영역과 구분선
    st.divider()
