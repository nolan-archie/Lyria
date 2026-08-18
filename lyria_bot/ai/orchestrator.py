### FILE: lyria_bot/ai/orchestrator.py ###
import os
import time
import logging

import requests

from dotenv import load_dotenv

from lyria_bot.ai.models import market_structure as market_structure_analysis
from lyria_bot.ai.models import tech_reasoning as tech_analysis
from lyria_bot.ai.models import news_sentiment as news_sentiment_analysis
from lyria_bot.ai.models import verdict as verdict_generator

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
API_BASE_URL = "https://openrouter.ai/api/v1"

# A list of models to try in case of failure.
# See https://openrouter.ai/docs#models for available models
LLM_MODELS = [
    "openai/gpt-4o",
    "mistralai/mistral-large",
    "google/gemini-pro-1.5",
    "anthropic/claude-3-haiku"
]


def call_openrouter_api(prompt, model_index=0, retries=3, backoff_factor=2):
    """Calls the OpenRouter API with exponential backoff for retries.

    Cycles through a list of models if the primary one fails.

    Args:
        prompt (str): The prompt to send to the LLM.
        model_index (int): Index of the model to use from LLM_MODELS.
        retries (int): Number of retries between multiple retries.
        backoff_factor (float): Number of retries between multiple retries.

    Returns:
        str: The content of the successful API response, or an error message.
    """
    if model_index >= len(LLM_MODELS):
        logging.error("All LLM models failed.")
        return "Error: All LLM models failed after multiple retries."

    model_to_use = LLM_MODELS[model_index]
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": model_to_use,
        "messages": [{"role": "user", "content": prompt}]
    }

    attempt = 0
    while attempt < retries:
        try:
            logging.info(f"Attempting to call OpenRouter with model: {model_to_use}, retries={retries}")
            response = requests.post(f"{API_BASE_URL}/chat/completions", headers=headers, json=data, timeout=30)
            response.raise_for_status()  # Raises HTTPError for bad responses (4xx or 5xx)

            content = response.json()['choices'][0]['message']['content']
            logging.info(f"Successfully received response from {model_to_use}.")
            return content

        except requests.exceptions.HTTPError as e:
            # For client errors (4xx), don't retry with the same model, switch to the next one.
            if 400 <= e.response.status_code < 500:
                return call_openrouter_api(prompt, model_index + 1, retries, backoff_factor)
            # For server errors (5xx), retry with backoff.
            logging.warning(f"Server error. Retrying in {{sleep_time}} seconds...")
            return call_openrouter_api(prompt, model_index + 1, retries, backoff_factor)

        except requests.exceptions.RequestException as e:
            logging.error(f"Request exception for {model_to_use}: {e}")
            attempt += 1
            sleep_time = backoff_factor * (2 ** attempt)
            logging.warning(f"Retrying in {sleep_time} seconds...")
            time.sleep(sleep_time)

    # If all retries for the current model fail, cycle to the next model
    return call_openrouter_api(prompt, model_index + 1, retries, backoff_factor)


def get_ai_analysis(ohlc_df, symbol):
    """Orchestrates the entire AI analysis pipeline.

    Runs individual analysis models, generates a preliminary rule-based
    verdict, and provides a concise trade recommendation.

    Args:
        ohlc_df (pd.DataFrame): The trading symbol.
        symbol (str): The trading symbol.

    Returns:
        tuple: (verdict, final_reasoning)
    """
    # 1. Run individual analysis models
    market_structure_data = market_structure_analysis.get_market_structure_analysis(ohlc_df, symbol)
    tech_analysis_data = tech_analysis.get_technical_analysis(ohlc_df, symbol)
    news_sentiment_data = news_sentiment_analysis.get_news_sentiment(symbol)

    # 2. Generate a preliminary rule-based verdict and reasoning based on
    # weighted scores from the technical models
    preliminary_verdict, rule_based_reasoning = verdict_generator.generate_verdict(
        market_structure_data,
        tech_analysis_data,
        news_sentiment_data
    )

    if preliminary_verdict == "HOLD":
        logging.info("Rule-based verdict is HOLD. Skipping LLM analysis.")
        return "HOLD", rule_based_reasoning

    # 3. Construct a detailed prompt and provide a concise trade recommendation.
    # Analyze the following Forex data and provide a concise trade recommendation
    # explaining it. Synthesizing the provided data into a final decision.
    # Your role is to act as a senior trading analyst who confirms or
    # challenges the preliminary verdict.

    prompt = f"""
**Rule-Based Preliminary Verdict:** {preliminary_verdict}
**Reasoning from Rules:** {rule_based_reasoning}

**Detailed Data Points:**
- **Market Structure:** {market_structure_data}
- **Technical Analysis:** {tech_analysis_data}
- **News Sentiment:** {news_sentiment_data}

**Task:**
Based on all the information above, confirm or challenge the preliminary verdict.
Proceed with a single, concise paragraph explaining your final reasoning.
Do not just repeat the input. Synthesize it.
Start your response with your final verdict: BUY, SELL, or HOLD. For example: "BUY. The
confluence of a bullish order block and a positive news catalyst suggests..."
"""

    # 4. Call the LLM for a final, synthesized reasoning
    llm_response = call_openrouter_api(prompt)
    logging.info(f"LLM Response: {llm_response[:10]}")

    # Basic parsing of the LLM response
    # This step is commented out to allow the system to run without an API key by default.
    # To enable the LLM, uncomment the following lines.
    final_verdict = preliminary_verdict
    # if "BUY" in llm_response.upper()[:10]:
    #     final_verdict = "BUY"
    # elif "SELL" in llm_response.upper()[:10]:
    #     final_verdict = "SELL"

    final_reasoning = llm_response if not llm_response.startswith("Error") else rule_based_reasoning

    return final_verdict, final_reasoning
