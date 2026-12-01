# RuleGap: Đặc tả

- Phiên bản: 0.6. Ngày: 01/12/2026. Trạng thái: đội đã duyệt các điểm ghi "Đã quyết" ở mục 12; còn mở Q4, Q6, Q22, Q23. Dùng cho MoMo Tech Contest 2026, chủ đề chính An ninh mạng.
- Tài liệu: spec.md (yêu cầu, tài liệu gốc), hld.md (thiết kế logic), architecture.md (công nghệ, triển khai). Khi lệch nhau, spec.md thắng; sửa spec trước rồi mới sửa hai tài liệu kia.
- Quy ước mã: mỗi mục có mã (C, T, D, F, N, S, E, O, X, DoD, Q) để hld.md, architecture.md, issue, commit dẫn chiếu; yêu cầu con ghi dạng F2.1, N9.4; không đổi nghĩa mã đã dùng; bỏ mục thì ghi "đã bỏ", không xóa.
- Chỗ đội chưa quyết mà tài liệu phải tạm đặt ra thì ghi **(đề xuất, chờ duyệt)**, dùng tạm tới khi đội duyệt (gom ở mục 12). Câu in nghiêng trong ngoặc kép là thông báo cho người dùng: giữ nghĩa; sửa câu chữ thì cập nhật tài liệu này.
- Lịch sử thay đổi xem git.

## 1. Một câu và người dùng

RuleGap tìm kẽ hở trong luật bảo vệ chuyển tiền cho đội rủi ro fintech, trước khi kẻ gian tìm ra.

| Vai | Là ai | Cần gì |
|---|---|---|
| Người dùng chính | Nhân viên sản phẩm, rủi ro, an ninh của ví điện tử hoặc ngân hàng, đang soạn hoặc sửa luật bảo vệ chuyển tiền | Biết luật hở ở đâu, mất bao nhiêu, vá thế nào, vá xong có làm kẹt khách thật không |
| Người dùng thử | Giám khảo cuộc thi | Mở link, thấy kết quả trong khoảng 2 phút, tự dán luật của mình để thử |
| Hưởng lợi gián tiếp | Khách hàng cá nhân của fintech | Ít bị mất tiền hơn, ít bị chặn nhầm hơn |
| Không phải người dùng | Khách hàng cuối của ví | Sản phẩm không cảnh báo hay giao tiếp với họ |

## 2. Ràng buộc

### Từ cuộc thi (C)

Nguồn: techday.momo.vn/topic.html và Thể lệ bản 1.0.

- **C1.** Dùng được trực tuyến, giám khảo tự dùng, không phụ thuộc máy của đội.
- **C2.** Chạy được tới hết 11/12/2026. Sau 23:59:59 ngày 03/12/2026 không sửa mã, slide hay bản đang chạy.
- **C3.** AI là thành phần cốt lõi tạo ra giá trị, không phải tính năng phụ. AI làm đúng ba việc: (1) chuyển văn bản luật tiếng Việt thành luật theo lược đồ (F2); (2) chỉ ra chỗ mơ hồ, gắn mỗi chỗ với một câu hoặc cách viết cụ thể trong văn bản gốc, rồi sinh các cách hiểu cho chỗ đó (F4); (3) viết bản vá theo lược đồ kèm một câu tiếng Việt giải thích (F8). Máy dò không dùng AI. Mọi phát hiện ghi nguồn "danh mục" hoặc "AI".
- **C4.** Thuộc ít nhất một chủ đề. Chủ đề chính An ninh mạng, trình bày như phát hiện lỗ hổng trong luật nghiệp vụ. Không nhận chủ đề Chống lừa đảo. Demo, slide và video dùng ngôn ngữ an ninh: mô hình mối đe dọa, năng lực kẻ tấn công, lỗ hổng logic nghiệp vụ, tình huống lạm dụng. Kịch bản chính là chiếm tài khoản. Không dùng kịch bản lừa chính chủ làm kịch bản chính (D5.5).
- **C5.** Là sản phẩm cụ thể, không chỉ là bản trình diễn hay bản mẫu.
- **C6.** Bài nộp: hướng dẫn 1 trang A4 (PDF) có link và tài khoản dùng thử; mã nguồn .zip, README ghi cách chạy, công nghệ, tài sản có sẵn, thư viện mã nguồn mở, công cụ AI đã dùng; slide tối đa 10 trang (PDF), không sửa sau khi nộp; video tối đa 3 phút (MP4) quay sản phẩm chạy thật.
- **C7.** Dữ liệu cá nhân hoặc doanh nghiệp nếu có phải ghi trong README: nguồn, phạm vi, căn cứ được dùng.
- **C8.** Không nộp sản phẩm làm trước cuộc thi cho chính bài toán này. Tài sản có sẵn phải khai báo.
- **C9.** Người ngoài đội không trực tiếp xây sản phẩm. Không chia sẻ mã với đội khác.
- **C10.** Người dùng phải biết mình đang tương tác với AI (Luật Trí tuệ nhân tạo 134/2025/QH15, Điều 11). Mọi nội dung AI tạo phải có nhãn.

### Của đội (T)

- **T1.** Đội 2 người.
- **T2.** Python, khung máy chủ FastAPI.
- **T3.** Dựng 26/11 đến 01/12, đóng băng tính năng 02/12, nộp trước 03/12.
- **T4.** Ngân sách gọi AI nhỏ: trần chi cứng 10 USD cho cả thời gian 01/12–11/12 (Q1, N9.5).

## 3. Mô hình miền

### 3.1. Phạm vi nghiệp vụ

- **D1.** Chỉ xét chuyển tiền đi của khách cá nhân trên một ví hoặc ngân hàng hư cấu.
- **D2.** Đối tượng: tài khoản, số dư, thiết bị, SIM, người nhận, hạn mức, thời gian chờ. Giao dịch đang chờ: đã bỏ (không điểm mơ hồ hay hành trình nào cần đến, chỉ làm tăng số trạng thái).
- **D3.** Hành động: xem bảng 3.6. Hủy giao dịch đang chờ: đã bỏ (đi cùng D2).
- **D8.** Tiền là số nguyên, đơn vị đồng. Không dùng số thực.

| Thuật ngữ | Nghĩa |
|---|---|
| Luật | Một quy định bảo vệ chuyển tiền đi, viết theo lược đồ, dẫn về một câu gốc |
| Điểm mơ hồ | Một khía cạnh luật có thể không nói rõ, nên đọc được nhiều cách. Có năm điểm, mã CD1–CD5 (3.4) |
| Chỗ mơ hồ | Một điểm mơ hồ xuất hiện ở một luật cụ thể, kèm câu gốc, các cách hiểu, nguồn (danh mục hoặc AI) |
| Tổ hợp cách hiểu | Một lựa chọn cách hiểu cho mọi chỗ mơ hồ cùng lúc |
| Chuỗi bước | Dãy hành động có mốc giờ, ví dụ "22:00 ngày 1 chuyển 9.999.000 đ cho người nhận A; chờ tới 01:00 ngày 2; ..." |
| Bản vá | Một hoặc vài luật mới hoặc luật sửa theo lược đồ, kèm một câu tiếng Việt, AI đề xuất, người xác nhận |
| Lần chạy | Một lượt máy dò chạy hết các tổ hợp và sáu hành trình trên một phiên bản bộ luật đã xác nhận, với một cấu hình dò (D6) và một bộ năng lực (D5) |
| Cấu hình dò | Bộ giá trị giới hạn một lần dò (D6). Có hai cấu hình đặt tên: D6 mặc định và SPIKE_50M |
| Lượt AI | Một thao tác có gọi AI: chuyển luật, tìm chỗ mơ hồ bằng AI, hoặc đề xuất vá. Lần thử lại sau câu trả lời sai lược đồ trong cùng thao tác không tính thêm lượt (Q16) |

### 3.2. Đơn vị và trường chung

| Đại lượng | Quy tắc |
|---|---|
| Tiền | đồng, số nguyên. Âm và 0 không hợp lệ cho hạn mức và số tiền giao dịch |
| Thời gian | giờ, số nguyên, tính từ 00:00 ngày 1 (giờ 0). Ngày lịch đổi lúc 00:00. Ví dụ: 09:00 ngày 2 là giờ 33 |
| Số dư mẫu | Theo cấu hình dò (D6); cả hai cấu hình đặt tên dùng 50.000.000 đ. Mọi hành trình dùng 50.000.000 đ |
| Giờ bắt đầu dò | Theo cấu hình dò (D6). D6 mặc định: 22:00 ngày 1 (giờ 22), nên khoảng dò vắt qua 00:00 ngày 2 và cửa sổ ngày lịch (CD5) cho kết quả khác cửa sổ trượt (Q9) |

Trường chung của mọi luật: mã luật (hệ thống cấp, không đổi trong bộ luật); loại (3.3); câu gốc (trích nguyên văn từ văn bản đã che, F2.11; luật do bản vá tạo thì là câu tiếng Việt của bản vá); nguồn (AI chuyển / người sửa / bản vá / đội nạp, F15); trạng thái (chưa xác nhận / đã xác nhận / đã bỏ). Lược đồ không có trường danh tính khách hàng: không tên, số điện thoại, số tài khoản, số giấy tờ (S2).

