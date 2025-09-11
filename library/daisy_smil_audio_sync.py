import logging
from pathlib import Path
from lxml import etree
from typing import Dict, Tuple


class DaisySMILAudioSync:
    def __init__(self, log_file: str = "audio_sync.log"):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()  # Also log to console
            ]
        )
        self.logger = logging.getLogger(__name__)

    def _format_time(self, seconds_str: str) -> str:
        try:
            total_seconds = float(seconds_str)
        except (ValueError, TypeError):
            return "0:00:00.000"

        minutes, seconds = divmod(total_seconds, 60)
        hours, minutes = divmod(minutes, 60)

        return f"{int(hours)}:{int(minutes):02d}:{seconds:06.3f}"

    def sync(self, smil_file: Path, sync_data: Dict[str, Tuple[str, str]]):
        """
        Parses a .smil file, injects <audio> elements, and updates the
        dtb:totalElapsedTime metadata based on sync_data.

        Args:
            smil_file: The path to the .smil file to modify.
            sync_data: A dictionary mapping a mark name to a tuple of (audio_file, timestamp).
        """
        if not smil_file.exists():
            print(f"Error: SMIL file not found at {smil_file}")
            return

        parser = etree.XMLParser(remove_blank_text=True, recover=True)
        try:
            tree = etree.parse(str(smil_file), parser)
        except etree.XMLSyntaxError as e:
            print(f"Error parsing {smil_file}: {e}")
            return

        root = tree.getroot()
        ns = {'smil': 'http://www.w3.org/2001/SMIL20/'}

        parsed_chunks = {}
        chunk_ends = {}
        for mark, (audio_file, time_val) in sync_data.items():
            parts = mark.split('-')
            # Check for segment marks like 'start-0-123'
            if len(parts) == 3 and (parts[0] == 'start' or parts[0] == 'end') and parts[2].isdigit():
                chunk_id, index_str = parts[1], parts[2]
                if chunk_id not in parsed_chunks:
                    parsed_chunks[chunk_id] = []
                parsed_chunks[chunk_id].append({
                    'index': int(index_str),
                    'file': audio_file,
                    'time': str(time_val)
                })
            # Check for chunk end marks like 'end-0'
            elif len(parts) == 2 and parts[0] == 'end':
                chunk_id = parts[1]
                chunk_ends[chunk_id] = {'file': audio_file, 'time': str(time_val)}

        # Calculate and update dtb:totalElapsedTime ---
        # The total time is the highest 'end' mark value from the sync data.
        max_time_seconds = 0.0
        if chunk_ends:
            for chunk_info in chunk_ends.values():
                try:
                    time_val = float(chunk_info['time'])
                    if time_val > max_time_seconds:
                        max_time_seconds = time_val
                except ValueError:
                    continue

        total_duration_str = self._format_time(str(max_time_seconds))

        # Find the <head> section and update the metadata
        head = root.find('smil:head', namespaces=ns)
        if head is not None:
            meta_tag = head.find("smil:meta[@name='dtb:totalElapsedTime']", namespaces=ns)
            if meta_tag is not None:
                meta_tag.set('content', total_duration_str)
                print(f"Updated dtb:totalElapsedTime to {total_duration_str}")
            else:
                # If it doesn't exist, create it
                etree.SubElement(head, "meta", name="dtb:totalElapsedTime", content=total_duration_str)
                print(f"Added dtb:totalElapsedTime: {total_duration_str}")

        # Inject audio elements into <par> tags ---
        for chunk_id, segments in parsed_chunks.items():
            sorted_segments = sorted(segments, key=lambda s: s['index'])

            for i, segment in enumerate(sorted_segments):
                target_id = f"sforsmil-{segment['index']}"
                target_element = root.find(f".//smil:par[@id='{target_id}']", namespaces=ns)
                if target_element is None:
                    self.logger.warning(f"Found seq element instead of par, id: {target_id}")
                    target_element = root.find(f".//smil:seq[@id='{target_id}']", namespaces=ns)

                if target_element is None:
                    self.logger.error(f"Warning: Could not find element with id '{target_id}' in {smil_file.name}")
                    continue

                start_time = segment['time']
                end_time = None
                is_last_segment = (i == len(sorted_segments) - 1)

                if not is_last_segment:
                    end_time = sorted_segments[i + 1]['time']
                elif chunk_id in chunk_ends:
                    end_time = chunk_ends[chunk_id]['time']

                if end_time is None:
                    print(f"Warning: No end time found for segment '{target_id}'. Skipping.")
                    continue

                audio_attribs = {
                    "src": segment['file'],
                    "clipBegin": self._format_time(start_time),
                    "clipEnd": self._format_time(end_time),
                }

                # Remove any existing audio element to prevent duplicates
                for old_audio in target_element.findall('smil:audio', namespaces=ns):
                    target_element.remove(old_audio)

                audio_element = etree.Element(f"{{{ns['smil']}}}audio", attrib=audio_attribs)
                target_element.append(audio_element)

        # --- 4. Write the modified file ---
        doctype_str = '<!DOCTYPE smil PUBLIC "-//NISO//DTD dtbsmil 2005-2//EN" "http://www.daisy.org/z3986/2005/dtbsmil-2005-2.dtd">'
        tree.write(
            str(smil_file),
            pretty_print=True,
            xml_declaration=True,
            encoding='utf-8',
            doctype=doctype_str
        )
        print(f"Successfully updated {smil_file.name}")