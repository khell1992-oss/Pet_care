# ==============================================================================
# model_loader.py : LLM 모델과 토크나이저 불러오기 (원래 # 5, # 11, # 12, # 23)
# ------------------------------------------------------------------------------
# 불러온 모델은 이 파일 안의 변수(tokenizer, model, lora_model)에 저장됩니다.
# 다른 파일에서는 model_loader.get_model() 로 꺼내 씁니다.
# ==============================================================================

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig

import config


# 불러온 모델을 담아 둘 곳 (처음에는 비어 있음)
tokenizer = None
model = None        # 기본 모델
lora_model = None   # LoRA를 붙인 모델 (config.USE_LORA = True 일 때만)


# 기본 모델 불러오기
def load_base_model():

    global tokenizer, model

    # 이미 불러왔으면 다시 불러오지 않기 (두 번 불러오면 GPU 메모리가 부족해짐)
    if model is not None:
        print("이미 모델을 불러왔어요 :", config.MODEL_ID)
        return model

    # 토크나이저 : 글자를 모델이 읽는 숫자(토큰)로 바꿔 주는 도구
    tokenizer = AutoTokenizer.from_pretrained(config.MODEL_ID)

    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # 4비트 양자화 설정 : 모델을 작게 만들어 GPU 메모리 절약
    quant_config = BitsAndBytesConfig(load_in_4bit=True,                      # 4bit 양자화 사용
                                      bnb_4bit_quant_type="nf4",              # 양자화 방식
                                      bnb_4bit_compute_dtype=torch.float16,   # T4는 bfloat16 대신 float16
                                      bnb_4bit_use_double_quant=True)         # 이중 양자화로 메모리 추가 절약

    model = AutoModelForCausalLM.from_pretrained(config.MODEL_ID,
                                                 device_map="auto",               # 실행 장치 자동 배치
                                                 quantization_config=quant_config)
    model.eval()

    print("기본 모델 불러오기 완료 :", config.MODEL_ID)

    return model


# 저장해 둔 LoRA 불러오기 (학습 없이 바로 사용)
def load_lora(lora_path=None):

    global lora_model

    from peft import PeftModel

    if model is None:
        print("기본 모델을 먼저 불러와 주세요. (load_base_model)")
        return None

    if lora_path is None:
        lora_path = config.LORA_PATH

    # 원래 모델(model) 위에 LoRA를 덧붙이기
    lora_model = PeftModel.from_pretrained(model, lora_path)

    # 학습이 아니라 답변만 할 거라서 평가 모드로 바꾸기
    lora_model.eval()

    print("LoRA 불러오기 완료 :", lora_path)

    return lora_model


# config 설정에 맞춰 한 번에 불러오기
def load_model():

    load_base_model()

    if config.USE_LORA:
        load_lora()
    else:
        print("LoRA는 사용하지 않아요. (config.USE_LORA = False)")


# 답변에 쓸 모델 꺼내기 : LoRA가 있으면 LoRA, 없으면 기본 모델
def get_model():

    if lora_model is not None:
        return lora_model

    return model
