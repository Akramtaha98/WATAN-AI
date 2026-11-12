W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/'
m=open(A+'main.py').read()
a1='def create_app(settings: Optional[Settings] = None'
a2=open(P+'pemeri_guard.py').read()
o2="buang kata pemeri itu atau tambah 'untuk' (contoh: adalah untuk membincangkan)."
o3="Contoh betul: 'diwajibkan' (satu perkataan) dan 'mengulang kaji' (dua perkataan). Jangan tandakan bentuk yang betul sebagai salah."
for a in (a1,a2,o2,o3): assert m.count(a)==1,('anchor',a[:50],m.count(a))
m=m.replace(a1,open(P+'split_defs.py').read()+'\n'+a1)
m=m.replace(a2,open(P+'pemeri_guard2.py').read())
m=m.replace(o2,o2+" Jika 'ialah' diikuti 'untuk' dan kata kerja, ganti dengan 'adalah untuk' (contoh: Matlamat ini adalah untuk meningkatkan kemahiran). Jangan sekali-kali menghasilkan pembetulan yang meletakkan ialah atau adalah terus sebelum kata kerja.")
m=m.replace(o3,"Contoh betul: 'diwajibkan' (satu perkataan) dan 'mengulang kaji' (dua perkataan). Contoh SALAH: 'mengulangkaji' (betul: 'mengulang kaji'), 'di wajibkan' (betul: 'diwajibkan'). Jangan tandakan bentuk yang betul sebagai salah.")
open(A+'main.py','w').write(m)
print('PATCHED7')
