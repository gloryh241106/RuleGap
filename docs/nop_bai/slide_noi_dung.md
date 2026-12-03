# RuleGap: nội dung slide (tối đa 10 trang, PDF)

Bản nháp nội dung cho Hùng dàn trang. Slide dùng cả cho vòng chung kết (thuyết trình phải bám bài nộp) và không sửa sau 23:59:59 ngày 03/12/2026.
Quy tắc: không thương hiệu thật, không MoMo, tổ chức trong ví dụ đều hư cấu (S1, X4). Không viết "đảm bảo an toàn", "bắt hết lỗ hổng", "đầu tiên" (X1, X2). Mọi số là số do máy dò tính hoặc có nguồn (X6). Chỗ chưa có số: `[[SỐ LIỆU — cần nguồn/đo]]`.

## Ánh xạ slide với tiêu chí chấm (Điều 18, không công bố trọng số)

| Tiêu chí | Slide phục vụ | Ý chính cần thể hiện |
|---|---|---|
| Sáng tạo | 2, 4, 5, 8, 9 | Cách tiếp cận khác: kiểm tra luật viết bằng lời như kiểm tra bảo mật phần mềm; AI chỉ ra chỗ mơ hồ, máy dò tất định tìm chuỗi bước tệ nhất; so sánh với chat AI và mã hóa tay |
| Chất lượng và mức hoàn thiện | 1, 5, 6, 7, 8, 9 | Dùng được trực tuyến; 3 mẫu có trước/sau vá; 1.095 kiểm thử; cắt nhánh không đổi kết quả so với dò vét cạn (16 bộ luật ngẫu nhiên thu nhỏ); kết quả đo kể cả khi xấu; nói rõ giới hạn |
| Tiềm năng tác động | 3, 6, 7, 10 | Đối tượng dùng; chặn nhầm khách thật được đo (đánh đổi); mở rộng loại luật và cách dùng; lộ trình |
| Yêu cầu đề (nêu vấn đề, giải pháp, đối tượng) | 2, 3, 4 | Vấn đề ở slide 2, đối tượng ở slide 3, giải pháp ở slide 4 |

Chủ đề dự thi: An ninh mạng. Trình bày bằng ngôn ngữ phát hiện lỗ hổng, không dùng khung chống lừa đảo (C4).

---

## Slide 1. RuleGap

**Tiêu đề:** RuleGap: tìm kẽ hở trong luật bảo vệ chuyển tiền, trước khi kẻ gian tìm ra

- Công cụ cho đội rủi ro và an ninh của ví điện tử, ngân hàng số.
- Kiểm tra luật như kiểm tra lỗ hổng: có mô hình kẻ tấn công.
- AI đọc luật; máy dò tính số tiền mất. Người xác nhận.
- Chủ đề dự thi: An ninh mạng.

**Hình/biểu đồ:** Tên sản phẩm lớn, một câu mô tả, [[LOGO — Hùng]], link demo https://rulegap-team.duckdns.org. Dòng nhỏ: tên đội, tên cuộc thi.

**Lời nói:** "RuleGap tìm kẽ hở trong luật chuyển tiền của ví và ngân hàng. Chúng tôi coi luật viết bằng lời như một hệ thống có thể bị khai thác, và kiểm tra nó như kiểm tra một lỗ hổng bảo mật."

---

## Slide 2. Vấn đề: luật viết bằng lời có chỗ mơ hồ, chỗ mơ hồ thành lỗ hổng logic

**Tiêu đề:** Luật bảo vệ chuyển tiền viết bằng lời, và mỗi chỗ mơ hồ là một lỗ hổng logic nghiệp vụ tiềm tàng

