
from food_db import get_recommend_foods


print("맞춤 사료 추천 데이터 테스트 시작!")

# 강아지 사료
dog_foods = get_recommend_foods(
    animal_type="강아지",
    allergens="닭고기",
    excluded_ingredients="옥수수",
    allergy_status="있음"
)

print("\n[강아지 추천 후보]")
print(dog_foods[["제품ID", "제품명", "성분 확인 결과"]])

# 고양이 사료
cat_foods = get_recommend_foods(
    animal_type="고양이",
    allergens="닭고기",
    excluded_ingredients="",
    allergy_status="있음"
)

print("\n[고양이 추천 후보]")
print(cat_foods[["제품ID", "제품명", "성분 확인 결과"]])

# 관상어 사료
fish_foods = get_recommend_foods("관상어")

print("\n관상어 추천 제품 수:", len(fish_foods))
