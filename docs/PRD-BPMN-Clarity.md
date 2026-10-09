**DOKUMEN KEBUTUHAN PRODUK**

*(Product Requirements Document)*

**RANCANG BANGUN VALIDATOR UNDERSTANDABILITY MODEL BPMN BERBASIS KERANGKA 50 GUIDELINE DAN LARGE LANGUAGE MODEL**

Lampiran Proposal Tesis Program Magister Informatika

**Nama Mahasiswa:** \[diisi\]

**NIM:** \[diisi\]

**Dosen Pembimbing:** \[diisi\]

**Nama kerja produk:** BPMN Clarity

**Versi dokumen:** 1.2 (turunan PRD v1.1)

**Tanggal:** 8 Oktober 2026

**PROGRAM STUDI INFORMATIKA PROGRAM MAGISTER**

**\[NAMA FAKULTAS DAN UNIVERSITAS\]**

**2026**

**DAFTAR ISI**



1\. Pendahuluan

1.1 Latar Belakang

Model proses bisnis yang dinyatakan dalam notasi *Business Process Model and Notation* (BPMN) 2.0 (OMG, 2011) dibaca oleh beragam pemangku kepentingan: analis bisnis memakainya untuk memahami organisasi, pelaksana proses untuk mengetahui tugasnya, dan pengembang perangkat lunak untuk memahami sistem *as-is* sebelum merancang sistem *to-be*. Karena fungsinya sebagai media komunikasi, **understandability** (keterpahaman) menjadi salah satu atribut kualitas terpenting dari sebuah model proses (Mendling et al., 2010a; Moreno-Montes de Oca et al., 2015).

Perangkat pemodelan yang tersedia saat ini, baik komersial maupun sumber terbuka, umumnya berfokus pada **correctness**, yaitu kesesuaian sintaks terhadap standar dan kelayakan eksekusi pada mesin alur kerja. Pemeriksaan terhadap aspek keterpahaman masih terbatas. Corradini et al. (2018) menghimpun 50 *guideline* understandability dari 89 publikasi, mendefinisikan metrik dan ambang batas (*threshold*) untuk sebagian di antaranya, serta membangun perangkat BEBoP yang mampu memeriksa 34 *guideline* secara otomatis. Sebagai pembanding, Signavio memeriksa 22 *guideline*, MagicDraw 8, Bizagi 7, dan Camunda 5.

Pengujian BEBoP terhadap 11.294 model dari koleksi BPM Academic Initiative (Kunze et al., 2012) menunjukkan bahwa seluruh model melanggar setidaknya satu *guideline*, dengan rata-rata sekitar delapan pelanggaran per model. *Guideline* yang paling sering dilanggar adalah *Provide activity descriptions* (96,66%), *Use default flows* (72,48%), dan *Labeling XOR gateway* (50,72%). Persentase pelanggaran juga meningkat seiring ukuran model, dari 13,22% pada model berukuran 5--15 elemen menjadi 37,61% pada model berukuran 101--150 elemen.

Sebanyak 16 dari 50 *guideline* tidak diperiksa BEBoP karena memerlukan pemahaman bahasa alami atau penilaian semantik, misalnya kejelasan *happy path*, konvensi pelabelan, dan kelayakan penggunaan *sub-process*. Corradini et al. (2018) secara eksplisit menyebut pemanfaatan indikator berbasis pemrosesan bahasa alami (Laue et al., 2016) sebagai arah penelitian lanjutan. Perkembangan *Large Language Model* (LLM) membuka peluang untuk mengisi celah tersebut. Penelitian ini merancang dan mengevaluasi sebuah validator yang menggabungkan pemeriksaan deterministik dengan penilaian berbasis LLM, sehingga ke-50 *guideline* dapat tercakup.

1.2 Rumusan Masalah

1.  Belum tersedia perangkat yang memeriksa ke-50 *guideline* understandability BPMN secara menyeluruh; perangkat terbaik (BEBoP) hanya mencakup 34 *guideline*.

2.  *Guideline* yang bersifat semantik (pelabelan, *happy path*, penggunaan *sub-process*) belum memiliki mekanisme pemeriksaan otomatis yang tervalidasi.

3.  Sebagian *guideline* bersifat rekomendasi dan dapat saling bertentangan, sehingga perangkat perlu mendukung keputusan pemodel, bukan sekadar memvonis kesalahan.

1.3 Pertanyaan Penelitian

**Tabel 1.** Pertanyaan penelitian

  ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  **Kode**   **Pertanyaan penelitian**
  ---------- ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  RQ1        Sejauh mana 50 guideline Corradini et al. dapat dioperasionalkan menjadi pemeriksaan deterministik, dan seberapa akurat pemeriksaan tersebut dibandingkan penilaian pakar?

  RQ2        Seberapa akurat dan konsisten LLM dalam menilai guideline understandability yang bersifat semantik dibandingkan penilaian pakar?

  RQ3        Apakah distribusi pelanggaran yang dihasilkan validator pada dataset publik konsisten dengan temuan empiris Corradini et al. (2018)?

  RQ4        Apakah penggunaan validator meningkatkan understandability model BPMN yang dibuat pengguna, dan bagaimana tingkat usabilitasnya?
  ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

1.4 Tujuan

1.  Merancang dan membangun validator understandability BPMN yang mencakup ke-50 *guideline*: 37 deterministik, 7 hibrida (deterministik + LLM), 5 berbasis LLM, dan 1 *checklist* manual.

2.  Mengoperasionalkan *guideline* menjadi aturan terukur beserta *threshold* yang dapat dikonfigurasi.