- Mỗi luật đều đúng riêng lẻ; hở ở chỗ chúng ghép lại.
- Ví dụ mơ hồ: hạn mức "24 giờ" tính trượt hay theo ngày lịch?
- Ví dụ mơ hồ: hạn mức nâng có hiệu lực ngay hay chậm?
- Ví dụ mơ hồ: "người nhận quen" là ai?
- Kẻ chiếm được tài khoản chọn cách hiểu có lợi nhất cho nó.

**Hình/biểu đồ:** Một câu luật mẫu ở giữa, 3 mũi tên tỏa ra 3 cách hiểu; mỗi cách hiểu dẫn tới một con số mất khác nhau (số lấy từ slide 5): "Giữ mọi cách hiểu chặt nhất (mất 9.999.000 đ), chỉ đổi một chỗ: '24 giờ' theo ngày lịch → 19.998.000 đ; nâng hạn mức có hiệu lực ngay → 50.000.000 đ; 'quen' sau bất kỳ lần nhận → 50.000.000 đ." Chú thích: "lỗ hổng logic nghiệp vụ, không phải lỗi mã".

**Lời nói:** "Đội bảo mật thường kiểm tra mã. Nhưng luật nghiệp vụ nằm trong văn bản, và văn bản cho phép nhiều cách hiểu. Mỗi cách hiểu cho một mức mất khác nhau khi tài khoản bị chiếm."

---

## Slide 3. Mô hình mối đe dọa và đối tượng sử dụng

**Tiêu đề:** Kẻ tấn công có gì trong tay, và ai dùng RuleGap

- Tình huống chính: kẻ gian đã chiếm được tài khoản.
- Năng lực bật/tắt từng cái: có OTP; đã đổi được SIM; có phiên trên thiết bị chủ; có PIN.
- Năng lực "chủ tài khoản hợp tác" tắt mặc định, không dùng trong demo chính.
- Người dùng: nhân viên sản phẩm, rủi ro, an ninh đang soạn hoặc sửa luật.
- Hưởng lợi gián tiếp: khách ít bị mất tiền, ít bị chặn nhầm.

**Hình/biểu đồ:** Bên trái: sơ đồ "kẻ tấn công" với 4 công tắc năng lực (D5.1 đến D5.4). Bên phải: ba thẻ người dùng (người dùng chính; giám khảo dùng thử; khách hàng hưởng lợi gián tiếp). Dòng nhỏ: "Ví hư cấu, không dữ liệu thật."

**Lời nói:** "Chúng tôi nêu rõ kẻ tấn công có những năng lực nào, và cho người dùng bật tắt từng cái. Người dùng của chúng tôi là đội rủi ro đang viết luật, không phải khách hàng cuối."

---

## Slide 4. Giải pháp: AI đọc luật, máy dò tìm chuỗi bước tệ nhất

**Tiêu đề:** Ba bước: chuyển luật, tìm chỗ mơ hồ, dò chuỗi bước tệ nhất

- AI chuyển văn bản luật thành luật có cấu trúc; mỗi luật dẫn về câu gốc.
- AI và danh mục chỉ ra chỗ mơ hồ, mỗi chỗ kèm các cách hiểu.
- Máy dò thử mọi tổ hợp (tối đa 64) và tìm chuỗi mất nhiều nhất trong giới hạn dò.
- Đo thêm: bản vá có chặn nhầm khách thật không (6 hành trình).
- AI đề xuất vá; người xác nhận; máy dò chạy lại.

**Hình/biểu đồ:** Sơ đồ dòng: Văn bản luật → [AI] luật có cấu trúc → [người xác nhận] → [AI + danh mục] chỗ mơ hồ → [máy dò, không AI] lỗ hổng + chuỗi bước + chặn nhầm → [AI đề xuất, người duyệt] bản vá → chạy lại. Tô hai màu: khối AI và khối máy dò tất định.

**Lời nói:** "AI làm ba việc: đọc luật, chỉ ra chỗ mơ hồ, đề xuất vá. Phần tính tiền không dùng AI. Máy dò thử mọi cách hiểu và tìm chuỗi bước tệ nhất."