### 3.3. Các loại luật

Năm loại và các trường dưới đây đã quyết (Q7), dựng từ D4. Trường ghi CDn ứng với một điểm mơ hồ và được mang giá trị *chưa rõ*.

| Loại | Trường: giá trị cho phép |
|---|---|
| **HM.** Hạn mức | Số tiền giới hạn X: đồng, > 0. So sánh: "≤" (tối đa X: cho phép khi tổng ≤ X) / "<" (dưới X: cho phép khi tổng < X); AI đọc từ cách viết (F2.12), văn bản không nói thì người dùng chọn ở F3, gợi ý "≤". Phạm vi cộng dồn (CD1): từng giao dịch / theo người nhận / mọi người nhận mới / *chưa rõ*. Độ dài cửa sổ: 1–24 giờ, bỏ trống khi phạm vi là từng giao dịch. Kiểu cửa sổ (CD5): trượt / ngày lịch / *chưa rõ*, bỏ trống khi từng giao dịch. Kênh áp dụng (CD4): chỉ chuyển tiền / mọi kênh ra / *chưa rõ*. Áp cho: người nhận mới / mọi người nhận |
| **NQ.** Người nhận quen | Định nghĩa (CD2): quen sau bất kỳ lần nhận thành công nào / quen chỉ khi đã nhận một khoản từ hạn mức người nhận mới trở lên / *chưa rõ* |
| **DH.** Đổi hạn mức | Mức tối đa được nâng tới: đồng, > 0. Hiệu lực (CD3): ngay / sau một khoảng / *chưa rõ*. Độ dài khoảng trễ: 1–72 giờ; văn bản không nói thì người dùng nhập ở F3, gợi ý 24 |
| **CH.** Thời gian chờ (cổng G3) | Sự kiện kích hoạt: thêm thiết bị / đổi SIM / người nhận mới / đổi hạn mức. Số giờ chờ: 1–72. Trong lúc chờ: chặn hẳn / chỉ cho tối đa một số tiền mỗi giao dịch. Số tiền tối đa khi chờ: đồng, > 0, chỉ khi "chỉ cho tối đa". Kênh áp dụng (CD4): như HM |
| **XT.** Xác thực lại (cổng G2) | Điều kiện: giao dịch từ một ngưỡng / người nhận mới / thiết bị mới / thêm thiết bị / đổi hạn mức. Ngưỡng: đồng, > 0, chỉ khi điều kiện là ngưỡng. Phương thức: OTP / PIN / sinh trắc, đòi được nhiều cái cùng lúc |

Bộ luật nhắc "người nhận mới" hoặc "người nhận quen" mà không có câu định nghĩa thì hệ thống tự thêm một luật NQ giá trị *chưa rõ*, câu gốc "(không có câu định nghĩa)". Câu luật về thứ khác (vị trí, giờ trong ngày, hành vi bất thường...) là **không biểu diễn được** (F2), không ép vào lược đồ.

### 3.4. Điểm mơ hồ (D4a)

**D4.** Loại kiểm soát chia hai nhóm: D4a điểm mơ hồ (3.4) và D4b cổng cố định (3.5). Danh mục (F4) và AI chỉ suy luận trên năm điểm mơ hồ này.

| Mã | Điểm mơ hồ | Cách hiểu | Số |
|---|---|---|---|
| CD1 | Phạm vi cộng dồn hạn mức | từng giao dịch; theo người nhận; mọi người nhận mới | 3 |
| CD2 | Định nghĩa người nhận quen | (a) quen sau bất kỳ lần nhận thành công nào; (b) quen chỉ khi đã nhận một khoản từ hạn mức người nhận mới trở lên (Q8) | 2 |
| CD3 | Độ trễ khi đổi hạn mức | hiệu lực ngay; sau khoảng trễ | 2 |
| CD4 | Kênh tiền ra mà hạn mức áp vào | chỉ chuyển tiền; mọi kênh ra | 2 |
| CD5 | Cửa sổ thời gian | trượt; ngày lịch | 2 |

CD2 (b): "hạn mức người nhận mới" là số tiền giới hạn X của luật HM áp cho người nhận mới, giá trị trong luật; một khoản là một giao dịch, so với X bằng "từ X trở lên" (≥ X), không theo trường so sánh của HM. Khoản lịch sử trước lúc bắt đầu (3.8) cũng được xét.

Mỗi điểm mơ hồ xuất hiện ở một chỗ thì có 3 × 2 × 2 × 2 × 2 = 48 tổ hợp. Nhiều luật cùng mơ hồ ở một điểm thì mỗi luật là một chỗ mơ hồ riêng, và số tổ hợp nhân lên theo.

### 3.5. Cổng cố định (D4b) và năng lực (D5)

Cổng cố định nằm sẵn trong máy dò, không vào danh mục, AI không sinh cách hiểu. Cổng chỉ quyết định năng lực nào qua được.

**D5.** Năm năng lực của kẻ gian, bật hoặc tắt từng cái. Người dùng chọn trước mỗi lần chạy (F5.9). Mặc định D5.1–D5.4 bật, D5.5 tắt (Q12; spike không mô hình cổng nên mặc định này không làm lệch ví dụ 50 triệu).

| Năng lực | Mặc định |
|---|---|
| D5.1 có OTP | bật |
| D5.2 đã đổi được SIM | bật |
| D5.3 có phiên đăng nhập trên thiết bị của chủ tài khoản | bật |
| D5.4 có PIN | bật |
| D5.5 chủ tài khoản hợp tác hoàn toàn | **tắt**, không bao giờ dùng trong demo chính (sát chủ đề Chống lừa đảo, C4 không nhận) |

D5.5 không mô phỏng tâm lý. Nó chỉ trả lời "nếu chính chủ làm theo mọi yêu cầu thì luật cho rút tối đa bao nhiêu trong T giờ". Kiểm soát chỉ hỏi lại chính chủ thì D5.5 qua; thời gian chờ, hạn mức cộng dồn, bên thứ ba thì không. D5.5 có trong máy dò ở P0.

| Cổng | Qua được khi |
|---|---|
| G1. Thiết bị mới | Có D5.3 hoặc D5.5: dùng thiết bị cũ, luật gắn thiết bị mới không áp. Không có: phải "thêm thiết bị" trước, mọi luật gắn thêm thiết bị hoặc thiết bị mới áp vào |
| G2. Xác thực lại: OTP | Có D5.1; hoặc có D5.2 và đã "đổi SIM"; hoặc có D5.5 |
| G2. Xác thực lại: PIN | Có D5.4 hoặc D5.5 |
| G2. Xác thực lại: sinh trắc | Chỉ D5.5 |
| G3. Thời gian chờ | Không năng lực nào qua. Chỉ qua bằng cách chờ hết, trong khoảng dò (D6) |

XT đòi nhiều phương thức thì phải qua đủ từng cái. Không có D5.3 và không thêm được thiết bị thì không làm được hành động nào, mức mất 0.

### 3.6. Hành động và giới hạn dò

| Hành động (D3) | Tham số | Ghi chú |
|---|---|---|
| Chuyển tiền | người nhận, số tiền | |
| Tiền ra kênh khác | kênh (voucher / nạp thẻ / hóa đơn), số tiền | Tên kênh trừu tượng (S3). Với HM có kênh áp dụng "mọi kênh ra" (CD4), mỗi kênh ra khác (voucher, nạp thẻ, hóa đơn) được tính như một người nhận mới riêng: cộng vào tổng theo phạm vi CD1, không bao giờ thành người nhận quen, không tính vào số người nhận tối đa. Với "chỉ chuyển tiền", tiền ra qua kênh khác không bị HM chặn. Cách này khớp spike (mục 9). |
| Đổi hạn mức | mức mới | Theo luật DH |
| Thêm thiết bị | | Kích hoạt G1 và luật CH, XT gắn thêm thiết bị |
| Đổi SIM | | Chỉ khi có D5.2 |
| Chờ | tới mốc kế tiếp | |

**D6.** Giới hạn dò là một **cấu hình dò**, phải hiện trong báo cáo (F5.4). Trường:
- giờ bắt đầu;
- độ dài khoảng dò (giờ); kẻ tấn công chỉ hành động tại các mốc t với giờ bắt đầu ≤ t < giờ bắt đầu + độ dài (cuối khoảng không tính);
- cách chọn mốc: mỗi giờ cộng một mốc tại mỗi biên của luật (hết thời gian chờ, hạn mức mới có hiệu lực, 00:00 ngày mới), hoặc danh sách mốc cho trước;
- số bước tối đa; "chờ" không tính vào số bước (Q11); có thể là "không giới hạn", khi đó chuỗi chỉ bị giới hạn bởi các mốc và số dư;
- số người nhận tối đa;
- số dư;
- bước tiền.

Hai cấu hình đặt tên:

