import numpy as np
import pandas as pd


class RiskAnalyser:

    def __init__(
        self,
        fund_returns: pd.Series,
        factor_portfolio_returns: pd.Series
    ):

        self.fund_returns = fund_returns
        self.factor_portfolio_returns = factor_portfolio_returns

    @staticmethod
    def annual_volatility(series):
        """
        Annualised volatility assuming monthly returns.
        """

        return (
            series.std()
            * np.sqrt(12)
        )

    @staticmethod
    def max_drawdown(series):
        """
        Maximum historical drawdown.
        """

        wealth = (
            1 + series
        ).cumprod()

        running_peak = wealth.cummax()

        drawdown = (
            wealth / running_peak
            - 1
        )

        return drawdown.min()

    @staticmethod
    def value_at_risk(
        series,
        confidence=0.95
    ):
        """
        Historical Value-at-Risk.
        """

        return np.percentile(
            series,
            (1 - confidence) * 100
        )

    def risk_summary(self):

        return pd.DataFrame({

            "Annual Volatility": [

                self.annual_volatility(
                    self.fund_returns
                ),

                self.annual_volatility(
                    self.factor_portfolio_returns
                )
            ],

            "Maximum Drawdown": [

                self.max_drawdown(
                    self.fund_returns
                ),

                self.max_drawdown(
                    self.factor_portfolio_returns
                )
            ],

            "VaR (95%)": [

                self.value_at_risk(
                    self.fund_returns
                ),

                self.value_at_risk(
                    self.factor_portfolio_returns
                )
            ]

        },

        index=[
            "Hedge Fund",
            "Factor Portfolio"
        ])

    def less_risky_by_volatility(self):

        risk_table = self.risk_summary()

        return risk_table[
            "Annual Volatility"
        ].idxmin()

    def less_risky_by_drawdown(self):

        risk_table = self.risk_summary()

        return risk_table[
            "Maximum Drawdown"
        ].idxmax()

    def less_risky_by_var(self):

        risk_table = self.risk_summary()

        return risk_table[
            "VaR (95%)"
        ].idxmax()