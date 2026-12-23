
import streamlit as st
import pandas as pd

from food_db import load_food_data


def show_value(value, unit=""):
    """값이 비어 있으면 미확인으로 표시"""
    if pd.isna(value) or str(value).strip() == "":
        return "미확인"

    return f"{value}{unit}"


def render_compare():
    st.header("🔎 사료 성분 비교")
    st.write("최대 3개의 사료를 선택하여 주요 정보를 비교할 수 있습니다.")

    # 사료 데이터 불러오기
    try:
        df = load_food_data()
    except Exception as e:
        st.error(f"사료 데이터를 불러오지 못했습니다: {e}")
        return

    # 동물 종류 선택
    animal_type = st.selectbox("동물 종류",
                               ["강아지", "고양이", "관상어"],
                               key="compare_animal_type")

    # 선택한 동물의 사료만 표시
    animal_df = df[df["대상 동물"] == animal_type].copy()

    if animal_df.empty:
        st.warning("등록된 사료가 없습니다.")
        return

    # 브랜드 목록 가져오기
    brand_names = sorted(animal_df["브랜드(제조사)"]
                         .dropna()
                         .astype(str)
                         .unique()
                         .tolist())

    # 브랜드 필터
    selected_brands = st.multiselect("브랜드(제조사) 선택",
                                     options=brand_names,
                                     placeholder="브랜드를 선택해 주세요. 선택하지 않으면 전체 브랜드가 표시됩니다.",
                                     key="compare_brands")

    # 선택한 브랜드 제품만 필터링
    if selected_brands:
        animal_df = animal_df[animal_df["브랜드(제조사)"].astype(str).isin(selected_brands)].copy()

    if animal_df.empty:
        st.warning("선택한 브랜드에 등록된 사료가 없습니다.")
        return

    # 제품 선택
    product_names = animal_df["제품명"].dropna().tolist()

    selected_products = st.multiselect("비교할 사료 선택 (최대 3개)",
                                       options=product_names,
                                       max_selections=3,
                                       key="compare_products")

    # 제품 선택
    product_names = animal_df["제품명"].dropna().tolist()

    if not selected_products:
        st.info("비교할 사료를 선택해 주세요.")
        return

    # 선택한 제품 데이터 가져오기
    selected_df = animal_df[animal_df["제품명"].isin(selected_products)].copy()

    # 비교 항목 구성
    comparison = {}

    for _, food in selected_df.iterrows():
        product_name = food["제품명"]

        comparison[product_name] = {"브랜드": show_value(food.get("브랜드(제조사)")),
                                    "대상 연령": show_value(food.get("대상 연령")),
                                    "사료 유형": show_value(food.get("사료 유형")),
                                    "제품 구분": show_value(food.get("제품 구분")),
                                    "가격": show_value(food.get("가격"), "원"),
                                    "포장 중량": (f"{food.get('포장 중량')}{food.get('포장 단위')}"
                                              if pd.notna(food.get("포장 중량"))
                                              and pd.notna(food.get("포장 단위"))
                                              else "미확인"),
                                    "원재료": show_value(food.get("원재료")),
                                    "조단백질": show_value(food.get("조단백질(%)"), "%"),
                                    "조지방": show_value(food.get("조지방(%)"), "%"),
                                    "조섬유": show_value(food.get("조섬유(%)"), "%"),
                                    "조회분": show_value(food.get("조회분(%)"), "%"),
                                    "수분": show_value(food.get("수분(%)"), "%"),
                                    "열량": show_value(food.get("열량(kcal/100g)"), " kcal/100g"),
                                    "알레르기 유발성분": show_value(food.get("알레르기 유발성분"))}

    # 비교표 출력
    st.subheader("📋 사료 비교 결과")

    comparison_df = pd.DataFrame(comparison)

    st.dataframe(comparison_df,
                 use_container_width=True,
                 height=600)

    st.caption("※ 미확인 항목은 사료 데이터에 정보가 등록되지 않은 항목입니다. "
               "알레르기 안전 여부를 보장하지 않으므로 원재료를 별도로 확인해 주세요.")