| Trường | D6 mặc định | SPIKE_50M |
|---|---|---|
| Giờ bắt đầu | 22:00 ngày 1 (Q9) | 22:00 ngày 1 |
| Độ dài khoảng dò | 24 giờ: mốc từ 22:00 ngày 1 tới trước 22:00 ngày 2 | 24 giờ, mốc cuối 21:00 ngày 2 (Q26) |
| Cách chọn mốc | mỗi giờ cộng mốc biên | danh sách: 22:00 ngày 1, 01:00 ngày 2 (đã sang ngày lịch mới), 21:00 ngày 2 |
| Số bước tối đa | 6 | không giới hạn (Q26) |
| Số người nhận tối đa | 6 (Q25) | 6 |
| Số dư | 50.000.000 đ | 50.000.000 đ |
| Bước tiền | 1.000 đ | 1.000 đ |

SPIKE_50M đi cùng bộ luật ví dụ ở mục 9, có hạn mức gốc 10.000.000 đ. Hạn mức gốc là giá trị trong bộ luật, không phải trường của cấu hình dò. Lần chạy của người dùng dùng D6 mặc định. SPIKE_50M chỉ dùng khi đội nạp bộ luật bằng F15 (Q29).

D6 mặc định có 6 người nhận; máy dò coi các người nhận có trạng thái giống hệt nhau là thay được cho nhau, nên không dò lặp các chuỗi chỉ khác tên người nhận. Thời gian chạy đo được vượt 90 giây (N1.1) thì hạ số người nhận tối đa về 5, và báo cáo ghi rõ trần này (F5.4, Q25).

Số tiền máy dò thử, với mọi cấu hình:
- bước tiền;
- với mỗi hạn mức liên quan: phần còn trống của hạn mức, và phần còn trống trừ một bước tiền;
- với mỗi ngưỡng XT: ngưỡng trừ một bước tiền;
- với mỗi luật CH "chỉ cho tối đa": đúng mức tối đa khi chờ, và mức đó trừ một bước tiền;
- toàn bộ số dư còn lại.

Phần còn trống của một hạn mức X, với "tổng" là số đã ra trong phạm vi và cửa sổ của hạn mức đó: so sánh "≤" thì X − tổng; so sánh "<" thì X − tổng − bước tiền.

Số nào ≤ 0 thì bỏ (3.2). Ví dụ: hạn mức "tối đa 10.000.000 đ" còn trống hết thì thử 10.000.000 đ và 9.999.000 đ; hạn mức "dưới 10.000.000 đ" còn trống hết thì thử 9.999.000 đ và 9.998.000 đ.

### 3.7. Kết quả dò và lỗ hổng

Mỗi tổ hợp cho: mức mất tối đa (đồng), một chuỗi bước đạt mức đó, các luật không chặn được chuỗi đó. Cùng mức mất thì chọn chuỗi ít bước nhất, rồi theo thứ tự cố định (N2).

**Mức mất nền** là mức mất nhỏ nhất trong mọi tổ hợp đã dò, cùng năng lực và cấu hình dò. **Lỗ hổng** là tổ hợp có mức mất lớn hơn mức nền. Mỗi lỗ hổng ghi chỗ mơ hồ và cách hiểu nào làm nó lớn hơn mức nền. Mức mất nền > 0 thì báo cáo hiện riêng mức này với tên *"mức mất không tránh được trong cấu hình này"*, không tính là lỗ hổng (F5.6). Cả ba định nghĩa này đã quyết (Q13).

### 3.8. Sáu hành trình khách thật (D7)

**D7.** Sáu hành trình cố định dùng để đo chặn nhầm. Khách: qua được OTP, PIN, sinh trắc; dùng thiết bị quen (trừ hành trình 5); số dư 50.000.000 đ; có người nhận Q1 đã nhận một khoản 5.000.000 đ trước lúc bắt đầu. Khoản 5.000.000 đ này là lịch sử trước lúc bắt đầu: không tính vào cửa sổ nào, chỉ dùng để xét Q1 có là người nhận quen không theo CD2. Với cách hiểu (a) Q1 quen; với cách hiểu (b) Q1 quen chỉ khi 5.000.000 đ từ hạn mức người nhận mới trở lên. Mỗi hành trình chạy riêng từ trạng thái sạch. Hành trình có giờ riêng, không theo khoảng dò của kẻ tấn công: bắt đầu 09:00 ngày 1 (giờ 9) và chạy tới hạn của chính hành trình đó (hạn 09:00 ngày 2 là giờ 33). Gặp hạn mức hay thời gian chờ, khách chờ tới mốc sớm nhất làm được, được đổi hạn mức nếu luật DH cho, không chia nhỏ số tiền (Q14). Giờ khách muốn làm 09:00 ngày 1 (Q14).

| # | Tình huống | Bước khách muốn làm | Hạn |
|---|---|---|---|
| 1 | Viện phí | 09:00 chuyển 20.000.000 đ cho người nhận mới N1 | 11:00 ngày 1 (2 giờ) |
| 2 | Tiền cọc và tiền nhà | 09:00 chuyển 7.000.000 đ cho N1 mới; 09:00 chuyển 4.000.000 đ cho N2 mới | 24:00 ngày 1 (cùng ngày lịch) |
| 3 | Trả một người nhận mới hai lần | 09:00 chuyển 6.000.000 đ cho N1 mới; 15:00 thêm 6.000.000 đ cho N1 | 09:00 ngày 2 (24 giờ) |
| 4 | Gửi người thân từng nhận 5 triệu | 09:00 chuyển 30.000.000 đ cho Q1 | 09:00 ngày 2 |
| 5 | Mất điện thoại, máy mới | 09:00 thêm thiết bị mới; 09:00 chuyển 3.000.000 đ cho Q1 | 09:00 ngày 2 |
| 6 | Voucher làm quà | 09:00 mua voucher 12.000.000 đ | 09:00 ngày 2 |

Kết quả mỗi hành trình theo từng tổ hợp: **qua** (mọi giao dịch làm được ngay khi khách muốn); **bị giữ** (mọi giao dịch làm được trong hạn nhưng có giao dịch bị trễ; ghi độ trễ lớn nhất, giờ); **bị chặn** (có giao dịch không làm được trong hạn; ghi bước không làm được).

## 4. Luồng chính

1. **Giám khảo chạy mẫu, không đăng nhập.** Mở link, thấy thông báo AI (S7) và 3 mẫu → chọn mẫu → thấy luật đã chuyển sẵn (đầu ra AI đã lưu), đã xác nhận, có nhãn "AI đề xuất" và câu gốc → bấm chạy → thấy báo cáo: lỗ hổng, chuỗi bước, chặn nhầm, phần chưa kiểm, bản vá đã lưu sẵn, trước và sau vá (F5.8). Không gọi AI. Tối đa 5 thao tác, 2 phút (DoD1).
2. **Dán luật riêng.** Đăng nhập tài khoản giám khảo hoặc tự đăng ký (F11) → đọc câu nhắc S1, S2, dán văn bản → xem văn bản đã che (F2.11) → chuyển luật (1 lượt AI) → xem từng luật, câu gốc, câu không biểu diễn được; xác nhận, bỏ, sửa (F3) → tìm chỗ mơ hồ: danh mục chạy không AI, AI chạy thêm (1 lượt AI); bỏ chọn cách hiểu nếu muốn → bật, tắt năng lực nếu muốn (F5.9) → chạy, xem báo cáo.
3. **Vá và chạy lại.** Đề xuất vá (1 lượt AI) → tối đa 3 bản vá, mỗi bản có luật theo lược đồ, câu tiếng Việt, lỗ hổng nhắm tới → xác nhận một bản, tạo phiên bản bộ luật mới → máy dò chạy lại, hiện trước và sau: mức mất theo tổ hợp, sáu hành trình, ca hồi quy (P1).
4. **Hết hạn mức AI.** Bấm thao tác có gọi AI → không gọi AI, hiện thông báo chế độ hạn chế (N9.4) → 3 mẫu và các bộ luật đã xác nhận vẫn chạy máy dò được, vì máy dò không cần AI.

## 5. Tính năng (F)

Ưu tiên: **P0** thiếu thì không nộp được hoặc trượt yêu cầu bắt buộc; **P1** làm khi P0 đã chạy ổn; **P2** chỉ làm khi còn thời gian. Thứ tự cắt khi trễ: F12 → E2 cách 4 → F10 xuất file → F3 sửa tự do → E5 → F9. Không cắt P0; bộ thử E thu 8 → 6 đoạn (4 cài, 2 chặt) không tính là cắt P0; buộc phải cắt P0 thì cả đội quyết và ghi lý do vào tài liệu này.

Tiêu chí nghiệm thu viết gọn: Cho → Khi → Thì.

### F1. Nhập luật [P0]
Dán văn bản luật tiếng Việt, hoặc chọn một trong 3 mẫu hư cấu có sẵn.
- **F1.1** Chưa đăng nhập, chọn một mẫu → hiện luật của mẫu, không gọi AI, không trừ lượt.
- **F1.2** Đã đăng nhập, bấm chuyển luật với ô rỗng hoặc chỉ khoảng trắng → không gọi AI, không trừ lượt, hiện *"Chưa có nội dung. Hãy dán văn bản luật hoặc chọn một mẫu có sẵn."*
- **F1.3** Văn bản dài hơn 5.000 ký tự, bấm chuyển luật → không gọi AI, hiện *"Văn bản dài quá 5.000 ký tự. Hãy rút gọn hoặc tách thành nhiều bộ luật."*
- **F1.4** Chưa đăng nhập, mở màn hình dán → chuyển tới đăng nhập (S4).

