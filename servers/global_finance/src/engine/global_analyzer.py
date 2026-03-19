from openai import OpenAI
import yaml
from pathlib import Path
import os
import json
import sys


def _log(message: str) -> None:
    print(message, file=sys.stderr)

class GlobalAnalyzer:
    def __init__(self, config_path: str = None):
        if config_path is None:
            # Default to config.yaml in pack root
            config_path = str(Path(__file__).parent.parent.parent / 'config.yaml')
        
        self.config = self._load_config(config_path)
        self._setup_client()
        
    def _load_config(self, config_path: str) -> dict:
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            _log(f"Error loading config: {e}")
            return {}
            
    def _setup_client(self):
        """Initialize DeepSeek API client via OpenAI SDK."""
        api_key = self.config.get('deepseek', {}).get('api_key') or os.environ.get('DEEPSEEK_API_KEY')
        if not api_key:
            self.client = None
            return

        try:
            self.client = OpenAI(
                api_key=api_key,
                base_url="https://api.deepseek.com"
            )
            self.model_name = self.config.get('deepseek', {}).get('model_name', 'deepseek-chat')
        except Exception as e:
            _log(f"Error checking OpenAI client: {e}")
            self.client = None

    def analyze_news(self, title: str) -> dict:
        """
        Analyze news title using DeepSeek.
        """
        if not self.client:
            return {'sentiment': 0, 'impact': 0, 'summary_kr': "API Key Missing"}

        prompt = f"""
        Analyze the following financial news title for US market context.
        Title: "{title}"
        
        Tasks:
        1. Sentiment Score: -100 (Negative) to 100 (Positive).
        2. Impact Score: 0 (No Impact) to 100 (High Impact).
        3. Translate/Summarize: Summarize the core meaning in ONE Korean sentence (honorific informal style, e.g. ~해요).

        Output strictly in JSON format (no markdown):
        {{
            "sentiment": <number>,
            "impact": <number>,
            "summary_kr": "<string>"
        }}
        """
        
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": "You are a financial analyst. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                stream=False
            )
            
            text = response.choices[0].message.content.strip()
            
            # Cleaning markdown code blocks if present
            if text.startswith("```"):
                lines = text.split('\n')
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines[-1].startswith("```"):
                    lines = lines[:-1]
                text = "\n".join(lines).strip()
            
            result = json.loads(text)
            return result
        except Exception as e:
            _log(f"Error analyzing '{title}': {e}")
            return {'sentiment': 0, 'impact': 0, 'summary_kr': "Error"}

if __name__ == "__main__":
    analyzer = GlobalAnalyzer()
    print(analyzer.analyze_news("Apple stock hits record high after AI announcement"))