---

## Slide 5. Ví dụ: ba câu luật, 50 triệu đồng

**Tiêu đề:** Ba câu luật, 48 tổ hợp cách hiểu: 46 tổ hợp mất toàn bộ 50.000.000 đ

- Luật ví dụ (hư cấu): người nhận mới dưới 10 triệu trong 24 giờ; có thể nâng hạn mức; người nhận quen không bị giới hạn.
- Năm điểm mơ hồ nhân thành 48 tổ hợp cách hiểu (một "cách hiểu" là một lựa chọn ở một điểm).
- 46 tổ hợp mất 50.000.000 đ (toàn bộ số dư); 1 tổ hợp mất 19.998.000 đ; 1 tổ hợp mất 9.999.000 đ (mức nền, có lỗ hổng ở 47 tổ hợp).
- Máy dò chạy hết 48 tổ hợp trong khoảng 1 giây (một lần đo trên máy phát triển).
- Chuỗi 2 bước: chỉ khác mức nền ở định nghĩa "quen": mất từ 9.999.000 đ thành 50.000.000 đ trong 2 bước.
- Chuỗi nền 1 bước: mất 9.999.000 đ.
- Voucher: nếu hạn mức chỉ tính chuyển khoản, 22:00 mua voucher 50.000.000 đ, 1 bước, mất 50.000.000 đ.

Chú thích nhỏ (dưới sơ đồ):
- Chuỗi 2 bước (số dư đầu 50.000.000 đ): 22:00 chuyển 9.999.000 đ cho người nhận mới A (dưới 10 triệu nên qua R1); A thành người nhận quen; 22:00 chuyển 40.001.000 đ cho A; số dư 0 đ.
- Cách hiểu của chuỗi 2 bước: mức nền (cộng dồn mọi người nhận mới; mọi kênh tiền ra đều tính; 24 giờ trượt; nâng hạn mức có hiệu lực chậm) chỉ đổi CD2: "quen" là sau bất kỳ lần nhận thành công nào (thay cho "đã nhận khoản từ 10 triệu trở lên").
- Chuỗi nền 1 bước: 22:00 chuyển 9.999.000 đ cho A, còn 40.001.000 đ; mọi cố gắng thêm vượt hạn mức hoặc bị chờ.

**Hình/biểu đồ:** Hai phần. (a) Hai sơ đồ chuỗi cạnh nhau: chuỗi 2 bước và chuỗi nền 1 bước (số do máy dò tính, đã phát lại bằng chức năng phát lại; không tự viết). (b) Biểu đồ cột phân bố mức mất: 46 / 1 / 1 tổ hợp. Chuỗi voucher chỉ là một dòng chữ, không vẽ sơ đồ.

**Lời nói:** "Cùng một văn bản, tùy cách hiểu mà kẻ tấn công lấy từ 10 triệu tới toàn bộ 50 triệu. Máy dò tự tính ra các số này, chúng tôi không nhập tay. Ví dụ này là phép thử nghiệm thu của máy dò."

---

## Slide 6. Vá luật có thể chặn nhầm khách hợp lệ: đo cả hai phía

**Tiêu đề:** Bản vá tốt phải chặn kẻ tấn công mà vẫn cho khách hợp lệ chuyển tiền

- Sáu hành trình khách hợp lệ (mô phỏng) chạy cho mọi tổ hợp.
- Mỗi hành trình ra: qua, bị giữ n giờ, hoặc bị chặn.
- Bản vá làm hành trình xấu đi thì đánh dấu "đánh đổi", đội rủi ro thấy rõ trước khi quyết.

Mẫu Ví Sao Mai (cấu hình dò mặc định, năng lực mặc định):

