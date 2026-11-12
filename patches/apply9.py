A='/home/akram/watan-gpu0/app/api/'
m=open(A+'main.py').read()
o="pembetulannya ialah membuang kata pemeri atau menambah 'untuk' (contoh: Tujuan kami adalah menjayakan projek -> Tujuan kami adalah untuk menjayakan projek)."
n="pembetulannya ialah membuang kata pemeri (pilihan utama jika subjek ialah orang atau benda yang melakukan perbuatan, contoh: Dia adalah pergi ke pasar -> Dia pergi ke pasar). Tambah 'untuk' hanya jika subjek ialah tujuan, matlamat, objektif atau fungsi (contoh: Tujuan kami adalah menjayakan projek -> Tujuan kami adalah untuk menjayakan projek)."
assert m.count(o)==1,m.count(o)
open(A+'main.py','w').write(m.replace(o,n))
print('PATCHED9')