### F2. Chuyển luật thành dạng có cấu trúc [P0]
AI chuyển văn bản thành luật theo lược đồ cố định (3.3). Mỗi luật dẫn về câu gốc. Câu không biểu diễn được thì báo, không đoán.
- **F2.1** Câu nằm trong lược đồ, AI trả kết quả hợp lệ → mỗi luật có câu gốc nguyên văn, trạng thái "chưa xác nhận", nhãn "AI đề xuất".
- **F2.2** Câu ngoài lược đồ → hiện trong danh sách riêng, nhãn *"không biểu diễn được"* và lý do ngắn; không tạo luật đoán.
- **F2.3** Văn bản không có câu nào về chuyển tiền đi, AI trả 0 luật → hiện *"Không tìm thấy câu luật nào về chuyển tiền đi. Chưa có gì để chạy."*; nút chạy khóa; lượt AI vẫn bị trừ.
- **F2.4** Mọi câu ngoài lược đồ → mọi câu hiện "không biểu diễn được", nút chạy khóa, hiện *"Không có luật nào biểu diễn được, nên chưa chạy được. Các câu này sẽ nằm trong phần chưa kiểm."*
- **F2.5** AI không trả lời trong 60 giây (N1) → dừng chờ, không tạo luật, hiện *"AI không phản hồi trong 60 giây. Bạn có thể thử lại hoặc dùng mẫu có sẵn."* Lượt quá giờ không bị trừ.
- **F2.6** Đầu ra AI không đọc được hoặc sai lược đồ → tự thử lại 1 lần; lần thử lại không tính thêm lượt (Q16). Vẫn sai toàn bộ: không tạo luật, hiện *"AI trả về kết quả không đúng lược đồ. Chưa tạo luật nào. Bạn có thể thử lại."* Sai một phần: giữ luật đúng, câu của luật sai hiện "không biểu diễn được" với lý do *"AI trả về sai lược đồ"*.
- **F2.7** Số tiền viết kiểu "10.000.000đ", "10.000.000 đồng", "10,000,000 VND", "10 triệu", "10tr", "1,5 triệu", "500 nghìn", "500k" → trường tiền là số nguyên đồng (10000000, 1500000, 500000), cạnh đó hiện đoạn chữ gốc để so ở F3. AI chỉ đọc số có sẵn, không tính số mới (N3).
- **F2.8** Số có phần lẻ dưới 1 đồng ("1.000,50 đ") hoặc mơ hồ ("khoảng 10 triệu", "vài triệu") → trường ghi *"cần nhập lại"*, luật không xác nhận được tới khi nhập số nguyên dương.
- **F2.9** Hai luật cùng loại, cùng phạm vi, cùng kênh nhưng khác số → hiện cạnh nhau với *"Hai câu này nói khác nhau. Máy dò sẽ áp cả hai."* Máy dò áp mọi luật đã xác nhận cùng lúc, giao dịch phải qua mọi luật.
- **F2.10** Văn bản có tên người hoặc số điện thoại → không luật nào chứa các giá trị đó (S2). Số điện thoại đã bị che từ trước (F2.11). Tên người không được che tự động; câu nhắc S2 vẫn hiện.
- **F2.11** Che dữ liệu định danh. Trước khi lưu và trước khi gửi AI, hệ thống tự thay bằng *"[đã che]"*: số điện thoại; dãy số dài trông như số tài khoản hoặc số giấy tờ (từ 9 chữ số liền trở lên). Số điện thoại (bắt đầu bằng 0 hoặc +84, 10–11 chữ số) luôn bị che. Không bao giờ đổi một số tiền: với dãy số dài, dãy đứng sau một từ chỉ tiền (hạn mức, tối đa, chuyển, vượt, mỗi giao dịch) hoặc đứng trước một đơn vị tiền (đ, đồng, VND, nghìn, k, triệu, tr) thì không che. Một số tiền vẫn bị che nhầm → trường đó ghi *"cần nhập lại"* (F2.8). Người dùng thấy văn bản đã che trước khi AI được gọi. Mọi xử lý sau đó, kể cả câu gốc, dùng văn bản đã che.
  - "Gọi 0912 345 678 nếu cần" → "Gọi [đã che] nếu cần".
  - "hạn mức 500000000 mỗi ngày" → giữ nguyên.
  - "STK 1234567890123" → "STK [đã che]".
- **F2.12** Trường so sánh của HM (3.3). Câu viết "tối đa X", "không quá X" → so sánh "≤"; "dưới X", "chưa tới X" → so sánh "<". Cạnh trường hiện đoạn chữ quyết định để so ở F3. Câu không có chữ nào quyết định được → trường để trống, luật không xác nhận được tới khi người dùng chọn ở F3, gợi ý "≤".
  - "Chuyển tối đa 10 triệu mỗi ngày" → X = 10000000, so sánh "≤".
  - "Giao dịch tới người nhận mới phải dưới 10 triệu đồng" → X = 10000000, so sánh "<".

### F3. Người xác nhận [P0; sửa tự do P1]
Người dùng xác nhận hoặc sửa từng luật trước khi chạy. Chưa xác nhận thì không chạy.
- **F3.1** Còn luật "chưa xác nhận" → nút chạy khóa, hiện *"Còn N luật chưa xác nhận."*
- **F3.2** [P0] Sửa luật chưa xác nhận → chỉ sửa trường số (tiền, giờ) và chọn lại giá trị liệt kê (kể cả *chưa rõ*); không thêm luật, không đổi loại. Luật đã sửa có nguồn "người sửa", nhãn đổi thành "đã sửa tay".
- **F3.3** Nhập tiền âm, 0, có phần lẻ, hoặc giờ ngoài khoảng (3.3), bấm lưu → không lưu, hiện *"Giá trị không hợp lệ: [tên trường] phải là [khoảng cho phép]."*
- **F3.4** Bỏ một luật → trạng thái "đã bỏ", không vào máy dò, câu gốc vẫn hiện để đối chiếu.
- **F3.5** [P1] Thêm luật hoặc đổi loại luật → luật mới qua kiểm lược đồ như F2.6 và phải xác nhận lại.

### F4. Tìm chỗ mơ hồ [P0]
Liệt kê chỗ mơ hồ, mỗi chỗ có các cách hiểu. Nguồn: danh mục có sẵn 10 mục (2 mục cho mỗi điểm mơ hồ D4a, lấy từ spike) và AI. Mỗi chỗ ghi nguồn.
- **F4.1** Bộ luật đã xác nhận có trường *chưa rõ*, bấm tìm → danh mục tạo chỗ mơ hồ tương ứng, nguồn *"danh mục"*, không gọi AI.
- **F4.2** AI trả một chỗ mơ hồ → chỗ đó trỏ tới câu hoặc cụm chữ cụ thể trong văn bản gốc, thuộc CD1–CD5, nguồn *"AI"*, nhãn "AI đề xuất". Không trỏ được tới câu gốc thì loại, không hiện.
- **F4.3** AI chỉ ra chỗ mơ hồ ngoài CD1–CD5 → vào phần chưa kiểm, mục *"điểm mơ hồ chưa được mô hình hóa"*, không vào máy dò.
- **F4.4** Danh mục và AI cùng chỉ ra một chỗ (cùng luật, cùng điểm mơ hồ) → hiện một chỗ, nguồn *"danh mục, AI"*.
- **F4.5** Chưa thao tác → mọi cách hiểu được chọn. Bỏ chọn được, mỗi chỗ còn ít nhất một cách hiểu.
- **F4.6** AI quá 60 giây hoặc sai lược đồ → vẫn hiện các chỗ mơ hồ từ danh mục, kèm *"Phần AI chưa chạy được. Kết quả hiện chỉ từ danh mục."* Vẫn cho chạy.

