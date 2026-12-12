# Báo cáo cá nhân · Day26 Release gate — 2A202603987

## 1. Thông tin

- Họ tên: Khương Hoàng Nguyên
- MSSV: `2A202603987`
- Email: chưa cung cấp
- Dataset version chính: `ds-7dd41ea0b8`
- Dataset version peak: `ds-96d8e7954f`
- Python: 3.11 cho CP1; 3.13 cho eval offline trên Windows
- Bundle production cuối cùng: v2, digest `sha256:f1ef34e8c1c37433`

## 2. CP1 — Trace agent ADK

Đã cài TODO 2–7 trong `src/part1_adk_tracing.py`: OpenTelemetry instrumentation, tool `say_hello`, trace name/tag/metadata, workflow `researcher -> writer`, tạo trace ID trước và score `user-feedback`.

Chạy lại bằng Python 3.11 theo khuyến nghị của lab đã hoàn tất CP1. Các trace ID lấy từ Langfuse observations API v2:

- Example 1: `bf11b1be446686002ac64db88ec19d16` — có span `say_hello` và generation.
- Example 2: `e69bb5bd744a037188138f102599cb36` — session `demo-session-2`, trace name `hello-agent-request`, tags `google-adk`, `cookbook`, metadata `example=named-trace`.
- Example 3: `41f63b8d06a5a273eefc598de7f35cbb` — có agent spans `researcher` và `writer`, writer tóm tắt nội dung researcher.
- Example 4: `1943ef7c14b657e859f67b2468cc6e8e` — score `user-feedback=1`, kiểu `NUMERIC`, comment `The answer was helpful.`.

`run_async()` cần thiết vì OTel/Langfuse dùng async context để truyền context attributes qua task và gắn đúng trace/span. Nếu dùng vòng lặp synchronous ở đoạn cần context async, tên trace, tags và metadata có thể không được giữ trên span con.

## 3. CP2 — Release unit và baseline

- Registry v1: `release/registry.json`
- v1 digest: `sha256:417e8368e80dc27a`
- v1 report offline: `submission/reports/eval-v1-417e8368.json`
- v1 report có trace: `submission/reports/eval-v1-417e8368-traced.json`

Digest chỉ gồm `model`, `params`, `prompt`, `tools`; các trường mô tả như `name`, `description`, `commit_message` không làm đổi digest. Key lồng nhau được chuẩn hóa bằng JSON có `sort_keys=True`, nên thứ tự key không ảnh hưởng. Các trường pinned quyết định hành vi chạy thật nên phải nằm trong content hash.

Metric baseline v1:

| Metric | v1 |
|---|---:|
| score | 76.7% |
| category | 95.0% |
| priority | 60.0% |
| escalate | 75.0% |
| json_valid_rate | 100.0% |
| tool_error_rate | 0.0% |
| p95 latency | 1049.0 ms |
| cost/item | $0.000064 |

Field yếu nhất là `priority` (60.0%). Hai trace minh họa:

- Ticket `T003`, trace `ca1eeb3a33563195a520abc1f329dc01`: output `priority=P3`, field `priority` bị chấm sai.
- Ticket `T012`, trace `5ac435d87780076cd8011e51974cd6b9`: output `priority=P3`, field `priority` bị chấm sai.

Không được sửa v1 sau khi đăng ký vì registry lưu digest bất biến. Nếu file thay đổi, CLI phát hiện digest file khác digest trong registry và dừng; rollback đúng là dời label về version cũ, không sửa nội dung version cũ.

## 4. CP3 — Eval gate

Lần INCONCLUSIVE:

```text
python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --no-trace
python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/cp3-v1-limit10.json --out submission/reports/cp3-inconclusive.json
```

Kết quả `INCONCLUSIVE`, vì candidate chỉ có `n=10 < 15`.

Lần thử scratch:

- Bundle: `scratch/v1-temp.yaml`, temperature tăng lên 0.8.
- Report: `submission/reports/cp3-scratch.json`.
- Gate: `submission/reports/cp3-scratch-gate.json`.
- Kết quả: `FAIL`.
- `score_drop=0.066667 > 0.02`; các check JSON, tool error, latency và cost đều đạt.

`INCONCLUSIVE` nghĩa là chưa đủ bằng chứng để quyết định, không phải candidate kém chất lượng; vì vậy không được coi là `PASS`. `FAIL` chỉ xảy ra khi đủ mẫu/coverage nhưng có check chất lượng không đạt. `score_drop` phải so với baseline để bắt regression tương đối, kể cả khi score tuyệt đối vẫn vượt một ngưỡng chung.

## 5. CP4 — Candidate và phát hành

v2 sửa prompt bằng cách thêm luật rõ ràng cho P1/P2/P3 và luật `escalate`, giữ nguyên model `logix-mini`, temperature `0.2`, tool schema và max tokens. Bundle: `release/bundles/v2.yaml`.

| Metric | v1 | v2 |
|---|---:|---:|
| score | 76.7% | 91.7% |
| category | 95.0% | 95.0% |
| priority | 60.0% | 85.0% |
| escalate | 75.0% | 95.0% |
| p95 latency | 1049.0 ms | 1100.2 ms |
| cost/item | $0.000064 | $0.000083 |

Gate v2: `PASS`; score drop `-0.15`, latency ratio `1.0488 <= 1.3`, cost ratio `1.2969 <= 2.0`.

Audit:

- `rel-04938c901a`: `INCONCLUSIVE -> paused` do judge coverage 70%.
- `rel-1c89105a42`: `PASS -> promoted`, production chuyển từ v1 sang v2.

Trace so sánh cùng ticket `T003`:

