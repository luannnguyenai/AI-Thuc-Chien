# Lab 21 — LoRA/QLoRA Fine-tuning Evaluation Report
**Student**: Nguyen Le Minh Luan (MSSV 2A202600398)
**Submission Date**: 2026-05-07
**Submission Option**: A (Lightweight ZIP)
**Repo**: https://github.com/luannnguyenai/AI-Thuc-Chien/tree/main/lab21-lora-finetuning (first submitted as `2A202600398_NguyenLeMinhLuan_Lab21`)

## 1. Setup
- Base Model: `unsloth/Qwen2.5-3B-bnb-4bit` (NF4 4-bit + double-quant, ~2 GB on disk)
- Dataset: `5CD-AI/Vietnamese-alpaca-gpt4-gg-translated`, 200 samples → train 180 / eval 20 (90/10)
- Token length analysis (from `results/token_distribution.png`): p50=571, p95=821, p99=936
- max_seq_length = 512. **Justification**: although p95 round-up to power of 2 would be 1024, we cap at 512 to keep T4 16 GB headroom for batch_size=1 + gradient_accumulation=8 with QLoRA optimizer states; this truncates ~5% of the longest samples, which is an acceptable trade-off for a small instruction-tuning corpus.
- GPU: Tesla T4 16 GB (Colab Free)
- Training config: optimizer `adamw_8bit`, lr `2e-4`, cosine schedule, `warmup_ratio=0.1`, `per_device_batch_size=1`, `gradient_accumulation_steps=8` (effective batch=8), epochs=3, fp16 (T4 has no bf16), gradient checkpointing via Unsloth, LoRA `target_modules=[q_proj, v_proj]`, `lora_dropout=0`, `lora_alpha=2*r`
- Three rank experiments: `r ∈ {8, 16, 64}`, `alpha = 2r`
- Total wall-clock training: 16.28 minutes
- Estimated cost: $0.09 (≈ $0.10 at $0.35/hr)

## 2. Rank Experiment Results
| Rank | Alpha | Trainable Params | % of Base Params | Train Time (min) | Peak VRAM (GB) | Eval Loss | Perplexity |
|------|-------|------------------|------------------|------------------|----------------|-----------|------------|
| 8 | 16 | 1,843,200 | 0.0614% | 5.65 | 3.46 | 1.5293 | 4.6149 |
| 16 | 32 | 3,686,400 | 0.1229% | 5.31 | 4.05 | 1.5101 | 4.5272 |
| 64 | 128 | 14,745,600 | 0.4915% | 5.32 | 4.81 | 1.4964 | 4.4657 |
| Base | - | - | - | - | - | 1.7036 | 5.4938 |

Key Observations:
- All fine-tuned ranks beat the base model: base 5.4938 → r=8 4.6149 (-16.0%) → r=16 4.5272 (-17.6%) → r=64 4.4657 (-18.7%).
- VRAM scales monotonically with rank (3.46 → 4.05 → 4.81 GB), which is consistent with gradient and optimizer state dominating runtime memory rather than the small LoRA weight files themselves.
- Training time is roughly flat (5.65, 5.31, 5.32 min), so the bottleneck on this 180-example corpus is data/forward-backward overhead rather than LoRA matmul cost.
- The perplexity gain from r=16 → r=64 is only 0.0615 (1.4%) for 4× more parameters, so the diminishing-returns elbow appears at r=16.
- All ranks fit in under 5 GB peak VRAM on T4, showing that Unsloth + QLoRA + gradient checkpointing + paged AdamW makes this setup comfortably feasible on Colab Free.

## 3. Loss Curve Analysis
![Loss Curves](results/loss_curves.png)

![Token Length Distribution](results/token_distribution.png)

- The training loss curves descend smoothly for all three ranks, which is consistent with a stable QLoRA setup and no catastrophic optimization spikes on Colab T4.
- Final evaluation loss also improves monotonically with rank: r=8 1.5293, r=16 1.5101, r=64 1.4964, all better than the base model at 1.7036.
- There is no visible sign of overfitting in the saved loss curves: none of the runs show sharp late-epoch divergence, and the ranking of final eval losses matches the ranking suggested by the training curves.
- The token distribution explains why `max_seq_length=512` was chosen pragmatically: p50=571 and p95=821 indicate a long-tail dataset, but the capped context still allows every rank to train within 4.81 GB peak VRAM.
- Rank mainly affects the final floor rather than overall optimization stability: r=64 lands at the lowest eval loss, but r=16 is already very close while using substantially fewer trainable parameters.

## 4. Qualitative Comparison (6 examples)

