# Ngày 1 — Bài Tập & Phản Ánh
## Nền Tảng LLM API | Phiếu Thực Hành

**Thời lượng:** 1:30 giờ  
**Cấu trúc:** Lập trình cốt lõi (60 phút) → Bài tập mở rộng (30 phút)

---

## Phần 1 — Lập Trình Cốt Lõi (0:00–1:00)

Chạy các ví dụ trong Google Colab tại: https://colab.research.google.com/drive/172zCiXpLr1FEXMRCAbmZoqTrKiSkUERm?usp=sharing

Triển khai tất cả TODO trong `template.py`. Chạy `pytest tests/` để kiểm tra tiến độ.

**Điểm kiểm tra:** Sau khi hoàn thành 4 nhiệm vụ, chạy:
```bash
python template.py
```
Bạn sẽ thấy output so sánh phản hồi của GPT-4o và GPT-4o-mini.

---

## Phần 2 — Bài Tập Mở Rộng (1:00–1:30)

### Bài tập 2.1 — Độ Nhạy Của Temperature
Gọi `call_openai` với các giá trị temperature 0.0, 0.5, 1.0 và 1.5 sử dụng prompt **"Hãy kể cho tôi một sự thật thú vị về Việt Nam."**

**Bạn nhận thấy quy luật gì qua bốn phản hồi?** (2–3 câu)
> Ở temperature 0.0, model cho ra câu trả lời rất nhất quán và quyết đoán — thường là một sự thật phổ biến, được diễn đạt theo cách gần như giống hệt nhau qua nhiều lần gọi. Khi tăng lên 0.5 và 1.0, phản hồi trở nên đa dạng hơn về từ ngữ và lựa chọn nội dung, nhưng vẫn mạch lạc và hợp lý. Ở temperature 1.5, model có xu hướng sáng tạo và đôi khi bất ngờ hơn, nhưng cũng có nguy cơ tạo ra nội dung kém tự nhiên hoặc logic lỏng lẻo hơn.

**Bạn sẽ đặt temperature bao nhiêu cho chatbot hỗ trợ khách hàng, và tại sao?**
> Tôi sẽ đặt temperature ở mức **0.2 – 0.3** cho chatbot hỗ trợ khách hàng. Ở mức này, model cho ra câu trả lời nhất quán, chính xác và đáng tin cậy — rất quan trọng khi cần cung cấp thông tin chính xác về sản phẩm, chính sách hay quy trình. Độ ngẫu nhiên thấp giúp khách hàng luôn nhận được câu trả lời rõ ràng, tránh sự mơ hồ hoặc phản hồi không nhất quán giữa các lần tương tác.

---

### Bài tập 2.2 — Đánh Đổi Chi Phí
Xem xét kịch bản: 10.000 người dùng hoạt động mỗi ngày, mỗi người thực hiện 3 lần gọi API, mỗi lần trung bình ~350 token.

**Ước tính xem GPT-4o đắt hơn GPT-4o-mini bao nhiêu lần cho workload này:**
> - Tổng lượt gọi/ngày: 10.000 × 3 = **30.000 lượt**  
> - Tổng token output/ngày: 30.000 × 350 = **10.500.000 token** = 10.500 K token  
> - Chi phí GPT-4o: 10.500 × $0.010 = **$105/ngày**  
> - Chi phí GPT-4o-mini: 10.500 × $0.0006 = **$6.30/ngày**  
> - GPT-4o đắt hơn **~16,7 lần** so với GPT-4o-mini cho workload này.

**Mô tả một trường hợp mà chi phí cao hơn của GPT-4o là xứng đáng, và một trường hợp GPT-4o-mini là lựa chọn tốt hơn:**
> **GPT-4o xứng đáng:** Phân tích hợp đồng pháp lý hoặc tư vấn y tế — những tác vụ đòi hỏi độ chính xác cao, suy luận phức tạp, và lỗi có thể gây hậu quả nghiêm trọng. Chất lượng vượt trội của GPT-4o giúp giảm thiểu rủi ro và tăng độ tin cậy của sản phẩm.  
> **GPT-4o-mini là lựa chọn tốt hơn:** Phân loại nội dung đầu vào của người dùng (spam, ý định, chủ đề) hoặc trả lời FAQ đơn giản — các tác vụ ngắn, lặp lại với yêu cầu chất lượng vừa phải. Tiết kiệm ~94% chi phí giúp sản phẩm duy trì khả năng mở rộng quy mô.

---

### Bài tập 2.3 — Trải Nghiệm Người Dùng với Streaming
**Streaming quan trọng nhất trong trường hợp nào, và khi nào thì non-streaming lại phù hợp hơn?** (1 đoạn văn)
> Streaming đặc biệt quan trọng khi model cần sinh ra văn bản dài — chẳng hạn như viết bài luận, giải thích kỹ thuật chi tiết, hay hội thoại chatbot — vì người dùng có thể đọc ngay từ token đầu tiên thay vì chờ toàn bộ phản hồi hoàn tất, giúp giảm cảm giác "lag" và tăng trải nghiệm tương tác. Ngược lại, non-streaming phù hợp hơn khi xử lý hàng loạt (batch processing) trong backend, khi kết quả cần được xử lý như một chuỗi hoàn chỉnh trước khi dùng (ví dụ: phân tích JSON cấu trúc, dịch thuật toàn văn bản), hoặc khi phản hồi rất ngắn và độ trễ không đáng kể — trong những trường hợp này, streaming thêm độ phức tạp mà không mang lại lợi ích thực sự cho người dùng.


## Danh Sách Kiểm Tra Nộp Bài
- [x] Tất cả tests pass: `pytest tests/ -v`
- [x] `call_openai` đã triển khai và kiểm thử
- [x] `call_openai_mini` đã triển khai và kiểm thử
- [x] `compare_models` đã triển khai và kiểm thử
- [x] `streaming_chatbot` đã triển khai và kiểm thử
- [x] `retry_with_backoff` đã triển khai và kiểm thử
- [x] `batch_compare` đã triển khai và kiểm thử
- [x] `format_comparison_table` đã triển khai và kiểm thử
- [x] `exercises.md` đã điền đầy đủ
- [x] Sao chép bài làm vào folder `solution` và đặt tên theo quy định 
