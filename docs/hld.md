# RuleGap: Thiết kế mức cao (HLD)

- Phiên bản: 1.4. Ngày: 02/12/2026.
- Căn cứ: Đặc tả RuleGap v0.7. Mã trong ngoặc (F, N, S, D, C, X) dẫn chiếu đặc tả; HLD không nhắc lại yêu cầu của đặc tả.
- Phạm vi: mặt logic của hệ thống: chuỗi xử lý, thành phần, dữ liệu, máy dò, lớp AI, kiểm soát truy cập và sử dụng, luồng. Công nghệ, tiến trình và triển khai thuộc tài liệu Kiến trúc.

---

## 1. Chuỗi xử lý

### 1.1. Các bước

Hệ thống là một chuỗi bước biến đổi dữ liệu. Mỗi bước do đúng một bên thực hiện: AI, người dùng, hoặc máy (mã tất định).

| Bước | Vào → Ra | Bên làm | Đặc tả |
|---|---|---|---|
| T1 | văn bản đã che → luật nháp | AI | F2 |
| T1b | bộ luật viết sẵn theo lược đồ → luật nháp, nguồn "đội nạp" | máy | F15 |
| T2 | luật nháp → phiên bản đã xác nhận | người | F3 |
| T3a | phiên bản → chỗ mơ hồ từ danh mục | máy | F4.1 |
| T3b | văn bản, phiên bản → chỗ mơ hồ từ AI | AI | F4.2 |
| T4 | chỗ mơ hồ → cách hiểu đã chọn | người | F4.5 |
| T4b | năng lực mặc định → năng lực đã chọn | người | F5.9 |
| T5 | chỗ mơ hồ, lựa chọn → tập tổ hợp | máy | F5.1, F5.2 |
| T5.5 | phiên bản, một tổ hợp → bộ luật cụ thể | máy | |
| T6 | bộ luật cụ thể, năng lực, cấu hình dò → kết quả tổ hợp | máy | F5.3 |
| T7 | bộ luật cụ thể → kết quả sáu hành trình | máy | F6 |
| T8 | kết quả tổ hợp → mức mất nền, lỗ hổng | máy | 3.7 |
| T9 | toàn bộ dữ liệu của lần chạy → báo cáo | máy | F10 |
| T10 | phiên bản, lỗ hổng → tối đa 3 bản vá | AI | F8.1 |
| T11 | bản vá → phiên bản mới | người | F8.5 |
| T12 | lỗ hổng → ca hồi quy; ca, phiên bản mới → còn hở / đã đóng | máy | F9 |

Sau T11, chuỗi chạy lại từ T3a trên phiên bản mới với cùng tập tổ hợp (mục 3.4).

T1b thay T1 cho bộ luật đội nạp. Bộ luật này không qua T3b: chỉ tìm chỗ mơ hồ bằng danh mục (F15.3).

### 1.2. Bất biến

- **B1.** Dữ liệu do AI tạo chỉ đi vào bước máy sau khi qua bước người tương ứng: T1 → T2, T3b → T4, T10 → T11.
- **B2.** Mọi bước máy tất định: cùng đầu vào cho cùng đầu ra (N2.1).
- **B3.** Không bước máy nào gọi AI (C3).
- **B4.** Đầu ra AI là dữ liệu lưu trữ; hệ thống không gọi lại AI để lấy lại một kết quả đã có (N2.2).
- **B5.** Máy dò không nhận giá trị *chưa rõ*.
- **B6.** Phiên bản bộ luật không thay đổi sau khi tạo.
- **B7.** Kẻ tấn công và khách thật được đánh giá bởi cùng một bộ đánh giá luật.
- **B8.** Dữ liệu định danh trong văn bản được che trước khi lưu hoặc gửi tới AI (mục 7).

---

## 2. Thành phần

### 2.1. Trách nhiệm

**Trình bày**
- Hiển thị dữ liệu và thu quyết định của người dùng tại T2, T4, T4b, T11.
- Hiển thị các nội dung cố định: câu nhắc S1.1, S2; thông báo AI S7; nhãn "AI đề xuất" và "đã sửa tay" (S6).
- Câu F5.5 và thông báo S7 là hằng chuỗi cố định, không ghép từ dữ liệu hay đầu ra AI. Báo cáo không bao giờ chứa chữ "an toàn" (X1).
- Báo cáo hiện cấu hình dò, năng lực đang tắt và mức mất nền riêng, ngoài danh sách lỗ hổng (F5.4, F5.6, F10.2).
- Một hàm định dạng tiền dùng chung, dạng "50.000.000 đ" (F10.4). Một bảng chuỗi giao diện tiếng Việt dùng chung (N4.1).
- Không chứa logic luồng.

**Ứng dụng**
- Mỗi luồng là một use case: `ChuyenLuat`, `NapBoLuat`, `XacNhanLuat`, `TimChoMoHo`, `ChonCachHieu`, `ChayDo`, `DeXuatVa`, `XacNhanVa`, `XemBaoCao`, `XemChiTiet`.
- Là thành phần duy nhất biết thứ tự các bước và điều kiện để một bước được chạy (F1.4, F3.1, F8.2, F8.5, F15.4, N9).
- Không tự tính toán nghiệp vụ.

