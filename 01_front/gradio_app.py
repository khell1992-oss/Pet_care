# ==============================================================================
# gradio_app.py : 예전 Gradio 챗봇 화면 (원래 # 33, # 37, # 38) - 보관용
# ------------------------------------------------------------------------------
# 지금 사용하는 화면은 app.py(Streamlit)입니다.
# 이 파일은 Colab에서 백엔드(모델, 벡터 DB, API 서버)를 모두 켠 뒤 실행해야 합니다.
# ※ 출처 링크는 API 서버의 /pdf 주소로 바꿔서 보여줘요.
#   (브라우저에서 API_URL 주소에 접속할 수 있을 때만 PDF가 열려요)
#
# 261215 수정 : 응급 감지 에이전트 적용에 맞춰 chatbot 순서 변경
#   - 예전 : 화면에서 동물을 먼저 판별 → 모르면 바로 되묻기 → API 호출
#   - 지금 : 질문을 바로 API로 보냄 → API(에이전트)가 응급을 가장 먼저 확인
#            → API가 need_pet을 돌려줄 때만 되묻기
#     (예전 방식은 "잇몸이 하얘졌어요" 같은 응급 질문도 동물을 몰라서 되묻기에서 멈췄음)
#
# 사용법 (노트북 셀) :
#     !pip install -q gradio
#     import sys; sys.path.insert(0, FRONT_FOLDER)
#     import gradio_app
#     gradio_app.launch()
# ==============================================================================

import time

import gradio as gr
import requests

import config
from classifier import llm_pet_type


API_URL = f"http://127.0.0.1:{config.API_PORT}"

# 모를 때 사용자에게 보여줄 질문
ASK_TEXT = "어떤 동물에 대한 질문을 하고싶은가요? 사이드바에 있는 동물의 명칭을 입력해 주세요."

# 되물었는데도 엉뚱하게 답했을 때 보여줄 문장
RETRY_TEXT = "잘못된 답변입니다. '강아지' 또는 '고양이' 또는 '관상어'로만 답해 주세요."

# 되묻기 전에 받은 원래 질문과, 그 질문이 대화에서 몇 번째 자리였는지 저장해 둘 곳
waiting_question = ""
waiting_count = 0


# ------------------------------------------------------------------------------
# 1. 챗봇 함수 (원래 # 37)
# ------------------------------------------------------------------------------

# 이전 대화를 글자만 남겨서 정리 (출처·소요 시간은 서버에서 잘라냄)
def clean_history(old_history):

    chat_history = []

    for item in old_history:
        content = item["content"]

        if isinstance(content, list):
            content = "".join(part["text"] for part in content if part.get("type") == "text")

        chat_history.append({"role": item["role"], "content": content})

    return chat_history


# API에 질문 보내고 결과(딕셔너리) 받기
def ask_api(question, chat_history, before_pets, pets):

    response = requests.post(API_URL + "/chat",
                             json={"question": question,
                                   "history": chat_history,
                                   "before_pets": before_pets,
                                   "pets": pets},
                             timeout=120)

    # 서버 오류면 오류 내용을 담아서 돌려주기
    if response.status_code != 200:
        return {"status": "error",
                "message": f"서버 오류가 발생했습니다. 상태 코드: {response.status_code}"}

    return response.json()


def chatbot(message, history, before_pets):

    global waiting_question, waiting_count

    start_time = time.time()

    # 1) 방금 전에 내가 되물었는지 확인
    asked_before = False

    if len(history) > 0:
        last_text = str(history[-1]["content"])

        if ASK_TEXT in last_text or RETRY_TEXT in last_text:
            asked_before = True

    # 2) 되물은 뒤의 대답이면 : 대답에서 동물을 꺼내서, 원래 질문과 함께 보내기
    if asked_before:

        pet_type = llm_pet_type(message)

        # 대답에서도 동물을 모르겠으면 다시 안내
        if pet_type == ["모름"]:
            return RETRY_TEXT

        result = ask_api(waiting_question,
                         clean_history(history[:waiting_count]),
                         before_pets,
                         pet_type)

    # 3) 새 질문이면 : 동물 판별 없이 바로 API로 보내기
    #    (API 안의 에이전트가 응급 판단 → 동물 판단 → 답변 순서로 처리)
    else:
        result = ask_api(message,
                         clean_history(history),
                         before_pets,
                         [])

    # 4) API 결과에 따라 보여줄 글 정하기
    status = result["status"]

    # 동물을 모르겠다고 하면 되묻기 : 원래 질문과 자리를 저장해 두기
    if status == "need_pet":
        waiting_question = message
        waiting_count = len(history)
        return ASK_TEXT

    # 서버 오류
    if status == "error":
        return result["message"]

    # 응급(emergency)이면 병원 안내 문구, 일반(ok)이면 답변이 answer_markdown에 들어 있음
    # 출처 링크(/pdf?...)를 API 서버 주소로 바꿔서 누를 수 있게 하기
    answer = result["answer_markdown"].replace("](/pdf?", f"]({API_URL}/pdf?")

    elapsed_time = time.time() - start_time

    return f"{answer}\n\n---\n⏱️ 생성 소요 시간: {elapsed_time:.2f}초"


