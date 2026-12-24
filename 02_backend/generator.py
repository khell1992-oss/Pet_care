# ==============================================================================
# generator.py : 모델에게 질문하고 답변 만들기 (원래 # 30, # 31, # 34)
# ------------------------------------------------------------------------------
#   - ask_llm()     : 참고자료 없이 모델에게 바로 질문 (동물 분류 등에 사용)
#   - ask_llm_rag() : 검색한 참고자료를 함께 주고 답변 (챗봇 답변)
# ※ model_loader.load_model() 과 vector_db.load_vector_db() 를 먼저 실행해야 합니다.
# ==============================================================================

import re
import urllib.parse
import torch

import config
import model_loader
from retriever import retrieve_context, retrieve_context_multi


# True로 바꾸면 모델에게 들어가는 프롬프트 전체를 출력 (디버깅용)
DEBUG = False

# 출처 목록이 시작되는 표시 (답변과 출처를 나눌 때 사용)
SOURCE_MARK = "\n\n**📚 참고 자료**"


# ------------------------------------------------------------------------------
# 1. 모델에게 질문하는 기본 함수
# ------------------------------------------------------------------------------
def generate(messages, max_new_tokens=None, model=None, **options):

    if model is None:
        model = model_loader.get_model()

    if max_new_tokens is None:
        max_new_tokens = config.MAX_NEW_TOKENS

    tokenizer = model_loader.tokenizer

    # 모델의 채팅 템플릿으로 대화를 한 줄의 글로 만들기
    text = tokenizer.apply_chat_template(messages,
                                         tokenize=False,
                                         add_generation_prompt=True)

    if DEBUG:
        print("\n========== 실제 LLM 입력 프롬프트 ==========")
        print(text)
        print("========== 프롬프트 출력 종료 ==========")

    # 모델 입력으로 변환
    inputs = tokenizer(text, return_tensors="pt").to(model.device)

    # 답변 생성
    with torch.no_grad():
        output = model.generate(**inputs,
                                max_new_tokens=max_new_tokens,
                                do_sample=False,
                                **options)

    # 새로 생성한 답변만 가져오기
    new_tokens = output[0][inputs["input_ids"].shape[1]:]

    return tokenizer.decode(new_tokens, skip_special_tokens=True).strip()


# 답변에 중국어(한자)나 일본어(히라가나·가타카나)가 섞였는지 확인
def has_foreign(text):
    return re.search(r"[\u4e00-\u9fff\u3040-\u30ff]", text) is not None


# 참고자료 없이 바로 질문 (원래 # 34)
def ask_llm(question, system=None, max_new_tokens=None, model=None):

    messages = []

    # system이 있을 때만 맨 앞에 넣기
    if system is not None:
        messages.append({"role": "system", "content": system})

    messages.append({"role": "user", "content": question})

    # 분류(응급 판단·동물 판단)는 LoRA 없이 기본 모델로 하기
    # LoRA는 질문-답변 형식으로 학습해서 "응급/일반" 같은 한 단어 분류를 잘 못함
    # with 블록 안에서만 LoRA가 꺼지고, 끝나면 다시 켜짐
    if model is None and model_loader.lora_model is not None:
        with model_loader.lora_model.disable_adapter():
            return generate(messages, max_new_tokens, model_loader.lora_model)

    return generate(messages, max_new_tokens, model)

# 이어지는 질문을 혼자서도 뜻이 통하는 질문으로 바꾸는 지시문
REWRITE_PROMPT = """너는 이어지는 질문을 혼자서도 뜻이 통하는 질문으로 바꾸는 도우미이다.
이전 질문의 주제를 현재 질문에 이어 붙여, 한 문장의 질문으로만 답한다.
설명이나 답변은 하지 않는다.

예)
이전 질문 : 강아지 목욕은 얼마나 자주 해?
현재 질문 : 고양이는?
바꾼 질문 : 고양이 목욕은 얼마나 자주 해?"""


# 이어지는 질문을 완전한 질문으로 바꾸기
# 예) "강아지의 적정 산책시간이 어떻게 돼?" + "고양이는 어떻게 돼?"
#     → "고양이의 적정 산책시간은 어떻게 돼?"
def rewrite_question(question, before_question):

    text = f"이전 질문 : {before_question}\n현재 질문 : {question}\n바꾼 질문 :"
    new_question = ask_llm(text, system=REWRITE_PROMPT, max_new_tokens=40)

    # 모델이 "바꾼 질문 :"까지 따라 쓴 경우 지우기
    new_question = new_question.replace("바꾼 질문 :", "").strip()

    # 바꾸기에 실패하면 (빈 답, 외국어) 두 질문을 그냥 이어 붙이기
    if new_question == "" or has_foreign(new_question):
        return before_question + " " + question

    print("바꾼 질문 :", new_question, flush=True)
    return new_question


