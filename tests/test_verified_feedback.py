import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import uuid
from api.verified_feedback import query_key, lookup_verified_correction
from deploy.feedback_worker import process
from deploy.import_feedback import import_votes


class VerifiedFeedbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.record = {'id': str(uuid.uuid4()), 'user_query': 'Apakah fungsi tanda soal?',
            'original_response': 'Tiada maklumat.', 'corrected_response': 'Tanda soal digunakan pada akhir ayat tanya.',
            'status': 'approved', 'evidence_verified': True, 'reviewed_by': str(uuid.uuid4()),
            'reviewed_at': '2026-10-22T00:00:00+00:00', 'evidence_urls': ['https://prpm.dbp.gov.my/'],
            'deployment_type': 'both', 'dataset_consent': True, 'rating': -1}

    def payload(self, kind='rag_hotfix'):
        return {'job': {'id': str(uuid.uuid4()), 'review_id': self.record['id'], 'kind': kind}, 'review': self.record.copy()}

    def test_hotfix_is_exact_scoped_and_safe_to_replay(self):
        payload = self.payload()
        process(payload, self.root/'artifacts', self.root/'rag')
        process(payload, self.root/'artifacts', self.root/'rag')
        self.assertEqual(lookup_verified_correction('  Apakah fungsi tanda soal? ', str(self.root/'rag'))['corrected_response'], self.record['corrected_response'])
        self.assertIsNone(lookup_verified_correction('Apakah fungsi tanda seru?', str(self.root/'rag')))
        self.assertEqual(len(list((self.root/'rag').glob('*.json'))), 1)
        self.assertFalse((self.root/'rag'/f"{query_key(self.record['user_query'])}.json").stat().st_mode & 0o077)

    def test_pending_and_unverified_cannot_publish(self):
        for changed in ({'status': 'pending'}, {'evidence_verified': False}, {'evidence_urls': []}, {'corrected_response': '<think>internal</think>Text'}):
            payload = self.payload()
            payload['review'].update(changed)
            with self.assertRaises(ValueError):
                process(payload, self.root/'artifacts', self.root/'rag')

    def test_newer_approved_correction_wins_out_of_order(self):
        payload = self.payload()
        process(payload, self.root/'artifacts', self.root/'rag')
        payload['review'].update(reviewed_at='2026-10-21T00:00:00+00:00', corrected_response='Older correction.')
        process(payload, self.root/'artifacts', self.root/'rag')
        self.assertEqual(lookup_verified_correction(self.record['user_query'], str(self.root/'rag'))['corrected_response'], self.record['corrected_response'])

    def test_dpo_artifact_and_manifest_do_not_train(self):
        result = process(self.payload('dpo'), self.root/'artifacts', self.root/'rag')
        self.assertFalse(result['automatically_trained'])
        pair = json.loads(next((self.root/'artifacts/dpo').glob('*.jsonl')).read_text())
        self.assertEqual(set(pair), {'prompt', 'chosen', 'rejected'})
        self.assertNotEqual(pair['chosen'], pair['rejected'])
        self.assertEqual(json.loads(next((self.root/'artifacts/manifests').glob('*.json')).read_text())['state'], 'ready_for_training')
        for change in ({'dataset_consent': False}, {'rating': 1}, {'corrected_response': self.record['original_response']}):
            payload = self.payload('dpo'); payload['review'].update(change)
            with self.assertRaises(ValueError):
                process(payload, self.root/'artifacts', self.root/'rag')

    def test_reader_ignores_corrupt_and_untrusted_files(self):
        target = self.root/f"{query_key(self.record['user_query'])}.json"
        target.write_text('{broken')
        self.assertIsNone(lookup_verified_correction(self.record['user_query'], str(self.root)))
        target.write_text(json.dumps(self.record)); target.chmod(0o666)
        self.assertIsNone(lookup_verified_correction(self.record['user_query'], str(self.root)))
        with patch.dict(os.environ, {'WATAN_VERIFIED_FEEDBACK_DIR': ''}):
            self.assertIsNone(lookup_verified_correction(self.record['user_query']))

    def test_sqlite_import_is_incremental_and_does_not_infer_consent(self):
        source = self.root/'feedback.sqlite3'
        with sqlite3.connect(source) as db:
            db.execute('create table feedback(message_id text, payload text)')
            db.execute('insert into feedback values(?,?)', ('message1',json.dumps({'question':'Soalan?','answer':'Jawapan.','rating':'unhelpful','correction':'Correction','user_comment':'wrong source'})))
        calls=[]
        rpc=lambda name, body: calls.append((name, body))
        cursor = import_votes(str(source), rpc)
        self.assertEqual(cursor, 1)
        self.assertEqual(import_votes(str(source), rpc, cursor), 1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1]['p_rating'], -1)
        self.assertEqual(calls[0][1]['p_comment'], 'wrong source')
        self.assertNotIn('dataset_consent', calls[0][1])

    def test_semantic_intent_match_preserves_entities_negation_numbers_and_scope(self):
        process(self.payload(), self.root/'artifacts', self.root/'rag')
        match = lookup_verified_correction('Terangkan kegunaan tanda soal.', str(self.root/'rag'))
        self.assertEqual(match['match_type'], 'semantic_intent')
        for query in ('Apakah fungsi tanda seru?', 'Apakah fungsi tanda soal dalam bahasa Arab?', 'Apakah fungsi bukan tanda soal?', 'Berikan dua contoh tanda soal.', 'Apakah kegunaan 2 tanda soal?'):
            self.assertIsNone(lookup_verified_correction(query, str(self.root/'rag')))
        # A malformed exact file must not be trusted by the semantic reader either.
        path=self.root/'rag'/f"{query_key(self.record['user_query'])}.json"
        record=self.record.copy();record['status']='pending';path.write_text(json.dumps(record))
        self.assertIsNone(lookup_verified_correction('Terangkan kegunaan tanda soal.', str(self.root/'rag')))
