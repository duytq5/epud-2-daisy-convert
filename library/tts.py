import os
import logging
from typing import Optional, Dict, List
from google.cloud import texttospeech_v1beta1
from google.cloud.texttospeech_v1beta1 import AudioEncoding


class SimpleTTS:
    def __init__(self, log_file: str = "tts_operations.log"):
        """
        Initialize TTS client with credentials from environment

        Args:
            log_file: Path to log file for operation tracking
        """
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()  # Also log to console
            ]
        )
        self.logger = logging.getLogger(__name__)

        # Initialize Google Cloud TTS client (v1beta1 for timepoints)
        # Expects GOOGLE_APPLICATION_CREDENTIALS env var to be set
        self.client = texttospeech_v1beta1.TextToSpeechClient()

        self.logger.info("TTS Client initialized (v1beta1 with timepoints support)")

    def tts(self,
            text_id: str,
            text: str,
            voice_name: str = "vi-VN-Standard-A",
            language_code: str = "vi-VN",
            audio_encoding: AudioEncoding = AudioEncoding.MP3,
            speaking_rate: float = 1.0,
            enable_time_pointing: bool = True,
            output_file: Optional[str] = None) -> Dict:
        """
        Convert text to speech using Google Cloud TTS direct synthesis

        Args:
            text_id: Unique identifier for this text
            text: Text content to convert
            voice_name: Voice to use for synthesis
            language_code: Language code for the voice
            audio_encoding: Audio format (MP3, LINEAR16, etc.)
            speaking_rate: Speech rate (0.25 to 4.0)
            enable_time_pointing: Whether to include word-level timing information
            output_file: Optional local file path to save audio

        Returns:
            Dictionary containing:
            - 'audio_content': Raw audio bytes
            - 'audio_file': Local file path (if output_file provided)
            - 'timepoints': List of word-level timing information (if enabled)

        Raises:
            Exception: If TTS operation fails
        """
        self.logger.info(f"Starting TTS for text_id: {text_id}")
        self.logger.info(f"Text length: {len(text)} characters")
        self.logger.info(f"Voice: {voice_name}")
        self.logger.info(f"Timepoints enabled: {enable_time_pointing}")

        try:
            # Prepare the synthesis request
            synthesis_input = texttospeech_v1beta1.SynthesisInput(text=text)

            voice = texttospeech_v1beta1.VoiceSelectionParams(
                language_code=language_code,
                name=voice_name
            )

            audio_config = texttospeech_v1beta1.AudioConfig(
                audio_encoding=audio_encoding,
                speaking_rate=speaking_rate
            )

            # Create request with timepoint options if enabled
            if enable_time_pointing:
                request = texttospeech_v1beta1.SynthesizeSpeechRequest(
                    input=synthesis_input,
                    voice=voice,
                    audio_config=audio_config,
                    enable_time_pointing=[
                        texttospeech_v1beta1.SynthesizeSpeechRequest.TimepointType.SSML_MARK
                    ]
                )
            else:
                request = texttospeech_v1beta1.SynthesizeSpeechRequest(
                    input=synthesis_input,
                    voice=voice,
                    audio_config=audio_config
                )

            # Perform the synthesis
            self.logger.info(f"Calling synthesize_speech for text_id: {text_id}")
            response = self.client.synthesize_speech(request=request)
            self.logger.info(f"TTS synthesis completed for text_id: {text_id}")

            # Prepare result
            result = {
                'audio_content': response.audio_content,
                'timepoints': []
            }

            # Save to file if requested
            if output_file:
                os.makedirs(os.path.dirname(output_file), exist_ok=True) if os.path.dirname(output_file) else None
                with open(output_file, 'wb') as f:
                    f.write(response.audio_content)
                result['audio_file'] = output_file
                self.logger.info(f"Audio saved to: {output_file}")

            # Extract timepoints if available
            if enable_time_pointing and hasattr(response, 'timepoints') and response.timepoints:
                timepoints = []
                for timepoint in response.timepoints:
                    timepoints.append({
                        'mark_name': timepoint.mark_name,
                        'time_seconds': timepoint.time_seconds
                    })
                result['timepoints'] = timepoints
                self.logger.info(f"Retrieved {len(timepoints)} timepoints for text_id: {text_id}")
            else:
                self.logger.info(f"No timepoints available for text_id: {text_id}")

            return result

        except Exception as e:
            self.logger.error(f"TTS failed for text_id: {text_id} - {str(e)}")
            raise

    def tts_with_marks(self,
                       text_id: str,
                       ssml_text: str,
                       voice_name: str = "vi-VN-Standard-A",
                       language_code: str = "vi-VN",
                       audio_encoding: AudioEncoding = AudioEncoding.MP3,
                       speaking_rate: float = 1.0,
                       output_file: Optional[str] = None
                       ) -> Dict:
        """
        Convert SSML text with marks to speech for precise timepoint tracking

        Args:
            text_id: Unique identifier for this text
            ssml_text: SSML text content with <mark> tags
            voice_name: Voice to use for synthesis
            language_code: Language code for the voice
            audio_encoding: Audio format (MP3, LINEAR16, etc.)
            speaking_rate: Speech rate (0.25 to 4.0)
            output_file: Optional local file path to save audio

        Returns:
            Dictionary containing audio content and timepoints for marks

        Example SSML:
            <speak>
            <mark name="start"/>Hello world<mark name="middle"/>
            This is a test<mark name="end"/>
            </speak>
        """
        self.logger.info(f"Starting SSML TTS for text_id: {text_id}")
        self.logger.info(f"SSML length: {len(ssml_text)} characters")

        try:
            # Prepare the synthesis request with SSML
            synthesis_input = texttospeech_v1beta1.SynthesisInput(ssml=ssml_text)

            voice = texttospeech_v1beta1.VoiceSelectionParams(
                language_code=language_code,
                name=voice_name
            )

            audio_config = texttospeech_v1beta1.AudioConfig(
                audio_encoding=audio_encoding,
                speaking_rate=speaking_rate
            )

            # Create request with timepoint tracking for SSML marks
            request = texttospeech_v1beta1.SynthesizeSpeechRequest(
                input=synthesis_input,
                voice=voice,
                audio_config=audio_config,
                enable_time_pointing=[
                    texttospeech_v1beta1.SynthesizeSpeechRequest.TimepointType.SSML_MARK
                ]
            )

            # Perform the synthesis
            response = self.client.synthesize_speech(request=request)
            self.logger.info(f"SSML TTS synthesis completed for text_id: {text_id}")

            # Prepare result
            result = {
                'audio_content': response.audio_content,
                'timepoints': []
            }

            # Save to file if requested
            if output_file:
                os.makedirs(os.path.dirname(output_file), exist_ok=True) if os.path.dirname(output_file) else None
                with open(output_file, 'wb') as f:
                    f.write(response.audio_content)
                result['audio_file'] = output_file
                self.logger.info(f"Audio saved to: {output_file}")

            # Extract timepoints for SSML marks
            if hasattr(response, 'timepoints') and response.timepoints:
                timepoints = []
                for timepoint in response.timepoints:
                    timepoints.append({
                        'mark_name': timepoint.mark_name,
                        'time_seconds': timepoint.time_seconds
                    })
                result['timepoints'] = timepoints
                self.logger.info(f"Retrieved {len(timepoints)} SSML mark timepoints for text_id: {text_id}")
            else:
                self.logger.info(f"No timepoints available for text_id: {text_id}")

            return result

        except Exception as e:
            self.logger.error(f"SSML TTS failed for text_id: {text_id} - {str(e)}")
            raise