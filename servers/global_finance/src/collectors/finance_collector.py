import yfinance as yf
import pandas as pd
import yaml
from pathlib import Path
from typing import Dict, List, Optional
import sys


def _log(message: str) -> None:
    print(message, file=sys.stderr)

class FinanceCollector:
    def __init__(self, config_path: str = None):
        """
        Initialize the Finance Collector with configuration.
        """
        if config_path is None:
            config_path = str(Path(__file__).parent.parent.parent / 'config.yaml')
        
        self.config = self._load_config(config_path)
        self.tickers = self.config.get('finance_api', {}).get('tickers', ["^GSPC", "^IXIC"])
        
    def _load_config(self, config_path: str) -> dict:
        """Load configuration from YAML file."""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            _log(f"Error loading config: {e}")
            return {}

    def get_market_data(self) -> pd.DataFrame:
        """
        Get current market data for configured tickers.
        """
        data = []
        for ticker_symbol in self.tickers:
            try:
                ticker = yf.Ticker(ticker_symbol)
                info = ticker.info
                # Some tickers might not return 'regularMarketPrice', need fallback
                price = info.get('currentPrice') or info.get('regularMarketPrice') or info.get('previousClose')
                
                # Fetch recent history for today's change if needed, but info usually has it
                # For indices like ^GSPC, info might differ.
                
                data.append({
                    'ticker': ticker_symbol,
                    'name': info.get('shortName', ticker_symbol),
                    'price': price,
                    'currency': info.get('currency', 'USD')
                })
            except Exception as e:
                _log(f"Error fetching data for {ticker_symbol}: {e}")
                
        return pd.DataFrame(data)

    def get_news_dataframe(self, limit: int = None) -> pd.DataFrame:
        """
        collect news for all tickers and return a dataframe.
        """
        if limit is None:
            limit = self.config.get('app', {}).get('max_news_results', 10)
            
        all_news = []
        seen_links = set()
        
        for ticker_symbol in self.tickers:
            try:
                ticker = yf.Ticker(ticker_symbol)
                news_items = ticker.news
                
                for item in news_items:
                    # yfinance news format can vary (top-level vs nested in 'content')
                    content = item.get('content', item)
                    
                    link = content.get('canonicalUrl', {}).get('url') or content.get('link') or item.get('link')
                    title = content.get('title') or item.get('title')
                    
                    if not title or not link:
                        continue

                    if link in seen_links:
                        continue
                    seen_links.add(link)
                    
                    # Handle publication date
                    pub_date = content.get('pubDate') or content.get('providerPublishTime') or item.get('providerPublishTime')
                    if isinstance(pub_date, str):
                        try:
                            pub_date = pd.to_datetime(pub_date, utc=True)
                        except:
                            pub_date = pd.Timestamp.now(tz='UTC')
                    elif isinstance(pub_date, (int, float)):
                        pub_date = pd.to_datetime(pub_date, unit='s', utc=True)
                    else:
                        pub_date = pd.Timestamp.now(tz='UTC')
                    
                    all_news.append({
                        'ticker': ticker_symbol,
                        'title': title,
                        'publisher': content.get('provider', {}).get('displayName') or item.get('publisher'),
                        'link': link,
                        'pubDate': pub_date,
                        'type': content.get('contentType') or item.get('type')
                    })
            except Exception as e:
                _log(f"Error fetching news for {ticker_symbol}: {e}")
        
        df = pd.DataFrame(all_news)
        
        if not df.empty:
            # Sort by date
            df = df.sort_values(by='pubDate', ascending=False)
            
            # Limit results
            if limit:
                df = df.head(limit)
                
        return df

    def get_ticker_price(self, ticker_symbol: str) -> dict:
        """
        Get real-time price for a specific ticker.
        """
        try:
            ticker = yf.Ticker(ticker_symbol)
            info = ticker.info
            # Try multiple fields for price
            price = info.get('currentPrice') or info.get('regularMarketPrice') or info.get('previousClose')
            
            return {
                'ticker': ticker_symbol,
                'price': price,
                'currency': info.get('currency', 'USD'),
                'change_percent': info.get('regularMarketChangePercent', 0),
                'name': info.get('shortName', ticker_symbol)
            }
        except Exception as e:
            _log(f"Error fetching price for {ticker_symbol}: {e}")
            return {}

    def get_ticker_news(self, ticker_symbol: str, limit: int = 5) -> List[dict]:
        """
        Get news for a specific ticker.
        """
        news_list = []
        try:
            ticker = yf.Ticker(ticker_symbol)
            news_items = ticker.news
            
            for item in news_items:
                content = item.get('content', item)
                link = content.get('canonicalUrl', {}).get('url') or content.get('link') or item.get('link')
                title = content.get('title') or item.get('title')
                
                if not title or not link:
                    continue
                    
                # Date parsing
                pub_date = content.get('pubDate') or content.get('providerPublishTime') or item.get('providerPublishTime')
                if isinstance(pub_date, (int, float)):
                    pub_date = pd.to_datetime(pub_date, unit='s', utc=True)
                else:
                    pub_date = pd.to_datetime(pub_date, utc=True) if pub_date else pd.Timestamp.now(tz='UTC')

                news_list.append({
                    'title': title,
                    'link': link,
                    'publisher': content.get('provider', {}).get('displayName') or item.get('publisher'),
                    'pubDate': pub_date
                })
                
                if len(news_list) >= limit:
                    break
                    
            return news_list
        except Exception as e:
            _log(f"Error fetching news for {ticker_symbol}: {e}")
            return []

if __name__ == "__main__":
    # Test
    collector = FinanceCollector()
    print("Fetching Market Data...")
    print(collector.get_market_data())
    print("\nFetching News...")
    print(collector.get_news_dataframe(limit=5))
