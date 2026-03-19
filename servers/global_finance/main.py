import sys
from pathlib import Path
import pandas as pd
import os

# Add src to path
sys.path.append(str(Path(__file__).parent))

from src.collectors.finance_collector import FinanceCollector
from src.engine.global_analyzer import GlobalAnalyzer
from src.database.db_manager import DBManager
from src.utils.date_utils import format_to_kst

def main():
    print("=== Global Finance Pack Phase 1 Start ===")
    
    # Initialize components
    try:
        collector = FinanceCollector()
        analyzer = GlobalAnalyzer()
        db_manager = DBManager()
    except Exception as e:
        print(f"Initialization Error: {e}")
        return

    # 1. Collect News
    print("\n1. Collecting US Market News...")
    df_news = collector.get_news_dataframe()
    
    if df_news.empty:
        print("No news found.")
        return
        
    print(f"Collected {len(df_news)} news items.")
    
    # 2. Analyze News
    print("\n2. Analyzing News (Sentiment, Impact, Translation)...")
    results = []
    
    for idx, row in df_news.iterrows():
        print(f"Analyzing: {row['title'][:50]}...")
        analysis = analyzer.analyze_news(row['title'])
        
        # Merge analysis results
        row_dict = row.to_dict()
        row_dict.update(analysis)
        results.append(row_dict)
        
    df_analyzed = pd.DataFrame(results)
    
    # 3. Apply Date Conversion (EST/UTC -> KST)
    print("\n3. Converting Timezone to KST...")
    if 'pubDate' in df_analyzed.columns:
        df_analyzed['pubDateKST'] = df_analyzed['pubDate'].apply(format_to_kst)
        
    # 4. Save to Database
    print("\n4. Saving to SQLite Database...")
    db_manager.save_dataframe(df_analyzed)
    
    # 5. Save to CSV
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    csv_path = output_dir / "global_analysis_result.csv"
    df_analyzed.to_csv(csv_path, index=False, encoding='utf-8-sig')
    print(f"Saved CSV to {csv_path}")
    
    # Display Top 3
    print("\n=== Top 3 Analysis Results ===")
    for idx, row in df_analyzed.head(3).iterrows():
        print(f"Title: {row['title']}")
        print(f"Sentiment: {row.get('sentiment', 0)} | Impact: {row.get('impact', 0)}")
        print(f"Summary (KR): {row.get('summary_kr', 'N/A')}")
        print(f"Time (KST): {row.get('pubDateKST', 'N/A')}")
        print("-" * 50)
        
    print("\n=== Phase 1 Execution Completed ===")

if __name__ == "__main__":
    main()
