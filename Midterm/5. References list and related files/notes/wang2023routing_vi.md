# Ghi chú học tập — Wang et al. (2023) paper #26

**Không phải bản dịch nguyên văn từng câu.** Bài gốc Elsevier, 18 trang. File này diễn giải **hết** Introduction → Conclusion + Appendix A bằng tiếng Việt, giữ công thức và logic. Đọc PDF gốc khi cần câu chữ chính thức.

- **Nguồn:** `01_VRP_paper/26_Medical_waste_routing_infectious_risk.pdf`
- **Trích dẫn APA:** Wang, N., Cui, W., Zhang, M., & Jiang, Q. (2023). Routing optimization for medical waste collection considering infectious risk and multiple disposal centers. *Expert Systems with Applications, 234*, Article 121035. https://doi.org/10.1016/j.eswa.2023.121035
- **Vai trò BA-VRP:** key paper **#26** — engine Pareto / ε-constraint / catastrophe avoidance (min max-risk). **Không** vay S-I + VanUlden làm metric lõi BA-VRP (đã khóa residual-entry 26/08).

---

## Thông tin bài

- Tạp chí: *Expert Systems With Applications* 234 (2023) 121035. Online 27/07/2023. Nhận 09/05, sửa 11/07, chấp nhận 20/07/2023.
- Tác giả: Nengmin Wang, Wei Cui (Xi’an Jiaotong); Meng Zhang (corresponding, Xi’an Technological University); Qi Jiang.
- Từ khóa: medical waste collection; routing optimization; infectious risk; multiple disposal centers; ε-constraint method.

---

## Tóm tắt (Abstract)

Tối ưu tuyến thu gom rác y tế quyết định hiệu quả và an toàn xử lý. Tính lây nhiễm làm sự cố nặng hơn; khối lượng lớn dẫn tới thực tế **nhiều trung tâm xử lý**.

Bài đề xuất **định nghĩa rủi ro lây** gắn với quá trình nhiễm **sau sự cố** và **dân số nhiễm cuối**. Có nhiều trung tâm + **tránh thảm họa** (catastrophe avoidance): mô hình **hai mục tiêu** trên **two-commodity formulation**, đồng thời **min rủi ro lây cực đại** và **min chi phí vận chuyển**.

Giải: **ε-constraint kết hợp trọng số** để lấy **cả Pareto front**, quy trình giải cải tiến. Instance lớn: **xấp xỉ nhanh**. Cuối: thử số + phân tích độ nhạy → một số insight quản trị.

---

## 1. Introduction

Rác y tế sinh ra khi cơ sở y tế khám chữa, phòng bệnh, chăm sóc. WHO (2018): khoảng **15%** chứa chất nhiễm, độc, hoặc phóng xạ. Tính lây là一面 hại: lưỡi dao, băng gạc, bệnh phẩm, máu, nước tiểu có thể mang virus/vi khuẩn (viêm phổi, tả, lao, viêm gan…).

COVID-19: lượng rác y tế tăng khoảng **40%** (WHO, 2021). Trung Quốc: trung bình ngày từ **3.233 tấn (2019)** lên **6.200 tấn (2021)**. Xử lý lượng tăng đột biến là vấn đề xã hội (Deepak et al., 2022).

**Thu gom** là khâu then chốt: xe chuyên dụng của doanh nghiệp đủ điều kiện lấy rác từ cơ sở y tế, chở tới trung tâm xử lý (Taslimi, Batta, & Kwon, 2020). Kế hoạch tuyến quyết định: vận hành bệnh viện suôn sẻ, tránh ô nhiễm thứ cấp, bảo vệ cộng đồng. Nếu xe gặp sự cố, thùng hỏng, rác rơi/rò → lây bệnh + ô nhiễm môi trường (WHO, 2017). Vì vậy tối ưu tuyến ảnh hưởng mạnh hiệu quả và an toàn.

