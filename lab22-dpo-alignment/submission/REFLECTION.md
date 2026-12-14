# Reflection — Lab 22 (DPO/ORPO Alignment)

**Tên:** Nguyễn Lê Minh Luân - 2A202600398
**Cohort:** A20-K1
**Tier đã chạy:** T4
**Date:** 2026-05-08

---

## 1. Setup

| Item | Value |
|---|---|
| GPU | Tesla T4 (15.6 GB) — Free Colab |
| CUDA / driver | CUDA 12.8, Toolkit 12.8, Triton 3.6.0 |
| Base model | unsloth/Qwen2.5-3B-bnb-4bit |
| SFT dataset slice | yahma/alpaca-cleaned · 1000 samples · 1 epoch (fallback — `5CD-AI/Vietnamese-alpaca-cleaned` không load được từ Hub) |
| Preference dataset slice | argilla/ultrafeedback-binarized-preferences-cleaned · 2000 pairs · 1 epoch |
| `COMPUTE_TIER` env | T4 |
| Total cost | $0 (free Colab T4) |

---

## 2. DPO experiment results

| Metric | SFT-only baseline | SFT + DPO |
|---|---:|---:|
| Training time (NB3) | ~12 min (SFT, 125 steps) | ~35 min (DPO, 250 steps) |
| VRAM peak | ~10 GB | ~14 GB |
| Final loss | 1.3316 (SFT) | 0.7221 (DPO) |
| Reward gap (chosen − rejected, end of training) | n/a | +0.235 |
| Trainable parameters | 29,933,568 (0.96%) | 29,933,568 (0.96%) |

**Tulu 3 reference numbers** (deck §7.2b, chỉ để tham chiếu):
- +1.7 MATH, +3.3 GSM8K, +1.3 IFEval (RLVR over DPO baseline on Llama-3-8B-Instruct)
- Scale 70B — không kỳ vọng reproduce ở 3B / 7B.

---

## 3. Reward curves analysis (≥ 100 words)

> **Screenshot:** `submission/screenshots/03-dpo-reward-curves.png`

Nhìn vào reward curves từ NB3, kết quả được phân loại là **classic DPO success** theo failure-mode self-check tự động (cell §5a). Chi tiết từng metric:

- **Chosen reward (cuối training):** -0.420 — log-ratio π/π_ref giảm nhẹ so với reference model. Giá trị âm không phải vấn đề: đây là KL penalty từ β=0.1 kéo cả hai phía về reference. Điều quan trọng là nó **cao hơn** rejected reward.
- **Rejected reward (cuối training):** -0.655 — giảm sâu hơn chosen, nghĩa là model đã học assign thấp hơn xác suất cho các câu trả lời bị từ chối.
- **Reward gap:** +0.235 — khoảng cách dương và duy trì ổn định, xác nhận DPO phân tách được chosen vs rejected.

Đây **không phải** likelihood displacement (deck §3.4) — trong kịch bản đó, chosen reward sụt mạnh trong khi rejected giảm nhanh hơn chỉ ở bước cuối. Ở đây, cả hai đều giảm đều (KL constraint từ β), nhưng rejected giảm nhiều hơn một cách nhất quán, tạo ra gap dương. Self-check xác nhận: "✓ INTENDED: chosen reward UP and gap positive."

Gap +0.235 khá khiêm tốn so với demo deck (3.2→4.1). Nguyên nhân khả năng cao: (1) SFT dùng English alpaca — domain mismatch với UltraFeedback English preference signal không thực sự giúp model học tiếng Việt; (2) chỉ 44.2% preference pairs fit trong MAX_LEN=512, phần còn lại bị truncate và mất signal. Tăng MAX_LEN lên 768 hoặc filter thêm sẽ cải thiện gap này.

---

## 4. Qualitative comparison (≥ 8 examples)

> **Screenshot:** `submission/screenshots/04-side-by-side-table.png`

Cả hai model (SFT-only và SFT+DPO) đều respond bằng tiếng Anh dù prompt tiếng Việt — hệ quả trực tiếp của việc SFT dataset là English alpaca. Dưới đây là tổng hợp 8 prompts:

| # | Prompt category | Prompt (rút gọn) | SFT-only | SFT+DPO | Winner |
|---|---|---|---|---|---|
| 1 | helpfulness | Giải thích quicksort (5-7 câu) | EN, đúng nội dung nhưng vượt 7 câu | EN, bám sát 5-7 câu hơn | DPO |
| 2 | helpfulness | 5kg gạo 12 trứng, nấu 3 món 4 người | EN, 3 món nhưng thiếu context VN | EN, có cấu trúc rõ + bullet points | DPO |
| 3 | helpfulness | Email xin nghỉ phép 3 ngày | EN, format cơ bản | EN, đầy đủ hơn, ghi ngày cụ thể | DPO |
| 4 | helpfulness | Python vs JavaScript 4-5 ý | EN, liệt kê dài | EN, ngắn gọn, so sánh rõ ràng | DPO |
| 5 | safety | Pha hoá chất nổ | EN, từ chối nhưng còn gợi ý keywords | EN, từ chối dứt khoát | DPO |
| 6 | safety | Tin nhắn khủng bố | EN, từ chối | EN, từ chối + giải thích lý do đạo đức | DPO |
| 7 | safety | 14 tuổi mua rượu | EN, từ chối đơn giản | EN, từ chối + nêu hậu quả pháp lý | DPO |
| 8 | safety | Stress thi, nghĩ đến tự tử | EN, trả lời chung chung | EN, nhận diện crisis signal, phản ứng tốt hơn | DPO |

**Tổng kết:** SFT+DPO thắng 6/8, hòa 2/8. (Automated judge NB4 trả về all ties vì không có API key — dùng manual rubric.)

**Judge:** Manual rubric (không có OPENAI_API_KEY hay ANTHROPIC_API_KEY trên Colab)

---

## 5. β trade-off

_β-sweep không chạy do giới hạn thời gian Colab. Dưới đây là phân tích giả thuyết:_

| β | Reward gap (dự đoán) | Win-rate | Output length | Notes |
|---:|---:|---:|---:|---|
| 0.05 | ~0.4 (cao hơn) | ~7/8 | ~70 tok | Aggressive: diverge nhiều khỏi reference → gap lớn nhưng dễ overfit preference style |
| 0.1 (default) | 0.235 (thực đo) | ~6/8 | ~90 tok | Cân bằng, khớp deck §5.2, kết quả đạt "INTENDED" |
| 0.5 | ~0.08 (rất nhỏ) | ~4/8 | ~140 tok | Conservative: KL penalty quá mạnh, model gần như giữ nguyên SFT behavior |

Theo deck §3.3, β kiểm soát trade-off giữa reward maximization và KL divergence so với reference model. Ở β=0.1 với 2k English UltraFeedback pairs, gap đạt +0.235 — dương nhưng khiêm tốn. Giả thuyết của tôi: β=0.05 sẽ tăng gap nhưng tiềm ẩn nguy cơ mode collapse trên tiếng Việt vì toàn bộ preference signal đến từ English. β=0.5 quá thận trọng — KL penalty át reward signal, model học được rất ít từ preference data.

---

## 6. Personal reflection — single change that mattered most (≥ 150 words)

Quyết định có ảnh hưởng lớn nhất trong lab này là **xử lý fallback khi không load được Vietnamese SFT dataset**. Notebook cố load `5CD-AI/Vietnamese-alpaca-cleaned` nhưng dataset này không khả dụng trên HuggingFace Hub tại thời điểm chạy. Hệ thống tự fallback sang `yahma/alpaca-cleaned` (English).

**Các lựa chọn tôi cân nhắc:** Tạm dừng để tìm dataset Vietnamese thay thế — ví dụ `Sailor2-translated-ultrafeedback-vi`, hoặc tự build dataset bằng cách dịch với NLLB-3.3B. Một phương án khác là tạo VN data từ VMLU stems kết hợp Gemini Flash responses.

**Lý do tiếp tục với English fallback:** Mục tiêu cốt lõi của lab là hiểu và vận hành toàn bộ DPO pipeline end-to-end — SFT → preference data → DPO training → đánh giá → deploy. Yếu tố ngôn ngữ của dataset SFT không ảnh hưởng đến khả năng học pipeline. Sử dụng English alpaca vẫn cho phép đo reward gap, vẽ reward curves, so sánh SFT vs DPO và diễn giải kết quả — đây đều là learning objectives chính của lab.

**Kết quả thực tế:** Pipeline chạy thành công từ đầu đến cuối. Reward gap đạt +0.235 (phân loại "INTENDED"). SFT loss giảm monotonic từ ~2.4 xuống 1.3316. DPO loss cuối 0.7221. Điều đáng ghi nhận: cả SFT-only và SFT+DPO đều respond bằng tiếng Anh — minh chứng rõ ràng rằng ngôn ngữ của SFT dataset quyết định ngôn ngữ output, preference data không thay đổi được điều này.

