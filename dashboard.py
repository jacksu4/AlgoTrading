# pip install streamlit backtrader yfinance pandas plotly
import streamlit as st
import backtrader as bt
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime

# -----------------------------------------------------------------------------
# 1. Strategy Class
# -----------------------------------------------------------------------------
class DualMAStrategy(bt.Strategy):
    """
    Dual Moving Average Crossover Strategy.
    - Buy when Fast SMA crosses over Slow SMA.
    - Sell when Fast SMA crosses under Slow SMA.
    """
    params = (
        ('fast_period', 10),
        ('slow_period', 30),
    )

    def __init__(self):
        # Define the indicators
        self.sma_fast = bt.indicators.SimpleMovingAverage(
            self.data.close, period=self.params.fast_period
        )
        self.sma_slow = bt.indicators.SimpleMovingAverage(
            self.data.close, period=self.params.slow_period
        )
        
        # CrossOver Signal: 1.0 if Fast crosses above Slow, -1.0 if Fast crosses below Slow
        self.crossover = bt.indicators.CrossOver(self.sma_fast, self.sma_slow)

        # To keep track of trade data for plotting
        self.trades_history = []  # List of dicts: {date, price, type}
        self.equity_curve = []    # List of dicts: {date, value}

    def next(self):
        # Record Portfolio Value every day
        self.equity_curve.append({
            'date': self.data.datetime.date(0),
            'value': self.broker.getvalue()
        })

        # Trading Logic
        if not self.position:
            # Buy Signal (Golden Cross)
            if self.crossover > 0:
                self.buy()
        else:
            # Sell Signal (Death Cross)
            if self.crossover < 0:
                self.close()

    def notify_order(self, order):
        """
        Triggered when an order is submitted, accepted, completed, etc.
        We only care about Completed orders to record the trade.
        """
        if order.status in [order.Completed]:
            trade_type = 'BUY' if order.isbuy() else 'SELL'
            self.trades_history.append({
                'date': self.data.datetime.date(0),
                'price': order.executed.price,
                'type': trade_type,
                'size': order.executed.size,
                'comm': order.executed.comm
            })

# -----------------------------------------------------------------------------
# 2. Streamlit App Configuration
# -----------------------------------------------------------------------------
st.set_page_config(page_title="Quant Trading Dashboard", layout="wide")
st.title("📈 Dual Moving Average Crossover Strategy")

# -----------------------------------------------------------------------------
# 3. Sidebar Inputs
# -----------------------------------------------------------------------------
st.sidebar.header("Strategy Parameters")

symbol = st.sidebar.text_input("Stock Symbol", value="NVDA").upper()

start_date = st.sidebar.date_input("Start Date", value=pd.to_datetime("2023-01-01"))
end_date = st.sidebar.date_input("End Date", value=datetime.today())

fast_period = st.sidebar.slider("Fast SMA Period", min_value=5, max_value=50, value=10)
slow_period = st.sidebar.slider("Slow SMA Period", min_value=10, max_value=200, value=30)

initial_cash = st.sidebar.number_input("Initial Cash ($)", value=100000, step=1000)
commission = st.sidebar.number_input("Commission Fee (e.g., 0.0005 = 0.05%)", value=0.0005, format="%.4f")

run_button = st.sidebar.button("Run Backtest")