Khác rác độc công nghiệp: **tính lây** phóng đại hậu quả sự cố. Không chỉ dân **trực tiếp** tại chỗ, còn dân **gián tiếp** qua chuỗi lây. Đo rủi ro truyền thống **không đủ**. Thách thức thứ hai: **khối lượng lớn** (Eren & Tuzkaya, 2021) → nhiều thành phố đổi cách quản lý.

Ví dụ **Tây An**: trước chỉ 1 trung tâm, thiết kế **70 tấn/ngày**. COVID: phát sinh **163,4 tấn/ngày**. Từ 2020 xây thêm trung tâm thường + khẩn. Hiện thường **262,5 tấn/ngày**; kể cả khẩn **487,5 tấn/ngày**.

Nhiều trung tâm giúp xử lý nhưng **phức tạp hóa** quyết định: phải **chọn trung tâm**, tôn trọng **công suất** (El-Sayed et al., 2010), lượng giao không vượt sức chứa. Tuyến xe cũng phức tạp hơn. Bài toán: tối ưu tuyến thu gom **có rủi ro lây + nhiều trung tâm**.

Hai nhóm tài liệu: (i) tuyến rác độc **công nghiệp** — khác đặc trưng y tế; (ii) tuyến rác y tế, tăng sau COVID, nhưng vẫn **bám đo rủi ro rác độc thông thường**. Lỗ hổng:

1. Bỏ qua tính lây và dân **nhiễm gián tiếp**.
2. Dù một số bài nhấn catastrophe avoidance (Chiou, 2016; Zhang, Wang, He, & Jiang, 2021), đa số **min tổng rủi ro kỳ vọng** → có thể còn **một sự cố cực nặng**.
3. Ít xét **nhiều trung tâm** và tác động công suất lên tuyến/rủi ro.

**Mục tiêu kép** bài này: min **rủi ro lây cực đại** và min **tổng chi phí vận chuyển**.

**Ba đóng góp:**

1. Định nghĩa rủi ro lây mới + mô hình bi-objective khác literature: (a) rủi ro gắn **tải tức thời**, **quá trình lây sau sự cố**, **dân nhiễm cuối**; (b) mục tiêu risk = **min max** (catastrophe avoidance); (c) quyết định **tuyến + chọn trung tâm**, ràng buộc công suất, ảnh hưởng cost/risk.
2. Thuật toán đúng: ε-constraint + weighting → **cả Pareto**. Xấp xỉ nhanh cho instance lớn. Cải tiến cả hai; kiểm chứng tốc độ bằng số.
3. Sensitivity vài tham số then chốt → insight cho doanh nghiệp thu gom.

**Bố cục:** §2 review · §3 định nghĩa infectious risk · §4 cost/risk + mô hình · §5 ε-constraint · §6 số + sensitivity · §7 kết luận.

---

## 2. Literature review

Ba chủ đề: tuyến **hazmat** (chiều đi) · tuyến **rác độc** (thu hồi) · tuyến **rác y tế**.

### 2.1. Tuyến vận chuyển hazmat

Khác VRP thường: phải đo **rủi ro**. Erkut & Ingolfsson (2005) liệt kê: traditional risk, population exposure, incident rate, perceived risk, expectation-variance, negative utility, **min-max risk**, conditional risk. Dạng phổ biến: bi-objective min cost + min risk. Mốc sớm: Zografos & Androutsopoulos (2004). Sau đó: đo rủi ro thực tế hơn + điều kiện vận tải khác.

Ví dụ đo rủi ro: Pradhananga et al. (2010) population exposure + ACS; Ardjmand et al. (2016) stochastic location-allocation-routing; Wang et al. (2018) min cost **và** min **max-risk từng xe** (tránh tổng thấp nhưng một xe rất cao); Zhang, Wang, & He (2019) risk theo **tải thật**, ε-constraint; Zhang et al. (2021) catastrophe avoidance, min **max population exposure**.

