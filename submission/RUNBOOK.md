# Tiếp tục Lab Day 16 trên AWS

Repo cá nhân: https://github.com/xuannghia2/Day16-Track2-Assignment

## Đã thực hiện trên Windows

- Checkout ở D:/VinAI/Day16-Track2-Assignment.
- Dependency ứng dụng cài bằng uv sync --locked --python 3.12.
- 11 kiểm thử local đạt; log tại submission/evidence/local-tests.txt.
- Kiểm thử API dùng LLM giả lập, kiểm thử cleanup dùng AWS/GCP CLI giả lập. Chúng không tạo tài nguyên cloud và không chứng minh CP1–CP4.

## Điều kiện để chạy cloud

Cần phiên AWS sandbox có quyền theo INSTRUCTOR.md, mã LAB_NAME do lớp cấp, AWS CLI, Docker daemon với Buildx và khóa API LLM có quyền dùng model hỗ trợ tool calling. Chỉ cài công cụ không tạo ra tài khoản sandbox hay credit.

Máy hiện có Git Bash nhưng chưa có AWS CLI, Docker và WSL. Có thể dùng một máy Linux của lớp đã có Docker và CLI; clone chính fork này vào máy đó. Chạy deploy/verify/logs/destroy trong cùng checkout, cùng phiên AWS, cùng Region và LAB_NAME. Không sao chép state hoặc credential lên GitHub.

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