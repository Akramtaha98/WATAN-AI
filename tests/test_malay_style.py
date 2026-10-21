import pytest
from api.malay_style import polish_educational_answer as polish

@pytest.mark.parametrize('answer,expected',[
 ('Jurnal itu adalah satu kumpulan kajian.','Jurnal itu ialah satu kumpulan kajian.'),
 ('Adalah sebuah institusi.','Ialah sebuah institusi.'),
 ('ADALAH SEORANG GURU.','IALAH SEORANG GURU.'),
 ('Hadiah itu adalah untuk ibu.','Hadiah itu adalah untuk ibu.'),
 ('Vitamin itu adalah baik.','Vitamin itu adalah baik.'),
 ('Contoh salah: Dia adalah seorang guru.','Contoh salah: Dia adalah seorang guru.'),
 ("'Dia adalah seorang guru' salah.","'Dia adalah seorang guru' salah."),
 ('`adalah satu` ialah contoh kod.','`adalah satu` ialah contoh kod.'),
])
def test_classifier_repairs_preserve_quotes_and_other_predicates(answer,expected):
 assert polish('Huraikan.',answer)==expected

@pytest.mark.parametrize('subject,obj,tool',[('Ali','lelaki','teropong'),('Siti','burung','kamera')])
def test_explicit_instrument_actor_is_preserved(subject,obj,tool):
 q=f"Jelaskan dua tafsiran '{subject} melihat {obj} dengan {tool}' dan hilangkan kekaburan."
 a=f"Ayat asal '{subject} melihat {obj} dengan {tool}'. 1. {subject} melihat {obj} menggunakan {tool}. 2. {subject} melihat {obj} yang memegang {tool}."
 result=polish(q,a)
 assert f'{subject} menggunakan {tool} untuk melihat {obj}.' in result
 assert f"'{subject} melihat {obj} dengan {tool}'" in result
 assert f'{subject} melihat {obj} yang memegang {tool}.' in result
 assert polish(q,result)==result


def test_frame_repair_requires_an_explicit_ambiguity_task():
 a='Ali melihat lelaki menggunakan teropong.'
 assert polish('Terangkan ayat biasa.',a)==a
 q="Jelaskan tafsiran 'Ali melihat lelaki dengan teropong'."
 a='Masih kabur: Ali melihat lelaki menggunakan teropong.'
 assert polish(q,a)==a