Điều kiện vận tải: mạng time-dependent (Androutsopoulos & Zografos, 2012); cấm đường + TW (Fan et al., 2015); hạn chế giao thông + GA trọng số (Hu et al., 2019); đường-sắt hai giai đoạn ngẫu nhiên (Ghaderi & Burdett, 2019); fleet không đồng nhất (Bula et al., 2019). Review rộng: Mohri, Mohammadi, & Gendreau (2022).

### 2.2. Thu gom rác độc (reverse)

Khác chiều đi: thu hồi. Cost + risk. Đo phổ biến: **tổng dân số phơi nhiễm kỳ vọng (TEPE)**. Mô hình: chọn đường, VRP, LRP.

Bảng 1 (rút): Das et al. 2012 path + vulnerability; Zhao & Zhu 2016 VRP explosive + TEPE + Tchebycheff; Asgari et al. 2017 LRP công nghệ xử lý; Zhao & Ke 2017 LRP + mua xe; Rabbani et al. 2018 LRP site risk NSGA-II/PSO; Saeidi-Mobarakeh et al. 2020 bi-level LRP; Rabbani et al. 2021 thêm cân workload.

### 2.3. Thu gom rác y tế

Khác rác công nghiệp; COVID làm nóng chủ đề.

Không trực tiếp risk: Nikzamir & Baradaran (2020) cost + phát thải; Eren & Tuzkaya (2021) TSP + safety score; Gao et al. (2021) periodic VRP.

Min risk kiểu TEPE: Govindan et al. (2021) LRP đa chu kỳ; Tirkolaee et al. (2021) thêm vi phạm TW; Kordi et al. (2022) fuzzy demand.

Đo khác: Taslimi et al. (2020) TEPE vận chuyển **+ occupational risk** (rác chờ tại cơ sở trước khi xe tới) — **set-partitioning VRP**; Ghannadpour et al. (2021) risk = tổng thời điểm tới.

Bảng 2: hầu hết TEPE, **không** phản ánh tính lây. Ít bài infectious waste (Zhao, Wu, & Ke 2021; Hassanpour et al. 2023) nhưng **ít** bàn **chuỗi lây sau sự cố** và dân nhiễm gián tiếp. Ít catastrophe avoidance; ít nhiều trung tâm.

**Novelty bài này (hàng “This paper” Bảng 2):** objectives cost + risk; metric = **maximum infectious risk**; mô hình **two-commodity VRP**; feature = **nhiều disposal centers**; giải = exact + approximation trên ε-constraint.

Lần đầu xét dân **nhiễm gián tiếp**. Ghép catastrophe avoidance + tải tức thời + nhiều trung tâm. Two-commodity; tính chất bài toán; exact + xấp xỉ; sensitivity.

---

## 3. Mô tả bài toán và công thức

### 3.1. Mô tả

Mạng: **1 depot** + tập cơ sở y tế + tập trung tâm xử lý. Mỗi cơ sở có lượng rác `q_i`. Depot có đội xe. Mỗi trung tâm có sức chứa `l_j`. Khoảng cách cung và đơn giá `c` biết trước.

Quyết định: xe xuất phát depot → thăm cơ sở lấy rác → giao **một** trung tâm → về depot. Hình 1: sơ đồ tuyến, số trên cung = mã xe.

Sự cố khi xe đang chở rác: chất lây lan tới dân gần chỗ; người nhiễm trực tiếp có thể lây tiếp cho đến khi lực lượng khẩn kiểm soát. Hai mục tiêu: min **max infectious risk** và min **tổng cost**.

**Giả thiết:**

1. Số xe depot **đủ**.
2. Mỗi cơ sở thăm **đúng một lần**; `q_i` không vượt sức chứa xe `Q`.
3. Mỗi xe giao rác cho **đúng một** trung tâm.
4. Tổng sức chứa mọi trung tâm ≥ tổng rác.

