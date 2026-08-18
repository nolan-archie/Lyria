### FILE: lyria_bot/core/voice_alerts.py ###
import os
import logging


class VoiceAlerts:
    def __init__(self, model_name="tts_models/en/ljspeech/tacotron2-DDC", output_dir="audio_alerts"):
        """Initializes the text-to-speech engine.

        See TTS documentation for options.

        Args:
            model_name (str): The TTS model to use.
            output_dir (str): Directory to save generated audio files.
        """
        self.model_name = model_name
        self.output_dir = output_dir
        self.tts = None

        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            logging.info(f"Created audio output directory: {self.output_dir}")

        try:
            from TTS.api import TTS
            # Initialize TTS
            # This will download the model on the first run
            self.tts = TTS(self.model_name)
        except Exception as e:
            logging.error(f"Failed to initialize TTS: {e}")
            logging.warning("Coqui TTS not initialized with model: {self.model_name}. Voice alerts will be "
                             "disabled.")

    def generate_alert(self, text, file_name):
        """Generates a .wav file from the given text.

        Args:
            text (str): The text to convert to speech.
            file_name (str): The name of the output file (without extension).
        """
        if not self.tts:
            logging.warning("TTS not available, cannot generate voice alert.")
            return

        try:
            output_path = os.path.join(self.output_dir, f"{file_name}.wav")
            self.tts.tts_to_file(text=text, file_path=output_path)
            logging.info(f"Generated voice alert saved to {output_path}")
            return output_path
        except Exception as e:
            logging.error(f"Failed to generate voice alert: {e}")
            return None


# Example usage:
if __name__ == "__main__":
    alerts = VoiceAlerts()

    # Generate a few example alerts
    alerts.generate_alert(text="Trade executed. Buy EURUSD.", file_name="trade_executed_eurusd_buy")
    alerts.generate_alert(
        text="Volatility Alert. Significant market volatility detected.",
        file_name="volatility_alert"
    )
    alerts.generate_alert(text="Connection to trading server lost.", file_name="connection_lost")
