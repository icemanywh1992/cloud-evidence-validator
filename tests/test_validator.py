import io
import json
import unittest
from unittest.mock import Mock

from src.validator import MAX_BYTES, inspect, process_record


class ValidatorTests(unittest.TestCase):
    def test_known_sha256(self):
        report = inspect("sample.json", b"{}")
        self.assertEqual(report["status"], "accepted")
        self.assertEqual(report["sha256"], "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a")

    def test_format_and_extension(self):
        for key, data, reason in [
            ("sample.txt", b"{}", "unsupported_extension"),
            ("sample.json", b"{", "invalid_format"),
            ("sample.json", b"42", "expected_json_object_or_array"),
            ("sample.json", b"\xff", "invalid_format"),
            ("sample.csv", b"id,name\n1\n", "inconsistent_csv_columns"),
            ("sample.csv", b"", "empty_file"),
        ]:
            with self.subTest(key=key, reason=reason):
                self.assertEqual(inspect(key, data)["reason"], reason)

    def test_quoted_csv(self):
        self.assertEqual(inspect("sample.CSV", b'id,name\n1,"Doe, Pat"\n')["status"], "accepted")


class EventTests(unittest.TestCase):
    def setUp(self):
        self.s3 = Mock()
        self.event = {"s3": {"bucket": {"name": "input"}, "object": {
            "key": "incoming%2Fevidence+one.json", "versionId": "v1",
        }}}

    def test_reads_exact_version_and_uses_stable_report_key_on_retry(self):
        self.s3.head_object.return_value = {"ContentLength": 2}
        self.s3.get_object.side_effect = [
            {"Body": io.BytesIO(b"{}")}, {"Body": io.BytesIO(b"{}")},
        ]
        for _ in range(2):
            process_record(self.event, self.s3, "output")
        self.s3.get_object.assert_called_with(
            Bucket="input", Key="incoming/evidence one.json", VersionId="v1"
        )
        first, second = self.s3.put_object.call_args_list
        self.assertEqual(first.kwargs, second.kwargs)
        self.assertEqual(first.kwargs["Bucket"], "output")
        self.assertEqual(json.loads(first.kwargs["Body"])["status"], "accepted")

    def test_large_object_is_rejected_without_download(self):
        self.s3.head_object.return_value = {"ContentLength": MAX_BYTES + 1}
        report = process_record(self.event, self.s3, "output")
        self.assertEqual(report["reason"], "size_limit")
        self.s3.get_object.assert_not_called()


if __name__ == "__main__":
    unittest.main()
