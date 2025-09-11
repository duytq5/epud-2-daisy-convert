import sys
from collections import defaultdict
from pathlib import Path
import shutil
from typing import Tuple

from library.daisy_smil_extract import DaisySMILExtract
from library.daisy_smil_audio_sync import DaisySMILAudioSync
from library.daisy_opf_updater import DaisyOPFUpdater
from library.tts import SimpleTTS

class BookConverter:
    def __init__(self):
        self.extractor = DaisySMILExtract()
        self.tts = SimpleTTS()
        self.audio_sync = DaisySMILAudioSync()
        self.opf_updater = DaisyOPFUpdater()

    def prepare_ssml(self, data: list[Tuple[str, str]]):
        res = []
        input = ""
        chunk_id = 0
        for id, text in data:
            start_mark = f'<mark name="start-{chunk_id}-{id}"/>'
            input += start_mark + text
            if len(input) > 1000:
                end_mark = f'<mark name="end-{chunk_id}"/>'
                input += end_mark
                res.append("<speak>" + input + "</speak>")
                input = ""
                chunk_id += 1
        if input:
            end_mark = f'<mark name="end-{chunk_id}"/>'
            input += end_mark
            res.append("<speak>" + input + "</speak>")
        return res

    def process(self, book_folder: Path):
        data = self.extractor.extract(book_folder)
        # Copy whole book folder into result folder
        resultFolder = book_folder.parent.parent.joinpath("result").joinpath(book_folder.name)
        if not resultFolder.is_dir():
            shutil.copytree(book_folder, resultFolder)
        # Map siml to list of siml id to text
        # dict[str, list[tuple(str, str)]]
        smil_map = defaultdict(list)
        for siml_string, text in data:
            smil_file, smil_id = siml_string.split("#")
            file_index = int(smil_file.split(".")[0].removeprefix("mo"))
            if not smil_id.startswith("sforsmil"):
                continue
            _, order = smil_id.split("-")
            smil_map[file_index].append((int(order), text))

        for key in sorted(list(smil_map.keys())):
            input = sorted(smil_map[key])
            text_inputs = self.prepare_ssml(input)
            for i, text_input in enumerate(text_inputs):
                file_name = f"mo{key}_{i}.mp3"
                output_file = resultFolder.joinpath(file_name)
                if output_file.exists():
                    print(f"File {output_file.name} already exists. Skipping.")
                    continue
                smil_file = resultFolder.joinpath(f"mo{key}.smil")
                result = self.tts.tts_with_marks(
                    file_name,
                    text_input,
                    output_file=output_file
                )
                timepoint_map = result.get("timepoints")
                mark_map = {}
                for tp_map in timepoint_map:
                    mark_name = tp_map["mark_name"]
                    time_seconds = tp_map["time_seconds"]
                    mark_map[mark_name] = (file_name, time_seconds)
                self.audio_sync.sync(smil_file, mark_map)
            # Do update book.opf file for every .smil file
            self.opf_updater.fix_opf(resultFolder.joinpath("book.opf"))