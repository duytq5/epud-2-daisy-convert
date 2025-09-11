import re
from pathlib import Path
from lxml import etree
from typing import Dict


class DaisyOPFUpdater:
    def _time_to_seconds(self, time_str: str) -> float:
        """Converts an H:MM:SS.mmm time string to total seconds."""
        try:
            parts = time_str.split(':')
            h = int(parts[0])
            m = int(parts[1])
            s = float(parts[2])
            return (h * 3600) + (m * 60) + s
        except (ValueError, IndexError):
            return 0.0

    def _seconds_to_time(self, seconds: float) -> str:
        """Converts total seconds to an H:MM:SS.mmm time string."""
        if seconds < 0:
            seconds = 0
        minutes, sec = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        return f"{int(hours)}:{int(minutes):02d}:{sec:06.3f}"

    def _calculate_total_time(self, book_folder: Path, smil_ns: Dict) -> str:
        """Scans all SMIL files to calculate the book's total duration."""
        file_durations = {}
        for smil_file in sorted(book_folder.glob("*.smil")):
            try:
                tree = etree.parse(str(smil_file))
                for audio in tree.findall('.//smil:audio', namespaces=smil_ns):
                    src = audio.get('src')
                    clip_end_str = audio.get('clipEnd')
                    if src and clip_end_str:
                        clip_end_sec = self._time_to_seconds(clip_end_str)
                        # Store the latest timestamp found for each audio file
                        if src not in file_durations or clip_end_sec > file_durations[src]:
                            file_durations[src] = clip_end_sec
            except Exception:
                continue  # Ignore broken or empty SMIL files

        total_duration_sec = sum(file_durations.values())
        return self._seconds_to_time(total_duration_sec)

    def fix_opf(self, opf_file: Path):
        """Reads, corrects, and overwrites the given .opf file."""
        book_folder = opf_file.parent
        print(f"--- Update OPF file: {opf_file.name} ---")

        parser = etree.XMLParser(recover=True, remove_blank_text=True)
        tree = etree.parse(str(opf_file), parser)
        root = tree.getroot()
        oeb_ns = {'oeb': 'http://openebook.org/namespaces/oeb-package/1.0/'}

        x_metadata = root.find('oeb:metadata/oeb:x-metadata', namespaces=oeb_ns)
        if x_metadata is not None:
            for meta in x_metadata.findall('oeb:meta', namespaces=oeb_ns):
                name = meta.get('name')
                if name == 'dtb:multimediaType':
                    meta.set('content', 'audioFullText')
                    print("Updated multimediaType to 'audioFullText'")
                elif name == 'dtb:multimediaContent':
                    if 'audio' not in meta.get('content', ''):
                        meta.set('content', 'audio, text, image')
                        print("Updated multimediaContent to include 'audio'")
                elif name == 'dtb:totalTime':
                    smil_ns = {'smil': 'http://www.w3.org/2001/SMIL20/'}
                    total_time = self._calculate_total_time(book_folder, smil_ns)
                    meta.set('content', total_time)
                    print(f"Calculated and set totalTime to '{total_time}'")

        manifest = root.find('oeb:manifest', namespaces=oeb_ns)
        if manifest is not None:
            existing_files = {item.get('href').split('/')[-1] for item in manifest}

            all_book_files = []
            for ext in ["*.mp3", "*.smil", "*.jpg", "*.png", "*.svg", "*.ttf", "*.css"]:
                all_book_files.extend(list(book_folder.glob(ext)))

            media_type_map = {
                ".smil": "application/smil", ".mp3": "audio/mpeg",
                ".jpg": "image/jpeg", ".png": "image/png", ".svg": "image/svg+xml",
                ".ttf": "application/x-font-ttf", ".css": "text/css"
            }

            for file_path in all_book_files:
                if file_path.name not in existing_files:
                    # Generate a unique ID based on the filename
                    new_id = f"gen-{file_path.stem.replace('.', '_')}"
                    media_type = media_type_map.get(file_path.suffix, "application/octet-stream")
                    etree.SubElement(manifest, "item", id=new_id, href=file_path.name,
                                     attrib={'media-type': media_type})
                    print(f"Added missing file to manifest: {file_path.name}")

        spine = root.find('oeb:spine', namespaces=oeb_ns)
        if spine is not None:
            manifest_items = {item.get('href'): item.get('id') for item in manifest}

            # Clear existing spine elements
            for itemref in spine.findall('oeb:itemref', namespaces=oeb_ns):
                spine.remove(itemref)

            # Find all SMIL files and sort them naturally (so mo2.smil comes before mo10.smil)
            smil_files = sorted(book_folder.glob("mo*.smil"), key=lambda p: int(re.search(r'(\d+)', p.name).group()))

            for smil_file in smil_files:
                if smil_file.name in manifest_items:
                    etree.SubElement(spine, "itemref", idref=manifest_items[smil_file.name])
            print("Rebuilt spine with all SMIL files in correct order.")

        doctype_str = '<!DOCTYPE package PUBLIC "+//ISBN 0-9673008-1-9//DTD OEB 1.2 Package//EN" "http://openebook.org/dtds/oeb-1.2/oebpkg12.dtd">'
        tree.write(
            str(opf_file),
            pretty_print=True,
            xml_declaration=True,
            encoding='UTF-8',
            doctype=doctype_str
        )
        print(f"\nSuccessfully fixed and updated {opf_file.name}")