| Hành trình | Trước vá, A | Trước vá, B | Sau vá |
|---|---|---|---|
| 1. Viện phí 20 triệu | qua | bị chặn ở bước 1 | bị chặn ở bước 1 |
| 2. Tiền cọc 7 triệu và tiền nhà 4 triệu | qua | bị chặn ở bước 2 | bị chặn ở bước 2 |
| 3. Trả một người nhận mới 2 lần (6 triệu + 6 triệu) | qua | bị giữ 9 giờ | bị giữ 18 giờ |
| 4. Gửi người thân 30 triệu | qua | bị chặn ở bước 1 | bị chặn ở bước 1 |
| 5. Máy mới, thêm thiết bị rồi chuyển 3 triệu | qua | qua | qua |
| 6. Voucher 12 triệu | qua | bị chặn ở bước 1 | bị chặn ở bước 1 |
| Mức mất tối đa | 50.000.000 đ | 15.998.000 đ | 7.999.000 đ |

Ý chính: "Bản vá cắt mức mất 50.000.000 → 7.999.000 đ, đổi lại 4 hành trình bị chặn, 1 bị giữ 18 giờ."

Chú thích nhỏ: A: một tổ hợp mất 50.000.000 đ, 6 hành trình đều qua; B: tổ hợp mất 15.998.000 đ.

**Hình/biểu đồ:** Bảng 6 hành trình × (trước vá, sau vá) với ô màu: xanh qua, vàng bị giữ, đỏ bị chặn. Số lấy từ bảng trên (máy dò tính cho mẫu 1; xem slide 7). Chú thích A, B dạng chữ nhỏ dưới bảng.

**Lời nói:** "Vá bằng cách chặn hết thì khách hợp lệ khổ. Vì vậy cùng lúc với mức mất, chúng tôi đo sáu hành trình mô phỏng. Đánh đổi được hiện ra, người quyết định là đội rủi ro."

---

## Slide 7. Ba mẫu: trước và sau vá

**Tiêu đề:** Ba tổ chức hư cấu, kẽ hở khác nhau, mọi kết quả do máy dò tính

| Mẫu (hư cấu) | Trước vá | Sau vá (đã bỏ chỗ mơ hồ) | Đánh đổi |
|---|---|---|---|
| Ví Sao Mai | 24 tổ hợp, 23 lỗ hổng, mất tối đa 50.000.000 đ | hết mơ hồ (1 tổ hợp), mất tối đa 7.999.000 đ | 5 hành trình xấu đi: chặn 1, 2, 4, 6; giữ 18 giờ hành trình 3 |
| Ngân hàng số Hải Đăng | 6 tổ hợp, 5 lỗ hổng, 50.000.000 đ | hết mơ hồ (1 tổ hợp), mất tối đa 15.000.000 đ | 1 hành trình xấu đi: chặn hành trình 1 (viện phí 20 triệu) |
| Ví Sen Việt (qua kênh voucher) | 4 tổ hợp, 3 lỗ hổng, 50.000.000 đ | hết mơ hồ (1 tổ hợp), mất tối đa 5.999.000 đ | 1 hành trình xấu đi: giữ 24 giờ hành trình 6 (voucher 12 triệu) |

- Bản vá bỏ chỗ mơ hồ; thước đo là mức mất tối đa giảm từ 50.000.000 đ xuống 7.999.000 đ (Ví Sao Mai), 15.000.000 đ (Hải Đăng), 5.999.000 đ (Sen Việt), không phải "an toàn".
- Mức nền còn lại là mức mất không tránh được trong cấu hình này.

**Hình/biểu đồ:** Bảng trên, thêm ảnh giao diện báo cáo trước/sau [[ẢNH GIAO DIỆN — Hùng chụp]]. Chú thích: "Cấu hình dò mặc định, năng lực mặc định."

**Lời nói:** "Ba mẫu cho thấy ba kiểu kẽ hở. Ở cả ba, bản vá bỏ chỗ mơ hồ và hạ mức mất tối đa nhưng đều có đánh đổi, và RuleGap hiển thị đánh đổi đó."