3.  Mengevaluasi akurasi pemeriksaan deterministik dan berbasis LLM terhadap anotasi pakar.

4.  Mengevaluasi dampak validator terhadap kualitas model dan usabilitasnya bagi pengguna.

1.5 Kontribusi Penelitian

-   **Kontribusi konseptual:** operasionalisasi 50 *guideline* menjadi spesifikasi pemeriksaan yang eksplisit, termasuk enam ekstensi di luar BEBoP (ID 25, 42, 43, 44, 49, 50).

-   **Kontribusi teknis:** arsitektur hibrida deterministik--LLM dengan validasi keluaran LLM (anti-halusinasi elemen) dan status *needs review* untuk keputusan yang harus diambil manusia.

-   **Kontribusi empiris:** data akurasi LLM dalam menilai kualitas label dan struktur BPMN, termasuk label berbahasa Indonesia, serta replikasi temuan Corradini et al. (2018).

1.6 Batasan

-   Model yang diperiksa adalah diagram *process* dan *collaboration* BPMN 2.0 dalam format XML; diagram *choreography* dan *conversation* tidak dicakup.

-   Penelitian berfokus pada understandability, bukan *correctness* eksekusi (misalnya *deadlock* atau *soundness*).

-   Bahasa label yang didukung adalah Bahasa Indonesia dan Bahasa Inggris.

-   PRD ini tidak menetapkan *tech stack*; pemilihan teknologi diserahkan pada tahap implementasi.

2\. Tinjauan Singkat dan Posisi Penelitian

Mendling et al. (2010a) merumuskan *Seven Process Modeling Guidelines* (7PMG) dan menunjukkan bahwa ukuran model adalah faktor dominan keterpahaman; Mendling et al. (2012) kemudian menurunkan *threshold* empiris, misalnya batas 31 elemen. Moreno-Montes de Oca dan Snoeck (2014) menyusun kerangka *guideline* pragmatik, namun tidak menyediakan perangkat pemeriksa. Leopold et al. (2016) memeriksa isu kualitas pada 585 model industri dengan perangkat yang tidak dirilis ke publik. Studi tentang pelabelan (Mendling et al., 2010b; Leopold et al., 2013) menunjukkan pentingnya pola *verb--object*, tetapi pemeriksaannya masih bergantung pada teknik NLP klasik.

Corradini et al. (2018) adalah kerangka paling lengkap yang tersedia, dengan 50 *guideline* yang dikelompokkan ke dalam lima kategori: General, Notation, Labelling, Patterns, dan Appearance. Penelitian ini memosisikan diri sebagai kelanjutan langsung kerangka tersebut, dengan menutup celah pada 16 *guideline* yang belum diperiksa BEBoP dan memvalidasi akurasinya secara empiris. Tabel 2 merangkum perbandingan cakupan.

**Tabel 2.** Perbandingan cakupan pemeriksaan otomatis terhadap 50 guideline

  ----------------------------------------------------------------------------------------------------------
  **Perangkat**                     **Guideline dicek otomatis**   **Keterangan**
  --------------------------------- ------------------------------ -----------------------------------------
  Camunda                           5                              Fokus correctness

  Bizagi                            7                              Proprietary

  MagicDraw                         8                              Proprietary

  Signavio                          22                             Proprietary

  BEBoP (Corradini et al., 2018)    34                             Open source; tanpa pemeriksaan semantik

  Validator usulan (BPMN Clarity)   49 otomatis + 1 manual         Deterministik + LLM; 6 ekstensi baru
  ----------------------------------------------------------------------------------------------------------

*Sumber: Tabel 8 Corradini et al. (2018), diolah.*

3\. Deskripsi Produk

3.1 Ringkasan

BPMN Clarity adalah aplikasi web mandiri yang memeriksa sebuah file BPMN terhadap 50 *guideline* understandability. Hasil pemeriksaan disajikan secara multi-modal: daftar *guideline* beserta statusnya ditampilkan berdampingan dengan diagram, dan elemen yang melanggar disorot langsung pada diagram. Pemeriksaan deterministik tersedia gratis tanpa batas, sedangkan penilaian berbasis LLM menggunakan sistem kredit.

3.2 Pengguna Sasaran

-   **Analis bisnis / perancang proses** yang memodelkan proses menggunakan Camunda Modeler, bpmn.io, Bizagi, atau Signavio.

-   **Dosen dan mahasiswa** mata kuliah manajemen proses bisnis dan rekayasa perangkat lunak, untuk *self-assessment* dan bahan ajar.

-   **Reviewer / penjamin mutu proses** yang mengevaluasi model buatan pihak lain.

3.3 Prinsip Perancangan

-   **Guideline adalah rekomendasi, bukan error.** Pengguna dapat memutuskan item *needs review* dan memberikan pengecualian (*waiver*) yang disertai alasan, karena beberapa *guideline* saling bertentangan (misalnya ID 14 vs ID 4, dan ID 19 vs ID 14).

-   **Perbaikan iteratif.** Pengguna mengunggah versi baru lalu membandingkan hasilnya: pelanggaran yang diperbaiki, pelanggaran baru, dan pelanggaran yang tetap ada.

-   **Deterministik dan dapat direproduksi.** Masukan, profil, dan versi engine yang sama selalu menghasilkan keluaran identik.

4\. Arsitektur Fungsional