# -----------------------------------------------------------------------------
# 4. Main Execution Logic
# -----------------------------------------------------------------------------
if run_button:
    with st.spinner(f"Downloading data for {symbol} and running backtest..."):
        try:
            # A. Download Data
            data = yf.download(symbol, start=start_date, end=end_date, progress=False, auto_adjust=True)
            
            # Flatten MultiIndex columns if present (fix for yfinance returning (Price, Ticker) tuples)
            if isinstance(data.columns, pd.MultiIndex):
                data.columns = data.columns.get_level_values(0)
            
            if data.empty:
                st.error(f"No data found for {symbol}. Please check the symbol and dates.")
            else:
                # Ensure data is correctly formatted for Backtrader
                # yfinance auto_adjust=True returns: Open, High, Low, Close, Volume
                # Backtrader expects 'Close' column.
                
                # Create Cerebro Engine
                cerebro = bt.Cerebro()
                
                # Add Data Feed
                # We use PandasData. We need to ensure the dataframe index is datetime.
                # We map the columns explicitly to match yfinance's Capitalized headers
                feed = bt.feeds.PandasData(
                    dataname=data,
                    open='Open',
                    high='High',
                    low='Low',
                    close='Close',
                    volume='Volume',
                    openinterest=None
                )
                cerebro.adddata(feed)
                
                # Add Strategy
                cerebro.addstrategy(DualMAStrategy, fast_period=fast_period, slow_period=slow_period)
                
                # Set Broker Config
                cerebro.broker.setcash(initial_cash)
                cerebro.broker.setcommission(commission=commission)
                
                # Run Backtest
                # We capture the strategy instance to access our custom logs
                strategies = cerebro.run()
                strategy_instance = strategies[0]
                
                # -------------------------------------------------------------------------
                # 5. Visualization & Metrics
                # -------------------------------------------------------------------------
                
                # --- Metrics Calculation ---
                final_value = cerebro.broker.getvalue()
                total_return = ((final_value - initial_cash) / initial_cash) * 100
                net_profit = final_value - initial_cash
                
                # Display Metrics
                col1, col2, col3 = st.columns(3)
                col1.metric("Final Portfolio Value", f"${final_value:,.2f}")
                col2.metric("Total Return", f"{total_return:.2f}%")
                col3.metric("Net Profit", f"${net_profit:,.2f}")
                
                # --- Prepare Data for Plotting ---
                # Extract price data for plotting
                plot_data = data.copy()
                plot_data['Fast_SMA'] = plot_data['Close'].rolling(window=fast_period).mean()
                plot_data['Slow_SMA'] = plot_data['Close'].rolling(window=slow_period).mean()
                
                # Extract Trades
                trades = strategy_instance.trades_history
                buy_dates = [t['date'] for t in trades if t['type'] == 'BUY']
                buy_prices = [t['price'] for t in trades if t['type'] == 'BUY']
                sell_dates = [t['date'] for t in trades if t['type'] == 'SELL']
                sell_prices = [t['price'] for t in trades if t['type'] == 'SELL']
                
                # --- Chart 1: Price & Signals ---
                fig_price = go.Figure()
                
                # Candlestick
                fig_price.add_trace(go.Candlestick(
                    x=plot_data.index,
                    open=plot_data['Open'],
                    high=plot_data['High'],
                    low=plot_data['Low'],
                    close=plot_data['Close'],
                    name='Price'
                ))
                
                # Fast SMA
                fig_price.add_trace(go.Scatter(
                    x=plot_data.index,
                    y=plot_data['Fast_SMA'],
                    line=dict(color='orange', width=1),
                    name=f'Fast SMA ({fast_period})'
                ))
                
                # Slow SMA
                fig_price.add_trace(go.Scatter(
                    x=plot_data.index,
                    y=plot_data['Slow_SMA'],
                    line=dict(color='blue', width=1),
                    name=f'Slow SMA ({slow_period})'
                ))
                
                # Buy Markers
                fig_price.add_trace(go.Scatter(
                    x=buy_dates,
                    y=buy_prices,
                    mode='markers',
                    marker=dict(symbol='triangle-up', color='green', size=12),
                    name='Buy Signal'
                ))
                
                # Sell Markers
                fig_price.add_trace(go.Scatter(
                    x=sell_dates,
                    y=sell_prices,
                    mode='markers',
                    marker=dict(symbol='triangle-down', color='red', size=12),
                    name='Sell Signal'
                ))
                
                fig_price.update_layout(
                    title=f"{symbol} Price & Trade Signals",
                    xaxis_title="Date",
                    yaxis_title="Price",
                    height=600,
                    template="plotly_dark"
                )
                
                st.plotly_chart(fig_price, use_container_width=True)
                
                # --- Chart 2: Equity Curve ---
                equity_df = pd.DataFrame(strategy_instance.equity_curve)
                if not equity_df.empty:
                    fig_equity = go.Figure()
                    fig_equity.add_trace(go.Scatter(
                        x=equity_df['date'],
                        y=equity_df['value'],
                        mode='lines',
                        line=dict(color='cyan', width=2),
                        fill='tozeroy', # Fill area below line
                        name='Portfolio Value'
                    ))
                    
                    fig_equity.update_layout(
                        title="Portfolio Value Over Time",
                        xaxis_title="Date",
                        yaxis_title="Value ($)",
                        height=400,
                        template="plotly_dark"
                    )
                    
                    st.plotly_chart(fig_equity, use_container_width=True)
                
                # --- Trade Log Table ---
                if trades:
                    st.subheader("Trade History")
                    trades_df = pd.DataFrame(trades)
                    st.dataframe(trades_df)
                else:
                    st.info("No trades were executed during this period.")

        except Exception as e:
            st.error(f"An error occurred: {e}")