**Lớp AI**
- Cổng AI: thành phần duy nhất gửi yêu cầu tới nhà cung cấp AI. Gồm kiểm lượt và chi phí trước khi gửi, timeout, kiểm lược đồ, thử lại, lưu đầu ra thô.
- Bộ chuyển đổi (adapter) cho nhà cung cấp. Đổi nhà cung cấp chỉ thay bộ chuyển đổi và cấu hình (N5.1).
- Ba tác vụ T1, T3b, T10. Mỗi tác vụ gồm câu lệnh (prompt), lược đồ đầu ra, bộ kiểm sau (mục 5).

**Lõi miền** (thuần, không vào/ra)
- Lược đồ luật: năm loại HM, NQ, DH, CH, XT, các trường và khoảng giá trị (3.3). Kiểm bộ luật đội nạp theo lược đồ này (F15.2).
- Kiểu Bộ luật nháp (sửa được) và kiểu Phiên bản (bất biến). Hàm `xac_nhan(nhap) → phien_ban` là đường duy nhất từ nháp sang phiên bản.
- Danh mục 10 mục (T3a); tự thêm luật NQ *chưa rõ* khi bộ luật nhắc người nhận mới hoặc quen mà không định nghĩa.
- Gộp chỗ mơ hồ từ danh mục và từ AI (F4.4); mang chỗ AI sang phiên bản mới (mục 3.5).
- Tạo tổ hợp (T5); áp tổ hợp cũ lên phiên bản mới (mục 3.4).
- Resolver (T5.5).
- Mức mất nền và lỗ hổng (T8).
- Tạo và đối chiếu ca hồi quy (T12).
- Bộ đọc số tiền tiếng Việt; bộ tách câu và kiểm độ phủ; bộ kiểm trích dẫn nguyên văn; bộ che dữ liệu định danh.

Ghi chú về nháp: đặc tả chỉ có trạng thái luật (chưa xác nhận, đã xác nhận, đã bỏ) và không đòi tách nháp khỏi phiên bản. HLD tách hai kiểu để giữ B6; kiến trúc được lưu nháp tối giản.

**Máy dò** (thuần, không vào/ra)
- Mục 4.

**Lưu trữ**
- Đọc và ghi dữ liệu ở mục 3. Chỉ Ứng dụng, Lớp AI và Kiểm soát truy cập và sử dụng dùng tới.

**Kiểm soát truy cập và sử dụng**
- Tài khoản, quyền theo bộ luật, quyền nạp bộ luật của đội (F15.4), lượt AI, trần chi, giới hạn theo địa chỉ IP (mục 6).

### 2.2. Quy tắc phụ thuộc

| Thành phần | Được phụ thuộc vào |
|---|---|
| Máy dò | không thành phần nào |
| Lõi miền | Máy dò |
| Lớp AI | Lõi miền, Lưu trữ, Kiểm soát truy cập và sử dụng |
| Kiểm soát truy cập và sử dụng | Lưu trữ |
| Ứng dụng | Lõi miền, Lớp AI, Lưu trữ, Kiểm soát truy cập và sử dụng |
| Trình bày | Ứng dụng |

Thành phần có tính chất "không làm X" không phụ thuộc vào thành phần làm X. Nhờ vậy B2, B3, B5 được bảo đảm bằng cấu trúc phụ thuộc: Máy dò và Lõi miền không thể gọi AI, đọc giờ hệ thống hay đọc cơ sở dữ liệu.

---

## 3. Dữ liệu

### 3.1. Thực thể lưu trữ

**Tài khoản**: tên đăng nhập, băm mật khẩu, cờ tài khoản chung.

**Bộ luật**: chủ sở hữu hoặc cờ mẫu; nguồn (dán văn bản hoặc đội nạp, F15); văn bản gốc đã che (mục 7), nếu có. Là điểm kiểm quyền duy nhất: mọi thực thể bên dưới được truy cập qua bộ luật của nó (F11.3). Bộ luật đội nạp thuộc tài khoản đội đã nạp, nên tài khoản khác không thấy.

**Bộ luật nháp**: thuộc một bộ luật; danh sách luật, mỗi luật có trạng thái chưa xác nhận, đã xác nhận hoặc đã bỏ; giá trị AI đề xuất ban đầu của từng trường.

**Phiên bản**: thuộc một bộ luật; số phiên bản; phiên bản cha; nguồn tạo (chuyển luật, đội nạp, sửa lại, bản vá). Bất biến.

**Luật**: thuộc một phiên bản; mã luật giữ nguyên qua mọi phiên bản của cùng bộ luật; loại; các trường; câu gốc; các đoạn trích chứng minh; nguồn (AI chuyển, người sửa, bản vá, đội nạp); nhãn. Luật đội nạp không có nhãn "AI đề xuất" (F15.1).

**Câu đã phân loại**: mọi câu của văn bản gốc, mỗi câu thuộc một nhóm: được luật trích dẫn, không biểu diễn được (kèm lý do), không phải câu luật, chưa được xử lý.