**Ký hiệu (Bảng 3):**  
`G(V,A)`; `V = {v_0} ∪ V_H ∪ V_D`; `V_H = {v_1,…,v_n}` cơ sở; `V_D = {v_{n+1},…,v_{n+m}}` trung tâm; `d_{ij}` khoảng cách; `c` cost/đơn vị; `K` số xe; `Q` sức chứa xe; `q_i` lượng rác cơ sở; `l_j` sức chứa trung tâm.

### 3.2. Infectious risk

Rủi ro lây = **dân số nhiễm cuối**: người **phơi trực tiếp** vì sự cố + người **nhiễm gián tiếp** sau đó (Hình 2). Ký hiệu Bảng 4: `r_{ij}`, nồng độ `C_{ij}`, tải `y_{ij}`, hàm lượng nhiễm/đơn vị rác `υ_η`, thể tích `vol_{ij}`, bán kính `R_{ij}`, chiều cao `H_{ij}`, tốc độ khuếch tán ngang `μ_{ij}`, thời gian khuếch tán `t_{ij}`, ngưỡng nồng độ `C_threshold`, mật độ dân `ρ_{ij}`, dân phơi trực tiếp `I_{ij}`, thời gian kiểm soát `T`, dân nhiễm cuối `I_{ij}(T)`, hệ số lây `λ_ϛ`, tổng dân `N`, dân chưa nhiễm `S_{ij}`.

#### 3.2.1. Dân phơi trực tiếp — VanUlden box

Sự cố → chất lây khuếch tán không khí. **VanUlden’s box:** vùng ảnh hưởng = **hình trụ**, đáy mặt đất, tâm = chỗ sự cố (Hình 3). Đáy phình theo thời gian; chiều cao ≈ độ cao lớp phản xạ khí quyển.

**Định nghĩa 1.** Nồng độ trên cung `(v_i,v_j)`:

\[
C_{ij}=\frac{\upsilon_\eta y_{ij}}{\mathrm{vol}_{ij}}=\frac{\upsilon_\eta y_{ij}}{\pi R_{ij}^{2} H_{ij}}=\frac{\upsilon_\eta y_{ij}}{\pi(\mu_{ij}t_{ij})^{2}H_{ij}}.
\]

Diện tích khuếch tán: `π R_{ij}^{2} = υ_η y_{ij} / (C_{ij} H_{ij})`. Khi nồng độ < ngưỡng thì khó gây nhiễm trực tiếp. Vùng nhiễm trực tiếp cần `C_{ij} ≥ C_threshold`, nên

\[
\pi R_{ij}^{2}=\frac{\upsilon_\eta y_{ij}}{C_{\mathrm{threshold}}H_{ij}}.
\]

Nhân mật độ dân:

\[
I_{ij}=\rho_{ij}\pi R_{ij}^{2}=\frac{\rho_{ij}\upsilon_\eta y_{ij}}{C_{\mathrm{threshold}}H_{ij}}.
\]

#### 3.2.2. Dân nhiễm cuối — mô hình S-I

Người nhiễm trực tiếp còn lây tiếp. Dùng **S-I** (Allen & Burgin, 2000): `I(t+Δt) = I(t) + λ_ϛ Δt S(t)`.

Với thu gom: `t=0`, `Δt=T` (thường 1 ngày; thời gian kiểm soát sự cố thường < 1 ngày).

**Định nghĩa 2.** `I_{ij}(T) = I_{ij} + λ_ϛ T S_{ij}`.

Vì `N = I_{ij} + S_{ij}`:

\[
I_{ij}(T)=I_{ij}+\lambda_\varsigma T(N-I_{ij})=(1-\lambda_\varsigma T)I_{ij}+\lambda_\varsigma T N.
\]

**Định nghĩa 3 — metric rủi ro cung:**

\[
r_{ij}=I_{ij}(T)=(1-\lambda_\varsigma T)\frac{\rho_{ij}\upsilon_\eta y_{ij}}{C_{\mathrm{threshold}}H_{ij}}+\lambda_\varsigma T N.
\]

→ `r_{ij}` **tăng theo tải tức thời** `y_{ij}`. Hằng số `λ_ϛ T N` không đổi theo tuyến (cùng `N,T,λ`).

