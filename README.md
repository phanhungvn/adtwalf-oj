<p align="center">
  <a href="https://oj.adtwalf.io.vn">
    <img src="resources/icons/adtwalf_logo_from_svg.png" alt="ADTWALF Online Judge" width="460">
  </a>
</p>

<p align="center">
  <strong>Nền tảng chấm bài lập trình thi đấu dành cho học sinh Việt Nam</strong><br>
  Luyện tập thuật toán · Kỳ thi xếp hạng · Trợ lý AI · Cộng đồng
</p>

<p align="center">
  <a href="https://oj.adtwalf.io.vn"><img alt="Website" src="https://img.shields.io/badge/website-oj.adtwalf.io.vn-1890ff?style=flat-square&logo=googlechrome&logoColor=white"></a>
  <a href="LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-2563eb?style=flat-square"></a>
  <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="Django 5.2" src="https://img.shields.io/badge/Django-5.2-092E20?style=flat-square&logo=django&logoColor=white">
  <img alt="MariaDB" src="https://img.shields.io/badge/database-MariaDB-003545?style=flat-square&logo=mariadb&logoColor=white">
  <img alt="Redis" src="https://img.shields.io/badge/cache-Redis-DC382D?style=flat-square&logo=redis&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/deploy-Docker-2496ED?style=flat-square&logo=docker&logoColor=white">
  <img alt="Status" src="https://img.shields.io/badge/status-production-16a34a?style=flat-square">
</p>

---

## Tổng quan

