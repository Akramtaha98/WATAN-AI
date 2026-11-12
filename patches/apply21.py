W='/home/akram/watan-gpu0/'
P=W+'patch/'
A=W+'app/api/main.py'
m=open(A).read()
a1='def create_app(settings: Optional[Settings] = None'
g19=open(P+'guard19.txt').read()
pr='betulkan petikan|semak petikan)'
pp='seperti setiap, semua, para atau beberapa.'
for a in (a1,g19,pr,pp): assert m.count(a)==1,('anchor',a[:50],m.count(a))
m=m.replace(a1,open(P+'defs21.py').read().rstrip('\n')+'\n'+a1)
m=m.replace(g19,g19+open(P+'guard21.txt').read())
m=m.replace(pr,'betulkan petikan|semak petikan|senaraikan kesalahan|kesalahan imbuhan|kesalahan ejaan)')
m=m.replace(pp,pp+' Jika diminta, pisahkan kesalahan kepada kategori Imbuhan (contoh: menselesaikan -> menyelesaikan) dan Ejaan (contoh: ditemuduga -> ditemu duga; 90 an -> 90-an). Analisis HANYA ayat yang dibekalkan dan abaikan frasa pengenalan seperti di bawah.')
open(A,'w').write(m)
print('PATCHED21')
