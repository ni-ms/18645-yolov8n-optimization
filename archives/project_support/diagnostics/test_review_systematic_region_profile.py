"""Evidence intake must reject tampering and prohibited raw target inspection data."""
from pathlib import Path
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from review_systematic_region_profile_v1 import extract_verified


class EvidenceIntakeChecks(unittest.TestCase):
    def package(self, root, name='results/derived.json', tamper=False):
        path = root / 'export.tar.gz'
        payload = b'{"samples": 12}\n'
        digest = hashlib.sha256(b'changed' if tamper else payload).hexdigest()
        inventory = json.dumps({'returned_files_sha256': {name: digest}}).encode()
        with tarfile.open(path, 'w:gz') as tar:
            for label, data in [(name, payload), ('summary_export_inventory.json', inventory)]:
                member = tarfile.TarInfo(label)
                member.size = len(data)
                tar.addfile(member, io.BytesIO(data))
        return path

    def test_tampered_returned_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                extract_verified(self.package(root, tamper=True), root / 'review')

    def test_raw_assembly_and_perf_traces_are_rejected(self):
        for name in ['candidate.s', 'candidate.disassembly.txt', 'cycles.perf.data', 'cycles.perf.script.ip.txt']:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                with self.assertRaisesRegex(ValueError, 'must stay on ECE'):
                    extract_verified(self.package(root, name=name), root / 'review')

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, 'Unsafe export'):
                extract_verified(self.package(root, name='../outside.json'), root / 'review')

    def test_valid_derived_export_checks_every_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = extract_verified(self.package(root), root / 'review')
            self.assertEqual(len(result['returned_files_sha256']), 1)
            self.assertTrue((root / 'review/results/derived.json').is_file())


if __name__ == '__main__':
    unittest.main()
