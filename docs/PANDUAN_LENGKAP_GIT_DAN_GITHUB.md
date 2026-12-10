# 📘 BUKU PANDUAN LENGKAP & ENSIKLOPEDIA GIT DAN GITHUB (100% TUNTAS)

Selamat datang di panduan komprehensif Git dan GitHub. Dokumen ini dirancang khusus dari tingkat pemula tanpa asumsi pengetahuan awal, membimbing Anda langkah demi langkah hingga menguasai seluruh perintah, strategi penyelamatan kode (*undo/restore/reset*), serta seluruh fitur ekosistem GitHub tanpa ada yang terlewat.

---

## DAFTAR ISI

1. [Bab 1: Model Mental & Fondasi Konseptual Git vs GitHub](#bab-1-model-mental--fondasi-konseptual-git-vs-github)
2. [Bab 2: Konfigurasi Identitas & Kredensial (Bebas Ketik Ulang Token)](#bab-2-konfigurasi-identitas--kredensial-bebas-ketik-ulang-token)
3. [Bab 3: Siklus Kerja Harian (Daily Lifecycle)](#bab-3-siklus-kerja-harian-daily-lifecycle)
4. [Bab 4: Manajemen Pembatalan, Penghapusan & Pengembalian Kode (Undo & Rollback)](#bab-4-manajemen-pembatalan-penghapusan--pengembalian-kode-undo--rollback)
   * 4.1. Membatalkan Perubahan File yang Belum di-Stage (*Discard Changes*)
   * 4.2. Mengeluarkan File dari Keranjang Staging (*Unstaging*)
   * 4.3. Mengedit Pesan Commit Terakhir / Menambah File yang Ketinggalan (*Amend*)
   * 4.4. Menghapus File dari Git Tapi Tetap Membiarkannya di Laptop (*Untrack*)
   * 4.5. Menghapus File Total (*Hard Delete*)
   * 4.6. Membersihkan File-File Sampah / Baru (*Git Clean*)
   * 4.7. Kotak Penyimpanan Rahasia Sementara (*Git Stash*)
   * 4.8. Membatalkan Commit yang Sudah Terlanjur Dibuat (*Revert vs Reset*)
   * 4.9. Mesin Waktu Penyelamat Terakhir (*Git Reflog*)
5. [Bab 5: Percabangan (Branching), Penggabungan (Merging) & Resolusi Konflik](#bab-5-percabangan-branching-penggabungan-merging--resolusi-konflik)
6. [Bab 6: Seluruh Fitur Ekosistem GitHub (Web Platform)](#bab-6-seluruh-fitur-ekosistem-github-web-platform)
   * 6.1. Repositori (Public, Private, Fork, Template, Rename & Delete)
   * 6.2. Issues, Labels, Milestones & Assignees
   * 6.3. Pull Requests (PR) & 3 Metode Merge
   * 6.4. Branch Protection Rules / Rulesets
   * 6.5. Git Tags & GitHub Releases
   * 6.6. GitHub Actions (CI/CD Otomatisasi)
   * 6.7. GitHub Pages (Website Dokumentasi Gratis)
   * 6.8. GitHub Discussions, Wiki & Projects (Kanban Board)
   * 6.9. GitHub Security & Gist
7. [Bab 7: Lembar Contekan Singkat (Cheat Sheet Cepat Tanggap)](#bab-7-lembar-contekan-singkat-cheat-sheet-cepat-tanggap)

---

## BAB 1: MODEL MENTAL & FONDASI KONSEPTUAL GIT VS GITHUB

Banyak pemula mengira Git dan GitHub adalah hal yang sama. Keduanya sangat berbeda namun saling melengkapi:

* **Git:** Adalah perangkat lunak (*software*) pengendali versi (Version Control System) yang berjalan **secara lokal di komputer/laptop Anda tanpa butuh koneksi internet**. Git mencatat setiap perubahan kode, baris demi baris, seperti mesin perekam waktu.
* **GitHub:** Adalah platform berbasis web (layanan *cloud* milik Microsoft) tempat Anda menyimpan salinan proyek Git secara online, berkolaborasi dengan orang lain, dan mempublikasikan karya Anda.

```
+-------------------------------------------------------------------------------+
| LAPTOP ANDA (OFFLINE)                                                         |
|                                                                               |
| [1. Working Directory] ---> [2. Staging Area (Index)] ---> [3. Local Repo]    |
| (File di folder Anda)        (Keranjang belanja siap commit)  (Database .git) |
|         |                                                         |           |
+---------|---------------------------------------------------------|-----------+
          |                                                         |
          |                      git push (Upload)                  |
          |               ----------------------------->            |
          |                                                         v
          |                      git pull (Download)       +--------------------+
          +------------------------------------------------| 4. GITHUB (CLOUD)  |
                                                           | (Remote Repo Web)  |
                                                           +--------------------+
```

### Memahami 4 Wilayah Kerja Git:
1. **Working Directory (Direktori Kerja):** Folder nyata di laptop tempat Anda membuka VS Code, menulis kode, mengedit file `.py`, `.sdf`, dll.
2. **Staging Area / Index (Area Persiapan):** Area transisi. Bayangkan seperti keranjang belanja sebelum bayar di kasir. Anda memilih file mana saja yang ingin dibungkus ke dalam rekaman snapshot berikutnya.
3. **Local Repository (Repositori Lokal):** Database tersembunyi di dalam folder `.git/` di laptop Anda. Ketika Anda melakukan `commit`, Git membungkus file yang ada di Staging Area menjadi sebuah snapshot permanen yang memiliki nomor identitas unik (disebut *Commit Hash*, misal: `dce1ffe`).
4. **Remote Repository (GitHub):** Salinan repositori lokal Anda yang disimpan di server cloud GitHub.

### 4 Status File di Git:
* **Untracked:** File baru dibuat di folder Anda, Git belum pernah melacaknya sama sekali.
* **Unmodified:** File yang sudah terlacak dan isinya sama persis dengan snapshot commit terakhir (tidak ada editan).
* **Modified:** File yang sudah terlacak, tetapi isinya baru saja Anda ubah dan belum dimasukkan ke keranjang Staging.
* **Staged:** File hasil editan yang sudah ditandai dan dimasukkan ke keranjang siap rekam (`git add`).

---

## BAB 2: KONFIGURASI IDENTITAS & KREDENSIAL (BEBAS KETIK ULANG TOKEN)

### 1. Mengatur Nama dan Email Global
Perintah ini hanya perlu dijalankan **satu kali selamanya** di laptop Anda:
```bash
git config --global user.name "Muhammad Syaamil Robbani"
git config --global user.email "sdmbiasaaja@gmail.com"
```
*Untuk mengecek apakah konfigurasi sudah tersimpan:*
```bash
git config --global --list
```

### 2. Trik Agar Tidak Diminta Mengetik Personal Access Token (PAT) Berulang Kali
Mengetik atau menempelkan token panjang `ghp_...` setiap kali mau `git push` sangat melelahkan. Anda bisa menyuruh Git mengingatnya di laptop secara aman:

**Cara Praktis (Menyimpan Kredensial di Laptop):**
```bash
git config --global credential.helper store
```
*Setelah perintah ini dijalankan, Git hanya akan meminta Username dan Token SATU KALI saja pada push berikutnya. Setelah itu, Git akan mengingatnya selamanya!*

---

## BAB 3: SIKLUS KERJA HARIAN (DAILY LIFECYCLE)

Dalam keseharian memprogram (misalnya menyetel PID, menambah algoritma, atau menulis laporan), inilah alur kerja standar yang selalu Anda pakai:

```
[Edit Kode di VS Code] ---> git status ---> git add . ---> git commit -m "..." ---> git push
```

### 1. `git status` — Memeriksa Kondisi Ruang Kerja
Jalankan perintah ini kapan saja Anda bingung file apa saja yang sudah diubah:
```bash
git status
```
* Merah = File modified atau untracked (belum masuk keranjang staging).
* Hijau = File staged (sudah di dalam keranjang, siap di-commit).

### 2. `git diff` — Mengintip Baris Kode yang Berubah
Sebelum menyimpan, Anda bisa melihat secara persis baris mana yang ditambah (+) atau dihapus (-):
```bash
# Melihat perubahan file yang belum di-stage
git diff

# Melihat perubahan pada 1 file tertentu saja
git diff pid_tuner.py

# Melihat perubahan pada file yang SUDAH di-stage
git diff --staged
```

### 3. `git add` — Memasukkan Perubahan ke Keranjang Staging
```bash
# Memasukkan seluruh file yang diubah sekaligus:
git add .

# Atau memasukkan satu file spesifik saja:
git add pid_tuner.py
```

### 4. `git commit -m "Pesan"` — Menyimpan Rekaman Snapshot
Commit adalah foto permanen dari proyek Anda. Selalu sertakan pesan yang jelas mengenai apa yang Anda lakukan:
```bash
git commit -m "Tuning gain PID Yaw untuk mengatasi arus badai Sadeng"
```
> **Tips Pesan Commit Profesional:**
> * Awali dengan kata kerja aktif: *Tambah*, *Perbaiki*, *Ubah*, *Hapus*, *Update*.
> * Contoh: `git commit -m "Perbaiki batas saturasi pendorong pada control_arbiter.py"`

### 5. `git push` — Mengunggah ke GitHub
Mengirimkan seluruh commit lokal Anda ke server cloud GitHub:
```bash
git push
```
*(Jika baru pertama kali push pada branch baru, gunakan: `git push -u origin main`).*

### 6. `git pull` & `git fetch` — Mengambil Perubahan dari GitHub
Jika Anda mengedit file langsung di web GitHub atau ada rekan tim yang melakukan push:
```bash
# Mengunduh dan langsung menggabungkan kode terbaru ke laptop:
git pull

# Hanya mengunduh info perubahan tanpa langsung menggabungkan:
git fetch
```

### 7. `git log` — Melihat Buku Riwayat Perjalanan Proyek
```bash
# Melihat riwayat lengkap:
git log

# Melihat riwayat ringkas 1 baris per commit (sangat rapi):
git log --oneline

# Melihat riwayat beserta diagram percabangan:
git log --oneline --graph --all
```

---

## BAB 4: MANAJEMEN PEMBATALAN, PENGHAPUSAN & PENGEMBALIAN KODE (UNDO & ROLLBACK)

Bagian ini adalah jawaban lengkap atas pertanyaan: *"Bagaimana jika saya ingin menghapus, membatalkan, atau mengembalikan kode seperti semula?"*

### 4.1. Membatalkan Perubahan File yang Belum di-Stage (*Discard Changes*)
**Skenario:** Anda baru saja mengotak-atik `pid_tuner.py`, tapi kodenya malah error dan berantakan. Anda ingin mengembalikan file tersebut persis seperti kondisi sebelum diedit tadi.

```bash
# Mengembalikan satu file tertentu ke kondisi semula:
git restore pid_tuner.py

# Mengembalikan SELURUH file di workspace ke kondisi semula sekaligus:
git restore .
```
*(Perintah klasik alternatif: `git checkout -- pid_tuner.py`).*

---

### 4.2. Mengeluarkan File dari Keranjang Staging (*Unstaging*)
**Skenario:** Anda terlanjur mengetik `git add .`, padahal ada 1 file yang belum selesai atau tidak sengaja masuk. Anda ingin mengeluarkannya dari keranjang staging tanpa menghapus ketikan Anda.

```bash
# Mengeluarkan 1 file dari staging:
git restore --staged pid_tuner.py

# Mengeluarkan semua file dari staging:
git restore --staged .
```
*(Perintah klasik alternatif: `git reset HEAD pid_tuner.py`).*

---

### 4.3. Mengedit Pesan Commit Terakhir atau Menambah File yang Ketinggalan (*Amend*)
**Skenario:** Anda baru saja menjalankan `git commit -m "Tuning PID"`, tapi ada typo di pesan, atau ada satu baris kode di `eeprom.bin` yang lupa Anda masukkan.

```bash
# 1. Jika ada file yang kelupaan, tambahkan dulu:
git add eeprom.bin

# 2. Perbaiki commit terakhir tanpa membuat commit baru:
git commit --amend -m "Pesan baru yang sudah direvisi"
```

---

### 4.4. Menghapus File dari Git Tapi Tetap Membiarkannya di Laptop (*Untrack*)
**Skenario:** Anda tidak sengaja meng-commit file besar atau file konfigurasi lokal (misal: `eeprom.bin` atau folder `log/`). Anda ingin Git **tidak melacaknya lagi**, tetapi filenya **TIDAK BOLEH HILANG** dari laptop Anda.

```bash
# Menghapus file dari pelacakan Git (file tetap aman di harddisk laptop):
git rm --cached eeprom.bin

# Menghapus seluruh folder dari pelacakan Git:
git rm -r --cached logs/

# Setelah itu simpan perubahannya:
git commit -m "Berhenti melacak eeprom.bin dan folder logs"
```
*(Pastikan nama file/folder tersebut sudah dicantumkan di `.gitignore` agar tidak masuk lagi di kemudian hari).*

---

### 4.5. Menghapus File Total (*Hard Delete*)
**Skenario:** Anda ingin menghapus file dari pelacakan Git sekaligus menghapusnya dari disk laptop:
```bash
git rm file_tidak_terpakai.py
git commit -m "Hapus file tidak terpakai"
```

---

### 4.6. Membersihkan File-File Sampah / Baru (*Git Clean*)
**Skenario:** Ada banyak file asing atau temporary yang belum pernah di-track di folder Anda dan Anda ingin membersihkannya dalam satu kedipan mata:
```bash
# 1. Selalu lakukan simulasi dulu (dry run) untuk melihat apa saja yang AKAN dihapus:
git clean -nd

# 2. Jika sudah yakin, hapus bersih:
git clean -fd
```

---

### 4.7. Kotak Penyimpanan Rahasia Sementara (*Git Stash*)
**Skenario:** Anda sedang asyik memprogram algoritma baru di tengah jalan (belum selesai dan belum layak di-commit). Tiba-tiba Anda harus segera berpindah branch atau menguji kode utama yang bersih. Anda tidak ingin membuang ketikan Anda, tapi juga belum mau meng-commit.

```bash
# 1. Simpan seluruh pekerjaan yang belum selesai ke dalam 'laci rahasia':
git stash save "Pekerjaan eksperimen waypoint baru"

# Workspace Anda sekarang seketika bersih kembali ke kondisi commit terakhir!

# 2. Melihat daftar barang di laci stash:
git stash list

# 3. Mengambil kembali pekerjaan tadi untuk dilanjutkan:
git stash pop

# 4. Jika simpanan di stash sudah tidak diperlukan dan ingin dibuang:
git stash drop
```

---

### 4.8. Membatalkan Commit yang Sudah Terlanjur Dibuat (*Revert vs Reset*)

Ada 2 cara membatalkan commit: **Revert** (Cara Aman) dan **Reset** (Cara Keras).

#### A. `git revert` (Cara Paling Aman & Disukai Profesional)
`git revert` membatalkan perubahan suatu commit dengan cara **membuat commit baru yang membalikkan perubahannya**. Riwayat masa lalu tidak pernah dihapus, sehingga sangat aman jika kode sudah di-push ke GitHub.

```bash
# 1. Cari nomor hash commit yang ingin dibatalkan lewat git log --oneline
# Misal hash-nya adalah dce1ffe

# 2. Lakukan pembatalan:
git revert dce1ffe

# 3. Push commit pembatalan ini ke GitHub:
git push
```

#### B. `git reset` (Menghapus Riwayat Commit Lokal)
`git reset` memundurkan jarum waktu commit. Ada 3 level kekuatan:

```
+---------------+---------------------+--------------------+--------------------+
| Perintah      | Riwayat Commit      | Keranjang Staging  | File di Folder     |
+---------------+---------------------+--------------------+--------------------+
| --soft        | Dibatalkan / Mundur | TETAP AMAN         | TETAP AMAN         |
| --mixed (std) | Dibatalkan / Mundur | DIBATALKAN         | TETAP AMAN         |
| --hard        | Dibatalkan / Mundur | DIHAPUS TOTAL      | DIHAPUS TOTAL      |
+---------------+---------------------+--------------------+--------------------+
```

1. **`git reset --soft HEAD~1` (Paling Ramah):**
   Membatalkan 1 commit terakhir. Kode Anda tidak hilang sama sekali, melainkan tetap berada di Staging Area (siap Anda perbaiki lalu commit ulang).
2. **`git reset --mixed HEAD~1` (Bawaan Standar):**
   Membatalkan 1 commit terakhir dan mengeluarkan file dari staging area. Kode ketikan Anda tetap utuh di folder kerja Anda.
3. **`git reset --hard HEAD~1` (BAHAYA!):**
   Membatalkan commit terakhir dan **MENGHAPUS SELURUH KETIKAN ANDA** kembali persis seperti kondisi commit sebelumnya. Gunakan hanya jika Anda benar-benar yakin ingin membuang pekerjaan tersebut.

> [!CAUTION]
> Jangan pernah menjalankan `git reset --hard` pada commit yang **sudah di-push ke GitHub**, karena akan merusak sinkronisasi repositori bagi siapa pun yang mengakses repo tersebut. Untuk kode yang sudah online, gunakan `git revert`.

---

### 4.9. Mesin Waktu Penyelamat Terakhir (*Git Reflog*)
**Skenario Terburuk:** Anda panik karena tidak sengaja menjalankan `git reset --hard` dan mengira kode Anda hilang selamanya dari muka bumi.

**Solusi Penyelamat:** Git tidak pernah langsung membuang data Anda. Git mencatat setiap gerakan kepala sistem di dalam **`git reflog`**.

```bash
# 1. Buka buku harian reflog:
git reflog
```
Anda akan melihat daftar aksi seperti:
```text
dce1ffe HEAD@{0}: reset: moving to HEAD~1
a1b2c3d HEAD@{1}: commit: Kode hebat yang tidak sengaja terhapus
```
```bash
# 2. Kembalikan jarum waktu ke nomor commit sebelum salah reset:
git reset --hard HEAD@{1}
```
*Seketika seluruh kode Anda yang dikira hilang kembali pulih 100%!*

---

## BAB 5: PERCABANGAN (BRANCHING), MERGING & RESOLUSI KONFLIK

Branch (cabang) memungkinkan Anda membuat ruang kerja paralel terpisah. Misalnya: branch `main` adalah kode stabil yang siap diuji di danau/laut, sedangkan branch `fitur-lqr` adalah tempat eksperimen kontroler baru tanpa takut merusak kode utama.

```
                  +--- [Eksperimen Fitur LQR] ---+
                 /                                \   (git merge)
[main: Commit 1] -------- [main: Commit 2] --------+---> [main: Gabungan Sukses]
```

### 1. Perintah Dasar Branch
```bash
# Membuat branch baru dan langsung berpindah ke sana:
git switch -c eksperimen-lqr
# (Perintah klasik: git checkout -b eksperimen-lqr)

# Melihat Anda sedang berada di branch mana:
git branch

# Berpindah kembali ke branch utama:
git switch main

# Mengunggah branch baru ke GitHub:
git push -u origin eksperimen-lqr

# Menghapus branch lokal yang sudah selesai digabung:
git branch -d eksperimen-lqr

# Menghapus branch di GitHub:
git push origin --delete eksperimen-lqr
```

### 2. Menggabungkan Branch (*Merging*)
Ketika fitur di branch `eksperimen-lqr` sudah selesai dan teruji, Anda ingin menggabungkannya ke branch `main`:
```bash
# 1. Pindah dulu ke branch tujuan penerima:
git switch main

# 2. Gabungkan branch fitur ke main:
git merge eksperimen-lqr
```

### 3. Cara Menangani Konflik Kode (*Merge Conflict*)
Konflik terjadi jika dua branch mengedit baris yang sama persis di file yang sama dengan isi yang berbeda. Git tidak bisa menebak mana yang benar, sehingga Git akan memberi tanda di file tersebut:

```python
<<<<<<< HEAD
thrust_limit = 0.85  # Dari branch main
=======
thrust_limit = 1.00  # Dari branch eksperimen
>>>>>>> eksperimen-lqr
```
**Cara Menyelesaikannya Sangat Mudah:**
1. Buka file tersebut di VS Code.
2. Hapus teks penanda `<<<<<<<`, `=======`, dan `>>>>>>>`.
3. Pilih baris mana yang ingin Anda pertahankan (atau gabungkan keduanya).
4. Simpan file, lalu jalankan:
   ```bash
   git add pid_tuner.py
   git commit -m "Selesaikan merge conflict batas thrust"
   git push
   ```

---

## BAB 6: SELURUH FITUR EKOSISTEM GITHUB (WEB PLATFORM)

GitHub bukan sekadar tempat menaruh file; ini adalah ekosistem rekayasa perangkat lunak terlengkap di dunia.

### 6.1. Pengaturan Repositori (Repository Settings)
Di halaman repositori Anda di browser, klik tab **Settings**:
* **Mengubah Nama Repo (Rename):** Di bagian *General* $\rightarrow$ *Repository name* $\rightarrow$ Rename.
* **Mengubah Status Publik / Privat (Visibility):** Scroll ke bagian paling bawah (*Danger Zone*) $\rightarrow$ *Change visibility* $\rightarrow$ Ubah ke Public atau Private.
* **Menghapus Repositori Secara Permanen (Delete Repository):** Di bagian *Danger Zone* $\rightarrow$ Klik *Delete this repository* $\rightarrow$ Ketik konfirmasi nama repo Anda untuk menghapus permanen.
* **Forking (Garpu Repositori):** Tombol **Fork** di pojok kanan atas halaman orang lain digunakan untuk menduplikasi repositori proyek publik (seperti ArduSub atau ROS 2) ke akun Anda sendiri untuk Anda kembangkan secara bebas.

### 6.2. Issues (Pelacakan Masalah & Daftar Tugas)
Tab **Issues** adalah buku catatan tugas dan bug tracking bawaan:
* Klik **New Issue** untuk mencatat bug, misal: *"Drift Heave pada kedalaman 5 meter saat arus kencang"*.
* **Labels:** Beri tag warna (misal: `bug`, `enhancement`, `documentation`).
* **Milestones:** Kelompokkan tugas ke target tanggal rilis (misal: `Uji Coba Lapangan Sadeng Tahap 1`).
* **Assignees:** Tentukan siapa anggota tim yang bertanggung jawab menyelesaikan masalah tersebut.

### 6.3. Pull Requests (PR) & Tinjauan Kode (Code Review)
Pull Request adalah mekanisme standar dunia untuk meminta izin menggabungkan kode dari branch fitur ke branch utama:
1. Ketika branch `eksperimen-lqr` di-push ke GitHub, GitHub akan memunculkan tombol kuning **Compare & pull request**.
2. Anda bisa menulis deskripsi apa saja yang diubah dan mengundang rekan tim/dosen untuk melakukan **Code Review** (memeriksa baris demi baris, memberi komentar perbaikan, dan klik *Approve*).
3. **3 Pilihan Metode Merge di GitHub:**
   * **Create a merge commit:** Menggabungkan semua riwayat commit apa adanya.
   * **Squash and merge (Sangat Dianjurkan):** Menyatukan 10 commit eksperimen kecil-kecil menjadi 1 commit rapi di branch utama.
   * **Rebase and merge:** Memindahkan commit secara linier tanpa cabang persimpangan.

### 6.4. Branch Protection Rules / Rulesets (Keamanan Branch)
Untuk mencegah orang lain (atau Anda sendiri saat mengantuk) tidak sengaja menghapus atau merusak branch `main`:
1. Masuk ke **Settings** $\rightarrow$ **Branches** (atau **Rulesets**).
2. Tambahkan aturan untuk branch `main`.
3. Anda bisa mencentang:
   * *Require a pull request before merging* (tidak boleh push langsung ke main, harus lewat PR).
   * *Require status checks to pass before merging* (harus lolos tes otomatis).

### 6.5. Git Tags & GitHub Releases (Distribusi Versi Resmi)
Ketika robot ROV Anda mencapai tonggak pencapaian besar (misal: selesai sidang skripsi atau pengujian laut), tandai dengan Versi Resmi:

```bash
# Membuat Tag rilis di Git:
git tag -a v1.0.0 -m "Versi Rilis 1.0.0: MANTRA ROV Autonomous Sadeng Benchmark"

# Mengunggah Tag ke GitHub:
git push origin v1.0.0
```
Di web GitHub, masuk ke tab **Releases**: Tag ini akan otomatis berubah menjadi halaman rilis formal tempat Anda bisa menyematkan file installer, dokumentasi PDF, dan catatan rilis (*Changelog*).

### 6.6. GitHub Actions (CI/CD Otomatisasi di Cloud)
Terletak di folder `.github/workflows/`. GitHub Actions adalah komputer virtual gratis yang disediakan GitHub untuk menjalankan tugas otomatis setiap kali Anda melakukan `git push`.
* *Contoh kegunaan:* Setiap kali Anda push kode baru, GitHub Actions otomatis menjalankan `colcon build` dan `pytest` untuk memastikan tidak ada kode ROS 2 yang rusak sebelum di-merge.

### 6.7. GitHub Pages (Hosting Web Dokumentasi Gratis)
GitHub menyediakan server web gratis untuk menampilkan situs web langsung dari repositori Anda:
1. Masuk ke **Settings** $\rightarrow$ **Pages**.
2. Pada bagian *Build and deployment*, pilih sumber dari branch `main` folder `/docs` atau root.
3. Repositori Anda akan memiliki website publik dengan alamat:  
   `https://sdmbiasaaja-png.github.io/mantra_simulation/`

### 6.8. GitHub Discussions, Wiki & Projects
* **Discussions:** Forum tanya-jawab bergaya Reddit/StackOverflow khusus repositori Anda.
* **Wiki:** Ensiklopedia dokumentasi multi-halaman untuk manual pengoperasian wahana.
* **Projects (Kanban Board):** Papan manajemen proyek interaktif bergaya Trello (kartu *Todo*, *In Progress*, *Done*) untuk memantau kemajuan riset robotika Anda.

### 6.9. GitHub Security & GitHub Gist
* **Dependabot:** Bot cerdas yang memberi tahu jika paket Python atau pustaka C++ Anda memiliki celah keamanan.
* **Secret Scanning:** Jika Anda tidak sengaja menuliskan password atau API Key di dalam kode dan ter-push ke GitHub, GitHub akan langsung memblokir atau menonaktifkan token tersebut demi keamanan.
* **GitHub Gist ([gist.github.com](https://gist.github.com)):** Layanan ringan untuk membagikan satu file cuplikan kode (*snippet*) secara instan ke forum atau dosen tanpa perlu membuat repositori utuh.

---

## BAB 7: LEMBAR CONTEKAN SINGKAT (CHEAT SHEET CEPAT TANGGAP)

Simpan contekan praktis ini untuk kebutuhan sehari-hari Anda:

| Kebutuhan Anda | Perintah yang Dijalankan |
| :--- | :--- |
| **Menyimpan Pekerjaan Hari Ini** | `git add .`<br>`git commit -m "Pesan penjelasan"`<br>`git push` |
| **Mengecek Status File** | `git status` |
| **Melihat Riwayat Singkat** | `git log --oneline` |
| **Membatalkan Editan 1 File (Belum di-add)** | `git restore nama_file.py` |
| **Membatalkan Seluruh Editan (Belum di-add)** | `git restore .` |
| **Mengeluarkan File dari Staging** | `git restore --staged nama_file.py` |
| **Hapus File dari Git Tapi Tetap Ada di Laptop** | `git rm --cached nama_file.ext` |
| **Simpan Sementara Pekerjaan Setengah Jadi** | `git stash` (lalu `git stash pop` untuk ambil lagi) |
| **Membatalkan Commit Terakhir Secara Aman** | `git revert HEAD` |
| **Memperbaiki Pesan Commit Terakhir** | `git commit --amend -m "Pesan baru"` |
| **Membuat & Pindah ke Branch Baru** | `git switch -c nama-fitur-baru` |
| **Mengambil Update Terbaru dari GitHub** | `git pull` |
| **Menyelamatkan Kode yang Hilang Akibat Salah Reset** | `git reflog` dilanjutkan `git reset --hard HEAD@{nomor}` |

---
*Buku panduan ini tersimpan secara permanen untuk referensi riset dan operasional repositori MANTRA ROV Anda.*
