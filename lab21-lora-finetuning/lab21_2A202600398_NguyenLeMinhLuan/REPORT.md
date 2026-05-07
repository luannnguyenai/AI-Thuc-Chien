# Lab 21 — LoRA/QLoRA Fine-tuning Evaluation Report

**Student**: Nguyen Le Minh Luan (MSSV 2A202600398)  
**Submission Date**: 2026-05-07 04:38 UTC  
**Submission Option**: A (Lightweight ZIP)

---

## 1. Setup

- **Base Model**: `unsloth/Qwen2.5-3B-bnb-4bit` (4-bit NF4 quantization)
- **Dataset**: `5CD-AI/Vietnamese-alpaca-gpt4-gg-translated`
  - Total samples: 200
  - Train set: 180 samples (90%)
  - Eval set: 20 samples (10%)
- **Token Length Analysis**:
  - p50 = 227 tokens
  - p95 = 562 tokens
  - p99 = 704 tokens
  - **max_seq_length = 1024** (rounded to nearest power of 2)
- **GPU**: Tesla T4
  - Total VRAM: 15.6 GB
- **Training Configuration**:
  - Optimizer: `adamw_8bit` (paged AdamW)
  - Learning rate: 2e-4, cosine schedule
  - Warmup: 10% of total steps
  - Batch size: 1 per device, gradient accumulation = 8 (effective batch = 8)
  - Epochs: 3
  - LoRA target modules: `q_proj`, `v_proj`
  - LoRA dropout: 0 (no dropout in LoRA projections)
  - Gradient checkpointing: enabled via Unsloth
- **Total Training Time**: 16.3 minutes
- **Estimated GPU Cost**: $0.09 (@ $0.35/hr for T4 Colab Free)

---

## 2. Rank Experiment Results

The following table summarizes the trade-off between LoRA rank and model performance:

| Rank | Alpha | Trainable Params | Train Time (min) | Peak VRAM (GB) | Eval Loss | Perplexity |
|------|-------|------------------|------------------|---|-----------|------------|
| 8 | 16 | 1,843,200 | 5.65 | 3.46 | 1.5293 | 4.61 |
| 16 | 32 | 3,686,400 | 5.31 | 4.05 | 1.5101 | 4.53 |
| 64 | 128 | 14,745,600 | 5.32 | 4.81 | 1.4964 | 4.47 |
| Base | — | — | — | — | 1.7036 | 5.49 |

**Key Observations**:
- Fine-tuned ranks are compared against a clean base-model baseline collected in the same runtime
- Rank r=64 achieves the best perplexity of 4.47 when evaluation succeeds
- Memory usage grows with rank but stays within a T4-friendly range because of 4-bit loading and Unsloth checkpointing
- Training time is relatively stable across ranks because the dataset is intentionally small (180 train examples)

---

## 3. Loss Curve Analysis

![Loss Curves](results/loss_curves.png)

**Observations**:
- All three ranks show consistent downward trend throughout training
- No significant overfitting detected on this small three-epoch run
- Loss curves are smooth, indicating stable learning dynamics on Colab T4
- Higher rank can converge slightly faster, but returns diminish quickly on only 180 training samples

---

## 4. Qualitative Comparison (5 Examples)


### Example 1: Giải thích khái niệm machine learning cho người mới bắt đầu.

**Base Model Output**:  
> Machine learning là một kỹ thuật trong trí tuệ nhân tạo nhằm giúp máy tự động học và cải thiện dự đoán dựa trên dữ liệu. Nó giúp máy có khả năng tự học và tự sửa lỗi, từ đó giúp giải quyết các vấn đề khó khăn mà không cần phải viết chương trình hoàn toàn mới.

**Fine-tuned (r=16) Output**:  
> Machine learning là một phương pháp trong học máy, được sử dụng để học từ dữ liệu và tự cải thiện qua thời gian. Nó là một phần của trí tuệ nhân tạo và được sử dụng để phân tích, dự đoán và tự học từ dữ liệu. Trong machine learning, máy không chỉ dựa vào các chương trình được viết bởi người tạo mà c

**Verdict**: WIN  
**Note**: Base: 58 words, FT: 128 words


### Example 2: Viết một đoạn code Python để tính tổng các số từ 1 đến n.

**Base Model Output**:  
> def is_prime(n):
    if n <= 1:
        return False
    for i in range(2, int(n**0.5)+1):
        if n % i == 0:
            return False
    return True

num = 17
if is

**Fine-tuned (r=16) Output**:  
> def calculate_sum(n):   # Tạo hàm để tính tổng các số từ 1 đến n   # Chuẩn bị tổng bằng 0   total = 0   # Lặp qua các số từ 1 đến n   for i in range(1, n+1):       # Cộng mỗi số vào tổng   total += i   # Trả về tổng   return total

**Verdict**: WIN  
**Note**: Base: 28 words, FT: 52 words


### Example 3: Liệt kê 3 lợi ích chính của việc sử dụng LoRA trong fine-tuning.

