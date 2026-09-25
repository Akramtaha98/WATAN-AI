import json
from pathlib import Path
import tempfile
import unittest

from scripts.verify_checkpoint_artifact import validate_adapter


class CheckpointArtifactTests(unittest.TestCase):
    def test_valid_qwen3_14b_adapter_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            adapter = Path(directory)
            (adapter / "adapter_config.json").write_text(
                json.dumps({"base_model_name_or_path": "unsloth/Qwen3-14B", "peft_type": "LORA"}),
                encoding="utf-8",
            )
            with (adapter / "adapter_model.safetensors").open("wb") as handle:
                handle.truncate(1_000_001)
            result = validate_adapter(adapter)
        self.assertEqual(result["base_model"], "unsloth/Qwen3-14B")
        self.assertEqual(result["weight_file"], "adapter_model.safetensors")

    def test_wrong_base_or_truncated_weights_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            adapter = Path(directory)
            (adapter / "adapter_config.json").write_text(
                json.dumps({"base_model_name_or_path": "unsloth/Qwen3-8B"}),
                encoding="utf-8",
            )
            (adapter / "adapter_model.safetensors").write_bytes(b"small")
            with self.assertRaisesRegex(ValueError, "expected unsloth/Qwen3-14B"):
                validate_adapter(adapter)


if __name__ == "__main__":
    unittest.main()