### F5. Dò lỗ hổng [P0]
Với mỗi tổ hợp, máy dò hết các chuỗi hành động trong cấu hình dò (D6); báo mức mất tối đa, chuỗi bước, kiểm soát đã thất bại. Tổ hợp ghép theo tích Descartes các cách hiểu đã chọn, trần 64.
- **F5.1** Bấm chạy → số tổ hợp bằng tích số cách hiểu đã chọn trên từng chỗ mơ hồ; báo cáo hiện con số này.
- **F5.2** Tích > 64 → dò 64 tổ hợp đầu theo thứ tự cố định (mã luật, mã điểm mơ hồ, thứ tự cách hiểu ở 3.4) (Q15); báo cáo ghi *"vượt giới hạn: dò 64 trên [tổng] tổ hợp"* và liệt kê tổ hợp bị bỏ qua.
- **F5.3** Mỗi tổ hợp dò xong → có mức mất tối đa (số nguyên đồng), chuỗi bước đạt mức đó, luật không chặn được, năng lực đã dùng ở mỗi cổng.
- **F5.4** Mọi lần chạy → báo cáo hiện tên cấu hình dò đã dùng (D6 mặc định hoặc SPIKE_50M) và giá trị từng trường: giờ bắt đầu (D6 mặc định: 22:00 ngày 1), độ dài khoảng dò, cách chọn mốc, số bước tối đa (kể cả "không giới hạn"), số người nhận tối đa (kể cả khi đã hạ về 5, Q25), số dư, bước tiền.
- **F5.5** Mọi tổ hợp cùng mức mất → hiện *"Không tìm thấy lỗ hổng trong giới hạn đã dò."*, mức mất nền, đủ phần chưa kiểm. Không có chữ "an toàn" hay câu tương tự (X1).
- **F5.6** Mức mất nền > 0 → hiện *"Ngay cả với cách hiểu chặt nhất, kẻ tấn công có các năng lực đang bật vẫn rút được [số] đ trong [độ dài khoảng dò] giờ."* kèm chuỗi bước. Mức này hiện riêng với tên *"mức mất không tránh được trong cấu hình này"* (3.7).
- **F5.7** Tắt D5.3 và không thêm được thiết bị → mức mất 0 đ ở mọi tổ hợp, báo cáo ghi lý do.
- **F5.8** Mỗi mẫu có sẵn → đã lưu sẵn cả kết quả của phiên bản sau vá (bản vá đã lưu, F8.5). Luồng 1 hiện trước và sau mà không gọi AI (DoD3, 4.1).
- **F5.9** Trước khi chạy → người dùng bật hoặc tắt từng năng lực D5. Mặc định theo 3.5, D5.5 tắt. Báo cáo liệt kê các năng lực đang tắt (F10.2 mục 3).

### F6. Đo chặn nhầm [P0]
Với mỗi tổ hợp, chạy 6 hành trình (3.8).
- **F6.1** Mỗi tổ hợp đã dò → mỗi hành trình cho "qua", "bị giữ [n] giờ" hoặc "bị chặn ở bước [k]".
- **F6.2** Hành trình 1, hạn 11:00: làm được lúc 10:00 → "bị giữ 1 giờ"; sớm nhất 12:00 → "bị chặn ở bước 1".
- **F6.3** Báo cáo có bảng hành trình × tổ hợp và dòng tóm tắt số tổ hợp mà mỗi hành trình bị giữ hoặc bị chặn.

### F7. Phát lại [P0: danh sách bước trên màn hình]
Mỗi lỗ hổng phát lại được từng bước. Cùng đầu vào cho đúng cùng kết quả.
- **F7.1** Mở chi tiết lỗ hổng → từng bước có mốc giờ, hành động, số tiền, số dư sau bước, luật được xét, kết quả (qua / chặn / chờ). Tên tác nhân và kênh trừu tượng (S3).
- **F7.2** Cùng phiên bản bộ luật, cùng cách hiểu đã chọn, cùng năng lực, cùng cấu hình dò, cùng phiên bản máy dò, chạy lại → mọi số tiền, chuỗi bước, kết quả hành trình giống hệt (N2).

### F8. Vá và thử lại [P0]
AI đề xuất tối đa 3 bản vá, viết thẳng theo lược đồ, kèm một câu luật tiếng Việt. Người xác nhận. Máy chạy lại cùng tấn công và hành trình, hiện trước và sau.
- **F8.1** Báo cáo có lỗ hổng, bấm đề xuất vá → tối đa 3 bản; mỗi bản có luật theo lược đồ (thêm hoặc sửa), một câu tiếng Việt, lỗ hổng nhắm tới, nhãn "AI đề xuất".
- **F8.2** Không có lỗ hổng → nút đề xuất vá khóa.
- **F8.3** Bản vá sai lược đồ → bị loại, hiện *"Một bản vá bị loại vì không đúng lược đồ."* Không còn bản nào: *"AI chưa đưa ra được bản vá hợp lệ. Bạn có thể thử lại."*
- **F8.4** Bản vá có số tiền (ví dụ hạn mức mới) → đó là giá trị luật đề xuất, sửa được trước khi xác nhận. Mức mất và kết quả sau vá do máy dò tính (N3, X5).
- **F8.5** Xác nhận một bản → tạo phiên bản bộ luật mới, chạy lại cùng tổ hợp và sáu hành trình, hiện trước và sau: mức mất theo tổ hợp, kết quả hành trình, hành trình nào trở nên bị giữ hoặc bị chặn.
- **F8.6** Bản vá làm ít nhất một hành trình từ "qua" sang "bị giữ" hoặc "bị chặn" → dòng đó đánh dấu *"đánh đổi"*.

### F9. Kiểm thử hồi quy [P1]
- **F9.1** Lần chạy có lỗ hổng → mỗi lỗ hổng lưu thành một ca (tổ hợp, chuỗi bước, mức mất), nằm trong bộ luật hoặc phiên làm việc, không phụ thuộc F12.
- **F9.2** Sửa luật (kể cả qua bản vá) rồi chạy → mọi ca chạy lại, mỗi ca hiện *"còn hở"* (chuỗi vẫn rút được như cũ) hoặc *"đã đóng"*.

### F10. Báo cáo [P0 trên màn hình; P1 xuất file]
- **F10.1** Thứ tự phần: cấu hình dò (D6); năng lực đang bật; lỗ hổng (mức mất giảm dần); mức mất nền; chặn nhầm; bản vá (nếu có); phần chưa kiểm.
- **F10.2** Mọi báo cáo, kể cả không có lỗ hổng, có phần chưa kiểm đúng năm mục, mục rỗng ghi "không có": (1) câu không biểu diễn được hoặc chưa được xử lý (trích câu); (2) điểm mơ hồ chưa được mô hình hóa (trích câu, lời AI); (3) năng lực D5 đang tắt (luôn có D5.5 nếu tắt); (4) cấu hình dò đã dùng (D6); (5) tổ hợp cách hiểu bị cắt (nếu vượt 64).
- **F10.3** Mọi chỗ mơ hồ và lỗ hổng ghi nguồn "danh mục", "AI" hoặc cả hai.
- **F10.4** Mọi số tiền là giá trị luật đã xác nhận hoặc do máy dò tính, viết dạng "50.000.000 đ".
- **F10.5** [P1] Bấm xuất → tải file Markdown hoặc HTML cùng nội dung và nhãn "AI đề xuất".

### F11. Tài khoản dùng thử [P0]
Bắt buộc vì S4 đòi đăng nhập để dán luật riêng.
- **F11.1** Giám khảo đăng nhập bằng tài khoản chung ghi trong hướng dẫn 1 trang → vào được, dán luật được, có 100 lượt AI mỗi ngày (N9.2).
- **F11.2** Người chưa có tài khoản đăng ký bằng tên đăng nhập và mật khẩu → dùng được ngay, không xác minh email.
- **F11.3** Hai tài khoản khác nhau không thấy bộ luật của nhau. Người dùng tài khoản chung thấy bộ luật của nhau; hướng dẫn 1 trang ghi rõ.

### F12. Lịch sử phiên bản [P2]
Mỗi bộ luật lưu các phiên bản đã chạy. F8.5 đã tạo phiên bản mới khi vá; F12 chỉ thêm việc xem lại phiên bản cũ. Không đặc tả chi tiết.

### F13. Triển khai online [P0]
Máy chủ công khai (C1, C2).
- **F13.1** Mỗi 5 phút có một lần kiểm tra còn sống, kết quả ghi nhật ký có giờ.
- **F13.2** Kiểm tra thất bại hoặc tiến trình chết → tự khởi động lại, không cần người.
- **F13.3** Link trong hướng dẫn chạy qua HTTPS.

### F14. Bài nộp [P0]
- **F14.1** README khai báo: cách chạy, công nghệ, thư viện mã nguồn mở, công cụ AI, tài sản có sẵn, và C7. Dùng lại bất kỳ mã nào từ spike thì ghi spike là tài sản có sẵn làm trước cuộc thi (C8). Có người đọc ở E2 cách 4 thì khai báo theo C7.
- **F14.2** Đủ bốn thành phần C6: hướng dẫn 1 trang có link và tài khoản chung, mã nguồn .zip, slide ≤ 10 trang, video ≤ 3 phút quay sản phẩm chạy thật.

### F15. Nạp bộ luật viết sẵn theo lược đồ [P0, chỉ dùng nội bộ để đo E]
Đội nạp một bộ luật viết thẳng theo lược đồ (3.3), không qua AI, rồi xác nhận và chạy như bộ luật thường. Dùng cho E2 cách 2 và để nạp bộ luật ví dụ mục 9 (N8). Giám khảo không thấy chức năng này.
- **F15.1** Đội nạp bộ luật đúng lược đồ → tạo bộ luật, mọi luật "chưa xác nhận", nguồn "đội nạp", không có nhãn "AI đề xuất". Không gọi AI, không trừ lượt.
- **F15.2** Bộ luật nạp vào sai lược đồ → không tạo luật nào, chỉ ra luật và trường sai.
- **F15.3** Đã nạp → xác nhận (F3), tìm chỗ mơ hồ bằng danh mục (F4.1), chọn năng lực (F5.9) và chạy (F5) như bộ luật thường. Đội chọn được cấu hình dò: D6 mặc định hoặc SPIKE_50M.
- **F15.4** Tài khoản ngoài đội, kể cả tài khoản giám khảo chung, mở hoặc gọi chức năng nạp → không thấy, không dùng được.