Gambar 1 menunjukkan komponen logis sistem. File yang diunggah diurai menjadi model graf internal yang memuat elemen, aliran, *pool*, *lane*, hierarki *sub-process*, serta *diagram interchange* (DI). Seluruh pemeriksaan hanya membaca model graf ini. Engine deterministik berjalan sinkron, sedangkan penilaian LLM berjalan asinkron. Hasilnya diagregasi dengan profil aturan dan *waiver* menjadi skor.


**Gambar 1.** Arsitektur fungsional validator

**Tabel 3.** Komponen logis sistem

  ----------------------------------------------------------------------------------------------------------------------------------------------
  **Komponen**           **Tanggung jawab**
  ---------------------- -----------------------------------------------------------------------------------------------------------------------
  Parser                 Membaca XML BPMN 2.0 menjadi model graf internal, termasuk bounds, waypoint, marker, dan warna dari DI.

  Engine deterministik   44 unit pemeriksaan (37 DET + bagian deterministik dari 7 HYB). Setiap unit bersifat pure function tanpa I/O.

  Kalkulator metrik      Metrik Appendix B Corradini et al.: SN, NOA, NOAJS, CNC, density, heterogenitas gateway, CFC, dan size class.

  AI Review              Menyusun ringkasan JSON model, memanggil LLM, memvalidasi keluaran, lalu menggabungkannya dengan hasil deterministik.

  Agregator dan skor     Menerapkan profil aturan dan waiver, menghitung skor dan benchmark.

  Antarmuka              Aplikasi web (unggah, hasil dua panel dengan sorotan, riwayat, perbandingan) dan REST API.
  ----------------------------------------------------------------------------------------------------------------------------------------------

Kontrak setiap unit pemeriksaan terdiri atas dua operasi: applies(model) untuk menentukan apakah *guideline* relevan, dan check(model, config) yang mengembalikan status respected, violated, needs_review, atau not_applicable beserta daftar pelanggaran. Setiap pelanggaran menyimpan identitas elemen agar dapat disorot pada diagram. Status needs_review dipakai bila algoritma hanya dapat mendeteksi kandidat pelanggaran dan keputusan akhir memerlukan penilaian manusia.

5\. Kebutuhan Fungsional

5.1 Katalog Guideline dan Spesifikasi Pemeriksaan

Metode pemeriksaan: **DET** (deterministik), **HYB** (deterministik untuk bagian terukur dan LLM untuk bagian semantik), **AI** (hanya LLM), dan **MAN** (*checklist* manual). Kolom BEBoP menandai *guideline* yang juga diperiksa oleh BEBoP.

Corradini et al. (2018) hanya mempublikasikan metrik eksplisit untuk ID 2 (SN ≤ 31) dan ID 18 (rumus *split/join*). *Threshold* lainnya merupakan operasionalisasi dalam penelitian ini dan akan dikalibrasi pada tahap evaluasi (lihat Bagian 10). Semua *threshold* dapat diubah melalui profil aturan.

**Tabel 4.** Guideline kategori General (ID 1--9)

  ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  **ID**   **Nama**                                          **Metode**   **BEBoP**   **Aturan pemeriksaan / threshold default**
  -------- ------------------------------------------------- ------------ ----------- ----------------------------------------------------------------------------------------------------------------------------------------------
  1        Validate models                                   DET          ✓           XML lolos XSD BPMN 2.0. Semua sourceRef/targetRef/attachedToRef/processRef menunjuk ID yang ada. ID unik.

  2        Minimize model size                               DET          ✓           Per process, SN = jumlah activity + gateway. Violated jika SN \> 31 (Mendling 2012a).

  3        Apply hierarchical structure with sub-processes   DET          ✓           Violated jika SN \> 31 dan tidak ada subProcess/callActivity di process tersebut.

  4        Apply symmetric modelling                         AI           --          AI menilai struktur blok split--join (SESE). *v2:* metrik structuredness Φ deterministik.

  5        Highlight the \"happy path\"                      AI           --          AI mengidentifikasi happy path dan menilai apakah ia lurus/terlihat jelas, dengan koordinat DI sebagai konteks.

  6        Minimise concurrency                              HYB          --          DET: AND-split yang semua cabangnya berisi task di lane yang sama → kandidat paralel semu. AI: menilai apakah paralelisme tersebut bermakna.

  7        Model loops via loop activities                   DET          ✓           Cycle sequence flow yang berisi tepat 1 activity (+ gateway) → sarankan loop marker.

  8        Provide activity descriptions                     DET          ✓           Setiap activity punya bpmn:documentation yang tidak kosong.

  9        Minimize gateway heterogeneity                    DET          ✓           Violated jika jumlah tipe gateway berbeda dalam satu process \> 2.
  ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

