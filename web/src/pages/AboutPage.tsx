import { useQuery } from '@tanstack/react-query';
import { FlaskConical } from 'lucide-react';
import type { ReactNode } from 'react';
import { settingsApi } from '@/api/endpoints';
import { PageHeader } from '@/components/PageHeader';
import { SeverityBadge } from '@/components/SeverityBadge';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card>
      <CardHeader title={title} />
      <CardBody className="space-y-2 text-sm leading-relaxed">{children}</CardBody>
    </Card>
  );
}

export default function AboutPage() {
  const settings = useQuery({ queryKey: ['settings'], queryFn: settingsApi.get });
  const b = settings.data ?? { b1: 0.25, b2: 0.5, b3: 0.75, groupingWindowSeconds: 60 };
  return (
    <div className="space-y-4">
      <PageHeader title="Giới thiệu" description="EndpointAD Lab – đồ án môn học UIT: phát hiện bất thường trong log endpoint" />
      <div role="note" className="flex items-start gap-3 rounded-lg border border-warning/60 bg-warning/10 p-4 text-sm">
        <FlaskConical className="mt-0.5 shrink-0 text-warning" size={18} aria-hidden />
        <div>
          <b>Giới hạn dữ liệu.</b> Hệ thống là phòng thí nghiệm học thuật: dùng dữ liệu công khai (BETH, LMD-2023, EVTX-ATTACK-SAMPLES) đã ẩn danh, hoặc dữ
          liệu <b>tổng hợp</b> khi chạy bản demo (biểu ngữ “DỮ LIỆU DEMO TỔNG HỢP”). Kịch bản T3 cấy chuỗi tấn công vào tập test – kết quả không suy rộng sang
          môi trường doanh nghiệp thật. LLM chỉ diễn giải, không quyết định nhãn.
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Block title="Điểm bất thường được tính thế nào?">
          <p>
            Mỗi sự kiện được nhiều mô hình chấm (Isolation Forest, PCA, Random Forest, XGBoost, DeepLog, LSTM giám sát). Điểm thô của từng mô hình được{' '}
            <b>chuẩn hóa ECDF</b> theo tập validation về khoảng [0, 1].
          </p>
          <p>
            Điểm <b>ensemble</b> là trung bình có trọng số của các điểm chuẩn hóa (trọng số chọn trên validation). Mô hình chuỗi chưa đủ ngữ cảnh (DeepLog cần ≥ 10,
            LSTM cần 50 sự kiện của host) bị loại và trọng số được chuẩn hóa lại.
          </p>
          <p>
            Nguồn điểm: <b>Trực tuyến</b> (ML Service trả trong 200 ms), <b>Tính sẵn</b> (dự phòng từ artifact khi ML chậm/lỗi), <b>Chưa chấm</b> (không có cả hai).
          </p>
        </Block>
        <Block title="Ngưỡng τ và cảnh báo">
          <p>
            Sự kiện là bất thường khi ensemble s ≥ τens. τ chỉ được chọn trên validation theo chính sách P1/P2 (BR-04); T3 dùng lại τ của T1.
          </p>
          <p>
            Các bất thường liên tiếp trên cùng host cách nhau ≤ {b.groupingWindowSeconds} giây được gom thành một cảnh báo. Cảnh báo đi qua các trạng thái Mới →
            Đã xác nhận → Đã xử lý / Báo động giả (ghi chú bắt buộc); trạng thái đóng không mở lại được.
          </p>
        </Block>
        <Block title="Mức độ nghiêm trọng">
          <p>Biên m = (s − τens) / (1 − τens). Ngưỡng hiện tại:</p>
          <ul className="space-y-1.5">
            <li className="flex items-center gap-2">
              <SeverityBadge severity="LOW" /> m &lt; {b.b1}
            </li>
            <li className="flex items-center gap-2">
              <SeverityBadge severity="MEDIUM" /> {b.b1} ≤ m &lt; {b.b2}
            </li>
            <li className="flex items-center gap-2">
              <SeverityBadge severity="HIGH" /> {b.b2} ≤ m &lt; {b.b3}
            </li>
            <li className="flex items-center gap-2">
              <SeverityBadge severity="CRITICAL" /> m ≥ {b.b3}
            </li>
          </ul>
          <p>Cảnh báo có technique tin cậy cao thuộc Credential Access hoặc Lateral Movement được nâng tối thiểu lên Cao. Mức độ gán khi tạo, không đổi khi cài đặt đổi.</p>
        </Block>
        <Block title="Metric đánh giá">
          <ul className="ml-5 list-disc space-y-1">
            <li>Precision = TP/(TP+FP); Recall = TP/(TP+FN); F1 = 2PR/(P+R); FPR = FP/(FP+TN).</li>
            <li>AUC-ROC, AUC-PR (average precision); Precision@100 = tỷ lệ dương trong 100 điểm cao nhất.</li>
            <li>Recall theo technique chỉ có ở T3. Faithfulness LLM = |đặc trưng trích dẫn ∩ top-5 SHAP| / |trích dẫn|; &lt; 0,6 bị gắn nhãn cảnh báo.</li>
            <li>Giá trị không tính được hiển thị <b>N/A kèm lý do</b>, không bao giờ thay bằng 0. Mọi số liệu lấy nguyên từ artifact đóng băng (BR-08).</li>
            <li>Mỗi kết quả là mean ± std trên 3 seed {'{13, 42, 2026}'}; chênh lệch nhỏ hơn tổng độ lệch chuẩn coi là tương đương.</li>
          </ul>
        </Block>
        <Block title="Kịch bản">
          <ul className="ml-5 list-disc space-y-1">
            <li><b>T1</b> – Windows Sysmon (LMD-2023), track W, chia theo thời gian.</li>
            <li><b>T2</b> – Linux eBPF (BETH), track L, chia theo host gốc.</li>
            <li><b>T3</b> – T1 + chuỗi tấn công cấy từ EVTX-ATTACK-SAMPLES (technique chưa thấy khi huấn luyện).</li>
            <li><b>LIVE</b> – sự kiện gửi trực tiếp qua /ingest (Log Sender) hoặc phát lại; <b>UPLOAD-*</b> – tệp CSV người dùng tải lên.</li>
          </ul>
        </Block>
        <Block title="Thời gian & quyền">
          <p>Mọi thời điểm hiển thị theo giờ Việt Nam (UTC+07:00); rê chuột để xem giá trị UTC.</p>
          <p>VIEWER xem; ANALYST thêm phân loại cảnh báo, xuất CSV, diễn giải LLM, phát lại, tải lên; ADMIN thêm quản lý tài khoản, nạp artifact, cài đặt và audit.</p>
        </Block>
      </div>
    </div>
  );
}