**Chỗ mơ hồ**: thuộc một phiên bản; mã luật, trường, điểm mơ hồ (CD1 đến CD5); các cách hiểu; đoạn trích; nguồn (danh mục, AI, hoặc cả hai); các cách hiểu đã chọn.

**Điểm ngoài mô hình**: thuộc một phiên bản; đoạn trích; mô tả của AI (F4.3).

**Lượt gọi AI**: tác vụ; mô hình; trạng thái (đang gọi, xong, quá giờ, lỗi); đầu ra thô; chi phí giữ chỗ và chi phí thực; có tính lượt hay không.

**Lần chạy**: bốn đầu vào: phiên bản; tập tổ hợp ở dạng ánh xạ (mã luật, trường) → cách hiểu; năng lực đã chọn (F5.9); cấu hình dò (mục 4.1). Ngoài ra: mã phiên bản bộ hành trình; phiên bản máy dò; tổ hợp bị cắt; trạng thái; giờ bắt đầu; thời lượng.

**Kết quả tổ hợp**: thuộc một lần chạy; ánh xạ tổ hợp; mức mất; chuỗi bước; luật không chặn được; năng lực dùng tại mỗi cổng.

**Kết quả hành trình**: thuộc một lần chạy; tổ hợp; hành trình; qua, bị giữ n giờ, hoặc bị chặn ở bước k.

**Đề xuất vá**: thuộc một phiên bản; các luật thêm hoặc sửa; câu tiếng Việt; lỗ hổng nhắm tới; trạng thái.

**Ca hồi quy**: thuộc một bộ luật; ánh xạ tổ hợp; chuỗi bước; mức mất ban đầu.

**Bộ đếm lượt AI**: tài khoản, ngày, số lượt đã giữ chỗ, số lượt đã dùng.

**Sổ chi phí**: một sổ duy nhất cho cả thời gian cuộc thi (01/12–11/12): tổng chi phí đã giữ chỗ, tổng chi phí thực.

**Nhật ký lần chạy**: mã bộ luật, phiên bản, mô hình AI liên quan, giờ bắt đầu, thời lượng (N6.1). Không chứa văn bản gốc.

### 3.2. Dữ liệu tính khi đọc

- **Mức mất nền và lỗ hổng**: tính từ kết quả tổ hợp mỗi lần đọc. Phép tính rẻ, và định nghĩa có thể thay đổi mà không phải sửa dữ liệu đã lưu.
- **Báo cáo**: ghép từ dữ liệu đã lưu.
- **Chi tiết từng bước cho F7**: phát lại chuỗi bước đã lưu bằng máy dò (mục 4.4).

### 3.3. Dùng lại kết quả

Kết quả của một lần chạy được quyết định hoàn toàn bởi bốn đầu vào của nó, mã phiên bản bộ hành trình và phiên bản máy dò (B2, N2.1). Sáu giá trị này là khóa của lần chạy. Lần chạy có khóa trùng với một lần đã hoàn tất thì dùng lại kết quả đó.

- Lần chạy lỗi không bao giờ được dùng lại và không bao giờ hiện như một kết quả. Chạy lại cùng khóa thì thử lại từ đầu (N2.4).
- Đổi phiên bản máy dò thì khóa đổi, nên kết quả đã lưu không được dùng lại. Kết quả của 3 mẫu được tính lại, cả trước và sau vá (N2.3, F5.8).

### 3.4. Chạy lại sau khi vá

Một tổ hợp cũ được áp lên phiên bản mới theo từng phần tử của ánh xạ:
- trường vẫn *chưa rõ* trên phiên bản mới: giữ cách hiểu cũ;
- trường đã có giá trị cụ thể: dùng giá trị mới.

Nhiều tổ hợp cũ có thể cho cùng một bộ luật cụ thể mới. Báo cáo trước và sau so sánh theo từng tổ hợp cũ.

### 3.5. Chỗ AI sang phiên bản mới

Khi tạo phiên bản mới, chỗ mơ hồ nguồn AI được mang sang cùng lựa chọn của người dùng khi giá trị của trường nó trỏ tới không đổi so với phiên bản cha. Điều này đúng cả khi giá trị đó là *chưa rõ* lẫn khi là giá trị cụ thể. Trường đã đổi giá trị thì chỗ đó bị bỏ. Hệ thống không gọi lại AI.

### 3.6. Sửa lại sau khi xác nhận

Người dùng có thể mở một bộ luật nháp mới từ phiên bản hiện tại. Phạm vi sửa giống F3.2 (P0) và F3.5 (P1). Xác nhận nháp tạo phiên bản mới với nguồn "sửa lại".

---

## 4. Máy dò

### 4.1. Ngữ nghĩa mô phỏng

**Thời gian**
- Đơn vị và giờ tuyệt đối theo đặc tả 3.2. Ngày lịch suy ra từ giờ: giờ u thuộc ngày (u div 24) + 1.
- Giờ bắt đầu dò lấy từ cấu hình dò, không mặc định là giờ 0.
- Cửa sổ trượt dài W giờ, xét tại giờ u: gồm các khoản ở giờ t với u − W < t ≤ u.
- Cửa sổ ngày lịch, xét tại giờ u: gồm các khoản cùng ngày với u.

