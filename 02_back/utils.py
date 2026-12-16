# ==============================================================================
# utils.py : 여러 곳에서 쓰는 작은 도구 모음
#   - ding()      : 셀 실행이 끝나면 알림음 (Colab 전용)
#   - check_gpu() : GPU 종류와 메모리 확인
# ==============================================================================

import time
import numpy as np


# 셀 실행이 끝났을 때 "띵-" 소리 내기 (원래 # 1)
def ding(do_sleep=True):

    # Colab(주피터) 화면에서만 소리를 낼 수 있어서, 안 되는 환경이면 그냥 넘어감
    try:
        from IPython.display import Audio, display
    except ImportError:
        return

    sr = 22050

    notes = [(440, 0.18),
             (550, 0.18),
             (880, 0.25)]

    sounds = []

    for freq, duration in notes:
        t = np.linspace(0, duration, int(sr * duration), False)

        envelope = np.ones_like(t)
        fade = int(sr * 0.02)

        envelope[:fade] = np.linspace(0, 1, fade)
        envelope[-fade:] = np.linspace(1, 0, fade)

        tone = np.sin(2 * np.pi * freq * t) * envelope
        sounds.append(tone)

        sounds.append(np.zeros(int(sr * 0.05)))

    sound = np.concatenate(sounds)

    display(Audio(sound, rate=sr, autoplay=True))

    if do_sleep:
        time.sleep(3)


# GPU 정보 확인 (원래 # 4 앞부분 GPU 확인 셀)
def check_gpu():

    import torch

    print("CUDA 사용 가능 :", torch.cuda.is_available())

    if not torch.cuda.is_available():
        print("GPU 런타임을 선택해 주세요. (런타임 → 런타임 유형 변경 → GPU)")
        return

    gpu = torch.cuda.get_device_name(0)
    total = torch.cuda.get_device_properties(0).total_memory   # 전체 메모리
    reserved = torch.cuda.memory_reserved(0)                     # 사용 중(예약된) 메모리

    print(f"GPU : {gpu}")
    print(f"전체 메모리 : {total / 1024**3:.2f} GB")
    print(f"남은 메모리 : {(total - reserved) / 1024**3:.2f} GB")
