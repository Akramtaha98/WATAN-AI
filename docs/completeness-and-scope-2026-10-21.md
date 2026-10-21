# Kelengkapan jawapan dan kategori dokumen

Keluaran `2026-10-21.malay-completeness-4`, arahan `2026-10-21.malay-v14`, mengekalkan dasar Bahasa Melayu sahaja, terjemahan dimatikan dan ketiadaan URL dalam isi jawapan. Metadata sumber kekal berasingan. Pengekod carian kekal pada CPU; model teks dan terowong tidak dimulakan semula.

## Penerangan bersama contoh

Kontrak tugasan mengenal pasti permintaan penerangan selain permintaan contoh. Laluan contoh kata pemeri yang disemak kini mengekalkan penerangan aturan daripada bukti, kemudian memilih bilangan contoh yang diminta bagi setiap istilah. Pengesah menolak senarai contoh semata-mata apabila penerangan turut diminta. Arahan penjana dan penyemak bantuan bahasa juga memerlukan kedua-dua komponen.

Ini tidak bermaksud pemeriksaan corak boleh membuktikan semua penerangan bahasa adalah lengkap atau betul. Pemeriksaan semantik dan semakan manusia masih diperlukan bagi soalan terbuka.

## Penapisan sumber pasport

Penyesuai halaman rasmi Imigresen memilih bahagian lengkap mengikut jenis permohonan, umur, tempat lahir dan kategori khusus yang dikenal pasti. Ia tidak menyimpan syarat permohonan sebagai fakta dalam kod. Butiran diambil daripada teks sumber semasa.

- Permohonan dewasa kali pertama tidak lagi menerima semua senarai kanak-kanak, kategori khusus atau butiran berlabel pembaharuan.
- Butiran pembaharuan dikekalkan apabila pembaharuan diminta.
- Nota dan pengecualian sumber dikekalkan. Hanya butiran lengkap yang jelas di luar skop dibuang, termasuk butiran khusus bawah 18 tahun apabila pemohon dinyatakan dewasa.
- Jika kategori diperlukan tetapi belum diketahui, chatbot meminta penjelasan khusus. Kategori khusus tidak boleh mengatasi umur yang dinyatakan; percanggahan umur dan kategori mesti diperjelas. Pengawal akhir tidak lagi menggantikan soalan penjelasan ini dengan penolakan DBP umum.
- Jika dua kategori tempat lahir mempunyai senarai yang sama, isi digabungkan tanpa kehilangan tajuk kategori. Jika senarai berbeza dan tempat lahir belum diketahui, penjelasan diminta.
- Teks sumber asal disimpan secara dalaman untuk menyemak bahawa setiap baris jawapan berasal daripada sumber. Penapisan diterbitkan semula sebelum pengesahan akhir. Metadata berdaftar sahaja tidak membenarkan tambahan fakta baharu.

Penapis deterministik ini khusus untuk halaman pasport berdaftar. Perkhidmatan pentadbiran lain menerima arahan kategori dan semakan kesesuaian bukti, tetapi belum mempunyai penyesuai kategori deterministik yang sama. Kategori khas yang tidak dikenal pasti diminta diperjelas, bukan dipetakan secara senyap kepada kategori biasa. Perubahan struktur halaman atau sumber yang tidak dapat dicapai masih boleh menyebabkan maklumat tidak dapat disahkan.

## Petikan dan kebersihan output

Label Melayu Artikel, Berita, Dokumen dan Wikipedia diiktiraf sebagai petikan apabila disertai soalan. Teks pengguna ialah bukti kefahaman bagi tugasan itu, bukannya pengesahan kebenaran rasmi di dunia sebenar. Arahan dalam petikan kekal data; fakta yang tiada tidak direka.

Dua penolakan palsu yang ditemui dalam ujian langsung diperbaiki dengan regresi:

1. Senarai rasmi yang lengkap tetapi berakhir dengan koma bertitik kini boleh diakhiri noktah untuk persembahan. Setiap perkataan, angka dan syarat tetap mesti sepadan dengan unit bukti. Pengesah umum masih menolak klausa terputus.
2. Penanda kata kerja Melayu yang lazim dalam kefahaman mengurangkan salah pengelasan ayat pendek. Jawapan kiraan ringkas dengan unit Melayu yang dikenal pasti boleh dipersembahkan sebagai ayat penuh. Ayat Inggeris dan tulisan Arab masih disekat dalam kawalan negatif.

Pengenalpastian bahasa automatik masih mempunyai batasan bagi nama, teks pendek dan bahasa serumpun. Perubahan ini tidak menjamin pengenalpastian sempurna setiap teks atau pembetulan setiap kesalahan tatabahasa yang mungkin wujud.

## Pengaktifan dan skop pengesahan

Suite penuh H200 pada keluaran akhir: **329 lulus**, tiga subujian dan satu amaran penyusutan API yang tidak menyekat. Proses API baharu **2645826**. Proses model **2254377** dan terowong **2193400** dikekalkan; API masih menggunakan CPU. Setiap pengaktifan menyimpan salinan pemulihan peribadi dan menjalankan ujian sebelum memulakan semula API sahaja.

Rekod percubaan pertama dan kedua yang gagal serta keluaran ketiga yang melepasi 23 kawalan langsung dikekalkan di `artifacts/watan-policy-completeness-2026-10-21/`; pembaikan kod dibuat sebelum soalan yang sama diuji semula. Pada keluaran akhir, **12/12** semakan kelengkapan/kategori/petikan dan **13/13** kawalan dasar secara langsung lulus. Angka ini ialah saringan terkawal, bukan peratus ketepatan semua jawapan. Keputusan langsung akhir direkodkan dalam `scope-live.json` dan `policy-live.json` di direktori tersebut. Respons terjana tidak digunakan untuk melatih model atau sebagai pengetahuan baharu dalam ChromaDB.

Ujian umum 43 soalan terdahulu pada `2026-10-21.malay-policy-5` mempunyai 11 lulus automatik, 23 memerlukan semakan manusia dan sembilan gagal saringan. Keputusan tersebut tidak dilabel semula sebagai keputusan keluaran baharu. Kes pengambilan berita/artikel/Wikipedia dan tafsiran ayat masih memerlukan kerja lanjut; tiada dakwaan kesiapsiagaan produksi keseluruhan atau sifar halusinasi dibuat.