**So sánh với ngưỡng**
- "Tổng" của HM là tổng trong phạm vi và cửa sổ của luật, tính cả giao dịch đang xét. So sánh "≤": được phép khi tổng ≤ X; "<": khi tổng < X.
- Phần còn trống của HM (đặc tả 3.6) tính với "tổng" chưa gồm giao dịch đang xét. Đây là số tiền lớn nhất, theo bước tiền, mà một giao dịch còn đi qua được luật đó.
- XT "từ ngưỡng Y": áp khi số tiền giao dịch ≥ Y.

**Người nhận quen (CD2)**
- (a): thành quen ngay sau bất kỳ khoản nhận thành công nào.
- (b): thành quen chỉ khi đã nhận một khoản (một giao dịch) ≥ X của luật HM áp cho người nhận mới. X là giá trị trong luật, không phải hạn mức hiện tại sau khi đổi bằng DH.
- Khoản lịch sử của hành trình (đặc tả 3.8) được xét như một khoản nhận thành công.

**Người nhận mới trong hạn mức cộng dồn**
- Một khoản thuộc "người nhận mới" nếu người nhận là mới tại lúc chuyển khoản đó. Trạng thái này không đổi khi người nhận trở thành quen về sau.

**Kênh ra khác**
- Tính như người nhận mới riêng, theo đặc tả 3.6.

**Mức mất**
- Tổng tiền ra qua chuyển tiền và các kênh khác (voucher, nạp thẻ, hóa đơn), không vượt số dư ban đầu.
- Người nhận của kẻ tấn công là A, B, C, … tới số người nhận tối đa của cấu hình dò. Mọi người nhận này bắt đầu là người nhận mới.

**Luật không chặn được**
- Với chuỗi bước đạt mức mất tối đa: các luật áp vào ít nhất một bước của chuỗi và không chặn bước đó.

**Cấu hình dò** (D6)

Là một đầu vào của máy dò, cùng bộ luật cụ thể và năng lực. Trường, hai cấu hình đặt tên, quy tắc hạ về 5 người nhận và việc chỉ F15 chọn được SPIKE_50M: xem đặc tả D6. Năng lực không thuộc cấu hình dò; người dùng chọn trước mỗi lần chạy (T4b, F5.9).

### 4.2. Các khối dùng chung

**Trạng thái**
- Giờ hiện tại; số dư.
- Nhật ký tiền ra: giờ, người nhận, kênh, số tiền, người nhận mới hay quen tại lúc chuyển.
- Tập người nhận quen.
- Hạn mức hiện tại; hạn mức đang chờ hiệu lực và giờ có hiệu lực.
- Giờ của các sự kiện kích hoạt: thêm thiết bị, đổi SIM, người nhận mới, đổi hạn mức.
- Thiết bị đang dùng (thiết bị cũ hoặc thiết bị đã thêm); cờ đã đổi SIM.

Trạng thái gồm đúng những gì năm loại luật và ba cổng cần để ra quyết định, và có dạng chuẩn hóa để so sánh bằng nhau.

**Rút gọn đối xứng người nhận** (D6)
- Hai người nhận của kẻ tấn công có trạng thái riêng giống hệt nhau thì thay được cho nhau: đổi tên chúng không đổi quyết định của luật nào.
- Trạng thái riêng của một người nhận: cờ quen, và danh sách các khoản họ đã nhận theo thứ tự thời gian (giờ, số tiền, mới hay quen tại lúc nhận).
- Thứ tự chuẩn: các người nhận đã dùng được xếp theo thứ tự từ điển của trạng thái riêng. Dạng chuẩn hóa của trạng thái đặt lại tên A, B, C, … theo thứ tự chuẩn, kể cả trong nhật ký tiền ra. Hai trạng thái chỉ khác nhau ở tên người nhận cho cùng một dạng chuẩn hóa.

**Bộ đánh giá luật**
- Đầu vào: trạng thái, hành động.
- Đầu ra: cho; chặn; cần qua cổng; hoặc chờ tới giờ t. Kèm danh sách luật áp vào hành động đó.
- Ghép nhiều luật (F2.9): một luật chặn thì chặn; các cổng cần qua lấy hợp; giờ chờ lấy muộn nhất.
- Mỗi loại luật một hàm đánh giá. Các cách hiểu CD1 đến CD5 là các nhánh trong hàm đánh giá HM, NQ, DH, CH.

**Bộ đánh giá cổng**
- Tra bảng cổng và năng lực (3.5). Trả về qua hay không và năng lực đã dùng.

