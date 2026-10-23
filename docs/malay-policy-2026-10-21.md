# Dasar Bahasa Melayu sahaja dan pembetulan menyeluruh

Dasar ini menggantikan kebolehan menjawab dalam bahasa Arab dan memaparkan terjemahan pada keluaran terdahulu. Pemprosesan pengekodan carian kekal pada CPU; model teks vLLM dan proses GPU lain tidak diubah.

## Penguatkuasaan bahasa

Pertanyaan dan petikan diperiksa sebelum penjanaan atau carian. Aksara bukan Latin, termasuk aksara Arab, disekat dengan penjelasan dalam Bahasa Melayu. Pertanyaan bahasa asing beraksara Latin diperiksa menggunakan penanda bahasa dan `langid` pada CPU. Sejarah bahasa asing ditapis daripada konteks susulan. Output akhir turut diperiksa dan tidak diterjemahkan secara senyap.

Pengesanan bahasa automatik mempunyai batasan bagi nama khas, ungkapan sangat pendek dan bahasa serumpun. Pengesan mentah tersalah mengelaskan beberapa ayat Melayu sebagai bahasa Indonesia atau Tagalog; penanda Melayu mengurangkan penolakan palsu ini. Ujian tidak membuktikan pengenalpastian sempurna bagi setiap bahasa atau campuran bahasa. Nama khas dan istilah yang dipetik tidak dengan sendirinya menjadikan jawapan berbahasa asing.

Kedua-dua laluan terjemahan awam dan backend memulangkan status 403 dengan penjelasan Melayu. Kawalan terjemahan dibuang daripada antara muka. Model tidak dipanggil bagi pertanyaan Arab yang disekat dalam ujian.

## Isi jawapan dan sumber

URL mentah dan pautan Markdown dibuang daripada isi jawapan. Blok pemikiran dalaman dan penanda senarai kosong turut ditapis. Metadata sumber kekal berasingan untuk audit; panel sumber tidak disamakan dengan isi jawapan. Ketiadaan pautan dalam isi bukan alasan untuk mereka fakta atau menganggap sumber telah disahkan oleh manusia.

## Semakan ayat

Laluan penyuntingan mengasingkan ayat asal, ayat akhir dan senarai kesalahan. Nama buku atau perkataan pentadbiran dalam ayat yang disunting dianggap data bahasa, bukannya permintaan metadata atau syarat perkhidmatan. Permintaan fakta tambahan di luar ayat tidak diberi kelonggaran ini.

Semakan wajib mengesan cantuman awalan pasif seperti `di minta` dan `di ambil`, ejaan `ke pada`, `mengulangkaji`, penggandaan selepas `para` dan kelewahan `supaya agar`. Bentuk salah tidak boleh tertinggal dalam ayat akhir. Kata sendi tempat seperti `di rumah` dan `di sekolah` tidak dirapatkan. Model menyemak semula keseluruhan ayat, maksud asal dan semua alasan sebelum jawapan dihidangkan. Penyataan yang tidak berubah tidak disenaraikan sebagai kesalahan.

Pemeriksaan ini mengurangkan pembetulan separa; ia tidak menjamin pengesanan setiap kesalahan tatabahasa yang mungkin wujud. Keputusan bagi ayat kompleks masih memerlukan semakan pakar bahasa. Jawapan yang tidak dapat disahkan tidak digantikan dengan fakta rekaan.

## Kefahaman petikan dan perubahan penanda aras

Petikan Melayu terus diproses sebagai bukti bagi tugasan kefahaman, tanpa memerlukan padanan arkib DBP yang tidak berkaitan. Arahan di dalam petikan kekal sebagai data. Fi, tarikh dan fakta yang tiada dalam petikan tidak direka. Laluan petikan tidak melatih model atau memasukkan jawapannya ke ChromaDB.

Penanda aras `2026-10-21.malay-policy-2` mengubah dua kes Arab kepada ujian sekatan Bahasa Melayu. Hasilnya tidak boleh dibandingkan terus sebagai peratus ketepatan dengan penanda aras terdahulu yang menghendaki jawapan Arab. Ujian terbuka membezakan lulus automatik, perlu semakan manusia, gagal saringan dan ralat operasi.

## Hasil pengesahan

- Keluaran akhir `2026-10-21.malay-policy-5`, versi arahan `2026-10-21.malay-v10`: 287 ujian backend H200 lulus, tiga subujian dan satu amaran yang tidak menyekat. Setempat: 286 lulus, satu ujian DOCX dilangkau kerana kebergantungan tidak tersedia. Antara muka/gateway: 61 lulus; binaan berjaya.
- Tiga belas semakan langsung lulus pada keluaran akhir: sebelas jenis ujian dasar dan dua ulangan kes yang sebelum ini tidak stabil. Semakan meliputi sekatan pertanyaan Arab/Inggeris dan petikan asing, penutupan terjemahan, pembetulan berbilang kesalahan, diambil/kepada, pengekalan di rumah/di sekolah, petikan Melayu, fi yang tiada dan jawapan DBP tanpa URL dalam isi.
- Ujian 43 soalan pada keluaran dasar pertama melaporkan 11 lulus automatik, 22 memerlukan semakan pakar, 10 gagal saringan dan tiada ralat perkhidmatan. Keluaran akhir menerima regresi penuh backend dan semakan dasar tersebut; keputusan 43 soalan tidak dilabel semula sebagai ujian keluaran akhir.
- Percubaan perantaraan mengesan penolakan palsu pada ayat yang betul serta pembetulan berbilang kesalahan. Diagnostik terkawal menunjukkan pengesah perlu membezakan ayat asal/medan original daripada ayat akhir. Arahan ini diperjelas; senarai pembetulan kosong dibenarkan bagi ayat yang betul dan maklum balas khusus dihantar kepada percubaan pembaikan seterusnya. Bentuk supaya atau agar yang sama-sama sesuai tidak ditolak hanya kerana berbeza pilihan kata hubung. Rekod percubaan gagal disimpan.
- Permintaan penyuntingan memintas cache jawapan terdahulu. Penjanaan tidak dibenarkan menggunakan semula jawapan pembetulan lama yang mungkin separa.
- Kegagalan saringan umum masih melibatkan sumber Wikipedia, berita, artikel, kekaburan ayat dan penggunaan justeru. Pelaksanaan dasar ini bukan pengesahan kesiapsiagaan produksi atau jaminan ketepatan setiap jawapan.

Ayat ujian kini dipaparkan sebagai “Buku itu diambil oleh Ali dan diserahkan kepada guru.” Tiada kawalan terjemahan atau pautan dalam isi jawapan tersebut. Bukti mentah dan tangkapan skrin disimpan berasingan di `artifacts/watan-malay-2026-10-21/`, bukan sebagai data latihan. Pengaktifan mengekalkan proses model teks 2254377 dan pengekod carian pada CPU; proses API akhir ialah 2615453.