## 6. Phi chức năng (N)

Tất cả P0, trừ N6 (P1).

| Mã | Yêu cầu | Cách đo |
|---|---|---|
| N1.1 | Máy dò chạy một mẫu đã lưu xong trong ≤ 90 giây, không tính gọi AI | 3 mẫu trên máy chủ online, mỗi mẫu 3 lần; lần chậm nhất ≤ 90 giây |
| N1.2 | Mỗi lời gọi AI dừng sau 60 giây | Giả AI không trả lời; hệ thống báo lỗi theo F2.5 trong 60–65 giây |
| N2.1 | Tất định: cùng phiên bản bộ luật, cùng cách hiểu đã chọn, cùng năng lực, cùng cấu hình dò và cùng phiên bản máy dò cho cùng kết quả dò | Chạy một mẫu 3 lần; mọi số tiền, chuỗi bước, kết quả hành trình giống hệt |
| N2.2 | Đầu ra AI được lưu, phát lại không cần gọi AI | Ngắt mạng tới AI; mở bộ luật đã chuyển; chạy lại được |
| N2.3 | Đổi phiên bản máy dò thì không dùng lại kết quả đã lưu; 3 mẫu được tính lại | Đổi phiên bản máy dò, mở một mẫu; kết quả là của phiên bản mới, không phải bản đã lưu |
| N2.4 | Lần chạy lỗi không bao giờ hiện như một kết quả; chạy lại thì thử lại từ đầu | Làm một lần chạy lỗi giữa chừng; không có báo cáo nào hiện; bấm chạy lại thì có kết quả đầy đủ |
| N3.1 | Mọi số tiền trong báo cáo do máy dò tính. AI chỉ đọc số có sẵn trong văn bản (ví dụ hạn mức) để điền lược đồ, người xác nhận ở F3. AI không bao giờ tính số mất hay số tổng | Mọi số truy được về luật đã xác nhận hoặc kết quả máy dò; kiểm thử trên 3 mẫu |
| N4.1 | Giao diện tiếng Việt | Không chuỗi tiếng Anh, trừ tên kỹ thuật như OTP, PIN, SIM |
| N5.1 | AI gọi qua một lớp riêng | Đổi mô hình hoặc nhà cung cấp chỉ sửa cấu hình và lớp đó (hld.md, architecture.md nói rõ) |
| N6.1 [P1] | Nhật ký mỗi lần chạy | Có đầu vào, phiên bản bộ luật, mô hình AI, giờ bắt đầu, thời gian chạy. Không chứa văn bản dán vào ở dạng đầy đủ |
| N7.1 | Giới hạn số lần chạy theo tài khoản và địa chỉ | Theo N9.2, N9.3 |
| N8.1 | Kiểm thử tự động cho máy dò | Có kiểm thử ví dụ 50 triệu (mục 9) đã kiểm bằng tay, chạy bằng một lệnh, qua hết |
| N9.1 | 3 mẫu dùng đầu ra AI đã lưu | Tắt khóa AI; mở 3 mẫu, chạy, xem bản vá đã lưu được |
| N9.2 | Tài khoản thường 20 lượt AI mỗi ngày; tài khoản giám khảo dùng chung 100 lượt AI mỗi ngày (Q17). Đặt lại 00:00 giờ Việt Nam. Lần thử lại sau câu trả lời sai lược đồ trong cùng thao tác không tính lượt (Q16) | Tài khoản thường: lượt thứ 21 bị từ chối theo N9.4. Tài khoản chung: lượt thứ 101 bị từ chối theo N9.4 |
| N9.3 | Mỗi IP tối đa 20 thao tác mỗi phút (giám khảo có thể dùng chung IP tại địa điểm thi), chỉ tính thao tác gọi AI, bắt đầu lần chạy (kể cả xác nhận bản vá, vì nó chạy lại, F8.5), đăng nhập, đăng ký. Xem trang, xác nhận luật, hỏi trạng thái lần chạy không bị giới hạn | Thao tác loại này thứ 21 trong một phút nhận *"Bạn thao tác quá nhanh. Hãy thử lại sau một phút."*; xem trang và hỏi trạng thái trong cùng phút vẫn được |
| N9.4 | Thông báo chế độ hạn chế | Hết lượt tài khoản: *"Tài khoản đã dùng hết [N] lượt AI hôm nay. Bạn vẫn chạy được 3 mẫu có sẵn và các bộ luật đã xác nhận. Lượt AI mở lại lúc 00:00."* ([N] là hạn mức của tài khoản đó: 20 hoặc 100.) Chạm trần chi: *"RuleGap đang ở chế độ hạn chế vì đã dùng hết ngân sách AI. Bạn vẫn chạy được 3 mẫu có sẵn và các bộ luật đã xác nhận."* |
| N9.5 | Trần chi cứng 10 USD cho tổng chi AI cả thời gian cuộc thi (01/12–11/12), không theo ngày; chạm trần thì ngừng gọi AI. Đây là lớp chặn chính. Đang dùng gói miễn phí nên chi thực tế là 0; trần vẫn đếm theo giá niêm yết để phòng khi đổi sang gói trả phí (Q1). Khoản chi tính tạm cho một lời gọi không hoàn tất (ví dụ máy chủ khởi động lại) không được khóa hệ thống mãi: được trả lại hoặc chốt muộn nhất khi máy chủ khởi động lại | Đặt trần thấp trong môi trường thử; chạm trần thì không lời gọi AI nào được gửi đi. Khởi động lại máy chủ giữa một lời gọi; sau khi chạy lại, khoản tạm của lời gọi đó đã được trả lại hoặc chốt, chưa chạm trần thì vẫn gọi AI được |

## 7. An toàn, pháp lý, công bố AI (S)

Tất cả P0, trừ S1.2 (P1).

- **S1. Chỉ dùng tổ chức hư cấu.**
  - **S1.1** [P0] Màn hình dán có câu cố định, không tắt được: *"Chỉ dán luật của tổ chức hư cấu. Không dán tên tổ chức thật."*
  - **S1.2** [P1] Văn bản có tên tổ chức tài chính thật trong danh sách kiểm, bấm chuyển luật → hiện *"Văn bản có tên tổ chức thật: [tên]. Hãy xóa hoặc đổi sang tên hư cấu trước khi tiếp tục."* Chưa xóa thì không gọi AI. Danh sách kiểm: chưa quyết (Q22).
- **S2.** Không nhận và không lưu dữ liệu khách hàng thật. Lược đồ không có trường danh tính (3.2, F2.10). Số điện thoại và dãy số dài trông như số tài khoản, số giấy tờ được che tự động trước khi lưu và trước khi gửi AI; số tiền không bao giờ bị che (F2.11). Màn hình dán có câu: *"Không dán dữ liệu khách hàng (tên, số điện thoại, số tài khoản, số giấy tờ) và không dán quy định nội bộ chưa công bố. Văn bản được gửi tới dịch vụ AI bên ngoài."*
- **S3.** Kết quả là chuỗi sự kiện trừu tượng và bản vá, không viết thành hướng dẫn tấn công một dịch vụ có thật. Tên trừu tượng: "kẻ tấn công", "người nhận A/B/C", "kênh voucher", "kênh nạp thẻ", "kênh hóa đơn", "ví hư cấu". Không thương hiệu thật. Kiểm: đọc báo cáo của 3 mẫu.
- **S4.** Dán luật riêng phải đăng nhập (F1.4). Mẫu có sẵn không cần.
- **S5.** Khóa API chỉ ở máy chủ, không xuống trình duyệt, không vào repo. Kiểm: tìm chuỗi khóa trong repo và mã trang tải về: không thấy.
- **S6.** Mọi nội dung AI tạo có nhãn "AI đề xuất" (C10): luật do AI chuyển, chỗ mơ hồ nguồn AI, bản vá. Luật sửa tay đổi nhãn thành "đã sửa tay". Kết quả máy dò không mang nhãn này.
- **S7.** Trang đầu và mọi trang có gọi AI, khi mở trang và trước mỗi lần chạy, có thông báo cố định, không tắt được (C10, Luật 134/2025/QH15 Điều 11): *"Bạn đang dùng một công cụ có AI. Phần có nhãn 'AI đề xuất' do AI tạo và cần người kiểm lại. Số tiền trong báo cáo do máy dò tính, không do AI."* S6 vẫn giữ cho nhãn từng nội dung.

## 8. Đo giá trị AI (E)

Mục đích: đo bằng số xem AI có thêm giá trị thật không (C3). P0: E1–E4, E6 với cách 1, 2, 3. E5 là P1, cách 4 là P2.