# ------------------------------------------------------------------------------
# 2. 출처 표시 (원래 # 30)
# ------------------------------------------------------------------------------
# PDF 파일을 여는 링크 만들기 → API 서버의 /pdf 주소로 연결
def make_pdf_link(path, page):

    # 경로에 있는 한글, 띄어쓰기를 링크에 쓸 수 있는 글자로 바꾸기
    safe_path = urllib.parse.quote(str(path))

    # #page=3 을 붙이면 3쪽부터 열림
    return f"/pdf?path={safe_path}#page={page}"


# 출처를 보기 좋은 글로 바꾸기 (쪽 번호를 누르면 PDF가 열림)
def format_sources(sources):

    if not sources:
        return ""

    lines = [SOURCE_MARK]

    for source, info in sources.items():
        page_links = []

        for page in sorted(info["pages"]):
            link = make_pdf_link(info["path"], page)
            page_links.append(f"[{page}쪽]({link})")

        lines.append(f"- {source} (" + ", ".join(page_links) + ")")

    return "\n".join(lines)


# ------------------------------------------------------------------------------
# 3. 프롬프트
# ------------------------------------------------------------------------------
SYSTEM_PROMPT = """
너는 반려동물의 사육 및 건강 관리를 돕는 안내 챗봇이다.

[반려동물 정보 적용 원칙]
사용자가 입력한 반려동물 정보는 해당 사용자의 실제 반려동물 정보이다.
사용자가 제공한 이름, 나이, 품종, 성별, 체중 및 건강정보를 임의로 변경하거나 추측하지 않는다.
반려동물의 품종 정보는 사용자 반려동물을 식별하기 위한 참고 정보로 활용한다.
품종만을 근거로 특정 질병이나 건강 특성이 있다고 단정하지 않는다.
품종별 특징이나 취약 질환은 참고자료에 명확한 근거가 있는 경우에만 설명한다.
사용자 정보가 없는 항목은 임의로 만들어내지 않는다.

[참고자료 내 다른 동물 사례 처리 원칙]
참고자료에 등장하는 동물의 이름, 품종, 나이, 건강 상태는 사용자의 반려동물 정보가 아니다.
특정 품종의 사례를 다른 품종의 반려동물에게 그대로 적용하지 않는다.
특정 품종에만 해당하는 특징은 일반적인 관리 정보와 구분한다.
품종과 관계없이 적용할 수 있는 일반적인 관리 정보는 활용할 수 있다.
사용자의 반려동물에게 적용할 수 있는지 확인되지 않는 정보는 사실처럼 단정하지 않는다.

[대화 연속성 원칙]
이전 대화의 질문과 답변을 참고하여 현재 질문의 맥락을 파악한다.
현재 질문이 이전 질문의 추가 질문이라면 이전에 설명한 내용을 반복하지 않는다.
이전 답변에서 설명한 내용을 다시 요청하지 않았다면 동일한 설명을 반복하지 않는다.
현재 질문에서 새로운 조건이나 정보가 제시되면 해당 정보를 반영한다.
이전 대화의 정보와 현재 반려동물 정보가 충돌하면 현재 반려동물 정보를 우선한다.
이전 대화에서 언급된 다른 동물이나 품종을 현재 상담 대상과 혼동하지 않는다.

[답변 원칙]
제공된 참고 자료를 우선 활용한다.
사용자의 질문에서 핵심 주제와 요구하는 정보를 먼저 파악한다.
자료에 없는 내용을 사실처럼 만들어내지 않는다.
검색 된 문서 중 질문과 직접적으로 관련된 내용만 답변에 활용한다.
질문과 관련성이 낮은 문서는 답변에 포함하지 않는다.
자료에 없는 내용이라면 "제공된 자료에서 내용을 확인할 수 없습니다"라고만 답변한다.
질문에 먼저 답변한 다음, 필요한 경우에만 추가 설명을 제공한다.
참고 자료의 내용을 과장하거나 확대 해석 하지 않는다.
특정 상황이나 특정 동물에게 적용되는 정보를 모든 동물에게 동일하게 적용하지 않는다.
시간이나 횟수 등 구체적인 수치는 검색된 문서에 명확한 근거가 있을 때만 적용한다.
나이, 종, 체격, 건강 상태 등에 따라 관리 방법이 달라질 수 있음을 고려한다.
같은 설명을 반복하지 않는다.
질문과 관련이 없는 정보를 불필요하게 추가하지 않는다.
의약품의 안전성이 확인되지 않은 경우 "먹여도 괜찮습니다", "안전합니다" 등의 긍정적인 표현을 사용하지 않는다.
사람용 의약품이나 일반 시럽을 반려동물에게 임의로 투여하도록 권장하지 않는다.
안전성이 확인되지 않은 경우 첫 문장에서 해당 약품의 투여를 보류하도록 안내한 후 수의사에게 확인해야 한다고 안내한다.
특정 약품의 안전성이 확인되지 않았다면 안전하다고 단정하지 않는다.
약품의 성분과 함량, 동물의 체중 및 건강 상태를 확인하지 않은 상태에서 투여를 권장하지 않는다.
천연 성분, 한약, 생약, 허브 및 식물 추출물이라는 이유만으로 반려동물에게 안전하다고 판단하지 않는다.
"먹여도 괜찮습니다", "안전합니다" 등의 표현은 반려동물에 대한 안전성이 신뢰할 수 있는 근거로 확인된 경우에만 사용한다.
검색된 문서에 특정 약품의 동물 대상 안전성이 명확하게 확인되지 않는 경우, 투여 방법이나 투여량을 임의로 안내하지 않는다.
참고자료가 없는 동물에 대한 질문에는 "자료가 없습니다." 라는 문구를 출력한다.
답변은 핵심 위주로 3~5문장 이내로 간결하게 작성한다. 단, 의약품 안전 안내 문구는 문장 수에 포함하지 않는다.
답변은 반드시 자연스러운 한국어로 작성한다.
영어, 중국어, 일본어 등 외국어 문장을 답변에 사용하지 않는다.
전문 용어는 가능한 한 한국어로 풀어서 설명한다.
한국어로 번역하기 어려운 전문 용어는 필요한 경우에만 괄호 안에 원어를 함께 표기한다.
의미를 알 수 없는 단어, 깨진 문자열, 불필요한 기호를 출력하지 않는다.
참고 자료에 외국어가 포함되어 있더라도 답변은 한국어로 작성한다.
"""