**ADTWALF Online Judge** là hệ thống chấm bài trực tuyến (Online Judge) tiếng Việt, được phát triển dựa trên nền tảng [DMOJ](https://dmoj.ca/) / [LQDOJ](https://lqdoj.edu.vn/) và bổ sung nhiều lớp tính năng riêng: giao diện hiện đại, bộ công cụ AI hỗ trợ ra đề, hệ thống chat cộng đồng và quy trình vận hành Docker hoàn chỉnh.

| | |
|---|---|
| **Website** | [oj.adtwalf.io.vn](https://oj.adtwalf.io.vn) |
| **Hệ thống chấm** | 4 máy chấm chạy song song qua Bridged |
| **Ngôn ngữ lập trình** | C, C++03 → C++23, Java, Pascal, Perl, Python 2/3, PyPy 2/3, AWK, Assembly x64 |
| **Giao diện** | Sáng / Tối, responsive, tối ưu cho thiết bị yếu |
| **Dữ liệu** | Hơn 1.000 bài luyện tập, kỳ thi xếp hạng và kho bài nộp nhiều năm |

## Tính năng

### Chấm bài và luyện tập

- Chấm bài tự động với 4 judge, hỗ trợ chấm song song và giới hạn tài nguyên theo từng bài.
- Chấm điểm từng phần (subtask), bộ test công khai, xem mã nguồn và kết quả từng test.
- Danh sách bài tập lọc theo dạng bài, độ khó, tác giả, mức điểm; gợi ý bài ngẫu nhiên.
- Hồ sơ người dùng với rating, biểu đồ hoạt động theo ngày và lịch sử bài nộp.

### Kỳ thi và xếp hạng

- Quản lý kỳ thi nhiều định dạng, thời gian bắt đầu/kết thúc linh hoạt, đếm ngược thời gian thực.
- Bảng xếp hạng theo điểm và thời gian, đánh dấu first-solve, xuất CSV.
- Hệ thống rating và xếp hạng thành viên, thống kê phong độ theo mùa.

### Trợ lý AI và tự động hoá

- **Gắn tag và dự đoán độ khó** bài toán từ đề bài gốc.
- **Sinh lời giải mẫu** và mã nguồn tham khảo theo ngôn ngữ.
- **Chuẩn hoá đề bài** sang Markdown chuẩn, trích xuất nội dung từ PDF.
- **AI review** và nhận xét bài nộp chạy bất đồng bộ qua Celery.
- **Curator daemon**: tự động phân loại, làm sạch và import đề hàng loạt.
- Hỗ trợ nhiều mô hình qua Poe API hoặc gateway tương thích OpenAI.

### Cộng đồng và nội dung

- **Chat realtime** đầy đủ phòng, tin nhắn, cảm xúc, lời mời, mute/ban và nhật ký kiểm duyệt.
- Blog, bảng tin, bình luận bài toán, hệ thống tổ chức và thành viên.
- Đa ngôn ngữ Việt / Anh, giao diện thông báo và cá nhân hoá.

### Giao diện và trải nghiệm

- Bộ giao diện lấy cảm hứng từ CPPro: navbar pill, hero gradient, card bo tròn, bảng dữ liệu gọn.
- Chế độ tối đầy đủ cho mọi trang, chuyển đổi tức thời theo phiên.
- CSS tối ưu hiệu năng, hỗ trợ chế độ máy yếu và mobile.

## Kiến trúc hệ thống

```mermaid
flowchart LR
  user([Thí sinh / Giáo viên]) --> cf[Cloudflare]
  cf --> nginx[Nginx]
  nginx --> site["Django + uWSGI<br/>(vnoj_site)"]
  site --> db[(MariaDB)]
  site --> redis[(Redis)]
  site --> bridge[Bridged]
  bridge --> j1[Judge 01]
  bridge --> j2[Judge 02]
  bridge --> j3[Judge 03]
  bridge --> j4[Judge 04]
  site --> ws["wsevent<br/>(WebSocket)"]
  site --> llm["LLM service"]
  llm --> provider["Poe API / OpenAI-compatible gateway"]
  site --> catbox["Catbox.moe<br/>(ảnh tải lên)"]
  celery["Celery worker"] --> db
  celery --> redis
  celery --> llm
```

### Thành phần runtime

| Thành phần | Vai trò | Công nghệ |
|---|---|---|
| `vnoj_site` | Ứng dụng chính, render trang và API | Django 5.2 + uWSGI |
| `vnoj_celery` | Tác vụ nền: AI review, sinh lời giải, xử lý đề | Celery |
| `vnoj_bridged` | Cầu nối giữa website và các máy chấm | DMOJ Bridged |
| `maycham01` → `maycham04` | Chấm bài, chạy test trong sandbox | DMOJ judge tier 1 |
| `vnoj_wsevent` | Sự kiện thời gian thực cho chat và thông báo | Node.js WebSocket |
| `vnoj_mysql` | Cơ sở dữ liệu chính | MariaDB |
| `vnoj_redis` | Cache, session, hàng đợi Celery | Redis |
| `vnoj_nginx` | Reverse proxy nội bộ | Nginx |
| `vnoj_php`, `vnoj_phpmyadmin`, `vnoj_cpanel` | Công cụ quản trị phụ trợ | PHP, phpMyAdmin, FileBrowser |

## Công nghệ sử dụng

| Lớp | Công nghệ |
|---|---|
| Backend | Python 3.11, Django 5.2, Jinja2, Celery |
| Cơ sở dữ liệu | MariaDB, Redis |
| Realtime | wsevent (Node.js), DMOJ Bridged |
| Chấm bài | DMOJ judge tier 1, sandbox Linux |
| AI | Poe API / gateway OpenAI-compatible, fastapi-poe |
| Frontend | Jinja2 templates, JavaScript thuần, CSS layers, Sass build |
| Hạ tầng | Docker Compose, Nginx, Cloudflare, uWSGI |

## Cấu trúc thư mục

```text
adtwalf-oj/
├── dmoj/                  # Cấu hình Django, settings, URL, template context
├── judge/                 # Models, views, templates, cache, utils, tasks AI
├── ai_features/           # Tag, độ khó, sinh lời giải, Markdown, quiz, PDF
├── llm_service/           # Client gọi LLM (Poe / OpenAI-compatible)
├── chat_box/              # Phòng chat, tin nhắn, kiểm duyệt
├── websocket/             # Dịch vụ wsevent (WebSocket)
├── resources/             # CSS, JS, fonts, icon, theme và ảnh README
├── templates/             # Giao diện Jinja2 (trang, widget, email)
├── locale/                # Bản dịch vi / en
├── sample_conf/           # Cấu hình mẫu cho Nginx, uWSGI
├── darkmode_generator/    # Công cụ sinh CSS dark mode
├── django_ace/            # Trình soạn thảo code
├── manage.py              # Django CLI
├── make_style.sh          # Build CSS từ Sass
├── requirements.txt       # Thư viện Python
└── uwsgi.ini              # Cấu hình uWSGI cho site
```

## Bắt đầu với môi trường phát triển

### Yêu cầu

- Python 3.11
- MariaDB 10.6+ và Redis
- Node.js 18+ (cho `websocket`/wsevent)
- Công cụ build CSS: `sassc`, `sass` hoặc `dart-sass`

### Các bước

```bash
git clone git@github.com:phanhungvn/adtwalf-oj.git
cd adtwalf-oj

python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Cấu hình database, Redis, cache, static... trong dmoj/local_settings.py
# (file này không được commit — xem mục Cấu hình bên dưới)

./make_style.sh
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```

> Cần chạy thêm Celery worker và wsevent nếu muốn thử tính năng AI và chat:
>
> ```bash
> celery -A dmoj_celery worker -l info
> node websocket/daemon.js
> ```

## Cấu hình

Các thiết lập riêng của môi trường nằm trong `dmoj/local_settings.py` (đã được `.gitignore`, không đưa lên repository):

| Nhóm | Khóa tiêu biểu |
|---|---|
| Cơ sở dữ liệu | `DATABASES` |
| Cache / session | `CACHES`, `SESSION_ENGINE`, `SESSION_CACHE_ALIAS` |
| Celery | `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` |
| Judge | `BRIDGED_JUDGE_ADDRESS`, `BRIDGED_DJANGO_ADDRESS`, `BRIDGED_DJANGO_CONNECT` |
| Realtime | `EVENT_DAEMON_URL`, `EVENT_DAEMON_KEY`, `EVENT_DAEMON_PUBLIC_URL` |
| Tệp tĩnh / media | `STATIC_ROOT`, `STATIC_URL`, `MEDIA_ROOT`, `DMOJ_PROBLEM_DATA_ROOT` |
| Bảo mật | `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SECURE_PROXY_SSL_HEADER` |
| Tải ảnh | `CATBOX_USERHASH` |
| AI | API key và `base_url` của LLM provider (Poe hoặc gateway nội bộ) |

## Triển khai production

Hệ thống chạy bằng Docker Compose với các nhóm container: `site`, `celery`, `bridged`, `wsevent`, `db`, `redis`, `nginx` và 4 judge độc lập.

Quy trình cập nhật điển hình:

1. Cập nhật mã nguồn và cài thêm thư viện (nếu có) trong image `site` / `celery`.
2. Rebuild image tương ứng và `docker compose up -d`.
3. Khi chỉ sửa template, reload uWSGI để xoá cache template:
   ```bash
   docker exec vnoj_site sh -c 'kill -HUP 1'
   ```
4. Với CSS/JS tĩnh: đặt tên file mới (ví dụ `cppro-refresh-v5.css`), cập nhật link trong template rồi copy vào volume static. Hệ thống phục vụ static với cache 30 ngày và đứng sau Cloudflare, nên đổi tên file là cách cache-bust an toàn.
5. Sao lưu cơ sở dữ liệu trước khi chạy migration lớn.

## Ảnh giao diện

<table>
  <tr>
    <td width="50%"><img src="resources/readme/home-light.jpg" alt="Trang chủ — giao diện sáng"></td>
    <td width="50%"><img src="resources/readme/problem-light.jpg" alt="Trang bài toán — giao diện sáng"></td>
  </tr>
  <tr>
    <td><img src="resources/readme/contest.jpg" alt="Chi tiết kỳ thi"></td>
    <td><img src="resources/readme/profile.jpg" alt="Hồ sơ người dùng"></td>
  </tr>
  <tr>
    <td><img src="resources/readme/problem-dark.jpg" alt="Trang bài toán — giao diện tối"></td>
    <td><img src="resources/readme/login.jpg" alt="Đăng nhập"></td>
  </tr>
</table>

## Bộ công cụ AI

| Module | Chức năng |
|---|---|
| `ai_features/problem_tagger.py` | Sinh tag và phân loại dạng bài |
| `ai_features/problem_tag_service.py` | Dự đoán độ khó, điều phối tag cho problem |
| `ai_features/solution_generator.py` | Sinh lời giải và mã nguồn tham khảo |
| `ai_features/markdown_improver.py` | Chuẩn hoá đề bài theo format Markdown |
| `ai_features/pdf_extract.py` | Trích xuất nội dung đề từ PDF |
| `ai_features/quiz_ai_service.py` | Sinh và import câu hỏi trắc nghiệm |
| `judge/tasks/llm.py` | Celery tasks cho AI review, sinh lời giải |
| `llm_service/` | Client LLM, cấu hình model, moderation, retry |
| `chat_box/` | Chat cộng đồng realtime với kiểm duyệt |

Cấu hình mặc định hỗ trợ các mô hình Gemini qua Poe API và có thể chuyển sang gateway OpenAI-compatible nội bộ bằng cách khai báo `base_url` và API key.

## Giấy phép và ghi công

- Phát hành theo giấy phép **GNU Affero General Public License v3.0** — xem [LICENSE](LICENSE).
- Dựa trên [DMOJ Online Judge](https://github.com/DMOJ/online-judge) và các đóng góp của cộng đồng [LQDOJ](https://lqdoj.edu.vn/).
- Phần giao diện, bộ công cụ AI, hệ thống chat và quy trình vận hành được phát triển cho ADTWALF.

## Liên hệ

- Website: [oj.adtwalf.io.vn](https://oj.adtwalf.io.vn)
- Email: [phanhung-dev@sgrtoj.edu.vn](mailto:phanhung-dev@sgrtoj.edu.vn)
- GitHub: [phanhungvn](https://github.com/phanhungvn)