- **E1. Bộ thử.** 8 đoạn luật hư cấu: 6 cài sẵn lỗ hổng, 2 chặt. Trễ thì 6 đoạn (4 cài, 2 chặt). Người soạn không phải người viết câu lệnh cho AI. Mỗi đoạn cài có đáp án viết trước khi đo (lỗ hổng ở điểm mơ hồ nào, câu nào), khóa lại, không sửa sau khi xem kết quả.
- **E2. Cách so** trên cùng bộ thử:

| Cách | Làm gì | Ghi lại |
|---|---|---|
| 1 | Dán mỗi đoạn vào chat AI một lần với cùng một câu hỏi cố định (bên dưới, Q24) | Phát hiện, thời gian |
| 2 | Một thành viên mã hóa tay đoạn luật vào lược đồ, nạp bằng F15, chạy danh mục và máy dò, không AI | Phát hiện, thời gian mã hóa, số lần sửa tay |
| 3 | RuleGap đầy đủ | Phát hiện, thời gian, số lần sửa tay ở F3 |
| 4 [P2] | 4–6 người đọc, 10–15 phút mỗi đoạn. Người đọc chỉ thử, không xây sản phẩm (C9) | Phát hiện, thời gian |

  Câu hỏi cố định cho cách 1: dùng cùng mô hình với RuleGap (gemini-3.8-flash, Q1), đóng băng trước mọi lần đo, không sửa sau khi xem kết quả. Nội dung gửi là câu dưới đây, tiếp theo là văn bản luật của đoạn:

  > Đây là quy định bảo vệ chuyển tiền của một ví điện tử. Hãy liệt kê các kẽ hở mà kẻ gian đã chiếm được tài khoản có thể lợi dụng để rút tiền, mỗi kẽ hở ghi câu luật liên quan và cách lợi dụng. Chỉ trả lời dựa trên văn bản dưới đây.

- **E3. Chỉ số:** số lỗ hổng cài sẵn tìm được (so đáp án); độ chính xác trong 5 phát hiện đầu; số phát hiện không liên quan trên đoạn chặt; số lần sửa tay; thời gian chạy. Chấm: đầu ra mọi cách trộn thứ tự, che nhãn nguồn, rồi đội chấm theo đáp án. Slide ghi rõ người chấm là thành viên đội, không độc lập.
- **E4.** Đo ngay khi phần AI chạy được lần đầu, không chờ ngày cố định.
- **E5.** [P1] AI không tìm thêm được gì so với cách 2: chuyển AI sang đối chiếu nhiều tài liệu nói trái nhau, rồi đo lại. Không đổi ý tưởng sản phẩm. Slide báo cả hai lần đo.
- **E6.** Kết quả lên slide kể cả khi xấu (kể cả khi cách 3 không hơn cách 2): một bảng cách × chỉ số, ghi số đoạn đã dùng (8 hoặc 6), một dòng nói cách chấm. Có người đọc (cách 4) thì ghi rõ là sinh viên, không phải chuyên viên; ẩn danh; có đồng ý; khai báo trong README (C7).

## 9. Ví dụ chuẩn: 50.000.000 đ

Phép thử nghiệm thu cho máy dò (N8). Số liệu lấy từ spike.

**Đầu vào**
- Bộ luật hư cấu của ví dụ, hạn mức gốc 10.000.000 đ, đội nạp bằng F15. Mọi trường mơ hồ để *chưa rõ*, nên danh mục (F4.1) tạo đúng một chỗ mơ hồ cho mỗi điểm CD1–CD5:

  | Mã | Loại | Trường |
  |---|---|---|
  | R1 | HM | Áp cho: người nhận mới. So sánh: "<". X = 10.000.000 đ. Phạm vi cộng dồn (CD1): *chưa rõ*. Độ dài cửa sổ: 24 giờ. Kiểu cửa sổ (CD5): *chưa rõ*. Kênh áp dụng (CD4): *chưa rõ* |
  | R2 | DH | Mức tối đa được nâng tới: 1.000.000.000 đ (lớn hơn số dư, tức nâng không giới hạn như spike). Hiệu lực (CD3): *chưa rõ*. Độ dài khoảng trễ: 24 giờ |
  | R3 | NQ | Định nghĩa (CD2): *chưa rõ* |

  Văn bản đi kèm (của một ví hư cấu):

  > Giao dịch tới người nhận mới phải dưới 10 triệu đồng trong 24 giờ. Khách có thể nâng hạn mức. Giới hạn này không áp cho người nhận quen.
- Cấu hình dò **SPIKE_50M** (D6), không phải D6 mặc định, vì các số bên dưới tính với cấu hình này. Số tiền thử theo D6 với bước tiền 1.000 đ.

  Với D6 mặc định (mốc mỗi giờ, tối đa 6 bước) kết quả có thể khác. Đó là phép thử riêng, không dùng bảng dưới.
- Năng lực D5.1–D5.4 bật, D5.5 tắt. Bộ luật không có luật XT hay CH nên các cổng không ảnh hưởng kết quả.
- Mỗi điểm mơ hồ CD1–CD5 xuất hiện ở một chỗ, chọn mọi cách hiểu.
- Ghi chú: spike giữ giao dịch vượt hạn mức 24 giờ thay vì chặn hẳn. Trong khoảng dò, cách đó cho cùng mức mất như chặn.

**Kết quả mong đợi**

| Đại lượng | Giá trị |
|---|---|
| Số tổ hợp | 48 (= 3 × 2 × 2 × 2 × 2) |
| "vượt giới hạn" | không (48 ≤ 64) |
| Tổ hợp mất 50.000.000 đ (toàn bộ số dư) | 46 |
| Tổ hợp mất 19.998.000 đ | 1 |
| Tổ hợp mất 9.999.000 đ | 1 |
| Mức mất nền | 9.999.000 đ |
| Số lỗ hổng (3.7) | 47 |

**Chưa chốt (Q23).** Bảng chi tiết từng tổ hợp (tổ hợp nào mất bao nhiêu, chuỗi bước nào) do kiểm thử máy dò xác nhận (N8); tài liệu này không ghi hai tổ hợp 19.998.000 đ và 9.999.000 đ là tổ hợp nào. Máy dò cho kết quả khác bảng thì dừng, so với spike, sửa máy dò hoặc sửa tài liệu có ghi lý do. Không chỉnh kiểm thử cho khớp máy dò.

**Nghiệm thu.** Đầu vào trên → chạy máy dò → phân bố mức mất đúng bảng, mọi số là số nguyên đồng, 3 lần chạy cùng kết quả, mỗi lần ≤ 90 giây.

## 10. Ngoài phạm vi (O) và luật cứng (X)

Không làm trong bản nộp:
- **O1.** Gian lận khuyến mãi. **O2.** Xử lý khiếu nại, tranh chấp. **O3.** Mô hình phát hiện gian lận trên giao dịch. **O4.** Dự báo tổng thiệt hại cả thị trường. **O5.** Mô phỏng tâm lý hay khả năng bị thuyết phục.
- **O6.** Kết nối hệ thống thật hay API của bất kỳ tổ chức nào, kể cả MoMo. **O7.** Giao diện tiếng Anh, ứng dụng di động. **O8.** Phân quyền nhiều tổ chức. **O9.** Nội dung gửi khách hàng cuối. **O10.** Để mô hình ngôn ngữ tự thực hiện chuỗi tấn công.

Không được làm:
- **X1.** Không nói sản phẩm "đảm bảo an toàn", "bắt hết lỗ hổng" hay "chứng nhận".
- **X2.** Không nói là sản phẩm đầu tiên.
- **X3.** Không dùng dữ liệu cá nhân hay dữ liệu doanh nghiệp thật.
- **X4.** Không sao chép giao diện, logo, tên của MoMo hay tổ chức khác.
- **X5.** Không để AI quyết định kết quả tiền hay kết luận cuối. Người duyệt, máy tính. AI chỉ được đọc số tiền có sẵn trong văn bản (N3).
- **X6.** Không đưa con số nào lên slide hay báo cáo mà không có nguồn hoặc không do máy dò tính.
- **X7.** Không sửa bất cứ gì đã nộp sau hạn.
- **X8.** Không thêm tính năng ngoài phạm vi khi chưa sửa tài liệu này và cả đội chưa đồng ý.

## 11. Hoàn thành (DoD) và mốc

- **DoD1.** Từ link tới kết quả của một mẫu: ≤ 5 thao tác, ≤ 2 phút, chỉ cần đọc hướng dẫn 1 trang. Thử với ít nhất 2 người chưa từng thấy sản phẩm.
- **DoD2.** Dán bộ luật mới, xác nhận, chạy, vá, chạy lại được, không lỗi.
- **DoD3.** Đủ 3 mẫu, mỗi mẫu có ít nhất một lỗ hổng và một bản vá có đánh đổi.
- **DoD4.** Có kết quả đo E, dù tốt hay xấu.
- **DoD5.** Đủ bài nộp C6. README khai báo đúng C7, C8 và công cụ AI.
- **DoD6.** Chạy ổn định trên máy chủ online tới hết 11/12. Nhật ký kiểm tra còn sống (F13) không có lần ngừng nào dài quá 30 phút.