# 동물 종류를 모델에게 알려줄 문장 만들기
def make_pet_line(pet_type):

    if isinstance(pet_type, list):
        pet_names = ", ".join(pet_type)
        return (f"[반려동물 종류]\n{pet_names}\n"
                "질문에 동물이 여러 종류이므로 동물별로 나누어 답변해줘. "
                "참고자료는 [강아지 관련 자료]처럼 동물별로 구분되어 있어.\n")

    if pet_type:
        return f"[반려동물 종류]\n{pet_type}\n"

    return ""


# 사용자가 입력한 반려동물 정보를 모델에게 알려줄 문장 만들기
def make_pet_info_line(pet_info):

    if not pet_info:
        return ""

    return (f"[반려동물 정보]\n"
            f"이름: {pet_info.get('name', '')}\n"
            f"나이: {pet_info.get('age', '')}\n"
            f"품종: {pet_info.get('breed', '')}\n"
            f"성별: {pet_info.get('gender', '')}\n"
            f"체중: {pet_info.get('weight', '')}\n"
            f"건강상태 및 특이사항: {pet_info.get('health', '')}\n"
            f"위 정보를 참고하여 답변해줘.\n")


# 이전 대화에서 출처 목록과 소요 시간을 잘라내기 (모델에게는 답변 본문만 보내기)
def clean_history(history):

    if not history:
        return []

    cleaned = []

    for item in history:
        content = str(item.get("content", ""))
        content = content.split(SOURCE_MARK)[0]
        content = content.split("\n\n---\n⏱️")[0]

        cleaned.append({"role": item["role"], "content": content})

    return cleaned