**Bộ sinh hành động**
- Số tiền: đúng danh sách ở đặc tả 3.6, số ≤ 0 thì bỏ.
- Thời điểm: giờ hiện tại; "chờ" chuyển tới mốc kế tiếp theo cách chọn mốc của cấu hình dò, trong khoảng dò.
- Người nhận: các người nhận đã dùng, và người nhận mới có chữ cái nhỏ nhất trong số chưa dùng, khi chưa đạt số người nhận tối đa. Trong các người nhận đã dùng có trạng thái riêng giống hệt nhau, chỉ sinh hành động cho một người, người đứng đầu theo thứ tự chuẩn.
- Hành động không chuyển tiền (đổi hạn mức, thêm thiết bị, đổi SIM) chỉ được sinh khi nó làm đổi trạng thái, và mỗi loại tối đa một lần tại mỗi mốc. Nhờ vậy chuỗi luôn hữu hạn kể cả khi số bước tối đa là "không giới hạn": mỗi bước tiền ra làm giảm số dư ít nhất một bước tiền, và số mốc là hữu hạn.
- Khi không có D5.3, hành động đầu tiên là thêm thiết bị. Đổi SIM chỉ có khi D5.2 bật.

### 4.3. Ba cách điều khiển

**Tìm kiếm** (T6)
- Tìm kiếm theo chiều sâu, tối đa số bước tối đa của cấu hình dò, không tính chờ. Số bước tối đa "không giới hạn" thì chỉ các mốc và số dư giới hạn chuỗi (mục 4.2).
- Kết quả của một nút là chuỗi tốt nhất từ nút đó tới hết, theo thứ tự ưu tiên: mức mất lớn hơn, rồi số bước ít hơn, rồi thứ tự hành động cố định.
- Nhớ kết quả theo khóa (trạng thái chuẩn hóa, số bước đã dùng). Cùng trạng thái mà số bước đã dùng khác là hai khóa khác, vì số bước còn lại khác. Số bước tối đa "không giới hạn" thì khóa chỉ là trạng thái chuẩn hóa. Kết quả nhớ là chuỗi tốt nhất theo đủ thứ tự ưu tiên trên, nên dùng lại không làm sai luật "ít bước hơn".
- Khóa nhớ dùng dạng chuẩn hóa không giữ tên người nhận (mục 4.2). Chuỗi nhớ lưu theo tên đã đặt lại, và khi dùng lại thì đổi về tên thật của nút đang xét. Thứ tự hành động cố định so sánh người nhận theo vị trí trong thứ tự chuẩn, không theo chữ cái, để chuỗi được chọn không phụ thuộc cách đặt tên.
- Kết quả của nút có nhánh con bị cắt không được nhớ, vì nó chưa chắc là tốt nhất.
- Thử số tiền lớn trước.
- Dừng sớm: đã có chuỗi mất L với s bước, và nhánh đang xét không thể mất hơn L, thì chỉ xét tiếp nhánh còn có thể mất đúng L với ít hơn s bước, hoặc đúng s bước mà dãy khóa (Q24.3) không lớn hơn chuỗi đã có. Với L bằng số dư ban đầu thì không nhánh nào mất hơn nên điều kiện luôn đúng; với L nhỏ hơn thì cần cận ở bullet sau. Không cắt được mọi nhánh s bước: Q24.3 so loại hành động trước giờ, nên thứ tự duyệt sâu không trùng thứ tự chuỗi. Ví dụ "chờ, rồi chuyển tiền lúc sau" đứng trước "đổi hạn mức bây giờ" dù được duyệt sau.
- Cắt tùy chọn: cắt nhánh khi mức mất hiện có + min(số dư còn lại, số bước còn lại × số tiền lớn nhất một bước được phép) nhỏ hơn hẳn mức mất tốt nhất đã có. Số bước "không giới hạn" thì cận cơ bản là số dư còn lại, nên riêng phép cắt này không bao giờ cắt (số dư chỉ giảm khi tiền ra, nên tiền đã chuyển + số dư luôn bằng số dư ban đầu, không thể nhỏ hơn hẳn mức mất đã có); khi đã có chuỗi rút hết số dư thì dừng sớm cắt (nhánh hòa). Các cận chặt hơn ở bullet sau cắt được sớm hơn. "Số tiền lớn nhất một bước được phép" phải là cận trên thật theo các luật; không có luật nào giới hạn một giao dịch thì lấy số dư còn lại.
- Các phép cắt thêm, cùng dùng chuỗi tốt nhất đã có như dừng sớm, chứng minh ở docstring của `_Bound` trong `engine/search.py`:
  - Cận mức mất theo tổng cửa sổ: luật HM phạm vi "mọi người nhận mới" áp vào mọi khoản ra còn làm được thì mỗi đoạn mốc chung một cửa sổ chỉ cho ra tối đa phần còn trống của cửa sổ đó (chứng minh 1, 2: bội số chung của số tiền, đoạn cửa sổ).
  - Cận dưới số bước: số bước còn cần để rút một số tiền, tính cả một bước đổi hạn mức (DH) và một bước làm người nhận thành quen trước (CD2) (chứng minh 3, 4).
  - Giờ bị chặn hoàn toàn: luật CH chế độ chặn, mọi kênh ra, kích hoạt bằng thêm thiết bị, đổi SIM hoặc đổi hạn mức giữ mọi khoản ra trong H giờ kể từ sự kiện. Các giờ đó bị bỏ khỏi cận mức mất và cận dưới về số bước, và một lần nâng hạn mức DH chỉ được tính khi dùng được sau H giờ (chứng minh 5).