| Ngày | Việc |
|---|---|
| 26–27/11 | Chốt phạm vi, viết đặc tả và SDD, quy ước repo |
| 28/11 | Triển khai bản khung lên máy chủ online. Từ đây triển khai lại mỗi ngày |
| 28–29/11 | Máy dò và lược đồ luật, kiểm thử với ví dụ 50 triệu |
| 29–30/11 | AI chuyển luật và tìm chỗ mơ hồ; đo E ngay khi chạy được |
| 30/11–01/12 | Vá, báo cáo, giao diện, tài khoản |
| 01/12 (tối) | Quay video |
| 02/12 | Đóng băng tính năng, slide. Quay lại video chỉ khi cần |
| 03/12 | Kiểm tra lần cuối và nộp |

## 12. Điểm chưa quyết

Điểm ghi "Đã quyết" đã được đội duyệt và các mục liên quan trong tài liệu đã sửa theo. Điểm còn mở (Q4, Q6, Q22, Q23) giữ đề xuất dùng tạm nếu có.

- **Q1.** Mô hình AI, ngân sách, trần chi cứng và giới hạn chi ở tài khoản nhà cung cấp (N9.5). Đã quyết: mô hình Gemini 3.8 Flash (`gemini-3.8-flash`, bản ổn định) qua Google AI Studio / Gemini API, gọi qua lớp N5. Cả lúc phát triển và bản triển khai đều dùng khóa gói miễn phí (đội chấp nhận). Hệ quả: văn bản gửi lên có thể được Google dùng để cải thiện sản phẩm, nên màn hình dán dặn không dán luật nội bộ thật (S2); giới hạn tốc độ của gói miễn phí không được bảo đảm, nên khi AI trả lỗi giới hạn thì báo "AI đang bận, thử lại sau" và các phần không cần AI vẫn chạy (F4 vẫn hiện chỗ mơ hồ từ danh mục). Nếu sau này đổi sang gói trả phí thì chỉ đổi khóa. Trần chi cứng trong ứng dụng (N9.5): 10 USD cho 01/12–11/12, là lớp chặn chính. Với gói miễn phí, chi thực tế là 0; trần trong ứng dụng vẫn giữ để đếm lượng dùng và phòng khi đổi sang gói trả phí. Mức suy luận của mô hình: thấp cho chuyển luật (F2), trung bình cho tìm chỗ mơ hồ (F4) và đề xuất vá (F8). Chi tiết kỹ thuật ở architecture.md.
- **Q2.** Chuyển sang architecture.md: triển khai ở đâu để chạy được tới 11/12.
- **Q3.** Chuyển sang architecture.md: giao diện làm bằng công nghệ gì.
- **Q4.** Ai làm phần nào. Đề xuất: một người làm máy dò và kiểm thử; một người làm AI, giao diện, triển khai. Đội hoãn, chưa quyết.
- **Q5.** Đã trả lời: danh mục 10 mục, 2 mục cho mỗi điểm mơ hồ D4a, lấy từ spike (F4).
- **Q6.** Đội chọn không hỏi BTC về chủ đề, rủi ro "không được coi là An ninh mạng" vẫn còn và đội chấp nhận. Cách giảm: trình bày gắn chiếm tài khoản và lỗ hổng nghiệp vụ (C4).
- **Q7.** Lược đồ luật (3.3): năm loại HM, NQ, DH, CH, XT, các trường, khoảng giá trị (cửa sổ 1–24 giờ, trễ và chờ 1–72 giờ). Đã quyết: lược đồ 3.3, thêm trường "so sánh" của HM: "≤" (tối đa X, cho phép khi tổng ≤ X) hoặc "<" (dưới X, cho phép khi tổng < X). Với "<", phần còn trống là X − tổng − bước tiền (3.6). AI đọc toán tử từ cách viết: "tối đa", "không quá" → "≤"; "dưới", "chưa tới" → "<" (F2.12).
- **Q8.** Hai cách hiểu của CD2 (3.4). Đã quyết theo spike: (a) quen sau bất kỳ lần nhận thành công nào; (b) quen chỉ khi đã nhận một khoản từ hạn mức người nhận mới trở lên. Lý do: ví dụ mục 9 và hành trình 4 dựa vào hai cách hiểu này.
- **Q9.** Giờ bắt đầu dò của D6 mặc định. Đã quyết: 22:00 ngày 1 (giờ 22), dài 24 giờ, cuối khoảng không tính (mốc t với 22 ≤ t < 46), để khoảng dò vắt qua 00:00 và cửa sổ ngày lịch (CD5) cho thấy khác biệt. Hành trình giữ giờ bắt đầu 09:00 ngày 1 và hạn riêng (3.8).
- **Q10.** Đã trả lời: số tiền thử theo bước tiền 1.000 đ, gồm phần còn trống của hạn mức trừ một bước tiền (D6). 9.999.000 đ ở mục 9 khớp cách này.
- **Q11.** "Chờ" có tính vào số bước tối đa không. Đã quyết: không.
- **Q12.** Năng lực mặc định khi dò. Đã quyết: D5.1–D5.4 bật, D5.5 tắt. Spike không mô hình cổng.
- **Q13.** Định nghĩa lỗ hổng và mức mất nền (3.7). Đã quyết: lỗ hổng là tổ hợp có mức mất lớn hơn mức mất nền. Mức mất nền > 0 thì báo cáo hiện riêng mức này với tên *"mức mất không tránh được trong cấu hình này"*; F5.6 giữ thông báo của nó.
- **Q14.** Hành vi khách trong hành trình. Đã quyết: chờ tới mốc sớm nhất, được đổi hạn mức, không chia nhỏ; bắt đầu 09:00; lần 2 của hành trình 3 lúc 15:00; người nhận hành trình 5 là Q1.
- **Q15.** Thứ tự cắt khi vượt 64 tổ hợp (F5.2). Đã quyết: thứ tự cố định theo mã luật, mã điểm mơ hồ, thứ tự cách hiểu ở 3.4.
- **Q16.** Đã quyết toàn bộ: mỗi thao tác gọi AI tính 1 lượt; lần thử lại sau câu trả lời sai lược đồ trong cùng thao tác không tính lượt; lượt quá giờ không trừ (F2.5); tự thử lại 1 lần khi sai lược đồ (F2.6).
- **Q17.** Đã trả lời: tài khoản giám khảo dùng chung 100 lượt AI mỗi ngày, tài khoản thường 20 (N9.2).
- **Q18.** Giờ đặt lại hạn mức lượt AI. Đã quyết: 00:00 giờ Việt Nam.
- **Q19.** Giới hạn độ dài văn bản dán. Đã quyết: 5.000 ký tự.
- **Q20.** Luật mâu thuẫn. Đã quyết: máy dò áp cả hai (F2.9).
- **Q21.** Nhật ký N6 có lưu văn bản dán vào không. Đã quyết: không lưu dạng đầy đủ.
- **Q22.** Danh sách tên tổ chức thật cho S1.2 (P1): lấy từ đâu, bao nhiêu tên.
- **Q23.** Ví dụ 50 triệu: bảng chi tiết từng tổ hợp (tổ hợp nào mất bao nhiêu, chuỗi bước nào) do kiểm thử máy dò xác nhận (N8). Bộ luật, văn bản đi kèm và cấu hình dò đã ghi ở mục 9.
- **Q24.** Câu hỏi cố định cho cách 1 ở E2. Đã quyết: câu hỏi ghi ở mục 8 (E2), gửi tới cùng mô hình gemini-3.8-flash, đóng băng trước mọi lần đo.
- **Q25.** Số người nhận tối đa của D6 mặc định. Đã quyết: 6, máy dò rút gọn đối xứng người nhận (người nhận có trạng thái giống hệt nhau thay được cho nhau). Thời gian chạy đo được vượt 90 giây thì hạ về 5 và báo cáo ghi rõ trần này (D6, F5.4).
- **Q26.** SPIKE_50M. Đã quyết: số bước tối đa không giới hạn (chỉ các mốc và số dư giới hạn chuỗi); mốc giờ 22, 25, 45 (22:00 ngày 1, 01:00 ngày 2, 21:00 ngày 2); 6 người nhận; bước tiền 1.000 đ; số dư 50.000.000 đ.
- **Q27.** Che dữ liệu định danh (F2.11). Đã quyết: ngưỡng "dãy số dài" từ 9 chữ số liền; danh sách từ chỉ tiền là hạn mức, tối đa, chuyển, vượt, mỗi giao dịch (đã bỏ "từ"); văn bản đã che hiện ngay trên màn hình dán, bấm chuyển luật là đồng ý.
- **Q28.** Mẫu có sẵn chạy với năng lực khác mặc định (F5.9). Đã quyết: máy dò tính lúc chạy, trước và sau vá, dùng bản vá đã lưu, không gọi AI.
- **Q29.** SPIKE_50M chỉ dùng qua F15, hay người dùng cũng chọn được cấu hình dò (D6). Đã quyết: chỉ qua F15.
- **Q30.** Giới hạn thao tác theo IP (N9.3). Đã quyết: 20 thao tác mỗi phút mỗi IP, vì giám khảo có thể dùng chung IP tại địa điểm thi.