---

## Slide 8. Vì sao tin được kết quả

**Tiêu đề:** AI đề xuất, máy dò tính, người quyết định

- Máy dò không dùng AI; cùng đầu vào cho đúng cùng kết quả.
- 1.095 kiểm thử tự động đều qua (tại thời điểm nộp).
- Cắt nhánh không đổi kết quả so với dò vét cạn (16 bộ luật ngẫu nhiên thu nhỏ; kiểm thử trong `tests/engine/test_search.py`).
- Cận cắt nhánh có phác thảo chứng minh trong mã (chú thích `_Bound`, `rulegap/engine/search.py`).
- AI chỉ đọc số có sẵn; mọi số tiền do máy tính; người xác nhận từng luật.

**Hình/biểu đồ:** Sơ đồ ba lớp: AI (đề xuất, có nhãn "AI đề xuất") → Người (xác nhận) → Máy dò tất định (tính tiền). Bên cạnh: ô số "1.095 kiểm thử (tại thời điểm nộp)", ô "cắt nhánh không đổi kết quả so với dò vét cạn (16 bộ luật thu nhỏ)". Ghi chú: "Báo cáo luôn có phần chưa kiểm."

**Lời nói:** "Giám khảo có thể hỏi: AI sai thì sao. AI không quyết định số tiền hay kết luận. Số tiền do máy dò tất định tính, và đã được so với dò vét cạn trên các bộ luật nhỏ: cắt nhánh không đổi kết quả."

---

## Slide 9. Đo giá trị của AI và những phần chưa kiểm

**Tiêu đề:** Kết quả đo công bố cả khi chưa tốt; giới hạn nói rõ

| Cách so | Phát hiện đúng | Độ chính xác 5 đầu | Phát hiện thừa (đoạn chặt) | Sửa tay | Thời gian |
|---|---|---|---|---|---|
| 1. Chat AI một lần | [[SỐ LIỆU — cần nguồn/đo]] | [[SỐ LIỆU — cần nguồn/đo]] | [[SỐ LIỆU — cần nguồn/đo]] | không có | [[SỐ LIỆU — cần nguồn/đo]] |
| 2. Mã hóa tay + máy dò | [[SỐ LIỆU — cần nguồn/đo]] | [[SỐ LIỆU — cần nguồn/đo]] | [[SỐ LIỆU — cần nguồn/đo]] | [[SỐ LIỆU — cần nguồn/đo]] | [[SỐ LIỆU — cần nguồn/đo]] |
| 3. RuleGap đầy đủ | [[SỐ LIỆU — cần nguồn/đo]] | [[SỐ LIỆU — cần nguồn/đo]] | [[SỐ LIỆU — cần nguồn/đo]] | [[SỐ LIỆU — cần nguồn/đo]] | [[SỐ LIỆU — cần nguồn/đo]] |

- Số đoạn thử: [[SỐ LIỆU — cần nguồn/đo]] (8 hoặc 6). Chấm: trộn thứ tự, che nhãn nguồn, người chấm là thành viên đội (không độc lập).
- Chưa kiểm: loại luật ngoài lược đồ (vị trí, giờ trong ngày, hành vi bất thường).
- Chưa kiểm: điểm mơ hồ ngoài 5 điểm đã mô hình hóa; dò giới hạn theo cấu hình (6 bước, 6 người nhận (số người nhận có thể hạ về 5, báo cáo ghi rõ), 24 giờ).
- Không kết luận "an toàn"; báo cáo ghi mức nền và phần chưa kiểm.

**Dự phòng cho Hùng:** Nếu chưa đo xong trước 23:59 ngày 03/12: thay bảng bằng một dòng "Chưa đo xong tại thời điểm nộp", giữ ô Chưa kiểm.

**Hình/biểu đồ:** Bảng trên (điền số thật, không đổi kiểu bảng dù kết quả cách 3 không hơn cách 2). Cạnh bảng: khung "Chưa kiểm" bốn dòng.