---

## 4. Mô hình tối ưu tuyến

Vì risk phụ thuộc tải tức thời → **two-commodity** (Baldacci, Hadjiconstantinou, & Mingozzi, 2004; Zhao & Ke, 2017; Zhang et al., 2019).

**Biến:**

- `x_{ij} ∈ {0,1}`: xe đi cung `(v_i,v_j)` (đoạn depot/cơ sở).
- `y_{ij}`: phần **có tải** trên cung; `z_{ij}`: phần **trống**; `y_{ij}+z_{ij}=Q`.
- `k`: số xe dùng.
- `u_{ij} ∈ {0,1}`: xe từ cơ sở `v_i` tới trung tâm `v_j`.

### 4.1. Max-risk và cost — hai giai đoạn (Hình 5)

- **Stage-I:** depot → chuỗi cơ sở (thu gom).
- **Stage-II:** cơ sở cuối → trung tâm → về depot.

Xe **rỗng** trên `(v_0, v_i)` (mọi cơ sở) và `(v_j, v_0)` (mọi trung tâm về depot).

**Mệnh đề 1.** `r_{0i}=0` (∀ cơ sở) và `r_{j0}=0` (∀ trung tâm về depot).

Max-risk Stage-I = max `r_{ij}` trên cặp cơ sở–cơ sở. Cost Stage-I = `∑ c d_{ij} x_{ij}` trên `{v_0}∪V_H` → `V_H`.

Max-risk Stage-II = max `r_{ij}` cơ sở → trung tâm. Cost Stage-II = `∑ (c d_{ij} + c d_{j0}) u_{ij}`.

### 4.2. Bài toán P0 (bi-objective)

**Mục tiêu (1)** — catastrophe avoidance:

\[
\min f_1=\min\max_{v_i,v_j\in V_H\cup V_D} r_{ij}=\min\max I_{ij}(T).
\]

**Mục tiêu (2)** — cost:

\[
\min f_2=\sum_{v_i\in\{v_0\}\cup V_H}\sum_{v_j\in V_H} c d_{ij}x_{ij}+\sum_{v_i\in V_H}\sum_{v_j\in V_D}(c d_{ij}+c d_{j0})u_{ij}.
\]

**Ràng buộc (ý nghĩa):**

| # | Ý |
|---|---|
| (3) | Cân bằng two-commodity tại mỗi cơ sở: tổng `(y+z)` ra − vào = `2 q_i`. Ví dụ Hình 6: cơ sở `v_7`, `q_7=6`, `Q=20`: `(y_{74}+z_{72})−(y_{27}+z_{47})=(10+16)−(4+10)=12=2×6`. |
| (4) | Tổng tải `y` vào trung tâm = tổng rác. |
| (5)–(6) | Phần trống / xuất phát depot: xe rỗng lúc đi (`z_{i0}` tổng = `kQ`). |
| (7)–(8) | `y+z = Q x` (cung thu gom); `y+z = Q u` (cung tới trung tâm). |
| (9) | Mỗi cơ sở thăm đúng 1 lần (bậc vào/ra). |
| (10) | `k ≤ K`. |
| (11) | Mỗi xe ≤ 1 trung tâm. |
| (12) | `∑ y_{ij} ≤ l_j` công suất trung tâm. |
| (13) | Công thức `I_{ij}(T)` như Định nghĩa 3. |
| (14)–(16) | `k` nguyên; `y,z ≥ 0`; `x,u` nhị phân. |

---

## 5. Phương pháp giải

P0 = **MIP hai mục tiêu**. Weighting dễ làm 1 mục tiêu nhưng **khó lấy cả Pareto**. ε-constraint: giữ 1 mục tiêu, mục tiêu kia thành `f ≤ ε`, quét ε (Haimes et al., 1971). Kết hợp MIP đúng có thể lấy **cả front** (Bérubé, Gendreau, & Potvin, 2009) — tiện phân tích tính chất và sensitivity.