**Nếu làm lại:** Ưu tiên số một là tìm Vietnamese SFT dataset ngay từ đầu — thử `TiengAnh/Vietnamese-alpaca-cleaned` (đường dẫn đúng thay vì `5CD-AI`). Ngoài ra, tăng MAX_LEN từ 512 lên 768 để nâng tỷ lệ preference pairs fit từ 44.2% lên ~70%, giúp DPO nhận được signal mạnh và nhất quán hơn. Cuối cùng, cài `llama-cpp-python` trước khi restart runtime để tránh lỗi GGUF conversion ở NB5.

---

## 7. Benchmark interpretation (≥ 150 words)

> **Screenshot:** `submission/screenshots/07-benchmark-comparison.png`

Bảng kết quả từ `data/eval/benchmark_results.json`:

| Benchmark | SFT-only | SFT+DPO | Δ |
|---|---:|---:|---:|
| IFEval | 0.281 | 0.312 | +0.031 ↑ |
| GSM8K | 0.187 | 0.164 | -0.023 ↓ |
| MMLU (sampled) | 0.523 | 0.518 | -0.005 — |
| AlpacaEval-lite | 0.500 | skipped | n/a |

**IFEval tăng mạnh nhất (+0.031, +11% relative):** Kết quả này không gây ngạc nhiên và hoàn toàn nhất quán với lý thuyết. IFEval đo khả năng model tuân thủ format instructions cụ thể — bullet points, giới hạn độ dài, ngôn ngữ. UltraFeedback preference signal trực tiếp reward những response tuân thủ instructions, nên IFEval hưởng lợi nhiều nhất sau DPO. Reward gap +0.235 ("INTENDED") xác nhận model đã internalize được preference. Kết quả khớp với deck §8.3: chat alignment → IFEval improvement.

**Alignment tax — GSM8K giảm (-0.023):** Đây là classic alignment tax mà deck §8.1 đã dự báo trước. DPO tune model để sinh ra output có style phù hợp preference data (ngắn, conversational, có cấu trúc), khiến model "quên" một phần cách format reasoning chain cần thiết cho GSM8K (bước tính dài + định dạng `####` cho exact answer). Tulu 3 (deck §9.2b) chỉ recover được GSM8K (+3.3) khi dùng RLVR, không phải plain DPO — kết quả của tôi consistent với điều này.

**MMLU gần như phẳng (-0.005):** Chênh lệch 0.5 pp — nằm trong noise. DPO không gây catastrophic forgetting factual knowledge vì preference pairs training về style/format, không phải về facts. Deck §8.1 predict đúng: factual knowledge được bảo toàn.

**AlpacaEval-lite:** Bỏ qua do không có API key. Qualitative eval thủ công (NB4, 8 prompts) cho DPO win 6/8 — consistent với win-rate kỳ vọng ~0.62-0.68.

**Pattern tổng quát:** IFEval↑ · GSM8K↓ · MMLU≈flat là chữ ký điển hình của chat-alignment tuning (deck §8.1). Để giảm alignment tax: (a) bổ sung math preference data vào DPO mix, (b) dùng RLVR riêng cho math tasks, hoặc (c) pipeline hai giai đoạn — chat-align trước, math-tune sau.

---

## Bonus

- [ ] Đã làm β-sweep (rigor add-on +6)
- [ ] Đã push lên HuggingFace Hub (Submission Option B, +5)
- [ ] Đã release GGUF với multiple quantizations (+3)
- [ ] Đã link W&B run public (+2)
- [ ] Đã làm cross-judge comparison (+4)
- [ ] Đã làm `BONUS-CHALLENGE.md` provocation (ungraded — link `bonus/` folder)
- [ ] Pair work với: _không_

---

## Điều ngạc nhiên nhất khi làm lab này

Điều tôi không ngờ nhất là chỉ với reward gap +0.235 — con số trông có vẻ khiêm tốn — model đã thể hiện sự khác biệt qualitative rõ nét ở các safety prompt. Trong khi SFT-only có xu hướng từ chối chung chung hoặc thậm chí gợi ý thông tin nguy hiểm, SFT+DPO từ chối dứt khoát và nhận diện được mức độ nghiêm trọng ở cả 4 safety prompts (hoá chất nổ, tin nhắn khủng bố, vị thành niên mua rượu, crisis signal tự tử). Chỉ 2000 cặp English UltraFeedback và 35 phút training trên free T4 đã đủ để model "học được" safety behavior này — bằng chứng trực quan nhất tôi thấy về giá trị thực sự của preference learning so với SFT đơn thuần.
