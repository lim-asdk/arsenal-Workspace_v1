import sqlite3
import pandas as pd
import os
from pathlib import Path
import sys


def _log(message: str) -> None:
    print(message, file=sys.stderr)

class DBManager:
    def __init__(self, db_path: str = None):
        if db_path is None:
            config_path = Path(__file__).parent.parent.parent / 'config.yaml'
            import yaml
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    db_rel_path = config.get('output', {}).get('db_path', 'data/global_analysis.db')
                    db_path = str(Path(__file__).parent.parent.parent / db_rel_path)
            except:
                db_path = str(Path(__file__).parent.parent.parent / 'data/global_analysis.db')
        
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()
        
    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS global_analysis (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT,
                title TEXT,
                link TEXT,
                publisher TEXT,
                pubDate TEXT,
                pubDateKST TEXT,
                sentiment_score REAL,
                impact_score REAL,
                summary_kr TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_ticker ON global_analysis (ticker)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pubDate ON global_analysis (pubDate)')
        
        conn.commit()
        conn.close()
        
    def save_dataframe(self, df: pd.DataFrame):
        if df.empty:
            return
            
        conn = sqlite3.connect(self.db_path)
        
        # Rename/Map columns
        rename_map = {
            'sentiment': 'sentiment_score',
            'impact': 'impact_score'
        }
        df_save = df.rename(columns=rename_map)
        
        # Ensure columns exist
        cols = ['ticker', 'title', 'link', 'publisher', 'pubDate', 'pubDateKST', 'sentiment_score', 'impact_score', 'summary_kr']
        existing_cols = [c for c in cols if c in df_save.columns]
        
        df_save[existing_cols].to_sql('global_analysis', conn, if_exists='append', index=False)
        conn.close()
        _log(f"Saved {len(df)} records to {self.db_path}")

    def query_latest(self, limit: int = 5) -> pd.DataFrame:
        """
        Retrieve the latest analysis results sorted by impact score.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            query = f"""
                SELECT * FROM global_analysis 
                ORDER BY impact_score DESC, pubDate DESC 
                LIMIT {limit}
            """
            df = pd.read_sql_query(query, conn)
            conn.close()
            return df
        except Exception as e:
            _log(f"Error querying database: {e}")
            return pd.DataFrame()

