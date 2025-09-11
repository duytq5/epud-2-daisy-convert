import os
import time
import zipfile
import tempfile
import requests
from pathlib import Path
from typing import Optional, Dict, Any
from xml.etree import ElementTree as ET


class DaisyPipelineClient:
    def __init__(self, base_url: str = "http://localhost:8181"):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()

    def check_service_status(self) -> bool:
        try:
            response = self.session.get(f"{self.base_url}/ws/alive", timeout=10)
            return response.status_code == 200
        except requests.RequestException:
            return False

    def get_scripts(self) -> Optional[Dict[str, Any]]:
        try:
            response = self.session.get(f"{self.base_url}/ws/scripts")
            response.raise_for_status()
            root = ET.fromstring(response.content)
            scripts = {}

            for script in root.findall('.//{http://www.daisy.org/ns/pipeline/data}script'):
                script_id = script.get('id')
                script_href = script.get('href')
                if script_id and script_href:
                    scripts[script_id] = script_href

            return scripts
        except requests.RequestException as e:
            print(f"Error getting scripts: {e}")
            return None

    def get_script_info(self, script_id: str) -> Optional[Dict[str, Any]]:
        try:
            response = self.session.get(f"{self.base_url}/ws/scripts/{script_id}")
            response.raise_for_status()
            root = ET.fromstring(response.content)
            return {"xml": root, "raw": response.content}
        except requests.RequestException as e:
            print(f"Error getting script info for {script_id}: {e}")
            return None

    def create_epub3_to_daisy3_job(self, epub_path: Path, output_name: str = None) -> Optional[str]:
        if not os.path.exists(epub_path):
            print(f"Error: EPUB file not found: {epub_path}")
            return None

        # Create job request XML
        job_request = self._create_epub3_to_daisy3_request(epub_path, output_name)

        try:
            # Create multipart request with the EPUB file and job request
            with open(epub_path, 'rb') as epub_file:
                # Create a temporary zip file containing the EPUB
                with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as temp_zip:
                    with zipfile.ZipFile(temp_zip.name, 'w') as zipf:
                        zipf.writestr(os.path.basename(epub_path), epub_file.read())

                    # Prepare multipart request
                    files = {
                        'job-data': ('data.zip', open(temp_zip.name, 'rb'), 'application/zip'),
                        'job-request': ('request.xml', job_request, 'application/xml')
                    }

                    response = self.session.post(f"{self.base_url}/ws/jobs", files=files)

                    # Clean up
                    files['job-data'][1].close()
                    os.unlink(temp_zip.name)

                    response.raise_for_status()

                    # Parse response to get job ID
                    root = ET.fromstring(response.content)
                    job_id = root.get('id')

                    if job_id:
                        print(f"Job created successfully with ID: {job_id}")
                        return job_id
                    else:
                        print("Error: No job ID returned")
                        return None

        except requests.RequestException as e:
            print(f"Error creating job: {e}")
            if hasattr(e.response, 'content'):
                print(f"Response content: {e.response.content.decode('utf-8', errors='ignore')}")
            return None

    def _create_epub3_to_daisy3_request(self, epub_path: str, output_name: str = None) -> str:
        if output_name is None:
            output_name = Path(epub_path).stem + "_daisy3"

        job_request_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<jobRequest xmlns="http://www.daisy.org/ns/pipeline/data">
    <script href="{self.base_url}/ws/scripts/epub3-to-daisy3"/>
    <input name="source">
        <item value="./{os.path.basename(epub_path)}"/>
    </input>
    <option name="output-name">{output_name}</option>
</jobRequest>'''

        return job_request_xml

    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        try:
            response = self.session.get(f"{self.base_url}/ws/jobs/{job_id}")
            response.raise_for_status()

            root = ET.fromstring(response.content)
            job_info = {
                'id': root.get('id'),
                'href': root.get('href'),
                'status': root.get('status'),
                'messages': []
            }

            for message in root.findall('.//{http://www.daisy.org/ns/pipeline/data}message'):
                msg_info = {
                    'level': message.get('level'),
                    'sequence': message.get('sequence'),
                    'content': message.text
                }
                job_info['messages'].append(msg_info)

            return job_info

        except requests.RequestException as e:
            print(f"Error getting job status for {job_id}: {e}")
            return None

    def wait_for_job_completion(self, job_id: str, check_interval: int = 5, timeout: int = 1800) -> bool:
        start_time = time.time()

        while time.time() - start_time < timeout:
            status_info = self.get_job_status(job_id)

            if not status_info:
                print(f"Error: Could not get status for job {job_id}")
                return False

            status = status_info.get('status')
            print(f"Job {job_id} status: {status}")

            for message in status_info.get('messages', []):
                if message.get('level') in ['ERROR', 'WARN']:
                    print(f"  {message['level']}: {message['content']}")

            if status == 'SUCCESS':
                print(f"Job {job_id} completed successfully!")
                return True
            elif status in ['FAIL', 'ERROR']:
                print(f"Job {job_id} failed with status: {status}")
                for message in status_info.get('messages', []):
                    if message.get('level') == 'ERROR':
                        print(f"  ERROR: {message['content']}")
                return False

            time.sleep(check_interval)

        print(f"Timeout waiting for job {job_id} to complete")
        return False

    def download_job_results(self, job_id: str, output_path: Path) -> bool:
        try:
            response = self.session.get(f"{self.base_url}/ws/jobs/{job_id}/result")
            response.raise_for_status()
            os.makedirs(os.path.dirname(output_path), exist_ok=True)

            with open(output_path, 'wb') as f:
                f.write(response.content)

            print(f"Results downloaded to: {output_path}")
            return True

        except requests.RequestException as e:
            print(f"Error downloading results for job {job_id}: {e}")
            return False

    def convert_epub3_to_daisy3(self, epub_path: Path, output_path: Path,
                                output_name: str = None, timeout: int = 1800) -> bool:
        print(f"Starting EPUB3 to DAISY3 conversion...")
        print(f"Input: {epub_path}")
        print(f"Output: {output_path}")

        # Check if service is running
        if not self.check_service_status():
            print("Error: DAISY Pipeline service is not running")
            return False

        # Create conversion job
        job_id = self.create_epub3_to_daisy3_job(epub_path, output_name)
        if not job_id:
            return False

        # Wait for job completion
        if not self.wait_for_job_completion(job_id, timeout=timeout):
            return False

        # Download results
        if not self.download_job_results(job_id, output_path):
            return False

        print("Conversion completed successfully!")
        return True
