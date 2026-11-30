# Tiếp tục Lab Day 16 trên AWS

Repo cá nhân: https://github.com/xuannghia2/K5-L3-Track2-DAY16-CanXuanNghia-2A202603805-CloudDeployment4AI

## Đã thực hiện trên Windows

- Checkout ở D:/VinAI/K5-L3-Track2-DAY16-CanXuanNghia-2A202603805-CloudDeployment4AI.
- Dependency ứng dụng cài bằng uv sync --locked --python 3.12.
- 11 kiểm thử local đạt; log tại submission/evidence/local-tests.txt.
- Kiểm thử API dùng LLM giả lập, kiểm thử cleanup dùng AWS/GCP CLI giả lập. Chúng không tạo tài nguyên cloud và không chứng minh CP1–CP4.

## Điều kiện để chạy cloud

Cần phiên AWS sandbox có quyền theo INSTRUCTOR.md, mã LAB_NAME do lớp cấp, AWS CLI, Docker daemon với Buildx và khóa API LLM có quyền dùng model hỗ trợ tool calling. Chỉ cài công cụ không tạo ra tài khoản sandbox hay credit.

Máy đã có Git Bash, Python 3.12 và AWS CLI 2.42.7; chưa có Docker Desktop và WSL. Lượt cloud cuối dùng CodeBuild để build và kiểm chứng API, đã hoàn tất CP0–CP4; xem REPORT.md. Có thể dùng một máy Linux của lớp đã có Docker và CLI; clone chính fork này vào máy đó. Chạy deploy/verify/logs/destroy trong cùng checkout, cùng phiên AWS, cùng Region và LAB_NAME. Không sao chép state hoặc credential lên GitHub.

## Trình tự chạy trong Bash sau khi có sandbox

Thay các giá trị trong dấu <> bằng thông tin lớp cấp. Không chạy nguyên placeholder.

```bash
export AWS_PROFILE=day16-sandbox
export AWS_REGION=<REGION_DUOC_CAP>
export LAB_NAME=day16-<MA_NHOM>
aws sts get-caller-identity
```

Nếu dùng credential phiên tạm thời theo hướng dẫn lớp, không đặt AWS_PROFILE khi profile đó không tồn tại. So khớp account/role trước khi deploy.

Sao chép .env.example thành .env và nhập LLM_PROVIDER, LLM_MODEL, LLM_API_KEY bằng editor riêng trên máy. Không dùng key giả cho lượt kiểm chứng thật.

```bash
python3 app/read_key.py .env --settings
python3 app/read_key.py .env >/dev/null
aws --version
docker info >/dev/null
docker buildx version
```

Lưu đầu ra deploy, verify và logs vào thư mục riêng không commit. Không bật set -x.

```bash
mkdir -p .evidence-private
set -o pipefail
./aws/lab.sh deploy v1 2>&1 | tee .evidence-private/deploy.txt
./aws/lab.sh verify 2>&1 | tee .evidence-private/verify.txt
./aws/lab.sh logs 2>&1 | tee .evidence-private/logs.txt
```

Chỉ chạy verify/logs nếu deploy thành công. Nếu deploy thất bại hoặc dừng sớm, vẫn phải kiểm tra và dọn tài nguyên đã tạo. CloudWatch có thể nhận log chậm: gọi lại logs cho đến khi có chat_ok của request vừa verify.

Sau khi lưu bằng chứng, dọn ngay bằng đúng nhánh CLI:

```bash
./aws/lab.sh destroy 2>&1 | tee .evidence-private/cleanup.txt
```

Nếu dọn thất bại, giữ checkout và .states/, đọc lỗi rồi kiểm tra Console hoặc hỏi trợ giảng. Chỉ đánh dấu hoàn tất khi có cleanup_ok cho đúng LAB_NAME hoặc bằng chứng thu hồi tương đương theo rubric.

## Hoàn thiện bản nộp

Điền submission/REPORT.md bằng dữ liệu thật của cùng lượt chạy: dòng Deployed, digest sha256 đầy đủ, DAY16_SMOKE, chat_ok có cùng request_id/release, tool_calls, danh tính deploy/runtime và cleanup_ok. Che thông tin tài khoản, IP riêng tư và loại bỏ mọi key/token. Chỉ tải báo cáo lên trang khóa học sau khi đã hoàn thành và kiểm tra cleanup.

## Chạy lại kiểm thử trên máy này

Trong PowerShell, từ thư mục gốc repo:

```powershell
$env:PATH="$PWD\.local-tools;D:\Git\bin;" + $env:PATH
$env:PYTHONUTF8='1'
& .\app\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

.local-tools/python3 là shim Python riêng của máy, được gitignore. Trên Linux có python3 và Bash, chạy python3 -m unittest discover -s tests -v với dependency ứng dụng đã được cài.
## Build image từ xa trên AWS (đã bổ sung)

Nếu không có Docker Desktop, dùng AWS CodeBuild để build Dockerfile của lab bằng máy Linux từ xa. Cài dependency tùy chọn trong scripts/requirements-aws-build.txt, rồi đặt AWS_BUILD_MODE=codebuild và AWSCLI_BIN trỏ đến AWS CLI v2. Cần AWS_PROFILE đã đăng nhập. Gọi aws/lab.sh deploy v1 như nhánh CLI thông thường.

scripts/aws_remote_build.py chỉ đóng gói các file ứng dụng được chỉ định; không gửi .env, key hoặc Terraform state lên build job. Role build chỉ được đọc source của job, ghi log của job và push image vào đúng ECR repository. Project CodeBuild, bucket source, inline policy, role và log group của build được dọn trong finally. Receipt và build log được giữ trong .evidence-private/ trên máy.

Từ máy Windows đã chuẩn bị, scripts/run_cloud_lab.py chạy toàn bộ deploy → verify → logs → destroy, lưu bằng chứng riêng và chỉ báo thành công nếu có request_id khớp cùng cleanup_ok. Script này đang gắn với profile day16-lab, Region ap-southeast-2 và LAB_NAME day16-nghiacx-cli; đọc cấu hình trước khi dùng trên tài khoản khác. Các adapter Git Bash riêng của máy nằm ở .local-tools/ và không được commit.

Đặt AWS_VERIFY_MODE=codebuild để chạy app/smoke.py từ máy kiểm chứng AWS thay vì mạng máy cá nhân. Job kiểm chứng chỉ nhận smoke.py và URL dịch vụ, không nhận API key. Một rule TCP 8080 cho IPv4 /32 của job được thêm với mô tả day16-remote-test; job và helper đều thu hồi rule sau kiểm tra. Role kiểm chứng chỉ có quyền ingress trên đúng security group của lab. Log gốc được lưu riêng trước khi tài nguyên job bị xóa.

## Chatbot thật trên máy cá nhân

Chạy `app/.venv/Scripts/python.exe scripts/serve_local.py`, hoặc chọn task VS Code **Day16: Chat with real Gemini**. Launcher đọc provider/model/key từ `.env` đã được gitignore và chạy server tại http://127.0.0.1:8080/. `/version` hiển thị `version=local-live` và provider thực tế. Không chạy đồng thời hai server trên cổng 8080.

`scripts/serve_local_demo.py` chỉ là demo offline trả lời theo mẫu; không dùng chế độ đó để hỏi kiến thức chung. Giao diện của server thật hiển thị **Đã kết nối**, thay vì **Demo cục bộ**.