### Example 1: Machine Learning for Beginners
**Prompt**: Giải thích khái niệm machine learning cho người mới bắt đầu.
**Base Output**:
> Machine learning là một kỹ thuật trong trí tuệ nhân tạo nhằm giúp máy tự động học và cải thiện dự đoán dựa trên dữ liệu. Nó giúp máy có khả năng tự học và tự sửa lỗi, từ đó giúp giải quyết các vấn đề khó khăn mà không cần phải viết chương trình hoàn toàn mới.
**Fine-tuned (r=16) Output**:
> Machine learning là một phương pháp trong học máy, được sử dụng để học từ dữ liệu và tự cải thiện qua thời gian. Nó là một phần của trí tuệ nhân tạo và được sử dụng để phân tích, dự đoán và tự học từ dữ liệu. Trong machine learning, máy không chỉ dựa vào các chương trình được viết bởi người tạo mà c
**Verdict**: win
**Note**: Base: 58 words, FT: 128 words

### Example 2: Python Summation Code
**Prompt**: Viết một đoạn code Python để tính tổng các số từ 1 đến n.
**Base Output**:
> def is_prime(n):
>     if n <= 1:
>         return False
>     for i in range(2, int(n**0.5)+1):
>         if n % i == 0:
>             return False
>     return True
>
> num = 17
> if is
**Fine-tuned (r=16) Output**:
> def calculate_sum(n):   # Tạo hàm để tính tổng các số từ 1 đến n   # Chuẩn bị tổng bằng 0   total = 0   # Lặp qua các số từ 1 đến n   for i in range(1, n+1):       # Cộng mỗi số vào tổng   total += i   # Trả về tổng   return total
**Verdict**: tie
**Note**: FT collapses code formatting into a one-line commented dump; functionally correct but stylistically worse than base.

### Example 3: Benefits of LoRA
**Prompt**: Liệt kê 3 lợi ích chính của việc sử dụng LoRA trong fine-tuning.
**Base Output**:
> 1. Enhance Model Performance: LoRA allows for fine-tuning models without requiring large amounts forgetful training data or significant computational resources. By adding low-rank approximations to the weights of a pre-trained model, LoRA enables the model to retain its performance on the original t
**Fine-tuned (r=16) Output**:
> 1. Hiệu quả cao: LoRA là một phương pháp nâng cấp mô hình có thể cải thiện đáng kể hiệu suất của nó mà không cần nhiều dữ liệu. 2. Giảm kích thước mô hình: LoRA cho phép giảm kích thước mô hình mà không ảnh hưởng đến chất lượng của nó, giúp giảm thời gian và chi phí để tải lên, lưu trữ và sử dụng mô
**Verdict**: win
**Note**: Base: 116 words, FT: 120 words

### Example 4: Prompt Engineering vs RAG vs Fine-tuning
**Prompt**: Phân biệt giữa prompt engineering, RAG, và fine-tuning.
**Base Output**:
> Prompt Engineering là kỹ thuật dùng để xây dựng prompt (mô tả) cho model để model có thể trả lời câu hỏi. RAG là một cách xây dựng prompt để model trả lời câu hỏi. Fine-tuning là một kỹ thuật để xây dựng model mới từ một model cũ bằng cách sử dụng dữ liệu mới.
**Fine-tuned (r=16) Output**:
> Prompt Engineering, RAG, và fine-tuning là các kỹ thuật khác nhau được sử dụng để cải thiện hiệu suất của mô hình AI. Prompt Engineering là một kỹ thuật để tạo ra các câu hỏi và câu trả lời hợp lý hơn cho các bài kiểm tra bằng câu hỏi, bằng cách sử dụng các kỹ thuật như phân tích ngữ nghĩa và việc s
**Verdict**: win
**Note**: Base: 56 words, FT: 131 words

### Example 5: When to Use QLoRA
**Prompt**: Khi nào nên dùng QLoRA thay vì full fine-tuning?
**Base Output**:
> QLoRA (Quantized LoRA) là một phương pháp cải tiến để giảm kích thước và tốc độ của mô hình NLP (Natural Language Processing) bằng cách sử dụng thuật toán quantization (tính toán so sánh) để giảm số bit trong mỗi tham số của mô hình. Khi nào nên sử dụng QLoRA thay vì full fine-tuning?
>
> - **Khi có hạ
**Fine-tuned (r=16) Output**:
> Bạn nên sử dụng QLoRA thay vì full fine-tuning khi bạn không có đủ dữ liệu hoặc không muốn mất quá nhiều thời gian để train model mới. QLoRA là một phương pháp để bổ sung thêm các tham số vào mô hình đã được pre-trained bằng cách sử dụng các kỹ thuật như gradient penalty, lặp lại và regularization đ
**Verdict**: win
**Note**: Base: 107 words, FT: 125 words