# ------------------------------------------------------------------------------
# 2. 화면 꾸미기 (원래 # 33)
# ------------------------------------------------------------------------------
CUSTOM_CSS = """
.gradio-container { background-color: #FFFFFF !important; color: #171717 !important; font-family: sans-serif; }
#main-container { max-width: 950px; margin: auto; }
.gradio-container h1, .gradio-container h2, .gradio-container h3,
.gradio-container p, .gradio-container label { color: #171717 !important; }
#chatbot { background-color: #FFFFFF !important; color: #171717 !important;
           border: 1px solid #D4D4D4 !important; border-radius: 12px !important; }
#chatbot .message { background-color: #F2F2F2 !important; color: #171717 !important;
                    border-radius: 16px !important; border: none !important; }
#chatbot .message p, #chatbot .message span { color: #171717 !important; }
button.primary { background-color: #171717 !important; color: #FFFFFF !important;
                 border: 1px solid #171717 !important; border-radius: 12px !important; }
footer { display: none !important; }

#animal-sidebar { padding: 18px; background-color: #F7F7F7; border-radius: 12px; }
#animal-sidebar button { min-height: 55px; border-radius: 10px !important;
                         font-weight: 600 !important; transition: all 0.2s ease; }
#animal-sidebar h3 { font-size: 25px !important; }
#animal-sidebar button:disabled { opacity: 1 !important; cursor: default !important; }
#animal-sidebar button.primary, #animal-sidebar button.primary:disabled {
    background-color: #171717 !important; color: #FFFFFF !important; border: 1px solid #171717 !important; }
#animal-sidebar button.secondary, #animal-sidebar button.secondary:disabled {
    background-color: #FFFFFF !important; color: #171717 !important; border: 1px solid #D4D4D4 !important; }
"""


# ------------------------------------------------------------------------------
# 3. 사이드바 함수 (원래 # 38)
# ------------------------------------------------------------------------------
ICONS = {"강아지": "🐶", "고양이": "🐱", "관상어": "🐠"}


# 동물 리스트에 맞는 사이드바 글과 버튼 모양 만들기
def change_pet(pet_list):

    pet_text = "## 현재 선택한 동물\n"

    for pet in pet_list:
        pet_text += ICONS.get(pet, "") + " " + pet + "\n\n"

    def style(pet):
        return gr.update(variant="primary" if pet in pet_list else "secondary")

    return pet_text, style("강아지"), style("고양이"), style("관상어")


# 입력칸의 글을 기억해 두기 (보낸 뒤 입력칸이 비워져도 지우지 않기)
def remember_text(text, saved_text):

    if isinstance(text, dict):
        text = text.get("text", "")

    if text is None or text.strip() == "":
        return saved_text

    return text


# 질문이 들어오면 답변보다 먼저 동물을 판별해서 사이드바 바꾸기
def update_sidebar(typed, pets):

    no_change = (gr.update(), gr.update(), gr.update(), gr.update())

    if typed.strip() != "":

        pet_type = llm_pet_type(typed, pets)

        if pet_type == ["모름"]:
            return no_change + (pets, "")

        return change_pet(pet_type) + (pet_type, "")

    if len(pets) == 0:
        return no_change + (pets, typed)

    return change_pet(pets) + (pets, typed)


# 새로운 채팅 : 모두 처음 상태로
def new_chat():

    return ([],
            "## 현재 선택한 동물\n",
            gr.update(variant="secondary"),
            gr.update(variant="secondary"),
            gr.update(variant="secondary"),
            [],
            "")


# ------------------------------------------------------------------------------
# 4. 화면 만들고 실행
# ------------------------------------------------------------------------------
def launch(port=7860):

    with gr.Blocks() as demo:

        # 접속한 사람마다 따로 저장되는 공간
        pets_state = gr.State([])   # 인식된 동물 리스트
        text_state = gr.State("")   # 마지막으로 입력한 글

        with gr.Column():

            gr.Markdown("# 반려돌봄단\n강아지와 고양이에 대한 질문을 입력해 주세요.")

            new_chat_btn = gr.Button("+ 새로운 채팅", variant="secondary", size="sm")

            with gr.Row(equal_height=True):

                # 왼쪽 - 동물 표시 (눌러도 반응 없는 버튼)
                with gr.Column(scale=1, min_width=180, elem_id="animal-sidebar"):
                    selected_pet_text = gr.Markdown("## 현재 선택한 동물\n")
                    gr.Markdown("## 동물 종류")
                    dog_btn = gr.Button("🐶 강아지", variant="secondary", interactive=False)
                    cat_btn = gr.Button("🐱 고양이", variant="secondary", interactive=False)
                    fish_btn = gr.Button("🐠 관상어", variant="secondary", interactive=False)

                # 오른쪽 - 채팅
                with gr.Column(scale=4):
                    chat_ui = gr.ChatInterface(fn=chatbot, additional_inputs=[pets_state])

        sidebar_outputs = [selected_pet_text, dog_btn, cat_btn, fish_btn, pets_state, text_state]

        chat_ui.textbox.change(fn=remember_text,
                               inputs=[chat_ui.textbox, text_state],
                               outputs=text_state,
                               show_progress="hidden")

        chat_ui.chatbot.change(fn=update_sidebar,
                               inputs=[text_state, pets_state],
                               outputs=sidebar_outputs,
                               show_progress="hidden")

        new_chat_btn.click(fn=new_chat,
                           inputs=None,
                           outputs=[chat_ui.chatbot_value] + sidebar_outputs)

    demo.launch(share=False,
                server_port=port,
                css=CUSTOM_CSS,
                theme=gr.themes.Base(),
                allowed_paths=[config.PDF_FOLDER])

    return demo
