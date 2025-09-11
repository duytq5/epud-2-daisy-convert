from pathlib import Path
from lxml import etree

from typing import List, Dict, Optional

from lxml.etree import ElementTree


class DaisySMILExtract:
    def find_content_xml(self, book_folder: Path) -> Optional[Path]:
        """Find content.xml or similar DTBook file in book folder"""
        possible_names = ['content.xml', 'book.xml', 'dtbook.xml']
        for name in possible_names:
            content_file = book_folder / name
            if content_file.exists():
                return content_file
        return None
    def extract(self, book_folder: Path):
        content_file = self.find_content_xml(book_folder)
        if not content_file:
            print("No content.xml or DTBook file found!")
            return

        # Perform dfs to find all element with smilref
        parser = etree.XMLParser(recover=True)
        tree = etree.parse(str(content_file), parser)
        root = tree.getroot()
        q: List[ElementTree] = [root]
        data_to_tts = []
        while q:
            node = q.pop()
            attributes = node.attrib
            if "smilref" in attributes:
                text = etree.tostring(node, method='text', encoding='unicode').strip()
                data_to_tts.append((attributes["smilref"], text))
            for child in node:
                q.append(child)
        return sorted(data_to_tts)