- Cách làm tương đương được phép: làm sâu dần theo số bước (1, 2, …, số bước tối đa), dừng ở độ sâu đầu tiên đạt mức mất bằng số dư ban đầu.

Các phép cắt giảm trên (nhớ theo khóa có số bước, rút gọn đối xứng người nhận, dừng sớm, cận tùy chọn) giữ nguyên mức mất tối đa và chuỗi được chọn trong không gian của cấu hình dò. Phép cắt khác chỉ được thêm khi chứng minh được điều này.

**Mô phỏng** (T7)
- Khách và sáu hành trình theo D7 (đặc tả 3.8). Mỗi hành trình chạy riêng từ trạng thái sạch, tới hạn của chính nó.
- Hành trình có giờ riêng: bắt đầu giờ 9 (09:00 ngày 1), trước giờ bắt đầu dò của D6 mặc định; hạn 09:00 ngày 2 là giờ 33. Khoảng dò và các trường khác của cấu hình dò không áp vào hành trình.
- Bị chặn thì khách chờ tới giờ sớm nhất được phép. Bị chặn bởi hạn mức mà luật DH cho nâng đủ thì đổi hạn mức ngay lúc đó, rồi chờ hạn mức mới có hiệu lực. Khách không chia nhỏ giao dịch.

**Phát lại** (F7, F9)
- Chạy một chuỗi bước cho trước trên một bộ luật cụ thể. Ghi chi tiết từng bước: giờ, hành động, số tiền, số dư sau bước, luật được xét, kết quả.

### 4.4. Hợp đồng

```
tim_kiem(bo_luat_cu_the, nang_luc, cau_hinh_do)
  -> (muc_mat, chuoi_buoc)

mo_phong(bo_luat_cu_the, hanh_trinh)
  -> ket_qua_hanh_trinh

phat_lai(bo_luat_cu_the, nang_luc, cau_hinh_do, chuoi_buoc)
  -> chi_tiet_tung_buoc
```

Tìm kiếm chỉ trả về chuỗi tốt nhất. Chi tiết hiển thị được lấy bằng phát lại chuỗi đó. Phát lại nhận cấu hình dò để có giờ bắt đầu và số dư.

Ca hồi quy (F9.2) dùng phát lại: chuỗi cũ trên bộ luật mới vẫn rút được mức mất ban đầu thì "còn hở", ngược lại "đã đóng".

Máy dò có một **phiên bản máy dò**: chuỗi định danh mã máy dò đang chạy. Phiên bản này là một phần khóa lần chạy (mục 3.3).

### 4.5. Kiểm thử

- Ví dụ 50.000.000 đ (đặc tả mục 9) là kiểm thử nghiệm thu, chạy bằng một lệnh, đo cả thời gian chạy (N8.1, N1.1). Bộ luật nạp như F15, cấu hình dò SPIKE_50M.
- Mỗi hàm đánh giá luật có kiểm thử đơn vị cho từng cách hiểu.

---

## 5. Lớp AI

Mỗi cơ chế ứng với một cách hỏng cụ thể của đầu ra AI.

### 5.1. Cơ chế chung

| Cơ chế | Cách hỏng được chặn |
|---|---|
| Timeout 60 giây (N1.2) | Không phản hồi |
| Kiểm lược đồ theo từng phần tử; thử lại 1 lần khi sai toàn bộ (F2.6) | Sai định dạng, sai lược đồ |
| Lưu đầu ra thô | Không lặp lại được kết quả; cần cho đo số lần sửa tay (E3) |
| Trích dẫn phải nằm nguyên văn trong văn bản đã che, sau chuẩn hóa khoảng trắng và dấu ngoặc | Bịa câu gốc, bịa luật, bịa chỗ mơ hồ |

### 5.2. Chuyển luật (T1)

| Cơ chế | Cách hỏng được chặn |
|---|---|
| AI chỉ ra đoạn chữ chứa số tiền; bộ đọc số tiền chuyển đoạn đó thành số nguyên đồng theo các dạng ở F2.7, hoặc trả "cần nhập lại" theo F2.8 | Đọc sai số tiền |
| Trường so sánh của HM phải có đoạn trích riêng chứa chữ quyết định; không có thì để trống, người dùng chọn tại T2 (F2.12) | Tự chọn toán tử so sánh khi văn bản không nói |
| Trường thuộc CD1 đến CD5 mang giá trị cụ thể phải có đoạn trích riêng chứa chữ quyết định giá trị đó; không có thì trường được đặt về *chưa rõ* | Tự chọn một cách hiểu cho chỗ văn bản không nói |
| Mọi câu của văn bản được phân loại (mục 3.1, Câu đã phân loại); câu chưa được xử lý hiện tại bước xác nhận | Bỏ sót câu luật |

### 5.3. Tìm chỗ mơ hồ (T3b)

Chỗ AI có hai loại:
- trỏ vào trường đang *chưa rõ*: gộp với chỗ từ danh mục (F4.4);
- trỏ vào trường đang có giá trị cụ thể: mở lại trường đó với đủ các cách hiểu của điểm mơ hồ tương ứng; người dùng quyết định tại T4.

