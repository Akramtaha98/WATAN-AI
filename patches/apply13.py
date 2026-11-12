A='/home/akram/watan-gpu0/app/api/'
m=open(A+'main.py').read()
o='Keluarkan soalan sahaja, tanpa pengenalan atau penjelasan.'
n='''Contoh:
Perbualan: Pengguna: Apakah maksud peribahasa air dicencang tidak akan putus? Pembantu: Maksudnya perselisihan antara saudara akan reda juga. | Soalan terakhir: Apa maksudnya? => Apakah maksud peribahasa air dicencang tidak akan putus?
Perbualan: Pengguna: Apakah maksud peribahasa air dicencang tidak akan putus? Pembantu: Maksudnya perselisihan antara saudara akan reda juga. | Soalan terakhir: Beri contoh ayat. => Berikan satu contoh ayat yang menggunakan peribahasa air dicencang tidak akan putus.
Perbualan: Pengguna: Siapa pengarang novel Ranjau Sepanjang Jalan? Pembantu: Pengarangnya ialah Shahnon Ahmad. | Soalan terakhir: Bila dia dilahirkan? => Bila Shahnon Ahmad dilahirkan?
Perbualan: Pengguna: Apakah maksud peribahasa air dicencang tidak akan putus? Pembantu: Maksudnya perselisihan antara saudara akan reda juga. | Soalan terakhir: Apakah fungsi tanda koma? => Apakah fungsi tanda koma?
'''+o
assert m.count(o)==1,m.count(o)
open(A+'main.py','w').write(m.replace(o,n))
print('PATCHED13')
