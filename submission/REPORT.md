# Báo cáo Day 16 · Triển khai chatbot trên AWS

## Lượt chạy

| Trường | Giá trị |
| --- | --- |
| Repo cá nhân | https://github.com/xuannghia2/K5-L3-Track2-DAY16-CanXuanNghia-2A202603805-CloudDeployment4AI |
| Ngày thực hiện | 30/11/2026, giờ Việt Nam (UTC+7) |
| Cloud và cách triển khai | AWS CLI + CloudFormation, ECS Fargate |
| Tên lab | `day16-nghiacx-cli` |
| Region | `ap-southeast-2` (Sydney) |
| Release | `v1` |
| Provider / model | `gemini` / `gemini-3.1-flash-lite` |
| Image digest | `sha256:06e35a215aceec5da09ceeca17d6c77730b6001c8cb1ebbea71f05ec5591ea4f` |
| Môi trường build và kiểm chứng | AWS CodeBuild tạm thời; máy cá nhân chạy Git Bash, Python 3.12.16, AWS CLI 2.42.7 |
| Trạng thái | CP0–CP4 hoàn tất; tài nguyên cloud đã thu hồi |

## CP0 · Chuẩn bị

Đã fork repo, cài dependency đúng app/uv.lock, đăng nhập AWS bằng credential tạm thời qua profile `day16-lab`, xác minh account của project và cấu hình Gemini trong `.env` được gitignore. Danh tính triển khai là phiên assumed-role `AccountFullAccessRole`; không dùng access key dài hạn trong repo. Console xác nhận Free plan và 100 USD credit ở thời điểm kiểm tra trước triển khai.

Máy Windows chưa có Docker/WSL. Vì vậy, bổ sung `AWS_BUILD_MODE=codebuild` để build cùng Dockerfile bằng Docker Buildx trên CodeBuild, vẫn triển khai dịch vụ bằng nhánh AWS CLI/CloudFormation của lab. Source gửi cho build chỉ gồm các file ứng dụng được chỉ định, không gồm `.env`, API key hoặc state. Hạ tầng chính vẫn theo `aws/infra.yaml`.

## CP1 · Deploy image lên cloud

Lệnh chạy trong cùng checkout, profile, Region và LAB_NAME:

```bash
export AWS_PROFILE=day16-lab
export AWS_REGION=ap-southeast-2
export LAB_NAME=day16-nghiacx-cli
export AWS_BUILD_MODE=codebuild
./aws/lab.sh deploy v1
```

Đã tạo ECR repository, push image Linux amd64 và triển khai ECS Fargate task bằng image digest. Kết quả thực thi:

```text
Successfully created/updated stack - day16-nghiacx-cli
Deployed v1 (sha256:06e35a215aceec5da09ceeca17d6c77730b6001c8cb1ebbea71f05ec5591ea4f). Run aws/lab.sh endpoint to get the task URL.
```

ECS ghi nhận 1 task chạy, 0 task pending. Container khởi động với `version=v1 provider=gemini model=gemini-3.1-flash-lite`; health check của container trả HTTP 200.

## CP2 · Gọi API cloud

Mạng máy cá nhân timeout khi truy cập cổng 8080, dù IPv4 đã khớp rule /32. Để kiểm chứng độc lập, dùng `AWS_VERIFY_MODE=codebuild`: chạy chính `app/smoke.py` từ một máy CodeBuild tạm thời trên AWS. Chỉ mở thêm TCP 8080 từ IPv4 /32 của máy kiểm chứng, sau đó thu hồi rule. Máy kiểm chứng không nhận API key Gemini.

```bash
export AWS_VERIFY_MODE=codebuild
./aws/lab.sh verify
```

Kết quả thật từ dịch vụ ECS Fargate, không phải demo local:

```text
DAY16_SMOKE {"status": "ok", "version": "v1", "model": "gemini-3.1-flash-lite", "provider": "gemini", "request_id": "419fe23a25964c23bc4b6160f9856816", "reply": "Theo ghi chú Day 16, các bước triển khai chatbot trên cloud (tùy thuộc vào nền tảng bạn chọn) như sau:\n\n**Trên AWS:**\n1. **ECR:** Lưu trữ Docker image của chatbot.\n2. **ECS (với Fargate):** Lập lịch và chạy container chatbot.\n3. **CloudWatch:** Thu thập và lưu trữ log của hệ thống.\n\n**Trên Google Cloud (GCP):**\n1. **Artifact Registry:** Lưu trữ Docker image.\n2. **Cloud Run:** Triển khai và vận hành container.\n3. **Cloud Logging:** Thu thập log hoạt động.\n\n*Lưu ý:* Đối với việc quản lý các thông tin nhạy cảm (secrets), bạn nên sử dụng các dịch vụ chuyên dụng như **AWS Secrets Manager** hoặc **GCP Secret Manager** để bảo mật thay vì hard-code trực tiếp vào mã nguồn."}
```

CloudWatch ghi nhận `GET /healthz`, `GET /version` và `POST /chat` đều trả HTTP 200 cho lượt kiểm chứng này. Model Gemini thực sự xử lý câu hỏi và sử dụng tool của chatbot.