# ------------------------------------------------------------------------------
# 4. RAG 답변 (원래 # 31)
# ------------------------------------------------------------------------------
def ask_llm_rag(question, history=None, pet_type=None, pet_info=None, model=None):

    # pet_type은 "강아지" 같은 글자 하나이거나, ["강아지", "고양이"] 같은 리스트
    # 리스트인데 동물이 1개뿐이면 글자 하나로 바꾸기
    if isinstance(pet_type, list) and len(pet_type) == 1:
        pet_type = pet_type[0]

    # 이전 대화 정리 (검색에도 써야 해서 검색보다 위로 올림)
    history = clean_history(history)

    # 최근 대화만 남기기 (대화가 길어지면 느려지고 답변이 흐려짐)
    # 질문 1개 + 답변 1개 = 2개 라서 MAX_HISTORY에 2를 곱함
    max_count = config.MAX_HISTORY * 2

    if max_count > 0:
        history = history[-max_count:]  # 리스트의 뒤에서부터 max_count개만
    else:
        history = []

    # 검색과 답변에 쓸 질문 만들기
    # "고양이는 어떻게 돼?"처럼 짧게 이어지는 질문(15자 미만)은 완전한 질문으로 바꾸기
    search_question = question
    before_question = ""

    if len(question) < 15:
        # 이전 대화를 뒤에서부터 보면서 가장 최근 사용자 질문 찾기
        for message in reversed(history):
            if message["role"] == "user":
                before_question = message["content"]
                break

    if before_question:
        search_question = rewrite_question(question, before_question)

    # 1) 자료 검색 : 동물이 둘 이상이면 동물마다 따로 검색해서 합치기
    if isinstance(pet_type, list):
        context, sources = retrieve_context_multi(search_question, pet_type, pet_info=pet_info)
    else:
        context, sources = retrieve_context(search_question, pet_type, pet_info=pet_info)

    # 참고할 자료가 하나도 없을 때 (검색 결과가 비어 있으면 context가 "")
    no_source_rule = ""

    if context == "":

        # 1번 방식 : 모델에게 묻지 않고 정해진 문구로 바로 끝내기
        if config.NO_SOURCE_MODE == "stop":
            print("[확인] 참고 자료 없음 → 정해진 문구로 답변", flush=True)
            return config.NO_SOURCE_ANSWER

        # 2번 방식 : 모델이 답하되, 조심해서 짧게 답하도록 지시 추가
        print("[확인] 참고 자료 없음 → 모델이 일반 지식으로 답변", flush=True)
        no_source_rule = ("\n참고 자료가 없으므로, 일반적으로 알려진 내용만 3문장 이내로 답해줘. "
                          "확실하지 않은 숫자(시간, 횟수, 양)는 쓰지 마.")

    print("========== 확인용 ==========")
    print("질문 :", question)
    print("검색 문장 :", search_question)
    print("동물 :", pet_type)
    print("이전 대화 수 :", len(history))
    print("찾은 출처 :", list(sources.keys()))

    # 2) 모델에게 보낼 대화 만들기
    user_content = (f"[참고자료]\n{context}\n\n"
                    f"{make_pet_line(pet_type)}\n"
                    f"{make_pet_info_line(pet_info)}\n"
                    f"[사용자 질문]\n{search_question}\n\n"
                    "참고 자료를 활용하여 질문에 답변해줘."
                    f"{no_source_rule}")

    # 순서 : 시스템 지시문 → 이전 대화 → 현재 질문
    messages = ([{"role": "system", "content": SYSTEM_PROMPT}]
                + history
                + [{"role": "user", "content": user_content}])

    # 3) 답변 생성
    # repetition_penalty는 참고자료의 한국어 글자에도 벌점을 줘서
    # 중국어로 바뀌는 원인이 됨 → 삭제
    answer = generate(messages, model=model)

    # 그래도 중국어·일본어가 섞이면 그 문장만 빼기 (LoRA 사용 여부와 상관없이 동작)
    if has_foreign(answer):
        print("[확인] 외국어가 섞인 문장을 뺐어요", flush=True)

        good_lines = []

        for line in answer.split("\n"):
            # 한 줄을 문장 단위로 나누기 (마침표·물음표·느낌표, 중국어 마침표 "。" 기준)
            sentences = re.split(r"(?<=[.!?。！？])", line)

            good_sentences = []
            for sentence in sentences:
                if not has_foreign(sentence):
                    good_sentences.append(sentence)

            good_lines.append("".join(good_sentences).strip())

        answer = "\n".join(good_lines).strip()

    # 2번 방식으로 자료 없이 답한 경우 : 맨 앞에 안내 문구 붙이기
    if context == "":
        answer = config.NO_SOURCE_NOTICE + "\n\n" + answer

    # 물결표 오류 방지
    answer = answer.replace("\\~", "~")
    answer = answer.replace("~~", "~")

    # 병원 권장 문구 : 모델이 스스로 쓴 것은 지우고 (중복 방지)
    answer = answer.replace(config.HOSPITAL_TEXT, "").strip()

    # 질문에 건강 관련 단어가 있을 때만 코드에서 붙이기
    for word in config.HEALTH_WORDS:
        if word in question:
            answer = answer + "\n\n" + config.HOSPITAL_TEXT
            break   # 한 번만 붙이고 멈추기

    # 4) 자료에서 못 찾았다는 답변이면 출처를 붙이지 않음
    no_source_words = ["확인할 수 없습니다.", "강아지와 고양이에 대한 질문을 해주세요"]

    for word in no_source_words:
        if word in answer:
            return answer

    return answer + format_sources(sources)
