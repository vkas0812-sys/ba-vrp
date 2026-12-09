---
name: thesis-algorithm-flowcharts
description: >-
  Creates academic algorithm flowcharts from pseudocode, implementation, equations, or a supplied figure.
  Use for thesis or paper solution-method diagrams, including baseline versus proposed methods,
  ε-constraint and Pareto loops, VRP/OR algorithms, and requests for “lưu đồ thuật toán” or “flowchart phương pháp giải”.
---

# Lưu đồ thuật toán cho thesis

## Xác định luồng trước khi vẽ

1. Xác định loại hình người dùng cần. Với **vẽ lại hình**, đối chiếu theo hình gốc. Với **mô tả cách thuật toán thực sự chạy**, đọc hàm được gọi khi chạy và đối chiếu với pseudocode hoặc chương phương pháp. Với **mô tả thuật toán đề xuất**, bám theo đặc tả đã chốt. Nếu các nguồn mâu thuẫn, ghi rõ bước hoặc ký hiệu khác nhau và dùng nguồn phù hợp với mục đích của hình.
2. Lập danh sách bước và cạnh trước khi đặt tọa độ. Ghi điều kiện nguyên văn hoặc tương đương logic, giá trị được khởi tạo, lệnh giải, thời điểm lưu kết quả, công thức cập nhật, đích của từng nhánh và đầu ra. Một vòng lặp phải chỉ đúng bước chạy lại. Thuật toán ε-constraint cần đối chiếu mục tiêu bị chặn, chiều của bất đẳng thức và bước cập nhật ε. Chỉ vẽ nhánh vô nghiệm, timeout, nghiệm khả thi hoặc lọc trội khi nguồn tương ứng có bước đó. Nếu ảnh thiếu chữ hoặc cạnh, nêu điểm chưa đọc được.
3. Giữ nguyên chỉ số bài toán và mục tiêu, chỉ số trên/dưới, dấu tối ưu và ý nghĩa tập kết quả. Phân biệt vô nghiệm với solver hết thời gian. Dùng nhãn động từ ngắn bằng ngôn ngữ của tài liệu và viết điều kiện dưới dạng câu hỏi có câu trả lời tương ứng với nhãn cạnh.

## Bố cục kiểu bài báo

- Tổ chức trục chính từ trên xuống. Dùng hình chữ nhật cho bước xử lý, hình thoi cho quyết định. Nền trắng, nét đen mảnh, chữ serif và công thức LaTeX. Dùng độ rộng hộp nhất quán trong cùng một hàng hoặc panel, với khoảng thở đủ cho nhãn và đầu mũi tên.
- Dùng mũi tên thẳng cho trục chính. Đưa các đường quay lại hoặc bỏ qua bước ra rìa cột, bẻ góc 90° và gắn nhãn tại đoạn vừa rời nút quyết định. Tránh giao nhau, xuyên qua hộp hoặc đi qua nhãn.
- Dùng một cột cho một phương pháp. Khi so sánh hai phương pháp, đặt các cột song song với nhãn `(a)` và `(b)`, cùng canh theo điểm bắt đầu và đầu ra tương đương khi có thể. Căn theo ý nghĩa của các bước. Nếu nhãn quá nhỏ ở chiều rộng trang đích, xếp panel theo chiều dọc hoặc dùng hình toàn chiều rộng trang.
- Đặt nhãn panel dưới từng cột. Để caption chung và số hình trong tài liệu chính để hệ thống định dạng đánh số. Với hình dựng lại từ bài báo, dẫn nguồn trong caption theo quy định của tài liệu khi có thông tin thư mục.

## Dựng và xuất hình

- Dùng TikZ cho bản chèn thesis/paper khi cần công thức và đường nối chính xác. Sao chép [mẫu TikZ hai panel](assets/epsilon-constraint-comparison.tex) sang thư mục hình của bài viết hoặc thư mục làm việc. Dùng các style `process box`, `decision`, `flow` và `branch`. Nội dung ε-constraint trong mẫu minh họa logic của hình tham chiếu, vì vậy hãy thay nội dung, cạnh và số panel theo thuật toán đang vẽ.
- Với bản xem nhanh trong chat, dùng Mermaid theo chiều dọc. Nếu thiếu LaTeX và cần file vector, dùng Graphviz hoặc công cụ vector hiện có. Kiểm tra trực quan vị trí nhãn trên đường gấp khúc và glyph toán vì hai chi tiết này dễ lệch khi đổi công cụ.
- Chạy từ thư mục chứa bản sao `.tex`. Mẫu cần `pdfLaTeX` với `standalone`, TikZ và `newtx`. Nếu thiếu `newtx`, bỏ lệnh nạp `newtxtext,newtxmath` để dùng serif của LaTeX. Với tiếng Việt có dấu, có thể dùng `LuaLaTeX` cùng `fontspec` và một font serif có glyph tiếng Việt.

  ```sh
  pdflatex -interaction=nonstopmode -halt-on-error epsilon-constraint-comparison.tex
  # Tùy định dạng đích, dùng một trong hai lệnh Poppler bên dưới.
  pdftocairo -svg epsilon-constraint-comparison.pdf epsilon-constraint-comparison.svg
  pdftocairo -png -r 600 -singlefile epsilon-constraint-comparison.pdf epsilon-constraint-comparison
  ```

- Bàn giao mã nguồn chỉnh sửa được và PDF vector cho LaTeX. Dùng SVG hoặc PNG đủ độ phân giải ở kích thước chèn nếu quy trình Word yêu cầu. Áp dụng định dạng người dùng chỉ định.

## Kiểm tra trước khi bàn giao

- Lần theo mỗi đường từ đầu đến đầu ra, kể cả đường lặp. So từng đích nhánh với nguồn. Với hình mẫu, `ε ≥ f₁ᴵ` đưa cột (a) về bước giải `P₁`, còn `P₃` vô nghiệm đưa cột (b) đến lọc trội. Khi cột (b) còn nghiệm, thêm cặp mục tiêu và cập nhật `ε` trước khi giải lại `P₃`.
- Mở bản render ở chiều rộng chèn thực tế. Kiểm tra chữ không đè viền, công thức đủ chỉ số, nhãn thuộc đúng cạnh, mũi tên rõ hướng và các panel cân bằng. Sửa nguồn rồi xuất lại nếu một chi tiết chưa đạt.
