# 모를 때 사용자에게 보여줄 질문
ASK_TEXT = "어떤 동물에 대한 질문을 하고싶은가요? 사이드바에 있는 동물의 명칭을 입력해 주세요."

# 되물었는데도 엉뚱하게 답했을 때 보여줄 문장
RETRY_TEXT = "잘못된 답변입니다. '강아지' 또는 '고양이' 또는 '관상어'로만 답해 주세요."

# 되묻기 전에 받은 원래 질문을 잠시 저장해 둘 곳
waiting_question = ""

# 원래 질문이 대화에서 몇 번째 자리에 있었는지 저장해 둘 곳
waiting_count = 0


# before_pets : 이 사람의 직전에 인식된 동물 리스트 (# 38의 pets_state에서 넘어옴) - 261125 수정
def chatbot(message, history, before_pets):

    global waiting_question, waiting_count

    # 1) 방금 전에 내가 되물었는지 확인
    asked_before = False

    if len(history) > 0:
        last_text = str(history[-1]["content"])

        if ASK_TEXT in last_text or RETRY_TEXT in last_text:
            asked_before = True

    # 2) 이번에 보낸 글에서 동물 판별 (# 36.5) - 261125 수정
    # 결과는 ["강아지"], ["강아지", "고양이"], ["모름"] 같은 리스트
    # 동물 이름이 없는 질문이면 직전 동물(before_pets)을 그대로 사용
    pet_type = llm_pet_type(message, before_pets)

    # 3) 모르겠으면 되묻기
    if pet_type == ["모름"]:

        # 이미 한 번 되물었는데 또 모르겠으면 다시 안내
        if asked_before:
            return RETRY_TEXT

        # 처음 되묻는 거라면, 원래 질문과 자리를 저장해 두기
        waiting_question = message
        waiting_count = len(history)

        return ASK_TEXT

    # 4) 답변할 질문과 이전 대화 정하기
    if asked_before:
        question = waiting_question
        old_history = history[:waiting_count]
    else:
        question = message
        old_history = history

    # 5) 이전 대화를 모델이 읽을 수 있는 형태로 정리
    chat_history = []

    for item in old_history:
        content = item["content"]

        # 글자가 아니라 목록 형태로 오면 글자만 꺼내기
        if isinstance(content, list):
            text = ""
            for part in content:
                if part.get("type") == "text":
                    text = text + part["text"]
            content = text

        # 출처 목록과 소요 시간은 모델에게 보낼 필요가 없으니 먼저 잘라내기 - 261125 수정
        content = content.split("\n\n**📚 참고 자료**")[0]
        content = content.split("\n\n---\n⏱️")[0]

        # 자른 뒤에 담기
        chat_history.append({"role": item["role"],
                             "content": content})

    # 6) 답변 만들기
    start_time = time.time()

    # answer = ask_llm_rag(lora_model,
    #                      question,
    #                      history=chat_history,
    #                      pet_type=pet_type)

    response = requests.post("http://127.0.0.1:8000/chat",
                             json={"question": question,
                                   "history": chat_history,
                                   "pets": pet_type},
                             timeout=120)
    print("API 호출 :", response.request.method, response.url, "→", response.status_code)

    answer = response.json()["answer_markdown"]

    elapsed_time = time.time() - start_time

    return f"{answer}\n\n---\n⏱️ 생성 소요 시간: {elapsed_time:.2f}초"