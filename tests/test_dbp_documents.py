import asyncio,sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'warisan_pipeline'))
import pytest
from dbp_documents import allowed_dbp_url,document_text,DBPDocumentSource

@pytest.mark.parametrize('url',['https://dbp.gov.my/a.pdf','https://prpm.dbp.gov.my/Cari1?keyword=ayat','https://dewanbahasa.jendeladbp.my/'])
def test_domains(url):
    assert allowed_dbp_url(url)  # Jendela DBP is linked by the official dbp.gov.my portal.

@pytest.mark.parametrize('url',['http://dbp.gov.my/a','https://dbp.gov.my.evil.test/','https://jendeladbp.my.evil.test/','https://evil.test/dbp.gov.my','https://u:p@dbp.gov.my/','https://dbp.gov.my:444/a','https://dbp.gov.my/wp-admin/'])
def test_reject_untrusted_or_private_paths(url):assert not allowed_dbp_url(url)

def test_official_reply_is_separate_from_user_claim():
    html=b'<title>PRPM</title><table><tr><th>Soalan</th><th>Jawapan</th></tr><tr><td>Is wrong spelling correct?</td><td>No. Correct spelling is separate.</td></tr></table>'
    title,text=document_text(html,'text/html','https://prpm.dbp.gov.my/Cari1')
    assert 'Soalan: Is wrong' in text and 'Jawapan: No.' in text
    from api.post_processor import authoritative_context
    official=authoritative_context([{'snippet':text}])
    assert 'Is wrong' not in official and 'No.' in official

def test_inventory_survives_restart_and_failed_fetch_is_retryable(tmp_path):
    cfg={'inventory_path':str(tmp_path/'inventory.db'),'seeds':['https://dbp.gov.my/a.pdf']}
    src=DBPDocumentSource(cfg);src.fail(cfg['seeds'][0],'network');src.close()
    again=DBPDocumentSource(cfg)
    assert again.summary()=={'retry':1}
    again.enqueue(['https://evil.test/a.pdf']);assert again.summary()=={'retry':1}
    again.close()

def test_sitemap_discovery_is_not_claimed_as_indexed(tmp_path):
    cfg={'inventory_path':str(tmp_path/'inventory.db'),'seeds':['https://dbp.gov.my/map.xml'],'max_documents_per_cycle':1}
    src=DBPDocumentSource(cfg)
    class Fetch:
        async def get(self,url):
            if url.endswith('.xml'):return SimpleNamespace(url=url,content=b' \n<?xml version="1.0"?><urlset><url><loc>https://dbp.gov.my/a.pdf</loc></url></urlset>',headers={'content-type':'text/xml'})
            return None
    async def run():return [doc async for doc in src.items(Fetch())]
    assert asyncio.run(run())==[]
    assert src.summary()=={'discovered':1,'retry':1}
    src.close()


def test_real_pdf_text_extraction_and_encryption_rejection():
    import io
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject
    writer=PdfWriter();page=writer.add_blank_page(width=600,height=800)
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
    page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
    stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 72 720 Td (Dokumen bahasa Melayu ini menerangkan penggunaan kata sendi pada permukaan.) Tj ET')
    page[NameObject('/Contents')]=writer._add_object(stream)
    buf=io.BytesIO();writer.write(buf)
    _,text=document_text(buf.getvalue(),'application/pdf','https://dbp.gov.my/test.pdf')
    assert 'penggunaan kata sendi' in text
    writer.encrypt('private-test-password');encrypted=io.BytesIO();writer.write(encrypted)
    with pytest.raises(ValueError,match='encrypted_pdf'):
        document_text(encrypted.getvalue(),'application/pdf','https://dbp.gov.my/test.pdf')


def test_real_docx_paragraphs_and_tables_are_extracted():
    import io
    Document=pytest.importorskip('docx').Document
    d=Document();d.add_paragraph('Penggunaan kata sendi pada permukaan.')
    d.add_table(rows=1,cols=1).cell(0,0).text='Menulis pada kertas.'
    buf=io.BytesIO();d.save(buf)
    _,text=document_text(buf.getvalue(),'application/vnd.openxmlformats-officedocument.wordprocessingml.document','https://dbp.gov.my/test.docx')
    assert 'Penggunaan kata sendi' in text and 'Menulis pada kertas' in text


def test_new_dbp_documents_are_retrieved_but_external_urls_cannot_claim_dbp_authority():
    import numpy as np
    from tests.test_production_backend import service
    from api.main import Hit
    class PublicDocs:
        async def dense_where(self,vec,k,where):
            assert where=={'source_type':{'$in':['dbp_document','dbp_provided']}}
            return [Hit('dbp-new','Penjodoh bilangan gandar untuk roda.','dense',.9,'Penjodoh bilangan gandar','https://dbp.gov.my/new.pdf'),
                    Hit('external','Penjodoh bilangan gandar.','dense',.99,'Fake DBP','https://evil.test/new.pdf')]
    svc=service();svc.general=PublicDocs()
    hits,_,_,_=asyncio.run(svc._retrieve_dbp('Apakah penjodoh bilangan gandar?',np.array([1.,0.])))
    assert [h.id for h in hits]==['dbp-new']


def test_provided_file_changes_are_reprocessed_and_not_marked_official(tmp_path):
    folder=tmp_path/'provided';folder.mkdir()
    file=folder/'grammar.txt';file.write_text('Kata sendi pada digunakan untuk permukaan. Menulis pada papan putih.')
    cfg={'inventory_path':str(tmp_path/'inventory.db'),'provided_directory':str(folder)}
    src=DBPDocumentSource(cfg)
    async def read():return [d async for d in src.provided_items()]
    docs=asyncio.run(read());assert len(docs)==1 and docs[0].source_type=='dbp_provided'
    assert docs[0].url.startswith('provided://')
    src.mark(docs[0].url,'exported');assert asyncio.run(read())==[]
    file.write_text(file.read_text()+' Contoh baharu.')
    assert len(asyncio.run(read()))==1
    src.close()


def test_flipbook_wrapper_is_not_misrepresented_as_book_text():
    with pytest.raises(ValueError,match='embedded_document_not_resolved'):
        document_text(b'<title>Book</title><div class="_3d-flip-book" data-id="1"></div><p>Navigation and survey only.</p>','text/html','https://dbp.gov.my/3d-flip-book/book/')


def test_provided_document_provenance_does_not_expose_internal_uri():
    from api.main import ChromaRetriever
    hit=ChromaRetriever._hit('provided-1','Malay reference text',{'source_type':'dbp_provided','source_url':'provided://dbp/book.pdf','title':'Book'},.9,'dense')
    assert hit.reference_type=='provided_document' and hit.url=='' and hit.title=='Book'
