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

    def prepare_ssml(self, data: dict[str, list[Tuple[str, str]]]):
        res = []
        input = ""
        for smil_id_prefix, id_text_list in data.items():
            id_text_list = sorted(id_text_list)
            chunk_id = 0

            for id, text in id_text_list:
                start_mark = f'<mark name="start-{chunk_id}-{id}"/>'
                input += start_mark + text
                if len(input) > 1000:
                    end_mark = f'<mark name="end-{chunk_id}"/>'
                    input += end_mark
                    res.append((smil_id_prefix, "<speak>" + input + "</speak>"))
                    input = ""
                    chunk_id += 1
            if input:
                end_mark = f'<mark name="end-{chunk_id}"/>'
                input += end_mark
                res.append((smil_id_prefix, "<speak>" + input + "</speak>"))
        return res

    def process(self, book_folder: Path):
        data = self.extractor.extract(book_folder)
        # Copy whole book folder into result folder
        resultFolder = book_folder.parent.parent.joinpath("result").joinpath(book_folder.name)
        if not resultFolder.is_dir():
            shutil.copytree(book_folder, resultFolder)
        # Map siml to list of siml id to text
        # Group by file and then by smil_id_prefix
        # dict[str, dict[list[tuple(str, str)]]]
        smil_map: dict[int, dict[str, list[Tuple[str, str]]]] = defaultdict(dict)
        for smil_id_prefix, order, siml_string, text in data[:3000]:
            # print(f"{smil_id_prefix}{order}: {text[:100]} : {siml_string}")
            smil_file, smil_id = siml_string.split("#")
            file_index = int(smil_file.split(".")[0].removeprefix("mo"))
            if smil_id_prefix in smil_map[file_index]:
                smil_map[file_index][smil_id_prefix].append((order, text))
            else:
                smil_map[file_index][smil_id_prefix] = [(order, text)]

        for key in sorted(list(smil_map.keys())):
            text_inputs = self.prepare_ssml(smil_map[key])
            for i, (smil_id_prefix, text_input) in enumerate(text_inputs):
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

                print("Debug", file_name)
                print(text_input)
                print(len(text_input))
                print(timepoint_map)
                mark_map = {}
                for tp_map in timepoint_map:
                    mark_name = tp_map["mark_name"]
                    time_seconds = tp_map["time_seconds"]
                    mark_map[mark_name] = (file_name, time_seconds)
                self.audio_sync.sync(smil_id_prefix, smil_file, mark_map)
            # Do update book.opf file for every .smil file
            self.opf_updater.fix_opf(resultFolder.joinpath("book.opf"))