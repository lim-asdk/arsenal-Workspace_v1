import sys
import os
from pathlib import Path
from mcp.server.fastmcp import FastMCP
import pandas as pd

# Setup paths
current_dir = Path(__file__).parent
src_dir = current_dir / "src"
sys.path.append(str(src_dir))

# Imports
try:
    from collectors.finance_collector import FinanceCollector
    from engine.global_analyzer import GlobalAnalyzer
    from database.db_manager import DBManager
except ImportError:
    # Fallback if running from root or different context
    sys.path.append(str(current_dir))
    from src.collectors.finance_collector import FinanceCollector
    from src.engine.global_analyzer import GlobalAnalyzer
    from src.database.db_manager import DBManager

# Initialize Server
mcp = FastMCP("GlobalFinanceServer")

# Initialize Components
try:
    collector = FinanceCollector()
    analyzer = GlobalAnalyzer()
    db_manager = DBManager()
except Exception as e:
    print(f"Error initializing components: {e}", file=sys.stderr)

@mcp.tool()
def analyze_us_stock(ticker: str) -> str:
    """
    특정 미국 종목의 실시간 시세와 AI 뉴스 분석 결과를 종합 보고합니다.
    Args:
        ticker: 종목 코드 (예: AAPL, NVDA, TSLA)
    """
    try:
        # 1. Get Price
        price_data = collector.get_ticker_price(ticker)
        if not price_data:
            return f"❌ '{ticker}'에 대한 데이터를 가져올 수 없습니다. 티커를 확인해주세요."
        
        # 2. Get News
        news_list = collector.get_ticker_news(ticker, limit=3)
        
        # 3. Build Report
        currency = price_data.get('currency', 'USD')
        price = price_data.get('price', 'N/A')
        change = price_data.get('change_percent', 0)
        
        report = [f"📊 **{price_data.get('name', ticker)} ({ticker}) 분석 보고서**"]
        report.append(f"현재가: {price} {currency} (변동폭: {change:.2f}%)")
        report.append("-" * 40)
        
        if not news_list:
            report.append("최근 뉴스가 없습니다.")
        else:
            for news in news_list:
                # Analyze news content on the fly
                analysis = analyzer.analyze_news(news['title'])
                sentiment = analysis.get('sentiment', 0)
                impact = analysis.get('impact', 0)
                summary = analysis.get('summary_kr', '요약 없음')
                
                # Check sentiment icon
                s_icon = "😐"
                if sentiment > 20: s_icon = "🟢"
                elif sentiment < -20: s_icon = "🔴"
                
                # Check impact icon
                i_icon = "⚡" if impact >= 70 else "generic"

                report.append(f"📰 **{news['title']}**")
                report.append(f"   {s_icon} 감성: {sentiment} | ⚡ 파급력: {impact}")
                report.append(f"   🤖 AI 요약: {summary}")
                report.append("")
                
        return "\n".join(report)
        
    except Exception as e:
        return f"분석 중 오류 발생: {str(e)}"

@mcp.tool()
def get_global_top_news() -> str:
    """
    현재 본체 DB에 저장된 분석 결과 중 파급력(Impact)이 가장 높은 글로벌 뉴스를 조회합니다.
    """
    try:
        df = db_manager.query_latest(limit=5)
        if df.empty:
            return "📭 저장된 글로벌 뉴스 데이터가 없습니다."
            
        report = ["🌍 **Global Top 5 Impact News**"]
        for _, row in df.iterrows():
            title = row['title']
            impact = row['impact_score']
            summary = row['summary_kr']
            ticker = row['ticker']
            
            report.append(f"🔥 **[{ticker}] {title}**")
            report.append(f"   (파급력: {impact}점) -> {summary}")
            report.append("")
            
        return "\n".join(report)
    except Exception as e:
        return f"뉴스 로드 중 오류 발생: {str(e)}"

if __name__ == "__main__":
    mcp.run()