Lý do thực tiễn: đại dịch cần gom **nhanh, nhiều chuyến**. Ít cơ sở → ε + MIP đúng. Nhiều cơ sở → ε + xấp xỉ đa thức. Precedent: Wang et al. 2018; Zhang et al. 2021; Liang et al. 2023.

### 5.1. Exact: ε-constraint + weighting

**A0 (chuẩn):** biến P0 thành `min f_2` s.t. `f_1 ≤ ε` và `min f_1` s.t. `f_2 = f_2(x*)`. Lấy Ideal `(f_1^I, f_2^I)` và Nadir `(f_1^N, f_2^N)` (Hình 7). Khởi `Y_0={(f_1^N,f_2^I)}`, `ε = f_1^N − δ`. Lặp: giải P1, rồi P2, hạ ε, đến khi `ε < f_1^I`. Xóa nghiệm bị trội → Pareto `Y`.

**A1 (cải tiến):** **không** cần Ideal/Nadir. Một MIP `P3`: `min f_3 = f_2 + θ f_1` với `θ` rất nhỏ (khác bậc độ lớn so với `f_2`).

- **P1:** min `f_2` s.t. (3)–(16) và `max I_{ij}(T) ≤ ε` (17).
- **P2:** min `f_1` s.t. cost = `f_2(x_1*)` (18).
- **P3:** min `f_2 + θ max I` (19) s.t. (3)–(16).
- **P4 / P5:** min riêng `f_1` hoặc `f_2` (dùng chọn `θ`, `δ`).

`θ f_1(x_4*)` nhỏ hơn bậc `f_2(x_5*)`; `δ` nhỏ hơn bậc `f_1(x_4*)`.

**A1 steps:** P3; `Y_0=∅`, `ε=M` lớn; giải P3; nếu feasible, ghi `(f_1,f_2)`, đặt `ε = f_1* − δ`, lặp; nếu inf, xóa dominated → Pareto. Số MIP **ít hơn** A0 (Hình 8).

### 5.2. Xấp xỉ lớn

P3 NP-hard, gọi nhiều lần. Xấp xỉ **Order-first split-second** (Hình 9).

**Stage-I:** (1) subnet `G'` = depot + cơ sở; (2) TSP min cost, **Christofides** (đa thức); (3) điều kiện **cắt** tuyến: vượt `Q`; risk cung kế `> ε`; **min** risk từ cơ sở kế tới **mọi** trung tâm `> ε`; (4) xe 1 đi theo thứ tự TSP; chạm cắt → dừng, xe mới từ depot tiếp; (5) hết cơ sở → hết Stage-I.

**Stage-II:** mỗi xe, với tải và vị trí hiện tại, chọn trung tâm **min cost** `(d_{hj}+d_{j0})` sao cho risk `≤ ε` và còn sức chứa; rồi về depot.

TSP operator (Hình 10): sinh `n` TSP (TSP1 = Christofides), chạy split trên từng cái, lấy nghiệm tốt nhất.

**Tính chất 1.** Xe đã đi `p=(v_0,…,v_a)`, risk tới cơ sở kế `v_b`:

\[
r_{ab}=(1-\lambda_\varsigma T)\frac{\rho_{ab}\upsilon_\eta \sum_{v_h\in V(p)\setminus\{v_0\}} q_h}{C_{\mathrm{threshold}}H_{ab}}+\lambda_\varsigma T N.
\]

(Tải = tổng `q` đã lấy.)

**Tính chất 2.** Risk từ `v_b` tới một trung tâm `v_j`: mẫu tương tự, tử số `q_b + ∑ q` đã lấy.

**Hệ quả 1.** Min trên `j ∈ V_D` của risk đó.

**Ba điều kiện cắt:** `q_b + ∑ q > Q`; risk Property 1 `> ε`; min Property 2 `> ε`.

