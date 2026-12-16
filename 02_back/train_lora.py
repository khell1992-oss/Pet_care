# ==============================================================================
# train_lora.py : LoRA 파인튜닝 (원래 # 8 ~ # 10, # 13 ~ # 22)
# ------------------------------------------------------------------------------
# ※ 재학습이 필요할 때만 실행하세요. 챗봇 실행에는 필요 없습니다.
# ※ 학습한 모델 크기(config.MODEL_ID)와 나중에 불러올 모델 크기가 같아야 합니다.
#
# 사용법 (노트북 셀) :
#     !pip install -q datasets peft
#     import model_loader, train_lora
#     model_loader.load_base_model()
#     train_lora.run(save_path="/content/drive/MyDrive/dog_chatbot_lora_7b")
# ==============================================================================

import torch
import pandas as pd

import config
import model_loader


MAX_LENGTH = 1024   # 최대 토큰 길이

LLM_LR = 2e-4       # 학습률
LLM_EPOCHS = 2      # 전체 데이터를 몇 번 반복해서 학습할지
LLM_BATCH_SIZE = 1  # 한 번에 학습할 데이터 개수


# 데이터 불러와서 학습용 / 검증용 / 평가용으로 나누기 (원래 # 8 ~ # 10)
def load_dataset():

    from datasets import Dataset

    df = pd.read_csv(config.TRAIN_CSV_PATH, encoding="cp949")
    dataset = Dataset.from_pandas(df)

    # 1차 분리 : train 80% / 나머지 20%
    split1 = dataset.train_test_split(test_size=0.2, seed=42)

    # 2차 분리 : 나머지를 validation 10% / test 10%
    split2 = split1["test"].train_test_split(test_size=0.5, seed=42)

    train_data = split1["train"]
    valid_data = split2["train"]
    test_data = split2["test"]

    print("전체 :", len(dataset), "/ 훈련용 :", len(train_data),
          "/ 검증용 :", len(valid_data), "/ 평가용 :", len(test_data))

    return train_data, valid_data, test_data


# 질문과 답변을 모델이 보는 형식(토큰)으로 바꾸기 (원래 # 15)
def make_features(example):

    tokenizer = model_loader.tokenizer

    messages = [{"role": "user", "content": example["question"]},
                {"role": "assistant", "content": example["response"]}]

    text = tokenizer.apply_chat_template(messages,
                                         tokenize=False,
                                         add_generation_prompt=False)

    encoded = tokenizer(text, truncation=True, max_length=MAX_LENGTH)

    # 정답 데이터 = 입력 그대로 (다음 토큰 맞히기)
    encoded["labels"] = encoded["input_ids"].copy()

    return encoded


def run(save_path, output_dir="/content/drive/MyDrive/dog_chatbot_lora"):

    from transformers import TrainingArguments, Trainer, DataCollatorForSeq2Seq
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

    if model_loader.model is None:
        print("기본 모델을 먼저 불러와 주세요. (model_loader.load_base_model)")
        return

    tokenizer = model_loader.tokenizer

    # 1) 데이터 준비 (원래 # 16)
    train_data, valid_data, test_data = load_dataset()

    llm_train_ds = train_data.map(make_features, remove_columns=train_data.column_names)
    llm_valid_ds = valid_data.map(make_features, remove_columns=valid_data.column_names)

    # 2) LoRA 준비 (원래 # 13, # 14)
    lora_base = prepare_model_for_kbit_training(model_loader.model)

    lora_config = LoraConfig(r=8,                     # LoRA 랭크
                             lora_alpha=16,           # 학습 결과에 곱하는 스케일 값
                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
                             lora_dropout=0.05,       # 과적합 줄이기
                             task_type="CAUSAL_LM")   # 다음 토큰 예측 작업

    lora_model = get_peft_model(lora_base, lora_config)
    lora_model.print_trainable_parameters()

    # 3) 학습 설정 (원래 # 18, # 19)
    args = TrainingArguments(output_dir=output_dir,
                             learning_rate=LLM_LR,
                             num_train_epochs=LLM_EPOCHS,
                             per_device_train_batch_size=LLM_BATCH_SIZE,
                             per_device_eval_batch_size=1,
                             gradient_accumulation_steps=4,    # 4번 모아서 한 번 업데이트
                             gradient_checkpointing=True,      # 메모리 절약
                             gradient_checkpointing_kwargs={"use_reentrant": False},
                             logging_steps=10,
                             eval_strategy="epoch",
                             save_strategy="epoch",
                             report_to="none",
                             fp16=torch.cuda.is_available(),
                             seed=42)

    # 4) 학습 (원래 # 20, # 21)
    trainer = Trainer(model=lora_model,
                      args=args,
                      train_dataset=llm_train_ds,
                      eval_dataset=llm_valid_ds,
                      data_collator=DataCollatorForSeq2Seq(tokenizer, padding=True))

    trainer.train()

    # 5) 저장 (원래 # 22)
    lora_model.save_pretrained(save_path)
    tokenizer.save_pretrained(save_path)

    print("저장 완료 :", save_path)
    print("→ 05_config/config.py 의 LORA_PATH를 이 경로로 바꾸고 USE_LORA = True 로 설정하세요.")
