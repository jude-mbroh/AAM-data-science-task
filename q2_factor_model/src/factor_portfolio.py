import numpy as np
import pandas as pd


class FactorPortfolioAnalyser:

    def __init__(
        self,
        X_factors: pd.DataFrame,
        betas: pd.Series,
        fund_returns: pd.Series
    ):

        self.X_factors = X_factors
        self.betas = betas
        self.fund_returns = fund_returns

        self.factor_portfolio = None

    def construct_factor_portfolio(self):
        """
        Construct portfolio returns using regression betas.
        """

        X_selected = self.X_factors[self.betas.index]

        self.factor_portfolio = X_selected.dot(
            self.betas
        )

        return self.factor_portfolio

    @staticmethod
    def sharpe_ratio(series):
        """
        Annualised Sharpe ratio.
        Assumes monthly returns.
        """

        return (
            series.mean()
            / series.std()
            * np.sqrt(12)
        )

    def fund_sharpe_ratio(self):

        return self.sharpe_ratio(
            self.fund_returns
        )

    def factor_portfolio_sharpe_ratio(self):

        if self.factor_portfolio is None:
            self.construct_factor_portfolio()

        return self.sharpe_ratio(
            self.factor_portfolio
        )

    def comparison_table(self):

        if self.factor_portfolio is None:
            self.construct_factor_portfolio()

        comparison = pd.DataFrame({

            "Mean Return": [
                self.fund_returns.mean(),
                self.factor_portfolio.mean()
            ],

            "Volatility": [
                self.fund_returns.std(),
                self.factor_portfolio.std()
            ],

            "Sharpe Ratio": [
                self.fund_sharpe_ratio(),
                self.factor_portfolio_sharpe_ratio()
            ]

        },

        index=[
            "Hedge Fund",
            "Factor Portfolio"
        ])

        return comparison

    def preferred_strategy(self):

        comparison = self.comparison_table()

        winner = comparison[
            "Sharpe Ratio"
        ].idxmax()

        return winner