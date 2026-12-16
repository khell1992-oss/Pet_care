# ==============================================================================
# build_vector_db.py : PDF를 읽어서 벡터 DB 만들기 (원래 # 24 ~ # 27 - 2)
# ------------------------------------------------------------------------------
# ※ PDF 자료를 추가했거나 정제 방식을 바꿨을 때만 실행하세요.
#   평소에는 vector_db.load_vector_db() 로 저장해 둔 파일만 불러오면 됩니다.
#
# 순서 : PDF 읽기 → 정제 → 중복 제거 → 개인정보 가리기 → 청킹 → 벡터 DB 저장
# 사용법 (노트북 셀) :
#     import build_vector_db
#     build_vector_db.run()
# ==============================================================================

import os
import re
import unicodedata
from collections import Counter

import pandas as pd

import config


# ------------------------------------------------------------------------------
# 1. PDF 읽기 (원래 # 24)
# ------------------------------------------------------------------------------
# 자동 분류가 틀린 파일은 여기에 직접 적어서 고치기
PET_OVERRIDE = {"2019년 AAHA 반려견 생애주기별 가이드라인.pdf": "강아지",
                "고양이_환경적_요구_사항_가이드라인.pdf": "고양이",
                "고양이기르기.pdf": "고양이",
                "사람에 대한 고양이의 공격적 행동.pdf": "고양이"}

# 이 단어가 많이 나오면 강아지 자료, 고양이 자료로 판단
DOG_WORDS = ["강아지", "반려견", "노령견", "애견", "견종", "개가", "개는", "개의", "개를", "개와", "dog", "canine"]
CAT_WORDS = ["고양이", "반려묘", "묘종", "집사", "cat"]


# 하위 폴더에 있으면 폴더 이름으로 동물 정하기  예) "관상어/베타_사육.pdf" → "관상어"
def get_folder_pet(file_path):

    relative = os.path.relpath(file_path, config.PDF_FOLDER)
    parts = relative.split("/")

    if len(parts) > 1:
        # 자모가 나뉜 한글(NFD)을 완성형(NFC)으로 바꿔서 돌려주기
        return unicodedata.normalize("NFC", parts[0])

    return None


# 이 PDF가 어떤 동물 자료인지 정하기
def guess_pet(file_path, full_text):

    file_name = os.path.basename(file_path)

    # 1순위 : 직접 적어둔 파일
    if file_name in PET_OVERRIDE:
        return PET_OVERRIDE[file_name]

    # 2순위 : 하위 폴더 이름
    folder_pet = get_folder_pet(file_path)
    if folder_pet:
        return folder_pet

    # 3순위 : 단어 개수 세기
    dog_count = sum(full_text.count(word) for word in DOG_WORDS)
    cat_count = sum(full_text.count(word) for word in CAT_WORDS)

    if dog_count == 0 and cat_count == 0:
        return "공통"
    if dog_count >= cat_count * 3:
        return "강아지"
    if cat_count >= dog_count * 3:
        return "고양이"

    return "공통"


# 자료 폴더(하위 폴더 포함)의 PDF를 모두 읽어서 페이지별로 담기
def read_pdfs():

    import logging
    from pypdf import PdfReader

    # 한글 PDF에서 나오는 /UniKS-UTF16-H 경고 숨기기 (글자는 정상으로 읽힘)
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)

    file_paths_pdf = []

    # os.walk : 폴더 안의 하위 폴더까지 전부 돌면서 파일을 찾아줌
    for now_folder, sub_folders, files in os.walk(config.PDF_FOLDER):
        for file_name in files:
            if file_name.lower().endswith(".pdf"):
                file_paths_pdf.append(os.path.join(now_folder, file_name))

    file_paths_pdf.sort()
    print("찾은 PDF 파일 개수 :", len(file_paths_pdf))

    pages_all = []
    pet_counter = Counter()

    for file_path in file_paths_pdf:

        reader = PdfReader(file_path)

        file_name = os.path.basename(file_path)
        source_name = file_name.replace(".pdf", "").replace("_", " ")

        # 1) 페이지별 텍스트 모으기
        pages = []

        for page_number, page in enumerate(reader.pages, start=1):
            page_text = page.extract_text()

            if page_text:
                pages.append({"page": page_number, "text": page_text})

        # 2) 파일 전체 내용을 보고 동물 종류 정하기
        full_text = " ".join(p["text"] for p in pages)
        pet = guess_pet(file_path, full_text)
        pet_counter[pet] += 1

        print(f"[{pet}] {file_name}")

        # 3) 페이지마다 저장 (동물 종류도 같이)
        for p in pages:
            pages_all.append({"source": source_name,
                              "path": file_path,
                              "page": p["page"],
                              "text": p["text"],
                              "pet": pet})

    print("동물 종류별 파일 수 :", dict(pet_counter))
    print("텍스트가 있는 페이지 수 :", len(pages_all))

    return file_paths_pdf, pages_all