**Tabel 5.** Guideline kategori Notation (ID 10--25)

  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  **ID**   **Nama**                                 **Metode**   **BEBoP**   **Aturan pemeriksaan / threshold default**
  -------- ---------------------------------------- ------------ ----------- ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  10       Use pools consistently                   DET          ✓           \(a\) Di collaboration, setiap pool terhubung ke pool lain via ≥ 1 message flow. (b) Pool non-utama yang berisi isi proses → needs_review \"pertimbangkan black-box pool untuk partisipan eksternal\". Pool utama = pool dengan SN terbesar.

  11       Use lanes consistently                   DET          ✓           Lane tanpa activity dan tanpa intermediate event → violated.

  12       Use start and end events explicitly      DET          ✓           Setiap process dan expanded sub-process punya ≥ 1 start event dan ≥ 1 end event.

  13       Use start events consistently            DET          ✓           Lebih dari 1 start event dalam satu process (di luar event sub-process) → violated, dengan saran memakai event-based start.

  14       Use end events consistently              DET          ✓           Lebih dari 1 end event → needs_review (merge jika state-nya sama). Dua end event dengan label identik → violated.

  15       Restrict usage of terminate end events   DET          ✓           Ada terminate end event → violated.

  16       Use explicit gateways                    DET          ✓           Activity/event dengan \> 1 incoming atau \> 1 outgoing sequence flow → violated.

  17       Mark exclusive gateways                  DET          ✓           Exclusive gateway yang shape DI-nya tidak isMarkerVisible=\"true\" → violated.

  18       Split and join flows consistently        DET          ✓           Rumus paper. Untuk gateway x: bernilai 0 jika (in=1 ∧ out\>1) ∨ (in\>1 ∧ out=1); selain itu 1 (violated).

  19       Balance gateways                         DET          ✓           Split dipasangkan dengan join terdekat yang mem-post-dominasinya. Violated jika tipe keduanya berbeda, atau jumlah incoming AND-join ≠ jumlah outgoing AND-split. Event-based & complex gateway dikecualikan.

  20       Use meaningful gateways                  DET          ✓           Gateway dengan in = 1 dan out = 1 → violated.

  21       Minimize inclusive OR gateways           DET          ✓           Setiap inclusive gateway → 1 violation.

  22       Use default flows                        DET          ✓           XOR/OR split tanpa default flow → violated.

  23       Use messages consistently                AI           --          AI menilai pilihan elemen pesan: send/receive task (butuh effort) vs intermediate throw/catch event (otomatis) vs message start/end.

  24       Use message flows                        DET          ✓           Send/receive task & message event tanpa message flow → violated. Pada collapsed sub-process: \> 1 message flow keluar atau \> 1 masuk ke pool yang sama → violated.

  25       Use task types consistently              HYB          --          DET: ada task generik (tanpa tipe) → violated. AI: menyarankan tipe yang tepat (user/manual/service/send/receive/script) untuk setiap task.
  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