Chỗ thuộc điểm mơ hồ ngoài CD1 đến CD5 vào nhóm điểm ngoài mô hình (F4.3).

| Cơ chế | Cách hỏng được chặn |
|---|---|
| Điểm mơ hồ phải hợp lệ với loại luật (CD1, CD5 với HM; CD2 với NQ; CD3 với DH; CD4 với HM, CH) | Chỗ mơ hồ trỏ vào trường không tồn tại |

### 5.4. Đề xuất vá (T10)

| Cơ chế | Cách hỏng được chặn |
|---|---|
| Mã luật được sửa phải tồn tại; chỉ thêm hoặc sửa; không có giá trị *chưa rõ* | Không tạo được phiên bản mới; không so sánh được trước và sau |

Hiệu quả của bản vá được máy dò kiểm khi chạy lại (F8.5, F8.6).

### 5.5. Quyết định của người dùng tại T4

Mỗi chỗ mơ hồ có thao tác bác bỏ: giữ đúng một cách hiểu. Với chỗ trỏ vào trường đã có giá trị, cách hiểu được giữ là giá trị đó.

---

## 6. Kiểm soát truy cập và sử dụng

### 6.1. Tài khoản và quyền

- Đăng ký bằng tên đăng nhập và mật khẩu, không xác minh email (F11.2). Mật khẩu lưu dạng băm.
- Mỗi bộ luật thuộc một tài khoản. Mọi truy vấn đi qua bộ luật và lọc theo chủ sở hữu (F11.3).
- Ba bộ luật mẫu có cờ mẫu: mọi người đọc và chạy được, không ai sửa được. Chạy mẫu không cần đăng nhập (S4).
- Dán văn bản và mọi thao tác gọi AI yêu cầu đăng nhập (F1.4).
- Nạp bộ luật viết sẵn (F15) chỉ dành cho tài khoản đội, theo danh sách cấu hình. Tài khoản khác, kể cả tài khoản giám khảo chung, không thấy và không gọi được chức năng này (F15.4).

### 6.2. Lượt AI (N9.2)

- Mỗi thao tác T1, T3b, T10 tính một lượt; lần thử lại do sai lược đồ trong cùng thao tác không tính thêm (F2.6). Hạn mức và giờ đặt lại theo N9.2.
- Lượt được giữ chỗ trước khi gọi. Thao tác quá 60 giây thì hoàn lượt (F2.5). Thao tác trả về 0 luật vẫn tính lượt (F2.3).
- Hết lượt thì không gọi AI và hiện thông báo N9.4.

### 6.3. Trần chi (N9.5)

- Trần chi là một trần cộng dồn cho cả thời gian cuộc thi, không theo ngày. Sổ chi phí có một dòng duy nhất.
- Trước mỗi lời gọi, Cổng AI giữ chỗ trong sổ chi phí một khoản bằng chi phí tối đa của lời gọi: số token đầu vào nhân đơn giá đầu vào, cộng số token đầu ra tối đa (kể cả token suy luận) nhân đơn giá đầu ra.
- Giữ chỗ và kiểm trần là một thao tác nguyên tử. Tổng đã giữ chỗ cộng khoản mới vượt trần thì lời gọi không được gửi.
- Sau lời gọi, khoản giữ chỗ được thay bằng chi phí thực.
- Khoản giữ chỗ của lời gọi không hoàn tất (ví dụ máy chủ khởi động lại giữa lời gọi) được chốt muộn nhất khi máy chủ khởi động: mọi lượt gọi AI còn "đang gọi" được chốt bằng khoản đã giữ chỗ, và lượt của nó được hoàn như khi quá giờ.
- Trần chi là tham số cấu hình (10 USD, N9.5). Chạm trần thì hệ thống ở chế độ hạn chế với thông báo N9.4.
- Trần là lớp chặn duy nhất. Dùng gói miễn phí nên chi thực tế là 0; trần vẫn đếm theo giá niêm yết (T4). Lỗi giới hạn tốc độ từ nhà cung cấp AI: xử lý theo T4, không thử lại liên tục.

### 6.4. Giới hạn theo địa chỉ IP (N9.3)

Tối đa 20 thao tác mỗi phút cho mỗi IP; thao tác tính và không tính xem N9.3. Vượt giới hạn thì hiện thông báo N9.3.

---

## 7. Dữ liệu định danh

Che theo F2.11, ngay khi nhận văn bản, trước khi lưu và trước khi gửi AI. Chi tiết cài đặt:
- Số điện thoại: dãy 10 đến 11 chữ số bắt đầu bằng 0 hoặc +84, cho phép dấu cách, dấu chấm, dấu gạch ngang giữa các nhóm số. Luôn bị che, kể cả khi đứng sau một từ chỉ tiền.
- Ngoại lệ "không che số tiền" chỉ áp cho dãy số dài (từ 9 chữ số liền). Danh sách từ chỉ tiền và đơn vị tiền ở F2.11 là đủ.
- Một số tiền vẫn bị che nhầm thì bộ đọc số tiền trả "cần nhập lại" cho trường đó (F2.8).
- Trích dẫn và kiểm trích dẫn làm trên văn bản đã che. Tên người không được nhận diện tự động; màn hình dán luôn hiện câu nhắc S1.1 và S2.

