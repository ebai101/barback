import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from barback.app import Barback
from barback.audio_file import AudioFile
from barback.audio_processor import AudioProcessor
from barback.config import BarbackConfig
from barback.util.types import LoopResponse
from barback.validation import check_loop, check_silence, check_tonal_loop_key_signature
from barback.widgets.playback_dialog import PlaybackDialog


class LoopFilenameTests(unittest.TestCase):
    def test_parent_directory_does_not_turn_a_one_shot_into_a_loop(self):
        for directory in ("Pack", "LoopLab/OneShots", "Drum Loops"):
            with self.subTest(directory=directory):
                af = AudioFile(Path(directory) / "Kick.wav")
                with patch.object(af, "get_start_end_silence", return_value=(600, 0)):
                    self.assertEqual([i.kind for i in check_silence(af)], ["Silence"])
                self.assertEqual(check_loop(af), [])
                self.assertFalse(PlaybackDialog(af.file_path).is_looping)

    def test_mixed_case_loop_name_is_used_for_all_checks(self):
        af = AudioFile(Path("Synth_LoOp.wav"))
        with patch.object(af, "get_start_end_silence", return_value=(600, 0)):
            self.assertEqual(check_silence(af), [])
        response = LoopResponse(af.file_path, False, "no bpm found")
        with patch.object(af, "is_loop", return_value=response):
            self.assertEqual([i.kind for i in check_loop(af)], ["Loop"])
        self.assertEqual(
            [i.kind for i in check_tonal_loop_key_signature(af)], ["Key sig"]
        )
        self.assertTrue(PlaybackDialog(af.file_path).is_looping)

    def test_inapplicable_repairs_skip_before_loading(self):
        with patch.object(AudioProcessor, "load_goodhertz_plugin", return_value=None):
            processor = AudioProcessor(BarbackConfig())
        shot = AudioFile(Path("Loops/Kick.wav"))
        loop = AudioFile(Path("Synth_LOOP.wav"))
        with (
            patch.object(shot, "load") as load_shot,
            patch.object(loop, "load") as load_loop,
        ):
            self.assertTrue(processor.fix_loop(shot, 90))
            self.assertTrue(processor.fix_silence(loop))
            load_shot.assert_not_called()
            load_loop.assert_not_called()

    def test_batch_silence_repair_uses_silence_results(self):
        app = Mock()
        app.state.show_all_files = False
        app.state.audio_data = [Mock()]
        files = {
            "Silence": [AudioFile(Path("Kick.wav"))],
            "ZC": [AudioFile(Path("Hat.wav"))],
        }
        app._get_audiofiles_with_issue_kind.side_effect = lambda kind: files.get(
            kind, []
        )
        Barback.action_fix_all_issues(app)
        select = app.push_screen.call_args.args[1]
        with patch("barback.app.fix_silence_all_files") as fix:
            select("fix_silence")
            fix.assert_called_once_with(
                app, app.state, app.audio_processor, files["Silence"]
            )
