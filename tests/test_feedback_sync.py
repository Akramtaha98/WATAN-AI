import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from deploy.feedback_sync import sync_once


class FeedbackSyncTests(unittest.TestCase):
    def test_checkpoint_replay_and_failed_ingestion(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'votes.sqlite3'
            state=Path(directory)/'cursor.json'
            with sqlite3.connect(source) as db:
                db.execute('create table feedback(message_id text,payload text)')
                for i in range(2):
                    db.execute('insert into feedback values(?,?)',(str(i),json.dumps({'question':'Soalan','answer':'Jawapan','rating':'helpful'})))
            calls=[]
            def failing(name,body):
                calls.append(body)
                if len(calls)==2:
                    raise OSError('network failure')
            with self.assertRaises(OSError):
                sync_once(source,state,failing)
            self.assertFalse(state.exists())
            calls=[]
            result=sync_once(source,state,lambda name,body:calls.append(body))
            self.assertEqual(result['rowid'],2)
            self.assertEqual(len(calls),2)
            self.assertTrue(all(row['p_rating']==1 for row in calls))
            self.assertFalse(state.stat().st_mode&0o077)
            sync_once(source,state,lambda *_:self.fail('Already imported row replayed'))
            self.assertTrue(all('dataset_consent' not in row for row in calls))

    def test_missing_database_does_not_report_success(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                sync_once(Path(directory)/'missing',Path(directory)/'cursor.json',lambda *_:None)