**A2 (rút):** TSP1…TSPn; với mỗi τ: khởi xe, đi nếu ba điều kiện thỏa, không thì xe mới; tính `C_I, R_I`; gán trung tâm min cost khả thi; `C_{II}, R_{II}`; ghi `C_τ, R_τ`; chọn tốt nhất.

Độ phức tạp: Christofides `O(n^3)`; vòng xe `O(n^2)`; gán trung tâm `O(m n^2)` trong vòng TSP `n` → **`O(m n^4)`**.

**Định lý 1.** A2 giải P3 trong `O(m n^4)` (đa thức).

**Định lý 2.** Tỉ lệ xấp xỉ (vì `θ` nhỏ, P3 ≈ min cost):

\[
\alpha=\frac{3}{2}+\frac{Q\sum_{v_i\in V_H}(d_{0i}+D_{i0})}{2\sum_{v_i\in V_H}d_{0i}q_i},\quad D_{i0}=\max_{v_j\in V_D}(d_{ij}+d_{j0}).
\]

Càng gần 1 khi: vòng qua trung tâm không đội cost nhiều, hoặc `q_i` gần `Q`. Instance lớn: A1 nhưng bước giải P3 thay bằng A2.

**Phụ lục A (chứng minh Đl. 2, ý):** Cost Stage-I ≤ `(3/2) c T(TSP) + ∑ c d_{0i}` (Christofides 3/2). Stage-II ≤ `∑ c D_{i0}`. Cận dưới CVRP Bompadre et al. (2006): `max{∑ 2c d_{0i} q_i / Q, c T(TSP)}`; bài này còn vòng trung tâm nên `f_2` lớn hơn cận đó (bất đẳng thức tam giác). Chia hai trường hợp cận dưới = đại lượng nào lớn hơn → cùng ra `α` trên.

---

## 6. Phân tích số

CPLEX 12.10 + VS C++ 2022; PC 2.3 GHz, 16 GB, Win 11. **Không có benchmark sẵn** → sinh từ **Solomon**. 12 instance: #1–#6 nhỏ (lấy tối ưu); #7–#12 lớn. Một phần đỉnh = trung tâm; còn lại depot + cơ sở (Bảng 5). `Q` thỏa GT2; `q_i` = demand Solomon; số xe depot = số cơ sở (GT1); `l_j` đồng đều, thỏa GT4.

Tham số risk: `C_threshold = 1.6×10^4` Genomic Copies/m³ (cúm không khí); `υ_η = 2.25×10^7` Genomic Copies (giọt); `H_{ij}` random [2.5, 3.5] km; `ρ_{ij}` random [10, 100].

### 6.1. So thuật toán

| Mã | Ý |
|---|---|
| A0 | ε chuẩn + MIP đúng |
| A1 | ε+weighting + MIP đúng |
| A3 | ε+weighting + A2 (có TSP operator) |
| A4 | như A3 **không** TSP operator |
| A5 | NSGA-II |

A0/A1 chỉ #1–#6. A3/A4/A5 mọi instance.