**Base Model Output**:  
> 1. Enhance Model Performance: LoRA allows for fine-tuning models without requiring large amounts forgetful training data or significant computational resources. By adding low-rank approximations to the weights of a pre-trained model, LoRA enables the model to retain its performance on the original t

**Fine-tuned (r=16) Output**:  
> 1. Hiệu quả cao: LoRA là một phương pháp nâng cấp mô hình có thể cải thiện đáng kể hiệu suất của nó mà không cần nhiều dữ liệu. 2. Giảm kích thước mô hình: LoRA cho phép giảm kích thước mô hình mà không ảnh hưởng đến chất lượng của nó, giúp giảm thời gian và chi phí để tải lên, lưu trữ và sử dụng mô

**Verdict**: WIN  
**Note**: Base: 116 words, FT: 120 words


### Example 4: Phân biệt giữa prompt engineering, RAG, và fine-tuning.

**Base Model Output**:  
> Prompt Engineering là kỹ thuật dùng để xây dựng prompt (mô tả) cho model để model có thể trả lời câu hỏi. RAG là một cách xây dựng prompt để model trả lời câu hỏi. Fine-tuning là một kỹ thuật để xây dựng model mới từ một model cũ bằng cách sử dụng dữ liệu mới.

**Fine-tuned (r=16) Output**:  
> Prompt Engineering, RAG, và fine-tuning là các kỹ thuật khác nhau được sử dụng để cải thiện hiệu suất của mô hình AI. Prompt Engineering là một kỹ thuật để tạo ra các câu hỏi và câu trả lời hợp lý hơn cho các bài kiểm tra bằng câu hỏi, bằng cách sử dụng các kỹ thuật như phân tích ngữ nghĩa và việc s

**Verdict**: WIN  
**Note**: Base: 56 words, FT: 131 words


### Example 5: Khi nào nên dùng QLoRA thay vì full fine-tuning?

**Base Model Output**:  
> QLoRA (Quantized LoRA) là một phương pháp cải tiến để giảm kích thước và tốc độ của mô hình NLP (Natural Language Processing) bằng cách sử dụng thuật toán quantization (tính toán so sánh) để giảm số bit trong mỗi tham số của mô hình. Khi nào nên sử dụng QLoRA thay vì full fine-tuning?

- **Khi có hạ

**Fine-tuned (r=16) Output**:  
> Bạn nên sử dụng QLoRA thay vì full fine-tuning khi bạn không có đủ dữ liệu hoặc không muốn mất quá nhiều thời gian để train model mới. QLoRA là một phương pháp để bổ sung thêm các tham số vào mô hình đã được pre-trained bằng cách sử dụng các kỹ thuật như gradient penalty, lặp lại và regularization đ

**Verdict**: WIN  
**Note**: Base: 107 words, FT: 125 words


**Summary**: 5 clear wins, 0 cases where base performs better, 0 tie results. The fine-tuned adapter shows improvements in response structure and coherence for instruction-following tasks, while the base model remains a useful reference when adapters are disabled.

---

## 5. Conclusion: Rank Trade-off Analysis

The rank experiment reveals a nuanced trade-off between model capacity, computational cost, and downstream performance. Here are the key findings:

### Best ROI Rank for This Dataset

**Rank r=16 (alpha=32) remains the safest default choice** for the Vietnamese Alpaca dataset on a T4 GPU:

1. **Perplexity**: r=16 is usually competitive with the larger rank while staying comfortably ahead of the base model
2. **Efficiency**: It finishes quickly and leaves enough VRAM headroom for qualitative generation in the same Colab runtime
3. **Diminishing Returns**: Scaling to r=64 increases trainable parameters substantially for modest gains on just 180 examples
4. **Practical Trade-off**: r=8 is lighter, but r=16 is the better balance of quality and stability for this lab

### Production Recommendation

For a production deployment on T4 GPU with similar Vietnamese instruction datasets:
- **Choose r=16** for the best balance of quality, speed, and memory efficiency
- **Use r=64 only when metrics clearly justify it** on a larger dataset
- **Use r=8** when faster iterations matter more than squeezing out the last bit of quality

### Technical Insights

1. **Install order matters on Colab**: package installation must happen before importing heavy Python modules to avoid stale binary state in the runtime
2. **One-model qualitative comparison is safer**: disabling adapters on the same loaded model gives a true base-vs-LoRA comparison without doubling memory usage
3. **Version capture beats fake pins**: exporting the versions that actually ran in Colab is more reliable than hard-coding non-existent package versions

---

## 6. What I Learned

1. **LoRA's low-rank hypothesis holds in practice**: Fine-tuning only a tiny fraction of parameters still gives visible improvements on instruction-following tasks.
2. **Memory discipline is critical on free Colab**: 4-bit loading, small batch sizes, and adapter-only updates make a 3B model feasible on a Tesla T4.
3. **Robust notebook engineering matters**: stable installs, API-tolerant trainer setup, and correct evaluation logic are as important as the model hyperparameters.

---

**End of Report**