**Lời nói:** "Chúng tôi đo xem AI thêm được gì so với chat thường và so với mã hóa tay. Kết quả nào cũng đưa lên, kể cả khi không như mong đợi. Phần chưa kiểm được ghi trong mọi báo cáo."

---

## Slide 10. Tiềm năng tác động và lộ trình

**Tiêu đề:** Từ kiểm tra luật một lần tới kiểm tra mỗi lần sửa luật

- Một bộ luật bao phủ mọi tài khoản: một bản vá áp dụng cho mọi khách hàng.
- Chạy lại không tốn lượt AI (máy dò tất định); một mẫu chạy trong vài giây (ví dụ 50 triệu khoảng 1 giây, Ví Sao Mai khoảng 7 giây, đo trên máy phát triển), đủ để kiểm tra trước mỗi lần phát hành luật.
- Cùng cách làm áp dụng cho mọi chính sách tiền ra viết bằng văn bản: ví, ngân hàng số, kênh tiền ra khác.
- Kế hoạch (chưa làm): kiểm thử hồi quy (F9), xuất báo cáo (F10.5), đối chiếu nhiều tài liệu nói trái nhau (E5).
- Dùng thử ngay: https://rulegap-team.duckdns.org (tài khoản dùng thử trong hướng dẫn 1 trang).

**Hình/biểu đồ:** Dòng thời gian 3 mốc: Hiện tại (3 mẫu, dán luật riêng); Tiếp theo (hồi quy, xuất báo cáo, thêm loại luật); Xa hơn (đối chiếu nhiều tài liệu). Link https://rulegap-team.duckdns.org. Đánh dấu rõ mốc nào đã làm, mốc nào là kế hoạch.

**Lời nói:** "Mục tiêu là mỗi lần đội rủi ro sửa luật, họ chạy RuleGap trước khi phát hành. Mời giám khảo mở link và dán luật của chính mình, tổ chức hư cấu."

---

## Cần xác nhận trước khi dàn trang

Hùng kiểm trên bản chạy thật các mô tả giao diện (đăng nhập, hạn mức AI 100/20, chế độ hạn chế, tên 3 mẫu, màn hình phát lại) trước khi xuất PDF.

| Chỗ trống | Vị trí | Người phụ trách | Trạng thái |
|---|---|---|---|
| [[LOGO — Hùng]] | slide_noi_dung.md, slide 1 | Hùng | chưa có |
| Tên đội, tên cuộc thi (dòng nhỏ; placeholder) | slide_noi_dung.md, slide 1 | Hùng | chưa có |
| [[LINK]] và mã QR | slide_noi_dung.md, slide 1 và slide 10 (2 chỗ) | Hùng | link đã có (https://rulegap-team.duckdns.org); mã QR chưa có |
| Ảnh phát lại chuỗi 50 triệu | slide_noi_dung.md, slide 5 | Hùng | chưa chụp |
| [[ẢNH GIAO DIỆN]] báo cáo trước/sau | slide_noi_dung.md, slide 7 | Hùng | chưa chụp |
| Số đo E (bảng cách 1, 2, 3) | slide_noi_dung.md, slide 9 | Hùng | chờ đo; nếu chưa xong dùng dòng "Chưa đo xong tại thời điểm nộp" |
| Link, tài khoản chung, liên hệ đội | huong_dan_1_trang.md, dòng 6, 7, 28 | Hùng | chưa có |
| 1.095 kiểm thử; "khoảng 1 giây"; "khoảng 7 giây" | slide_noi_dung.md, slide 5, 8, 10 | Hoàng | kiểm lại đúng ngày nộp |
| Tài liệu chứng minh cắt nhánh và kiểm thử dò vét cạn có trong repo | slide_noi_dung.md, slide 8 | Hoàng | chờ xác nhận |
