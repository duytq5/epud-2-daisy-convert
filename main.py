import os
import shutil
import zipfile
from pathlib import Path
from dotenv import  load_dotenv
from library.book_converter import BookConverter
from library.daisy_pipleline_client import DaisyPipelineClient

def main():
    load_dotenv()
    required_path = ("epubs", "result", "books")
    for rp in required_path:
        path = Path(os.getcwd() + f"/{rp}")
        if not path.exists():
            os.makedirs(path)
    daisy_pipeline_client = DaisyPipelineClient()
    epub_folders = Path(os.getcwd() + "/epubs")
    books_folder = Path(os.getcwd() + "/books")
    for epub in epub_folders.glob("**/*.epub"):
        output_file = books_folder/(epub.name.removesuffix(".epub") + ".zip")
        output_folder = books_folder/(epub.name.removesuffix(".epub"))
        if output_folder.exists():
            print(f"Already process, skipping {epub.name}")
            continue
        print(f"Convert {epub.name} to DAISY 3")
        daisy_pipeline_client.convert_epub3_to_daisy3(epub, output_file, epub.name.removesuffix(".epub"))
        with zipfile.ZipFile(output_file, "r") as zip_ref:
            zip_ref.extractall(output_folder)
        shutil.copytree(output_folder/"result", output_folder, dirs_exist_ok=True)
        shutil.rmtree(output_folder/"result")

    book_folders = [d for d in books_folder.iterdir() if d.is_dir()]
    book_converter = BookConverter()
    for book_folder in sorted(book_folders):
        print(f"Perform TTS {book_folder.name}")
        book_converter.process(book_folder=book_folder)


if __name__ == "__main__":
    main()