
from pathlib import Path
import pandas as pd
import re


# CSV 파일 위치 설정
BASE_DIR = Path(__file__).resolve().parent.parent
CSV_PATH = BASE_DIR / "data" / "사료_DB.csv"


# 사료 데이터 불러오기
def load_food_data():

    if not CSV_PATH.exists():
        raise FileNotFoundError(
            f"사료 데이터 파일을 찾을 수 없습니다: {CSV_PATH}"
        )

    try:
        df = pd.read_csv(CSV_PATH, encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(CSV_PATH, encoding="cp949")

    # 컬럼명 정리
    df.columns = (
        df.columns
        .str.replace("\n", "", regex=False)
        .str.strip()
    )

    # 대상 동물 정보 정리
    df["대상 동물"] = df["대상 동물"].astype(str).str.strip()

    return df


# 사용자가 입력한 성분을 목록으로 변환
def parse_ingredients(text):

    if not isinstance(text, str) or not text.strip():
        return []

    ingredients = re.split(r"[,，/、\n·]+", text)

    return [
        item.strip()
        for item in ingredients
        if item.strip()
    ]


# 성분 비교를 위한 공백 정리
def normalize_ingredient(text):

    return re.sub(r"\s+", "", str(text)).lower()


# 맞춤 사료 추천 대상 제품 가져오기

def get_recommend_foods(animal_type,
                        allergens="",
                        excluded_ingredients="",
                        allergy_status="선택하세요",
                        food_type="상관없음",
                        preferred_ingredients=""):

    df = load_food_data()

    # 강아지와 고양이만 추천
    if animal_type not in ["강아지", "고양이"]:
        return df.iloc[0:0].copy()

    # 동물 종류 필터링
    df = df[
        df["대상 동물"] == animal_type].copy()

    # 사료 유형 필터링
    if food_type not in ["선택하세요", "상관없음", "건식 + 습식 혼합"]:
        selected_type = food_type.replace(" 사료", "").strip()

        df = df[df["사료 유형"].astype(str).str.strip()
                == selected_type].copy()

    allergy_list = parse_ingredients(allergens)
    excluded_list = parse_ingredients(excluded_ingredients)
    preferred_list = parse_ingredients(preferred_ingredients)

    results = []

    for _, row in df.iterrows():
        raw_ingredients = str(row.get("원재료", ""))

        raw_allergens = str(row.get("알레르기 유발성분", ""))

        ingredient_text = normalize_ingredient(raw_ingredients)
        allergen_text = normalize_ingredient(raw_allergens)

        # 알레르기 성분 확인
        matched_allergens = [item for item in allergy_list
                             if normalize_ingredient(item) in ingredient_text
                             or normalize_ingredient(item) in allergen_text]

        # 제외 성분 확인
        matched_excluded = [item for item in excluded_list
                            if normalize_ingredient(item) in ingredient_text
                            or normalize_ingredient(item) in allergen_text]

        # 위험 성분이 명확히 발견되면 제외
        if matched_allergens or matched_excluded:
            continue

        # 선호 원료 확인
        matched_preferred = [item for item in preferred_list
                             if normalize_ingredient(item) in ingredient_text]

        # 선호 원료가 포함될 때마다 점수 부여
        score = len(matched_preferred) * 10

        row = row.copy()

        row["추천 점수"] = score
        row["일치한 선호 원료"] = (", ".join(matched_preferred)
                            if matched_preferred else "일치 항목 없음")

        if allergy_status == "있음" and not allergy_list:
            row["성분 확인 결과"] = "알레르기 유발 식품 입력 필요"
        elif allergy_list:
            row["성분 확인 결과"] = "원재료 추가 확인 필요"
        else:
            row["성분 확인 결과"] = "알레르기 정보 확인 필요"

        results.append(row)

    if not results:
        return df.iloc[0:0].copy()

    result_df = pd.DataFrame(results)

    # 추천 점수가 높은 순서로 정렬
    result_df = result_df.sort_values(by="추천 점수",
                                      ascending=False)

    return result_df.reset_index(drop=True)
