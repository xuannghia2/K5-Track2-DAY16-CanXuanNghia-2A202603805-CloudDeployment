# Báo cáo Day 16 · Triển khai chatbot trên AWS

> BẢN NHÁP CHƯA ĐỦ ĐIỀU KIỆN NỘP. Chưa triển khai cloud, chưa có kết quả API, log cloud hoặc bằng chứng cleanup. Các mục chờ bên dưới không phải bằng chứng thực thi.

## Lượt chạy

| Trường | Giá trị |
| --- | --- |
| Ngày chuẩn bị | 30/11/2026, múi giờ Asia/Saigon |
| Cloud và cách triển khai | Chọn AWS CLI, CloudFormation và ECS Fargate |
| Tên lab | Chờ mã riêng do lớp cấp; chưa đặt LAB_NAME |
| Region | Dự kiến us-east-1; cần đối chiếu sandbox |
| Release | Dự kiến v1 |
| Provider và model | Chưa cấu hình |
| Image digest | Chưa có |
| Mã nguồn tham chiếu | VinUni-AI20k/Day16-Track2-Assignment |
| Commit đã tải | 62f4033247dff44cbc3883a34be0911797958f4d |

## Deploy và kiểm chứng API

Chưa chạy deploy vì chưa có phiên AWS sandbox và khóa LLM, AWS CLI và Docker chưa có trong môi trường được kiểm tra.

Sau khi hoàn tất CP0, chạy từ thư mục gốc repo trong Bash:

```bash
./aws/lab.sh deploy v1
./aws/lab.sh verify
./aws/lab.sh logs
```

Chờ bổ sung dòng xác nhận deploy với image digest và dòng DAY16_SMOKE có status, version, provider, model, reply, request_id của cùng lượt chạy thật.

## Đối chiếu log

Chưa có log CloudWatch. Chờ bổ sung dòng chat_ok có request_id và release khớp kết quả verify, kèm latency_ms và tool_calls.

## Danh tính, đường request và secret

Phần này mô tả thiết kế trong aws/README.md và aws/infra.yaml, chưa xác minh trên tài nguyên đã triển khai.

- Danh tính deploy: phiên AWS sandbox do lớp cấp, cần xác minh bằng aws sts get-caller-identity. Chưa xác định account hoặc role thực tế.
- Danh tính runtime: ECS task execution role phục vụ kéo image ECR, ghi CloudWatch log và đọc secret. Theo thiết kế, mã chatbot không cần ECS task role.
- Đường request: máy học viên gọi HTTP cổng 8080 tới public IPv4 của ECS Fargate task. Security group giới hạn nguồn vào theo STUDENT_CIDR /32; container gọi provider LLM qua HTTPS.
- Secret: nhánh mặc định lưu khóa trong SSM Parameter Store dưới dạng SecureString. ECS inject LLM_API_KEY khi task khởi động. Không đưa khóa, token, .env hoặc state vào bản nộp.

## Dọn tài nguyên

Trong phiên làm việc này chưa chạy lệnh tạo tài nguyên cloud. Không có tài nguyên do phiên này tạo cần thu hồi; điều này không phải xác nhận cleanup của một lượt deploy và không xác minh tài nguyên tồn tại từ trước.

Lệnh cần chạy sau khi đã lưu bằng chứng, kể cả khi deploy lỗi:

```bash
./aws/lab.sh destroy
```

Phải giữ nguyên checkout, .states/, LAB_NAME, account và Region cho đến khi lệnh hoàn tất. Chưa có dòng cleanup_ok lab=...; không đánh dấu CP4 đạt.

## Bước bị chặn và phần đã xác minh

- Đã tải mã nguồn và đọc SETUP.md, GUIDE.md, CHECKLIST.md, RUBRIC.md, SUBMISSION.md, REPORT_TEMPLATE.md và aws/README.md.
- Git Bash có tại D:/Git/bin/bash.exe. Python 3.11 có trong .lab-tools của workspace; container của ứng dụng dùng môi trường Python riêng theo Dockerfile.
- Chưa tìm thấy aws, gcloud hoặc docker trong PATH; đường dẫn Docker Desktop mặc định được kiểm tra không tồn tại.
- Không tìm thấy ~/.aws/config, ~/.aws/credentials hoặc thư mục cấu hình gcloud tại vị trí mặc định đã kiểm tra. Không có biến môi trường tên AWS/GOOGLE/GCLOUD/OPENAI/GEMINI/ANTHROPIC trong phiên được kiểm tra.
- Chờ truy cập sandbox, mã LAB_NAME và cấu hình khóa LLM an toàn trước khi thực hiện CP0–CP4.
- Đã kiểm tra trang nộp bài: hạn 12:00 ngày 02/12/2026 (giờ Việt Nam). Chưa bấm Bắt đầu và chưa tải báo cáo lên.

## Nguồn

- https://github.com/VinUni-AI20k/Day16-Track2-Assignment
- https://github.com/VinUni-AI20k/Day16-Track2-Assignment/blob/main/SUBMISSION.md
- https://github.com/VinUni-AI20k/Day16-Track2-Assignment/blob/main/aws/README.md

## Công việc local đã hoàn thành

- Fork: https://github.com/xuannghia2/Day16-Track2-Assignment
- Checkout làm việc: D:/VinAI/Day16-Track2-Assignment.
- Cài Python 3.12.16 và dependency đúng app/uv.lock bằng uv sync --locked --python 3.12; import ứng dụng thành công.
- Chạy 11 kiểm thử: 6 cleanup tests của repo và 5 API tests bổ sung. Kết quả: OK. Xem evidence/local-tests.txt.
- Kiểm thử API dùng LLM giả lập để kiểm tra health/version, đối chiếu request_id với log, số tool call, validation đầu vào, lỗi provider và câu trả lời rỗng.
- Kiểm thử cleanup dùng CLI giả lập để xác minh bảo vệ state/owner và xử lý lỗi quyền. Đã sửa ghi file test bằng LF để chạy được trên Windows.
- Các bài kiểm thử này không gọi LLM thật, không gọi AWS/GCP thật và không phải bằng chứng cloud cho CP1–CP4.
- Hướng dẫn tiếp tục: RUNBOOK.md. Chưa có Docker/AWS CLI, sandbox hoặc khóa LLM; chưa tạo tài nguyên cloud trong phiên này.