## CP3 · Đối chiếu CloudWatch log

Đã chạy `./aws/lab.sh logs` trước khi dọn. Dòng `chat_ok` của cùng request:

```text
2026-11-30T10:20:07.732000+00:00 ecs/chatbot/a9fb132df6694b2f9f4759d143821697 INFO:     chat_ok request_id=419fe23a25964c23bc4b6160f9856816 version=v1 latency_ms=3903 tool_calls=2
```

| Trường đối chiếu | Giá trị |
| --- | --- |
| request_id trong response và log | `419fe23a25964c23bc4b6160f9856816` |
| release | `v1` |
| latency_ms | `3903` |
| tool_calls | `2` |

Dòng log có timestamp UTC 10:20:07 ngày 30/11/2026, tương ứng 17:20:07 giờ Việt Nam. Log lấy từ task ECS của lượt triển khai đang kiểm chứng; các dòng từ lượt thử trước không được dùng để chứng minh request này.

## Danh tính, đường request và secret

- **Danh tính deploy:** AWS CLI profile `day16-lab`, phiên assumed-role `AccountFullAccessRole`, tạo/cập nhật CloudFormation, ECR và tài nguyên lab. Đây là quyền của người triển khai, không phải quyền của mã chatbot.
- **Danh tính runtime:** CloudFormation tạo ECS task execution role (`TaskExecutionRole`) để kéo image từ đúng ECR repo, ghi log vào log group của lab và đọc đúng SSM parameter chứa key. Mã chatbot không cần ECS task role vì chỉ gọi provider LLM qua HTTPS.
- **Đường request:** máy kiểm chứng CodeBuild → public IPv4 của ECS Fargate task, HTTP cổng 8080 → FastAPI `/healthz`, `/version`, `/chat` → Gemini qua HTTPS → phản hồi có `request_id`. ECS gửi stdout/stderr tới CloudWatch qua driver `awslogs`.
- **Mạng:** VPC có hai subnet, route qua Internet Gateway. Ingress giới hạn theo /32; rule của máy kiểm chứng có mô tả `day16-remote-test` và đã được thu hồi. Outbound của task cho phép HTTPS.
- **Secret:** key nằm trong SSM Parameter Store dưới dạng `SecureString`, ECS inject `LLM_API_KEY` lúc khởi động. Key không được ghi vào image, log hay báo cáo. CodeBuild dùng role build riêng chỉ có quyền cần cho source/log/ECR; job kiểm chứng chỉ có thêm quyền ingress trên đúng security group của lab. Các role tạm này đã bị xóa.

## CP4 · Dọn tài nguyên

Sau khi lưu kết quả API và dòng log khớp, chạy đúng nhánh CLI trong cùng checkout, account, Region và LAB_NAME:

```bash
./aws/lab.sh destroy
```

Kết quả thực thi của lượt thành công:

```text
cleanup_ok lab=day16-nghiacx-cli
```

Đối soát độc lập sau cleanup bằng AWS API:

```text
CLEANUP_AUDIT all_absent=True checks=24
```

Đã xác nhận không còn stack `day16-nghiacx-cli`, ECR repository/image của lab, SSM parameter theo prefix lab và log group `/ecs/day16-nghiacx-cli`. Ngoài việc dọn stack, đã kiểm tra không còn project CodeBuild, role tạm, bucket source và log group của cả 5 job build/kiểm chứng trong phiên làm bài. CloudWatch log và bằng chứng đã được lưu trên máy trước khi xóa tài nguyên. Không tạo Secrets Manager secret riêng nên không có bước xóa secret thủ công.

## Lỗi đã xử lý và giới hạn

- Model Gemini từng trả 503 khi quá tải ở kiểm tra local; lượt cloud được trích ở trên trả thành công.
- Sửa adapter Git Bash trên Windows để không chuyển SSM parameter path thành đường dẫn ổ đĩa và để chuyển đường dẫn file template sang định dạng Windows.
- Các lượt deploy thử lỗi đã được dọn; lượt thành công cuối có response, log và cleanup của cùng một lần chạy.
- Có 11 kiểm thử local đạt (6 kiểm thử cleanup mô phỏng và 5 kiểm thử API dùng LLM giả lập). Các kiểm thử local là bổ sung; bằng chứng CP1–CP4 ở trên lấy từ AWS thật.
- Phần L4 phát hành/quay lui `v1 → v2 → v1` là tự chọn, chưa thực hiện.
- Dịch vụ cloud đã dọn đúng yêu cầu nên URL runtime không còn được giữ để truy cập sau lab. Giao diện Cloudroom và chế độ demo local vẫn có trong mã nguồn.

## Tài liệu bài lab

- https://github.com/VinUni-AI20k/Day16-Track2-Assignment
- https://github.com/VinUni-AI20k/Day16-Track2-Assignment/blob/main/RUBRIC.md
- https://github.com/VinUni-AI20k/Day16-Track2-Assignment/blob/main/SUBMISSION.md