- v1: `ca1eeb3a33563195a520abc1f329dc01`, priority sai `P3`.
- v2: `4aff77f70b0b0fe29cabb4237ca21029`, priority đúng và trace mang version/digest của v2.

Đánh đổi là prompt dài hơn làm latency tăng khoảng 4.9% và cost tăng khoảng 29.7%; cả hai vẫn nằm trong giới hạn policy.

## 6. CP5 — Báo cáo sự cố hotfix

### Timeline

1. Sinh hotfix v3 từ production v2: digest `sha256:b12961f06330dc67`.
2. `rel-dfba12a87d`: gate `FAIL`, action `blocked`, production vẫn v2.
3. `rel-c3210857a2`: override `emergency-promotion-v1`, ticket `INC-2601`, action `override-promoted`, production tạm chuyển v3.
4. Eval production sau override cho thấy score 66.7% và JSON hợp lệ chỉ 90.0%.
5. `rel-1b330c1163`: rollback về v2, action `rolled-back`.

### Nguyên nhân gốc

Diff v2 → v3 chỉ đổi trường `params.temperature`: `0.2 -> 1.3`. Hậu quả trên cùng dataset:

- score: `91.7% -> 66.7%`, giảm 25 điểm phần trăm;
- category: `95.0% -> 70.0%`;
- priority: `85.0% -> 60.0%`;
- escalate: `95.0% -> 70.0%`;
- json_valid_rate: `100.0% -> 90.0%`.

Trace bằng chứng:

- `T002`, trace `1c12b7f30c7baf9dcdaca1ae2fbbd47c`: JSON hỏng, output có `"priority": P3"`.
- `T003`, trace `ae30e6137b8e1ffbffee1310ede88bc3`: priority trở lại sai `P3`.
- `T012`, trace `af792b307278f3ac315fc481255ddbdd`: priority sai `P3`.

Gate hỏng ở `json_valid_rate=0.90 < 0.95` và `score_drop=0.25 > 0.02`; tool error, latency và cost vẫn đạt.

Nếu policy chỉ có ngưỡng tuyệt đối, hotfix này vẫn bị bắt bởi `json_valid_rate=90%`, thấp hơn ngưỡng 95%. Tuy nhiên chỉ dựa vào ngưỡng tuyệt đối sẽ bỏ sót các regression score tương đối nếu JSON vẫn hợp lệ; check `score_drop` cung cấp bằng chứng bổ sung về chất lượng so với production.

Override phải luôn có allow-list, reason, ticket và audit append-only. Rollback nhanh hơn rollback code vì chỉ đổi label `production` từ v3 về v2, không build/deploy lại và không thay đổi version bất biến.

## 7. Bonus

### B1 — Canary sticky

Đã cài `StickyRouter.assign()` và `abort()`, thêm test trong `tests/test_my_canary.py`. Session đã được gán giữ nguyên cohort khi đổi tỷ lệ; sau abort session mới đi stable còn session canary cũ được trả về theo danh sách drain.

Hash ổn định theo `session_id` vẫn chưa đủ nếu mỗi lượt lại áp dụng tỷ lệ hiện tại: khi tỷ lệ đổi, cùng session có thể được đánh giá lại và đổi bundle. Vì vậy assignment phải được lưu theo session.

### B2 — Drift

Lệnh `python src/run.py drift` cho:

- `giao_tre`: 25.0% -> 57.5%
- `hang_hong`: 45.0% -> 5.0%
- `sai_dia_chi`: 5.0% -> 17.5%
- `hoan_tien`: 5.0% -> 10.0%
- `khac`: 20.0% -> 10.0%
- PSI: `1.4102`, mức `drift`.

Eval v2 trên peak (`ds-96d8e7954f`) cho score 90.0%, category 85.0%, priority 90.0%, escalate 95.0%, JSON hợp lệ 95.0%. Bundle không đổi nhưng phân phối đầu vào đổi nên metric production có thể đổi. Đề xuất cảnh báo: PSI `<0.1` ổn định, `0.1–0.2` theo dõi, `>0.2` cảnh báo drift và chạy eval theo phân khúc.

## 8. Khó khăn và cách xử lý

- Lần chạy trong sandbox bị `WinError 10061`; chạy lại với quyền mạng thì eval traces v1/v2/v3 gửi thành công lên Langfuse.
- CP1 chạy được Example 1 nhưng Example 2 gặp `RuntimeError: Event loop is closed` trong Google GenAI async client trên Python 3.13. Không tự tạo trace ID giả; giữ log lỗi để coach kiểm tra.
- Langfuse Prompt Management mirror không ghi được `langfuse_version` do kết nối bị từ chối ở lần `init`; local registry và eval trace vẫn có digest/version đầy đủ.

## 9. Tự đánh giá

- C1: 10/10 — đủ 4 trace CP1 và score; lần chạy Python 3.13 trước đó gặp lỗi event loop, sau đó đã chạy thành công bằng Python 3.11.
- C2: 15/15.
- C3: 25/25.
- C4: 20/20.
- C5: 20/20.
- C6: 7/10 — cần bổ sung họ tên, email, repository link và ảnh GitHub PR.
- B1: 5/5.
- B2: 5/5.

Điều học được nhiều nhất là production label chỉ là alias di động; digest/version bất biến, eval gate so với baseline và audit trail cùng tạo thành khả năng rollback có kiểm chứng.

## 10. Tài liệu tham khảo

- `README.md`, `CHECKPOINTS.md`, `RUBRIC.md`, `RULES.md` của lab.
- Langfuse Python SDK documentation và Google ADK workflow documentation.
- Công cụ AI: Codex, dùng để đọc yêu cầu, triển khai TODO, viết test bonus và kiểm tra report; toàn bộ số liệu/trace trong report được sinh từ repo này với MSSV `2A202603987`.