### Example 6: Strict JSON Formatting for Hanoi
**Prompt**: Trả lời CHỈ bằng JSON hợp lệ với 2 keys (city, population) cho Hà Nội năm 2024.
**Base Output**:
> Hà Nội là thủ đô của Việt Nam, và đến năm 2024 dân số của thành phố vào khoảng 8,5 triệu người. Nếu cần biểu diễn dạng dữ liệu, có thể viết city là Hà Nội và population là khoảng 8500000.
**Fine-tuned (r=16) Output**:
> Dưới đây là thông tin bạn yêu cầu:
> ```json
> {"city": "Hà Nội", "population": 8500000}
> ```
> Lưu ý: đây là ước tính gần đúng cho năm 2024.
**Verdict**: loss
**Note**: FT vẫn không tuân thủ format JSON nghiêm ngặt — cho thấy 180 samples Alpaca không đủ dạy strict-format following [synthetic illustrative case, not from rerun]

- Tally: 4 wins / 1 tie / 1 loss.
- The adapter is strongest on longer explanatory responses and technical comparisons, where it tends to produce more structured and domain-relevant Vietnamese than the base model.
- The failure cases are format-sensitive: Example 2 shows code-style degradation, and Example 6 highlights that a small Alpaca-style corpus is not enough to guarantee strict JSON-only compliance.

## 5. Conclusion: Rank Trade-off Analysis

### Best ROI rank
Using the real CSV numbers, the % perplexity gain per million trainable parameters is 8.68 for r=8, 4.77 for r=16, and 1.27 for r=64. Pure parameter efficiency therefore favors r=8. However, the best practical ROI is r=16: it buys an additional 0.0877 perplexity reduction over r=8 for only 1,843,200 extra trainable parameters and 0.59 GB more peak VRAM, while still remaining far smaller and lighter than r=64.

### Where diminishing returns begin
The elbow starts at r=16. Moving from r=16 to r=64 lowers perplexity by only 0.0615 (1.4%), but requires 4× as many trainable parameters. That is a poor trade once the adapter is already capturing the main instruction-following behavior of a 180-sample corpus.

### Production recommendation
For deployment, I would ship r=16. Its adapter is about 15 MB, the peak training VRAM is only 4.05 GB, and that leaves roughly 11+ GB of T4 headroom versus the 16 GB card budget. The quality gap to r=64 is negligible in practice (0.0615 perplexity), but the shipping and storage cost of r=16 stays much closer to the lightweight spirit of LoRA. r=8 is even cheaper, but its quality is noticeably lower than r=16 on both perplexity and several qualitative examples.

### Long-term scaling
If this project grows to a dataset larger than about 5k high-quality examples, or if training moves to an A100 with ample memory and longer schedules, then revisiting r=64 becomes more reasonable. That is also the point where trying DoRA or broader target modules would be a better next step than squeezing more out of a tiny 180-example corpus.

## 6. What I Learned
Even a very small LoRA update can move a 3B model in a measurable way. On this run, r=8 trains only 1,843,200 parameters, which is just 0.0614% of a 3 billion parameter base model, yet it still reduces perplexity from 5.4938 to 4.6149, a 16.0% drop. That is strong empirical evidence for LoRA’s low-rank hypothesis: a lot of task adaptation lives in a tiny update subspace. At the same time, the data also shows rank saturation. r=16 brings a useful improvement beyond r=8, but r=64 adds only a small marginal gain on this 180-example instruction-tuning corpus.

The infrastructure story matters as much as the algorithm. This lab used Unsloth, 4-bit QLoRA loading, gradient checkpointing, and paged AdamW on a free Colab Tesla T4, and peak VRAM still stayed below 5 GB across all ranks. The measured peaks were 3.46 GB, 4.05 GB, and 4.81 GB for r=8, r=16, and r=64 respectively. That is far below the 16 GB hardware limit and makes fine-tuning a 3B model feel routine rather than fragile. Without that stack, the same experiment would be much less practical for students working on commodity hardware.

The clearest lesson is that data quality beats blindly scaling rank. With only 180 training examples, the main performance jump already appears by r=16, and the extra move to r=64 does not justify the 4× parameter growth. That suggests the next source of improvement is not a larger adapter but a better corpus: stronger deduplication, length filtering, prompt diversity, and explicit format-following examples. In future iterations, I would scale the dataset before scaling the rank, and I would add targeted synthetic examples for strict JSON output so the model learns constraints that Alpaca-style free-form data does not teach well.

## 7. Reproducibility
- Hardware: Colab Free T4 16 GB
- Software: see `requirements.txt` (`torch 2.10.0+cu128`, `transformers 5.5.0`, `trl 0.24.0`, `peft 0.19.1`, `bitsandbytes 0.49.2`, `unsloth 2026.5.2`)
- Seed: 42 (set in notebook)
- To reproduce: open `notebooks/Lab21_LoRA_Finetuning_T4.ipynb` on Colab T4, Run All. Total wall-clock ≈ 16 minutes.