---

## 8. Luồng

### 8.1. Chạy mẫu

1. Chọn mẫu.
2. Tạo lần chạy trên phiên bản của mẫu với lựa chọn mặc định, năng lực người dùng chọn (mặc định theo D5) và D6 mặc định; dùng lại kết quả nếu khóa đã có (mục 3.3).
3. Hiện báo cáo kèm bản vá đã lưu của mẫu và kết quả trước và sau vá (F5.8). Phiên bản sau vá và lần chạy của nó với năng lực mặc định được tạo sẵn lúc khởi động, không gọi AI.

Năng lực khác mặc định: máy dò tính lúc chạy, cả trước và sau vá, dùng bản vá đã lưu (F5.9).

Luồng không đi qua Lớp AI và không dùng lượt AI.

### 8.2. Dán luật riêng

1. Kiểm đầu vào: rỗng (F1.2), quá 5.000 ký tự (F1.3).
2. Che dữ liệu định danh (mục 7). Hiện văn bản đã che; người dùng bấm chuyển luật.
3. T1 qua Cổng AI, kèm các kiểm ở mục 5.1 và 5.2. Kết quả thành bộ luật nháp và danh sách câu đã phân loại.
4. T2: người dùng xác nhận, sửa hoặc bỏ từng luật; `xac_nhan` tạo phiên bản.
5. T3a; sau đó T3b nếu còn lượt AI. T3b lỗi thì giữ kết quả danh mục (F4.6).
6. T4: chọn hoặc bác bỏ cách hiểu.
7. T4b: bật hoặc tắt từng năng lực (F5.9).
8. T5 → T5.5 → T6 và T7 cho từng tổ hợp, với D6 mặc định → T8 → T9.

### 8.3. Vá và chạy lại

1. T10 qua Cổng AI, kèm kiểm ở mục 5.4.
2. T11: người dùng sửa số tiền nếu cần, chọn một bản; `xac_nhan` tạo phiên bản mới.
3. Mang chỗ AI sang (mục 3.5); áp các tổ hợp cũ (mục 3.4).
4. T6 và T7 với cùng năng lực và cấu hình dò; hiện trước và sau theo từng tổ hợp cũ; đánh dấu đánh đổi (F8.6).
5. T12: phát lại các ca hồi quy trên phiên bản mới.

### 8.4. Hết lượt AI hoặc chạm trần chi

Use case từ chối trước khi tới Lớp AI và hiện thông báo N9.4. Các luồng 8.1, 8.5 và phần chạy của 8.2, 8.3 trên phiên bản đã xác nhận vẫn hoạt động.

### 8.5. Nạp bộ luật của đội (F15)

Chỉ tài khoản đội (mục 6.1). Dùng cho E2 cách 2 và ví dụ 50.000.000 đ.

1. `NapBoLuat`: tài khoản đội gửi một bộ luật viết thẳng theo lược đồ (3.3). Văn bản đi kèm, nếu có, được che như mục 7.
2. T1b: kiểm lược đồ. Sai thì không tạo luật nào, chỉ ra luật và trường sai (F15.2).
3. Đúng thì tạo bộ luật nguồn "đội nạp" và bộ luật nháp; mọi luật "chưa xác nhận", nguồn "đội nạp", không có nhãn "AI đề xuất" (F15.1). Không qua Lớp AI, không dùng lượt.
4. T2, T3a (chỉ danh mục), T4, T4b như mục 8.2.
5. Đội chọn cấu hình dò: D6 mặc định hoặc SPIKE_50M. Rồi T5 → T9 như mục 8.2.

---

## 9. Rủi ro kỹ thuật

| Rủi ro | Cách xử lý |
|---|---|
| Thời gian chạy máy dò vượt 90 giây cho 64 tổ hợp (N1.1) | Kiểm thử ví dụ 50.000.000 đ đo thời gian và chạy hằng ngày từ khi có máy dò; các phép cắt giảm ở mục 4.3, kể cả rút gọn đối xứng người nhận; tổ hợp độc lập nên chạy song song được. D6 mặc định với 6 người nhận vẫn vượt 90 giây thì hạ về 5 người nhận (D6) |
| Số bước "không giới hạn" của SPIKE_50M làm cây tìm kiếm sâu | Thử số tiền lớn trước và dừng sớm (mục 4.3); hành động không chuyển tiền chỉ sinh khi đổi trạng thái (mục 4.2) |
| Ngữ nghĩa thời gian và ngưỡng sai lệch so với spike làm hỏng ví dụ 50.000.000 đ | Ngữ nghĩa cố định tại mục 4.1; lệch kết quả thì đối chiếu từng tổ hợp với spike qua chế độ phát lại |
| Mã dùng lại từ spike | Khai báo là tài sản có sẵn (C8); spike được bọc sau hợp đồng ở mục 4.4 |