**Bảng 6 (rút):** A1 nhanh hơn A0 rõ (vd #1: 285s → 61s; #6: A0 >3600s, A1 3436s). A0/A1 không gánh #7–#12. A3 **< 1 giây** mọi instance. A5 chậm hơn A3 (17–700s). A3 lệch tối ưu: **f1 TB 18.79%**, **f2 TB 16.27%** (#1–#6).

Pareto A0 = A1 (Hình 11). Wilcoxon 95% (Bảng 7): A3 tốt hơn A4 khoảng nửa instance (TSP operator có ích). A5 thường gần tối ưu hơn đa thức nhưng chậm — **kém hợp lúc đại dịch cần gom nhanh**; vài instance A5 không thắng đa thức. Hypervolume (Hình 12): tối ưu cao nhất; A3 > A4.

### 6.2. Đổi sức chứa xe `Q`

Thử `0.75Q`; và `0.75Q` kèm `0.75c` (xe to thường đắt hơn đơn giá). Chỉ nghiệm tối ưu #1–#6 (Hình 13).

Giảm `Q` → **cost tăng** (ràng buộc chặt, ít tuyến khả thi). Xe lớn hơn có thể cost/risk thấp hơn. Nhưng có **điểm trùng** (đặc biệt #1): cùng tuyến dù khác `Q` — vì **risk**, không phải capacity, đang chặn. Nới `Q` không mãi giảm cost/risk khi feasibility bị **max infectious risk** chi phối.

Cải thiện nhờ tăng `Q` **chỉ** khi đơn giá `c` không tăng theo. Doanh nghiệp phải **nhét thông số mọi loại xe** vào mô hình rồi chọn.

### 6.3. Đổi sức chứa trung tâm `l_j`

Thử `1.25 l_j` và `0.75 l_j` trên #1–#6 (Hình 14). Xu hướng: tăng `l_j` **hạ cost và max-risk**; giảm thì ngược. #2 và #4 xu hướng yếu. Nếu `l_j` rất lớn ≈ **một** trung tâm tốt nhất luôn được chọn. Xây/nâng công suất đắt → giữ tổng công suất **mức vừa**. Trung Quốc ví dụ: duy trì công suất xử lý ~ **50%** dự phòng khẩn, tránh chi phí dư.

---

## 7. Kết luận

Tối ưu tuyến thu gom rác y tế quyết định xử lý an toàn/hiệu quả. Tính lây phóng đại sự cố; lượng lớn → nhiều trung tâm. Định nghĩa risk: **VanUlden + S-I**, gắn dân nhiễm cuối và **tải tức thời**. Mô hình two-commodity bi-objective: min cost + min **max** infectious risk (catastrophe avoidance + nhiều trung tâm).

Giải: ε-constraint + weighting (A1) lấy cả Pareto; xấp xỉ order-first split-second + điều kiện cắt + TSP operator (A2) cho instance lớn.

Số (Solomon): cải tiến thuật toán có hiệu lực. Giảm `Q` → cost tăng, nhưng không luôn khi max-risk đang chặn. Tăng `l_j` có lợi cost/risk nhưng cần mức công suất **hợp lý**, không xây vô hạn.

**Hướng mở (ba ý):**

1. Cho phép **tách** lượng rác tại cơ sở (hiện không split).
2. Risk **lưu tạm** tại cơ sở trước khi xe tới (Taslimi có occupational; bài này chưa).
3. Xấp xỉ tốt hơn (complexity/ratio); dùng nghiệm đa thức làm **warm start** metaheuristic đa mục tiêu.

**CRediT / xung đột / data:** Wang conceptual; Cui draft; Zhang method/software; Jiang edit. Không xung đột lợi ích. **Không dùng data thực trong bài** (“No data was used”). Tài trợ NSFC 72192830/72192834 và vài grant Trung Quốc.

---

## Ánh xạ sang BA-VRP (nhắc nội bộ)

| Wang #26 | BA-VRP đã khóa |
|---|---|
| Min **max** infectious risk `I_{ij}(T)` (S-I + VanUlden, tải `y_{ij}`) | Min **Ω_α residual-entry** sau Red vào `A_sensitive` (fuzzy memory). **Không** import S-I/VanUlden làm engine |
| ε-constraint Pareto cost–risk | Giữ ε-constraint / lex-ε |
| Catastrophe avoidance = không min tổng kỳ vọng | Cùng tinh thần: cap cực đại, không TEPE |
| Two-commodity, tải trên cung | Set-partitioning column `x_r`; risk trên **pattern** |
| Nhiều **disposal** `u_{ij}`, công suất `l_j` | Nhiều **C&D** `y_h` activate/operate, công suất trạm |
| Xe rỗng depot→first / last→depot → risk 0 | Depot-return chỉ tính nếu `mill_cross=1` |
| Demo Solomon ≠ field data | Demo 15/08 ≠ findings |

File này **không** thay PDF. Cite: Wang et al. (2023).
