A='/home/akram/watan-gpu0/app/api/'
m=open(A+'main.py').read()
o1="Jangan mereka nombor halaman, pautan atau sumber yang tidak dibekalkan. Jika sesuatu ayat"
n1="Peraturan penentu:\n- 'adalah' di hadapan frasa adjektif ATAU frasa sendi nama ialah BETUL (contoh: Bilik itu adalah bersih. Surat ini adalah untuk guru.). 'ialah' di hadapan frasa nama ialah BETUL (contoh: Beliau ialah pengarah syarikat.).\n- Jika perkataan selepas ialah atau adalah ialah tidak atau bukan, jenis frasa ialah Penafian (kata nafi) dan pembetulannya ialah membuang ialah atau adalah.\n- Jika selepas ialah atau adalah ialah kata kerja, jenis frasa ialah Frasa Kerja dan pembetulannya ialah membuang kata pemeri atau menambah 'untuk' (contoh: Tujuan kami adalah menjayakan projek -> Tujuan kami adalah untuk menjayakan projek).\n- JANGAN tukar 'adalah' kepada 'ialah' apabila frasa selepasnya ialah frasa adjektif atau frasa sendi nama; ayat sebegitu sudah betul.\n\n"
o2="Jika tiada kesalahan, jawab satu ayat sahaja: Tiada kesalahan bahasa ditemui, diikuti sebab ringkas."
n2="Jika tiada kesalahan, tulis: Tiada kesalahan bahasa ditemui. Kemudian tambah satu ayat sebab yang sebenar tentang teks itu (jangan salin arahan ini)."
for a in (o1,o2): assert m.count(a)==1,('anchor',a[:40],m.count(a))
m=m.replace(o1,n1+o1).replace(o2,n2)
open(A+'main.py','w').write(m)
print('PATCHED8')