# ------------------------------------------------------------------------------
# 2. 정제 (원래 # 26, # 26 - 1 ~ 26 - 3)
# ------------------------------------------------------------------------------
# 깨진 기호와 불필요한 공백 정리
def clean_text(text):

    text = re.sub(r"\(cid: \d+\)", "", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


# 페이지마다 clean_text 적용
def clean_pages(pages):

    cleaned = []

    for doc in pages:
        new_doc = dict(doc)                       # 출처, 쪽 번호 등은 그대로 복사
        new_doc["text"] = clean_text(doc["text"])
        cleaned.append(new_doc)

    return cleaned


# 같은 글이 들어 있는 페이지는 하나만 남기기
def remove_duplicates(pages):

    result = []
    seen_texts = set()
    duplicate_list = []

    for page in pages:

        if page["text"] in seen_texts:
            duplicate_list.append(f"{page['source']} {page['page']}쪽")
            continue

        seen_texts.add(page["text"])
        result.append(page)

    print("제거된 중복 페이지 수 :", len(duplicate_list))
    print("제거된 페이지 예시 :", duplicate_list[:5])

    return result, len(duplicate_list)


# 개인정보(주민등록번호, 이메일, 전화번호)를 [종류] 표시로 가리기
PERSONAL_PATTERNS = {"주민등록번호": r"\d{6}[-\s]?[1-4]\d{6}",
                     "이메일": r"[\w.+-]+@[\w-]+\.[\w.]+",
                     "전화번호": r"0\d{1,2}[-.\s]?\d{3,4}[-.\s]?\d{4}"}


def mask_personal_info(pages):

    masked = []
    found_counts = {name: 0 for name in PERSONAL_PATTERNS}

    for page in pages:

        text = page["text"]

        for name, pattern in PERSONAL_PATTERNS.items():
            found = re.findall(pattern, text)

            if found:
                found_counts[name] += len(found)
                text = re.sub(pattern, f"[{name}]", text)

        new_page = dict(page)
        new_page["text"] = text
        masked.append(new_page)

    print("가린 개인정보 개수 :", found_counts)

    return masked, found_counts


# ------------------------------------------------------------------------------
# 3. 청킹 (원래 # 26, # 26 - 7)
# ------------------------------------------------------------------------------
# 글을 일정한 크기로 자르기
def split_text(text, chunk_size=None, overlap=None):

    if chunk_size is None:
        chunk_size = config.CHUNK_SIZE
    if overlap is None:
        overlap = config.OVERLAP

    chunks = []
    start = 0

    while start < len(text):
        chunks.append(text[start:start + chunk_size])
        start += chunk_size - overlap

    return chunks


# 글자(한글, 영어)가 몇 개인지 세기
def count_letters(text):
    return len(re.findall(r"[가-힣a-zA-Z]", text))


def make_chunks(pages):

    dataset_chunk = []
    removed_count = 0

    for doc in pages:
        for chunk in split_text(doc["text"]):

            # 글자가 너무 적은 조각은 버리기 (페이지 번호, 머리말, 깨진 글자 등)
            if count_letters(chunk) < config.MIN_LETTERS:
                removed_count += 1
                continue

            dataset_chunk.append({"text": chunk,
                                  "source": doc["source"],
                                  "path": doc["path"],
                                  "page": doc["page"],
                                  "pet": doc["pet"]})

    print("사용할 조각 수 :", len(dataset_chunk))
    print("버린 조각 수 :", removed_count)

    return dataset_chunk


# ------------------------------------------------------------------------------
# 4. 벡터 DB 만들고 저장 (원래 # 27, # 27 - 1, # 27 - 2)
# ------------------------------------------------------------------------------
def build_and_save_index(dataset_chunk):

    import faiss
    from sentence_transformers import SentenceTransformer

    embedding_model = SentenceTransformer(config.EMBEDDING_MODEL)

    # 조각에서 텍스트만 꺼내서 벡터로 바꾸기
    chunk_texts = [chunk["text"] for chunk in dataset_chunk]

    doc_embeddings = embedding_model.encode(chunk_texts,
                                            convert_to_numpy=True,
                                            normalize_embeddings=True,
                                            batch_size=32,
                                            show_progress_bar=True)

    # 벡터 검색 공간 만들고 등록
    vector_index = faiss.IndexFlatIP(doc_embeddings.shape[1])
    vector_index.add(doc_embeddings.astype("float32"))

    # 드라이브에 저장
    faiss.write_index(vector_index, config.VECTOR_PATH)
    pd.DataFrame(dataset_chunk).to_csv(config.CHUNK_PATH, index=False, encoding="utf-8-sig")

    print("벡터 DB 저장 :", config.VECTOR_PATH, "/ 벡터 수 :", vector_index.ntotal)
    print("조각 정보 저장 :", config.CHUNK_PATH)


# ------------------------------------------------------------------------------
# 5. 전처리 전후 비교표 (원래 # 26 - 4 ~ 26 - 5 - 1)
# ------------------------------------------------------------------------------
def count_chars(pages):
    return sum(len(p["text"]) for p in pages)


def make_report(file_paths_pdf, raw_pages, cleaned_pages, final_pages, duplicate_count, found_counts):

    final_files = len(set(p["path"] for p in final_pages))

    compare_table = pd.DataFrame({"항목": ["PDF 파일 수", "페이지 수", "전체 글자 수"],
                                  "전처리 전": [len(file_paths_pdf), len(raw_pages), count_chars(raw_pages)],
                                  "전처리 후": [final_files, len(final_pages), count_chars(final_pages)]})

    compare_table["변화"] = compare_table["전처리 후"] - compare_table["전처리 전"]

    work_table = pd.DataFrame({"정제 작업": ["깨진 기호·공백 정리 (줄어든 글자 수)",
                                         "중복 페이지 제거 (제거된 페이지 수)",
                                         "개인정보 가리기 (가린 개수)"],
                               "결과": [count_chars(raw_pages) - count_chars(cleaned_pages),
                                      duplicate_count,
                                      sum(found_counts.values())]})

    return compare_table, work_table


# 표를 이미지로 저장 (보고서용, 한글 글꼴 필요 : !apt-get install -y fonts-nanum -qq)
def save_table_image(table, title, save_file):

    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    font_path = "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"
    font_manager.fontManager.addfont(font_path)
    plt.rc("font", family="NanumGothic")

    fig, ax = plt.subplots(figsize=(10, 0.6 * (len(table) + 2)))
    ax.axis("off")
    ax.set_title(title, fontsize=14, pad=10)

    shown = ax.table(cellText=table.astype(str).values,
                     colLabels=table.columns,
                     loc="center",
                     cellLoc="center")

    shown.auto_set_font_size(False)
    shown.set_fontsize(11)
    shown.scale(1, 1.6)
    shown.auto_set_column_width(list(range(len(table.columns))))

    # 맨 윗줄(열 이름)은 회색으로
    for (row, col), cell in shown.get_celld().items():
        if row == 0:
            cell.set_facecolor("#E6E6E6")

    fig.savefig(save_file, dpi=200, bbox_inches="tight")
    plt.show()


# ------------------------------------------------------------------------------
# 전체 실행
# ------------------------------------------------------------------------------
def run(save_images=False):

    file_paths_pdf, raw_pages = read_pdfs()

    cleaned_pages = clean_pages(raw_pages)
    dedup_pages, duplicate_count = remove_duplicates(cleaned_pages)
    masked_pages, found_counts = mask_personal_info(dedup_pages)

    # 정제된 페이지 저장
    pd.DataFrame(masked_pages).to_csv(config.CLEAN_PATH, index=False, encoding="utf-8-sig")
    print("정제된 문서 저장 :", config.CLEAN_PATH)

    dataset_chunk = make_chunks(masked_pages)
    build_and_save_index(dataset_chunk)

    compare_table, work_table = make_report(file_paths_pdf, raw_pages, cleaned_pages,
                                            masked_pages, duplicate_count, found_counts)
    print(compare_table)
    print(work_table)

    if save_images:
        save_table_image(compare_table, "전처리 전후 비교", config.DATASET_FOLDER + "/전처리_전후_비교표.png")
        save_table_image(work_table, "정제 작업별 결과", config.DATASET_FOLDER + "/정제_작업_결과표.png")

    return compare_table, work_table
