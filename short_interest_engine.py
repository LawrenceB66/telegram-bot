# IAL — SHORT INTEREST ENGINE
# Version 1.0 — API Validation
# December 2, 2026

import os
import json
from urllib.request import Request, urlopen
from urllib.parse import urlencode

API_URL = "https://api.api-ninjas.com/v1/shortinterest"


# DATA ACQUISITION

def fetch_short_interest(ticker):

    api_key = os.getenv("API_NINJAS_API_KEY")

    if not api_key:
        raise RuntimeError("API Ninjas API key missing")

    ticker = ticker.strip().upper()

    url = f"{API_URL}?{urlencode({'ticker': ticker})}"

    request = Request(
        url,
        headers={"X-Api-Key": api_key}
    )

    with urlopen(request, timeout=15) as response:
        data = json.loads(response.read().decode("utf-8"))

    if not isinstance(data, dict):
        raise ValueError("Unexpected API response")

    if data.get("ticker") != ticker:
        raise ValueError("Ticker validation failed")

    result = {
        "ticker": ticker,
        "settlement_date": data["settlement_date"],
        "shares_short": int(data["shares_short"]),
        "previous_shares_short": int(
            data["previous_shares_short"]
        ),
        "change_percent": float(data["change_percent"]),
        "short_percent_outstanding": float(
            data["short_percent_outstanding"]
        ),
        "days_to_cover": float(data["days_to_cover"]),
        "next_publication_date": data.get(
            "next_publication_date"
        )
    }

    return result


# INDEPENDENT VALIDATION

if __name__ == "__main__":

    try:
        result = fetch_short_interest("GME")

        print("SHORT INTEREST ENGINE | API SUCCESS")
        print(json.dumps(result, indent=4))

    except Exception as error:
        print(f"SHORT INTEREST ENGINE | ERROR | {error}")