**Tabel 6.** Guideline kategori Labelling (ID 26--39)

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  **ID**   **Nama**                           **Metode**   **BEBoP**   **Aturan pemeriksaan / threshold default**
  -------- ---------------------------------- ------------ ----------- --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  26       Document minor details             HYB          --          DET: label activity \> 6 kata, atau jumlah text annotation \> 30% jumlah activity → kandidat. AI: menilai apakah detail sebaiknya dipindah ke documentation.

  27       Use a labeling convention          HYB          --          DET → violated jika label mengandung salah satu dari: konjungsi (dan, atau, serta, and, or); kata tipe elemen (task, proses, process, gateway, event, aktivitas); atau singkatan (≤ 4 huruf kapital atau diakhiri titik, mis. \"Req.\"). AI: menilai keselarasan dengan bahasa bisnis dan tingkat abstraksi.

  28       Labelling pools                    DET          ✓           Pool tanpa nama → violated.

  29       Labelling lanes                    DET          ✓           Lane tanpa nama → violated.

  30       Labelling activities               HYB          ✓           DET: activity tanpa label, atau label duplikat (kecuali call activity yang sama) → violated. AI: pola verb + object dalam present tense.

  31       Labelling events                   HYB          ✓           DET: intermediate/boundary event bertipe (message, signal, timer, error, escalation, conditional, link) tanpa label → violated. AI: bentuk label sesuai tipe event (past participle / noun / waktu / kondisi).

  32       Labelling start and end events     DET          ✓           Ada \> 1 start (atau \> 1 end) event, dan ada yang tanpa label atau berlabel sama → violated.

  33       Labelling message events           DET          ✓           Message event tanpa message flow dan tanpa label → violated.

  34       Labelling XOR gateways             DET          ✓           Violated jika: XOR split tanpa label atau labelnya tidak diakhiri ?; XOR join berlabel; atau outgoing flow dari XOR/OR split tanpa label (kecuali default flow).

  35       Labelling AND gateways             DET          ✓           AND split/join berlabel, atau sequence flow yang keluar dari AND split berlabel → violated.

  36       Labelling converging gateways      DET          ✓           Gateway join (in \> 1, out = 1) berlabel → violated.

  37       Labelling data objects             DET          ✓           Data object reference tanpa nama → violated. Ada ≥ 2 reference ke data object yang sama tanpa data state dan tanpa \[state\] di label → violated.

  38       Labelling synchronised end/split   AI           --          AI membandingkan label end state sub-process dengan label gateway/flow tepat sesudahnya.

  39       Include loop marker annotations    DET          ✓           Activity dengan loop marker tanpa text annotation terasosiasi dan tanpa loop condition → violated.
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

**Tabel 7.** Guideline kategori Patterns (ID 40--42)

  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  **ID**   **Nama**                                     **Metode**   **BEBoP**       **Aturan pemeriksaan / threshold default**
  -------- -------------------------------------------- ------------ --------------- --------------------------------------------------------------------------------------------------------------------------------------------------------------------
  40       Reduce the number of redundant activities    HYB          --              DET: rantai ≥ 4 activity berurutan di lane yang sama tanpa boundary event → kandidat. AI: menilai apakah rantai tersebut bisa digabung atau dijadikan sub-process.

  41       Use sub-processes                            AI           --              AI menilai fragmen yang punya owner atau goal berbeda, atau yang dipakai ulang (→ call activity).

  42       Use sub-processes to scope attached events   DET          -- (ekstensi)   Boundary event bertipe sama menempel di ≥ 2 activity berurutan dengan target exception flow yang sama → violated.
  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

**Tabel 8.** Guideline kategori Appearance (ID 43--50)

  --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  **ID**   **Nama**                               **Metode**   **BEBoP**       **Aturan pemeriksaan / threshold default**
  -------- -------------------------------------- ------------ --------------- ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  43       Design neat and consistent models      DET          -- (ekstensi)   Violated (level model) jika rasio edge ortogonal \< 70%, atau rasio aspek bounding box process \< 1,2 (model tidak \"long and thin\").

  44       Avoid overlapping elements             DET          -- (ekstensi)   Violated jika: dua shape beririsan (toleransi 2px; boundary event di activity induknya dikecualikan); atau segmen edge memotong shape yang bukan endpoint-nya.

  45       Use linear sequence flows              DET          ✓               Sequence flow dengan jumlah tekukan (waypoint − 2) \> 2 → violated.

  46       Use linear message flows               DET          ✓               Aturan yang sama dengan ID 45, untuk message flow.

  47       Use a consistent process orientation   DET          ✓               Violated jika: ada pool vertikal; \> 30% sequence flow mengarah ke kiri; atau message flow dominan horizontal.

  48       Organize artifacts flows               MAN          --              Checklist manual di UI (ya/tidak/NA + catatan).

  49       Associate data objects consistently    DET          -- (ekstensi)   Association yang terhubung ke sequence flow atau gateway → violated. Association tanpa arah → violated.

  50       Keep a standard format                 DET          -- (ekstensi)   Shape activity yang width/height-nya menyimpang \> 20% dari median ukuran activity → violated (contoh di paper: activity \"Discuss...\" lebih besar dari yang lain). Penggunaan \> 3 warna fill berbeda → violated.
  --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

**Tabel 9.** Rekapitulasi metode pemeriksaan

  ----------------------------------------------------------------------------
  **Metode**    **Jumlah**   **Keterangan**
  ------------- ------------ -------------------------------------------------
  DET           37           Diukur langsung dari XML/DI

  HYB           7            Kandidat dari kode, penilaian semantik oleh LLM

  AI            5            Hanya LLM

  MAN           1            Checklist pengguna

  Total         50           34 di antaranya juga dicek BEBoP
  ----------------------------------------------------------------------------

5.2 Kebutuhan Fungsional Sistem

Kebutuhan fungsional diturunkan dari *user story* PRD v1.1 dan diberi kode KF.

**Tabel 10.** Daftar kebutuhan fungsional

  ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  **Kode**   **Kebutuhan (format user story)**                                                                                                                                                                               **Prioritas**
  ---------- --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- ---------------
  KF-001     Sebagai visitor, saya ingin melihat landing page dan katalog 50 guideline (nama, deskripsi, contoh baik/buruk), sehingga saya paham apa yang dicek sebelum mendaftar                                            Tinggi

  KF-002     Sebagai visitor, saya ingin login dengan Google, sehingga tidak perlu membuat password                                                                                                                          Tinggi

  KF-010     Sebagai user, saya ingin meng-upload file .bpmn/.xml, sehingga model saya langsung dicek terhadap guideline deterministik                                                                                       Tinggi

  KF-011     Sebagai user, saya ingin melihat daftar guideline beserta statusnya (hijau = respected, merah = violated, kuning = needs review, abu = N/A), sehingga saya tahu apa yang harus diperbaiki                       Tinggi

  KF-012     Sebagai user, saya ingin mengklik sebuah guideline dan melihat elemen pelanggarnya di-highlight di diagram, sehingga saya langsung tahu lokasinya                                                               Tinggi

  KF-013     Sebagai user, saya ingin mengklik sebuah elemen di diagram dan melihat guideline apa saja yang dilanggarnya                                                                                                     Sedang

  KF-014     Sebagai user, saya ingin setiap pelanggaran disertai deskripsi guideline, nilai terukur vs threshold, dan saran perbaikan, sehingga saya bisa belajar sambil memperbaiki                                        Tinggi

  KF-015     Sebagai user, saya ingin melihat Understandability Score, breakdown per kategori, dan benchmark size class                                                                                                      Tinggi

  KF-016     Sebagai user, saya ingin meng-upload versi baru dari model yang sama dan melihat perbandingannya (guideline yang baru lulus, baru dilanggar, tetap dilanggar), sehingga saya bisa memperbaiki secara iteratif   Tinggi

  KF-017     Sebagai user, saya ingin memutuskan item needs_review (\"benar melanggar\" / \"bukan pelanggaran\"), sehingga skor mencerminkan penilaian saya                                                                  Tinggi

  KF-018     Sebagai user, saya ingin men-waive pelanggaran dengan alasan wajib (mis. \"ID 14 dikorbankan demi ID 4\"), dan waiver tetap berlaku di versi berikutnya selama elemen dan guideline-nya sama                    Sedang

  KF-019     Sebagai user, saya ingin menjalankan AI Review (1 kredit) untuk 12 guideline AI/HYB, sehingga mendapat penilaian label dan pola yang tidak bisa diukur algoritma                                                Tinggi

  KF-020     Sebagai user, saya ingin mengisi checklist manual (ID 48)                                                                                                                                                       Rendah

  KF-021     Sebagai user, saya ingin membuat Rule Profile (aktif/nonaktif per guideline, override threshold), sehingga guideline sesuai dengan domain saya (mis. \"Model Eksekusi\" vs \"Model Komunikasi\")                Sedang

  KF-022     Sebagai user, saya ingin mengekspor laporan hasil sebagai PDF/Markdown/JSON, sehingga bisa dilampirkan di review atau tugas                                                                                     Sedang

  KF-023     Sebagai user, saya ingin melihat riwayat model dan versinya di dashboard                                                                                                                                        Tinggi

  KF-024     Sebagai user, saya ingin membeli AI credit dan melihat riwayat transaksi                                                                                                                                        Tinggi

  KF-025     Sebagai user, saya ingin membuat API key dan memanggil REST API untuk cek deterministik, sehingga bisa diintegrasikan ke tool atau CI saya                                                                      Sedang

  KF-030     Sebagai admin, saya ingin mengedit teks guideline (EN/ID), saran, dan default threshold lewat panel admin tanpa deploy ulang                                                                                    Tinggi

  KF-031     Sebagai admin, saya ingin melihat statistik agregat (guideline yang paling sering dilanggar, distribusi size class), sehingga bisa dibandingkan dengan temuan paper                                             Sedang

  KF-032     Sebagai admin, saya ingin mengelola daftar model AI yang tersedia dan paket kredit                                                                                                                              Tinggi
  ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

6\. Skor Understandability dan Benchmark

-   **Skor** = respected / (applicable − waived) × 100, dihitung atas *guideline* yang aktif pada profil.

-   Item *needs review* yang belum diputuskan pengguna diberi bobot 0,5.

-   *Guideline* AI/HYB yang bagian LLM-nya belum dijalankan dinilai dari bagian deterministiknya saja dan diberi label \"parsial\".

-   Skor juga dirinci per kategori: General, Notation, Labelling, Patterns, dan Appearance.

**Benchmark** membandingkan persentase *guideline* yang dilanggar model dengan rata-rata dataset Corradini et al. (2018) pada kelas ukuran yang sama (Tabel 11). Agar sebanding, benchmark hanya dihitung atas 34 *guideline* BEBoP.

**Tabel 11.** Rata-rata persentase guideline dilanggar per kelas ukuran model

  -------------------------------------------------------------------------------------------------
  **Kelas ukuran (elemen)**   **Jumlah model**   **Rata-rata elemen**   **% guideline dilanggar**
  --------------------------- ------------------ ---------------------- ---------------------------
  5--15                       6.604              10                     13,22%

  16--25                      2.683              20                     19,64%

  26--45                      1.432              33                     25,62%

  46--100                     541                63                     33,48%

  101--150                    34                 114                    37,61%

  Total                       11.294             18                     17,36%
  -------------------------------------------------------------------------------------------------

*Sumber: Tabel 7 Corradini et al. (2018).*

7\. Spesifikasi Penilaian Berbasis LLM

-   **Cakupan:** 12 *guideline*, yaitu ID 4, 5, 23, 38, dan 41 (AI) serta bagian semantik dari ID 6, 25, 26, 27, 30, 31, dan 40 (HYB). Satu kali penilaian memakai satu kredit.

-   **Masukan:** ringkasan JSON model, bukan XML mentah. Isinya: elemen (id, tipe, label, dokumentasi, lane, pool, koordinat), aliran, hierarki, hasil deterministik untuk *guideline* HYB, dan bahasa label.

-   **Keluaran:** JSON terstruktur sesuai skema. Untuk setiap *guideline*: status, ringkasan, dan daftar pelanggaran (element_id, pesan, saran).

-   **Validasi anti-halusinasi:** gid di luar cakupan dan element_id yang tidak ada di model dibuang lalu dicatat. Kegagalan parsing dicoba ulang sekali; bila tetap gagal, status menjadi *failed* dan kredit dikembalikan otomatis.

-   **Penggabungan HYB:** status akhir violated bila salah satu sumber (deterministik atau LLM) menyatakan violated. Sumber setiap pelanggaran tetap dicatat.

-   **Konfigurasi:** penyedia LLM dapat diganti (multi-provider), dengan *temperature* 0. Prompt memuat deskripsi resmi *guideline* dan aturan pelabelan Bahasa Indonesia (pola kata kerja + objek, misalnya \"Verifikasi Dokumen\").

8\. Kebutuhan Non-Fungsional

**Tabel 12.** Kebutuhan non-fungsional

  ----------------------------------------------------------------------------------------------------------------------------------------------
  **Kode**   **Atribut**       **Kebutuhan**
  ---------- ----------------- -----------------------------------------------------------------------------------------------------------------
  KNF-01     Kinerja           Pemeriksaan deterministik \< 3 detik (p95) untuk model ≤ 150 elemen; penilaian LLM \< 120 detik.

  KNF-02     Determinisme      File, profil, dan versi engine yang sama menghasilkan keluaran identik.

  KNF-03     Keamanan          Parser menolak external entity, akses jaringan, dan ekspansi entitas berlebih (XXE, billion laughs).

  KNF-04     Privasi           File hanya dapat diakses pemiliknya; LLM hanya menerima ringkasan JSON; penghapusan model menghapus file fisik.

  KNF-05     Bahasa            Antarmuka dan teks guideline tersedia dalam Bahasa Indonesia (default) dan Bahasa Inggris.

  KNF-06     Ekstensibilitas   Menambah guideline cukup dengan 1 unit pemeriksaan, 2 fixture, dan 1 entri katalog.

  KNF-07     Portabilitas      Dapat dipasang di server sendiri tanpa ketergantungan pada layanan cloud tertentu, kecuali penyedia LLM.
  ----------------------------------------------------------------------------------------------------------------------------------------------

9\. Entitas Data

Tabel 13 merangkum entitas data logis. Tipe data fisik ditentukan pada tahap implementasi.

**Tabel 13.** Entitas data logis

  ------------------------------------------------------------------------------------------------------------------------------
  **Entitas**                **Fungsi utama**                   **Atribut kunci**
  -------------------------- ---------------------------------- ----------------------------------------------------------------
  User & UserProfile         Identitas dan saldo kredit         email, ai_credits, preferred_language

  Guideline                  Katalog 50 guideline               gid, kategori, metode, deskripsi EN/ID, default_config

  RuleProfile & Item         Konfigurasi guideline per domain   enabled, config_override

  BPMNModel & ModelVersion   Model dan riwayat versinya         version_no, sha256, element_count, has_di

  CheckRun                   Satu kali pemeriksaan              profile_snapshot, engine_version, score, metrics, size_class

  GuidelineResult            Hasil per guideline                status, det_status, ai_status, measured

  Violation                  Pelanggaran per elemen             source, element_id, pesan, saran, review_decision, fingerprint

  Waiver                     Pengecualian beralasan             guideline, element_id, reason

  AIReviewRun                Log penilaian LLM                  model, status, token, credits_used, raw_response

  CreditTransaction          Mutasi kredit                      type, delta, balance_after
  ------------------------------------------------------------------------------------------------------------------------------

10\. Rencana Evaluasi Penelitian

Evaluasi dirancang untuk menjawab keempat pertanyaan penelitian. Tabel 14 memetakan setiap pertanyaan ke metode, data, metrik, dan target keberhasilan.

**Tabel 14.** Pemetaan pertanyaan penelitian ke evaluasi

  --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  **RQ**   **Evaluasi**                        **Data**                                                                          **Metrik**                                                      **Target**
  -------- ----------------------------------- --------------------------------------------------------------------------------- --------------------------------------------------------------- ---------------------------------------------
  RQ1      E1 Uji unit & golden test           Fixture good/bad per guideline; model Manage Amendment (Corradini et al., 2018)   Lulus/gagal; coverage                                           100% fixture lulus; coverage ≥ 90%

  RQ1      E2 Akurasi deterministik vs pakar   Sampel 60--100 model, dianotasi 2--3 pakar                                        Precision, recall, F1 per guideline                             Precision ≥ 0,90; recall ≥ 0,85

  RQ2      E3 Akurasi LLM vs pakar             Sampel yang sama, 12 guideline semantik                                           Precision, recall, F1; perbandingan antar-LLM                   F1 ≥ 0,75

  RQ2      E4 Konsistensi LLM                  Sampel yang sama, 3 kali run                                                      Kesepakatan antar-run (Fleiss\' κ); tingkat halusinasi elemen   κ ≥ 0,80; 0 halusinasi lolos ke UI

  RQ3      E5 Replikasi empiris                Dataset publik BPM Academic Initiative, filter seperti paper                      \% pelanggaran per kelas ukuran; korelasi Spearman              ρ ≥ 0,80 terhadap Tabel 7 paper

  RQ4      E6 Eksperimen pengguna              Mahasiswa BPM, desain pre-test/post-test                                          Skor understandability, uji pemahaman, waktu; SUS               Peningkatan signifikan (α = 0,05); SUS ≥ 68
  --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

10.1 Pembentukan Ground Truth

Dua sampai tiga pakar BPMN menganotasi sampel model secara independen dengan lembar anotasi per *guideline* dan per elemen. Kesepakatan antar-anotator diukur dengan Cohen\'s κ (dua anotator) atau Fleiss\' κ (tiga anotator) dan diinterpretasikan menurut Landis dan Koch (1977). Ketidaksepakatan diselesaikan melalui diskusi hingga konsensus. *Guideline* dengan κ \< 0,60 dilaporkan terpisah karena *ground truth*-nya kurang andal.

10.2 Kalibrasi Threshold

*Threshold* yang belum ditetapkan dalam literatur (ID 6, 9, 26, 40, 43, 45--47, 50) dikalibrasi menggunakan separuh sampel beranotasi (*calibration set*), lalu diuji pada separuh lainnya (*test set*). Tujuannya agar pemilihan *threshold* tidak bias terhadap data uji.

10.3 Eksperimen Pengguna

Peserta (mahasiswa mata kuliah BPM) memodelkan satu kasus proses. Setelah itu mereka memperbaiki modelnya dengan bantuan validator (kelompok perlakuan) atau tanpa validator (kelompok kontrol). Model akhir dinilai dengan skor understandability dan uji pemahaman oleh pembaca independen, yaitu jumlah jawaban benar dan waktu menjawab. Perbedaan antar kelompok diuji dengan *t-test* atau Mann--Whitney U, sesuai hasil uji normalitas. Usabilitas diukur dengan *System Usability Scale* (Brooke, 1996).

10.4 Ancaman terhadap Validitas

-   **Validitas konstruk:** skor berbasis *guideline* belum tentu identik dengan keterpahaman yang dirasakan. Hal ini dimitigasi dengan uji pemahaman pada E6.

-   **Validitas internal:** subjektivitas anotator, dimitigasi dengan anotasi independen dan pengukuran κ.

-   **Validitas eksternal:** dataset akademik dapat berbeda dari model industri. Bila memungkinkan, sampel diperluas dengan model industri yang telah dianonimkan.

-   **Reliabilitas:** keluaran LLM dapat berubah antar versi model. Versi model dan *prompt* dicatat pada setiap run.

11\. Di Luar Lingkup

-   Editor BPMN dan *auto-refactoring* model, yang merupakan *future work* menurut Corradini et al. (2018).

-   *Plugin* untuk Camunda Modeler atau bpmn.io (REST API disiapkan untuk keperluan ini).

-   Pemeriksaan *correctness* eksekusi: *deadlock*, *soundness*, dan simulasi token.

-   Metrik *structuredness* deterministik untuk ID 4.

-   Diagram *choreography* dan *conversation*.

-   Pemeringkatan atau pembobotan relevansi *guideline*.

-   Ruang kerja tim, SSO selain Google, dan impor format non-BPMN.

12\. Rencana Kerja

**Tabel 15.** Jadwal penelitian (enam bulan)

  ------------------------------------------------------------------------------------------------------------------------
  **Kegiatan**                                                       **B1**   **B2**   **B3**   **B4**   **B5**   **B6**
  ------------------------------------------------------------------ -------- -------- -------- -------- -------- --------
  Studi literatur lanjutan & finalisasi operasionalisasi guideline   ■                                            

  Parser, model graf, fixture good/bad (TDD)                         ■        ■                                   

  44 pemeriksaan deterministik, metrik, skor                                  ■        ■                          

  Antarmuka web, versi, perbandingan, waiver                                           ■        ■                 

  Penilaian LLM & validasi keluaran                                                    ■        ■                 

  Anotasi pakar & kalibrasi threshold (E2--E4)                                                  ■        ■        

  Replikasi dataset publik (E5)                                                                          ■        

  Eksperimen pengguna (E6)                                                                               ■        ■

  Analisis hasil & penulisan tesis                                                                       ■        ■
  ------------------------------------------------------------------------------------------------------------------------

13\. Risiko dan Mitigasi

**Tabel 16.** Risiko penelitian

  ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  **Risiko**                                            **Dampak**                           **Mitigasi**
  ----------------------------------------------------- ------------------------------------ ---------------------------------------------------------------------------------------
  Dataset BPM Academic Initiative tidak dapat diakses   E5 tertunda                          Gunakan koleksi model publik lain atau model hasil perkuliahan yang telah dianonimkan

  Kesepakatan antar-pakar rendah                        Ground truth lemah                   Panduan anotasi dan sesi kalibrasi anotator sebelum anotasi utama

  DI dari editor tidak konsisten                        Guideline appearance tidak akurat    Status not_applicable bila DI tidak ada; pengujian dengan beberapa editor

  Biaya atau perubahan API LLM                          E3--E4 terganggu                     Abstraksi multi-provider; catat versi model; batasi ukuran sampel

  Threshold tech report berbeda                         Hasil tidak sebanding dengan paper   Benchmark dibatasi pada 34 guideline BEBoP; threshold dapat dikonfigurasi
  ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

Daftar Pustaka

Brooke, J. (1996). SUS: A quick and dirty usability scale. Dalam P. W. Jordan et al. (Eds.), *Usability Evaluation in Industry* (hlm. 189--194). Taylor & Francis.

Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement, 20*(1), 37--46.

Corradini, F., Ferrari, A., Fornari, F., Gnesi, S., Polini, A., Re, B., & Spagnolo, G. O. (2015). *Quality assessment strategy: Applying business process understandability guidelines for learning* (Tech. Rep. 4.1). ISTI-CNR, University of Camerino.

Corradini, F., Ferrari, A., Fornari, F., Gnesi, S., Polini, A., Re, B., & Spagnolo, G. O. (2018). A guidelines framework for understandable BPMN models. *Data & Knowledge Engineering, 113*, 129--154.

Kunze, M., Berger, P., & Weske, M. (2012). BPM Academic Initiative -- Fostering empirical research. Dalam *BPM Demos*, Tallinn, Estonia.

Landis, J. R., & Koch, G. G. (1977). The measurement of observer agreement for categorical data. *Biometrics, 33*(1), 159--174.

Laue, R., Koop, W., & Gruhn, V. (2016). Indicators for open issues in business process models. Dalam *REFSQ 2016*, LNCS 9619 (hlm. 102--116). Springer.

Leopold, H., Eid-Sabbagh, R.-H., Mendling, J., Azevedo, L. G., & Baião, F. A. (2013). Detection of naming convention violations in process models for different languages. *Decision Support Systems, 56*, 310--325.

Leopold, H., Mendling, J., & Günther, O. (2016). Learning from quality issues of BPMN models from industry. *IEEE Software, 33*(4).

Mendling, J., Reijers, H. A., & van der Aalst, W. M. P. (2010a). Seven process modeling guidelines (7PMG). *Information and Software Technology, 52*(2), 127--136.

Mendling, J., Reijers, H. A., & Recker, J. (2010b). Activity labeling in process modeling: Empirical insights and recommendations. *Information Systems, 35*(4), 467--482.

Mendling, J., Sánchez-González, L., García, F., & La Rosa, M. (2012). Thresholds for error probability measures of business process models. *Journal of Systems and Software, 85*(5), 1188--1197.

Moreno-Montes de Oca, I., & Snoeck, M. (2014). *Pragmatic guidelines for business process modeling* (Tech. Rep. 2592983). KU Leuven.

Moreno-Montes de Oca, I., Snoeck, M., Reijers, H. A., & Rodríguez-Morffi, A. (2015). A systematic literature review of studies on business process modeling quality. *Information and Software Technology, 58*, 187--205.

Object Management Group. (2011). *Business Process Model and Notation (BPMN) Version 2.0*. OMG.

*Catatan: format sitasi perlu disesuaikan dengan pedoman penulisan program studi, dan detail bibliografi perlu diverifikasi terhadap sumber asli.*
