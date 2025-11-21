import yfinance as yf
import pandas as pd

symbol = "NVDA"
start_date = "2023-01-01"
end_date = "2025-11-21"

print(f"Downloading data for {symbol}...")
data = yf.download(symbol, start=start_date, end=end_date, progress=False, auto_adjust=True)

print("\nData Head:")
print(data.head())

print("\nData Columns:")
print(data.columns)

print("\nData Columns Type:")
print(type(data.columns))

if isinstance(data.columns, pd.MultiIndex):
    print("\nDetected MultiIndex columns. Flattening...")
    data.columns = data.columns.get_level_values(0)
    print("\nNew Columns:")
    print(data.columns)
